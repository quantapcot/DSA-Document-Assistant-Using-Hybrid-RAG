"""Orchestration service for AI Code Tutor (State 6.6.3 / C18 & C25)."""
from __future__ import annotations

import logging
import time
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.auth.errors import auth_error
from app.core.config import settings
from app.generation.llm_client import LLMError, request_deadline
from app.practice.catalog import CatalogService

from .context_builder import JudgeResultProvider, TutorContextBuilder
from .llm_gateway import GroqTutorGateway, TutorLLMProvider, map_llm_error
from .prompt_builder import TutorPromptBuilder
from .quota import TutorRateLimiterProtocol, enforce_token_budget
from .rag_adapter import (
    GroundingStatus,
    HybridRAGAdapter,
    RAG_OPTIONAL_MODES,
    RAG_REQUIRED_MODES,
)
from .schemas import (
    DEFAULT_TUTOR_DISCLAIMER,
    ENABLED_TUTOR_MODES,
    MAX_ADMISSION_TOKENS,
    MAX_COMPLETION_TOKENS,
    SOURCE_REQUIRED_MODES,
    TutorAssistRequest,
    TutorAssistResponse,
    TutorMode,
    TutorSection,
    resolve_completion_budget,
)
from .validator import StructuredResponseValidator

logger = logging.getLogger("app.tutor.service")


