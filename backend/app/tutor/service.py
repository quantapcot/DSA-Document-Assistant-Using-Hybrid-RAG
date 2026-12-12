"""Orchestration service for AI Code Tutor Foundation (State 6.6.1)."""
from __future__ import annotations

import logging
import time
from uuid import UUID, uuid4

from app.auth.errors import auth_error
from app.core.config import settings
from app.generation.llm_client import LLMError, request_deadline
from app.practice.catalog import CatalogService

from .context_builder import JudgeResultProvider, TutorContextBuilder
from .llm_gateway import GroqTutorGateway, TutorLLMProvider, map_llm_error
from .prompt_builder import TutorPromptBuilder
from .quota import TutorRateLimiterProtocol, enforce_token_budget
from .schemas import (
    ENABLED_TUTOR_MODES,
    MAX_ADMISSION_TOKENS,
    MAX_COMPLETION_TOKENS,
    TutorAssistRequest,
    TutorAssistResponse,
    TutorMode,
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

    def _validate_mode_and_feature_gates(self, request: TutorAssistRequest) -> None:
        # 1. Mode registry gate (only explain_code and context_qa enabled in 6.6.1)
        if request.mode not in ENABLED_TUTOR_MODES:
            raise auth_error(
                422,
                "tutor_mode_not_available",
                f"Chế độ Tutor '{request.mode.value}' chưa được kích hoạt ở giai đoạn hiện tại.",
            )

        # 2. C04: Provisional Judge contract gate
        if request.submission_id is not None:
            raise auth_error(
                422,
                "judge_integration_unavailable",
                "Tích hợp Judge (submission_id) chưa khả dụng ở giai đoạn hiện tại.",
            )

        # 3. Explicit RAG gate (no silent ignore)
        if request.include_rag_knowledge:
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
        if (
            request.mode in {TutorMode.EXPLAIN_CODE, TutorMode.DEBUG_ASSISTANCE, TutorMode.CODE_REVIEW}
            and not request.source_code.strip()
        ):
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

    def assist(
        self,
        *,
        user_id: UUID,
        request: TutorAssistRequest,
        request_id: str | None = None,
    ) -> TutorAssistResponse:
        trace_id = request_id or f"tutor_{uuid4().hex[:16]}"

        # Step 1: Feature gates & mode-specific validation (before DB/rate-limit/LLM)
        self._validate_mode_and_feature_gates(request)

        # Step 2: Per-user rate limit (atomic PostgreSQL bucket in production)
        self.rate_limiter.check(user_id)

        # Step 3: Load trusted public problem context via dsa_practice_api
        context = self.context_builder.build(self.catalog, request)

        # Step 4: Build trusted prompt & strict JSON schema
        built = self.prompt_builder.build(context)

        # Step 5: Enforce single-margin admission token budget (<= 3,800 tokens) before provider call
        reserved_estimate = enforce_token_budget(
            built.messages,
            built.response_format,
            max_completion_tokens=self.max_completion_tokens,
            max_admission_tokens=self.max_admission_tokens,
        )

        # Step 6: Invoke LLM gateway under request deadline
        deadline_token = request_deadline.set(time.monotonic() + self.request_timeout_seconds)
        try:
            raw_output = self.llm_provider.generate(
                built.system_prompt,
                built.user_prompt,
                response_format=built.response_format,
                max_tokens=self.max_completion_tokens,
                temperature=0.2,
            )
        except LLMError as exc:
            logger.warning(
                "tutor_llm_error request_id=%s mode=%s language=%s code=%s",
                trace_id,
                request.mode.value,
                request.language.value,
                exc.code,
            )
            raise map_llm_error(exc) from None
        finally:
            request_deadline.reset(deadline_token)

        # Step 7: Strictly validate LLM output and build server-controlled response
        response = self.response_validator.validate_and_build(
            raw_output,
            context=context,
            request_id=trace_id,
        )
        # Privacy-safe log: NEVER log raw source_code, user_question, prompt, or secrets
        logger.info(
            "tutor_assist_ok request_id=%s mode=%s language=%s problem_id=%s reserved_est=%d",
            trace_id,
            request.mode.value,
            request.language.value,
            context.problem.id,
            reserved_estimate,
        )
        return response