class TutorService:
    """Coordinate validation, rate limit, public context, prompt, budget, gateway, and validation."""

    def __init__(
        self,
        *,
        catalog: CatalogService,
        rate_limiter: TutorRateLimiterProtocol,
        llm_provider: TutorLLMProvider | None = None,
        judge_provider: JudgeResultProvider | None = None,
        rag_adapter: HybridRAGAdapter | None = None,
        context_builder: TutorContextBuilder | None = None,
        prompt_builder: TutorPromptBuilder | None = None,
        response_validator: StructuredResponseValidator | None = None,
        request_timeout_seconds: float | None = None,
        max_admission_tokens: int = MAX_ADMISSION_TOKENS,
        max_completion_tokens: int = MAX_COMPLETION_TOKENS,
    ):
        self.catalog = catalog
        self.rate_limiter = rate_limiter
        self.llm_provider = llm_provider or GroqTutorGateway()
        self.judge_provider = judge_provider
        self.rag_adapter = rag_adapter
        self.context_builder = context_builder or TutorContextBuilder()
        self.prompt_builder = prompt_builder or TutorPromptBuilder()
        self.response_validator = response_validator or StructuredResponseValidator()
        self.request_timeout_seconds = (
            request_timeout_seconds
            if request_timeout_seconds is not None
            else settings.TUTOR_REQUEST_TIMEOUT
        )
        self.max_admission_tokens = max_admission_tokens
        self.max_completion_tokens = max_completion_tokens

    @property
    def _rag_feature_active(self) -> bool:
        return self.rag_adapter is not None and self.rag_adapter.feature_enabled

    def _validate_mode_and_feature_gates(self, request: TutorAssistRequest) -> None:
        # 1. Mode registry gate (default runtime: 8/9 modes enabled; dsa_knowledge gated until 6.6.4B)
        enabled_modes = (
            ENABLED_TUTOR_MODES | {TutorMode.DSA_KNOWLEDGE}
            if self._rag_feature_active
            else ENABLED_TUTOR_MODES
        )
        if request.mode not in enabled_modes:
            raise auth_error(
                422,
                "tutor_mode_not_available",
                f"Chế độ Tutor '{request.mode.value}' chưa được kích hoạt ở giai đoạn hiện tại.",
            )

        # 2. C04 + State 6.6.2B: Real Judge gate (fail-closed when judge_provider is not configured)
        if request.submission_id is not None and self.judge_provider is None:
            raise auth_error(
                422,
                "judge_integration_unavailable",
                "Tích hợp Judge (submission_id) chưa khả dụng ở giai đoạn hiện tại.",
            )

        # 3. Explicit RAG gate (no silent ignore; disabled in default runtime)
        if request.include_rag_knowledge and not self._rag_feature_active:
            raise auth_error(
                422,
                "rag_integration_unavailable",
                "Tích hợp Hybrid RAG cho AI Code Tutor chưa khả dụng ở giai đoạn hiện tại.",
            )

        # 4. C03: Study Session trust boundary gate (deferred to State 6.7)
        if request.study_session_token is not None:
            raise auth_error(
                422,
                "study_session_not_supported",
                "Truy xuất tài liệu qua study_session_token chưa được hỗ trợ ở giai đoạn hiện tại.",
            )

        # 5. Mode-specific input requirements
        if request.mode in SOURCE_REQUIRED_MODES and not request.source_code.strip():
            raise auth_error(
                400,
                "invalid_tutor_mode_input",
                f"Chế độ '{request.mode.value}' yêu cầu source_code không được để trống.",
            )
        if request.mode == TutorMode.CONTEXT_QA and not request.user_question:
            raise auth_error(
                400,
                "invalid_tutor_mode_input",
                "Chế độ hỏi đáp theo ngữ cảnh yêu cầu user_question không được để trống.",
            )

    def _check_deadline(self, deadline: float) -> None:
        if time.monotonic() >= deadline:
            raise auth_error(
                504,
                "tutor_timeout",
                "AI Code Tutor đã vượt quá thời gian xử lý cho phép.",
            )

    def assist(
        self,
        *,
        user_id: UUID,
        request: TutorAssistRequest,
        request_id: str | None = None,
    ) -> TutorAssistResponse:
        trace_id = request_id or f"tutor_{uuid4().hex[:16]}"
        # C25: Full-pipeline request deadline covering all stages (not only the LLM call)
        deadline = time.monotonic() + self.request_timeout_seconds
        deadline_token = request_deadline.set(deadline)
        try:
            # Step 1: Feature gates & mode-specific validation (before DB/rate-limit/LLM)
            self._validate_mode_and_feature_gates(request)

            # Step 2: Per-user rate limit (atomic PostgreSQL bucket in production)
            self.rate_limiter.check(user_id)
            self._check_deadline(deadline)

            # Step 3: Load trusted public problem context + optional verified Judge result (State 6.6.2B)
            judge_context = None
            if request.submission_id is not None and self.judge_provider is not None:
                judge_context = self.judge_provider.get_sanitized_result(
                    user_id=user_id,
                    submission_id=request.submission_id,
                    problem_id=request.problem_id,
                    problem_version_id=request.problem_version_id,
                )
                if judge_context is None:
                    raise auth_error(
                        404,
                        "execution_not_found",
                        "Không tìm thấy kết quả chạy/nộp bài thuộc tài khoản và phiên bản đề bài hiện tại.",
                    )
                self._check_deadline(deadline)

            context = self.context_builder.build(self.catalog, request, judge_context=judge_context)
            self._check_deadline(deadline)

            # Step 4: Build compact trusted prompt & strict JSON schema
            built = self.prompt_builder.build(context)

            # Step 5: Resolve mode-specific completion budget & enforce admission token budget (C18)
            completion_budget = resolve_completion_budget(
                request.mode,
                request.hint_level,
                max_completion_cap=self.max_completion_tokens,
            )

            # Step 5b (State 6.6.4A gated): Optional/Required Hybrid RAG retrieval & budget-aware packing
            packed_evidences: tuple[dict, ...] | None = None
            require_citations = False
            use_rag = self._rag_feature_active and (
                request.mode in RAG_REQUIRED_MODES
                or (request.include_rag_knowledge and request.mode in RAG_OPTIONAL_MODES)
            )
            if use_rag and self.rag_adapter is not None:
                required_rag = request.mode in RAG_REQUIRED_MODES
                rag_res = self.rag_adapter.retrieve_and_pack(
                    context=context,
                    base_system_prompt=built.system_prompt,
                    base_user_prompt=built.user_prompt,
                    response_format=built.response_format,
                    completion_budget=completion_budget,
                    required=required_rag,
                    deadline=deadline,
                    message_builder=lambda block: self.prompt_builder.build(
                        context,
                        evidence_block=block,
                    ).messages,
                )
                if rag_res.grounding_status == GroundingStatus.RETRIEVAL_UNAVAILABLE:
                    self._check_deadline(deadline)
                    raise auth_error(
                        503,
                        "tutor_retrieval_unavailable",
                        rag_res.error_detail or "Hệ thống truy xuất Hybrid RAG hiện không khả dụng.",
                    )
                if required_rag and rag_res.grounding_status in {
                    GroundingStatus.ABSTAINED_NO_EVIDENCE,
                    GroundingStatus.ABSTAINED_BUDGET_EXCEEDED,
                }:
                    return TutorAssistResponse(
                        request_id=trace_id,
                        problem_id=context.problem.id,
                        problem_version_id=context.problem.version_id,
                        language=context.language,
                        mode=context.mode,
                        hint_level=context.hint_level,
                        generation_mode="abstained",
                        generation_error=rag_res.grounding_status.value,
                        judge_context_status="attached_verified" if judge_context is not None else "not_provided",
                        submission_id=judge_context.submission_id if judge_context is not None else None,
                        judge_verdict=judge_context.verdict if judge_context is not None else None,
                        summary=(
                            "Không tìm thấy đủ bằng chứng hợp lệ trong kho tri thức DSA hệ thống "
                            "trong giới hạn ngân sách token để trả lời có trích dẫn."
                        ),
                        sections=[
                            TutorSection(
                                title="Từ chối trả lời có kiểm soát (Abstention)",
                                content_md=(
                                    "Hệ thống không tạo câu trả lời không có nguồn dẫn ở chế độ tri thức DSA. "
                                    "Vui lòng cụ thể hóa câu hỏi hoặc rút gọn ngữ cảnh."
                                ),
                                source_basis="problem_statement",
                            )
                        ],
                        diagnostics=[],
                        complexity=None,
                        next_steps=["Thử đặt câu hỏi hẹp hơn theo chủ đề thuật toán của bài tập."],
                        citations=[],
                        disclaimer=DEFAULT_TUTOR_DISCLAIMER,
                    )
                if rag_res.has_evidence and rag_res.packed is not None:
                    candidate_built = self.prompt_builder.build(
                        context,
                        evidence_block=rag_res.packed.formatted_prompt_block,
                    )
                    if not required_rag:
                        try:
                            enforce_token_budget(
                                candidate_built.messages,
                                candidate_built.response_format,
                                max_completion_tokens=completion_budget,
                                max_admission_tokens=self.max_admission_tokens,
                            )
                        except HTTPException as exc:
                            is_budget_overflow = (
                                exc.status_code == 413
                                and isinstance(exc.detail, dict)
                                and exc.detail.get("code") == "token_budget_exceeded"
                            )
                            if not is_budget_overflow:
                                raise
                            logger.info(
                                "tutor_optional_rag_dropped_for_budget request_id=%s mode=%s",
                                trace_id,
                                request.mode.value,
                            )
                            candidate_built = None
                    if candidate_built is not None:
                        packed_evidences = rag_res.packed.evidences
                        require_citations = required_rag
                        built = candidate_built

            reserved_estimate = enforce_token_budget(
                built.messages,
                built.response_format,
                max_completion_tokens=completion_budget,
                max_admission_tokens=self.max_admission_tokens,
            )
            self._check_deadline(deadline)

            # Step 6: Invoke LLM gateway using the EXACT SAME completion_budget.
            # Phase 3.6: On `truncated_json` (reasoning models hitting tight per-mode completion caps),
            # perform at most 1 bounded concise-retry within remaining admission headroom & deadline.
            try:
                raw_output = self.llm_provider.generate(
                    built.system_prompt,
                    built.user_prompt,
                    response_format=built.response_format,
                    max_tokens=completion_budget,
                    temperature=0.2,
                )
            except LLMError as exc:
                if exc.code == "truncated_json" and (deadline - time.monotonic()) >= 8.0:
                    retry_user_prompt = (
                        built.user_prompt
                        + "\n\n<concise_retry_instruction>"
                        + "Previous JSON output was truncated at the token limit. "
                        + "Return a compact, complete JSON object matching the schema: "
                        + "brief summary (<= 2 sentences), 1 concise section, max 2 next_steps, no verbose prose."
                        + "</concise_retry_instruction>"
                    )
                    retry_messages = [
                        {"role": "system", "content": built.system_prompt},
                        {"role": "user", "content": retry_user_prompt},
                    ]
                    expanded_cap = min(
                        self.max_completion_tokens,
                        max(completion_budget + 512, 1280),
                    )
                    retry_budget = expanded_cap
                    try:
                        reserved_estimate = enforce_token_budget(
                            retry_messages,
                            built.response_format,
                            max_completion_tokens=retry_budget,
                            max_admission_tokens=self.max_admission_tokens,
                        )
                    except Exception:
                        retry_budget = completion_budget
                        try:
                            reserved_estimate = enforce_token_budget(
                                retry_messages,
                                built.response_format,
                                max_completion_tokens=retry_budget,
                                max_admission_tokens=self.max_admission_tokens,
                            )
                        except Exception:
                            # Extra concise instruction pushed admission over 3800 cap -> fail closed as tutor_invalid_output
                            raise auth_error(
                                502,
                                "tutor_invalid_output",
                                "AI Code Tutor tạm thời trả về phản hồi bị cắt ngắn vượt ngân sách token.",
                            ) from exc
                    logger.warning(
                        "tutor_truncated_json_retry request_id=%s mode=%s prev_budget=%d retry_budget=%d",
                        trace_id,
                        request.mode.value,
                        completion_budget,
                        retry_budget,
                    )
                    try:
                        raw_output = self.llm_provider.generate(
                            built.system_prompt,
                            retry_user_prompt,
                            response_format=built.response_format,
                            max_tokens=retry_budget,
                            temperature=0.2,
                        )
                        completion_budget = retry_budget
                    except LLMError as retry_exc:
                        logger.warning(
                            "tutor_llm_error request_id=%s mode=%s language=%s code=%s retry=1",
                            trace_id,
                            request.mode.value,
                            request.language.value,
                            retry_exc.code,
                        )
                        raise map_llm_error(retry_exc) from None
                else:
                    logger.warning(
                        "tutor_llm_error request_id=%s mode=%s language=%s code=%s",
                        trace_id,
                        request.mode.value,
                        request.language.value,
                        exc.code,
                    )
                    raise map_llm_error(exc) from None

            self._check_deadline(deadline)

            # Step 7: Strictly validate LLM output and build server-controlled response
            response = self.response_validator.validate_and_build(
                raw_output,
                context=context,
                request_id=trace_id,
                packed_evidences=packed_evidences,
                require_citations=require_citations,
            )
            # Privacy-safe log: NEVER log raw source_code, user_question, prompt, or secrets
            logger.info(
                "tutor_assist_ok request_id=%s mode=%s language=%s problem_id=%s reserved_est=%d comp_budget=%d",
                trace_id,
                request.mode.value,
                request.language.value,
                context.problem.id,
                reserved_estimate,
                completion_budget,
            )
            return response
        finally:
            request_deadline.reset(deadline_token)
