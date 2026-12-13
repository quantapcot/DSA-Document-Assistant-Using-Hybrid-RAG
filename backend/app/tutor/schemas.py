"""Pydantic request/response schemas and 8-mode registry for AI Code Tutor (State 6.6.3)."""
from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.core.config import settings
from app.practice.schemas import SupportedLanguage
from app.schemas.contracts import Citation


MAX_SOURCE_CODE_BYTES = 32 * 1024  # 32 KiB UTF-8
MAX_USER_QUESTION_CHARS = 1000
MAX_HTTP_BODY_BYTES = 64 * 1024  # 64 KiB raw HTTP request body
MAX_ADMISSION_TOKENS = 3800
MAX_COMPLETION_TOKENS = 1500

DEFAULT_TUTOR_DISCLAIMER = (
    "Nhận định này do AI Code Tutor suy luận tĩnh từ đề bài công khai và mã nguồn hiện tại; "
    "chưa có kết quả chấm từ Judge và chưa đối chiếu tài liệu Hybrid RAG."
)

JUDGE_GROUNDED_TUTOR_DISCLAIMER = (
    "Nhận định này kết hợp kết quả chấm công khai đã được hệ thống Judge xác thực (không truy cập hidden testcases) "
    "cùng suy luận của AI Code Tutor; kết quả cuối cùng luôn phụ thuộc vào hệ thống chấm chính thức."
)


class TutorMode(StrEnum):
    EXPLAIN_CODE = "explain_code"
    DEBUG_ASSISTANCE = "debug_assistance"
    PROGRESSIVE_HINTS = "progressive_hints"
    ALGORITHM_EXPLANATION = "algorithm_explanation"
    COMPLEXITY_ANALYSIS = "complexity_analysis"
    CODE_REVIEW = "code_review"
    OPTIMIZATION_SUGGESTIONS = "optimization_suggestions"
    DSA_KNOWLEDGE = "dsa_knowledge"
    CONTEXT_QA = "context_qa"


# C14 & Phase 8: Exactly 8/9 modes enabled in State 6.6.3; dsa_knowledge waits for State 6.6.4.
ENABLED_TUTOR_MODES: frozenset[TutorMode] = frozenset({
    TutorMode.EXPLAIN_CODE,
    TutorMode.CONTEXT_QA,
    TutorMode.DEBUG_ASSISTANCE,
    TutorMode.CODE_REVIEW,
    TutorMode.PROGRESSIVE_HINTS,
    TutorMode.ALGORITHM_EXPLANATION,
    TutorMode.COMPLEXITY_ANALYSIS,
    TutorMode.OPTIMIZATION_SUGGESTIONS,
})

# Modes that strictly require non-empty source_code
SOURCE_REQUIRED_MODES: frozenset[TutorMode] = frozenset({
    TutorMode.EXPLAIN_CODE,
    TutorMode.DEBUG_ASSISTANCE,
    TutorMode.CODE_REVIEW,
    TutorMode.COMPLEXITY_ANALYSIS,
    TutorMode.OPTIMIZATION_SUGGESTIONS,
})

# C18: Mode-specific completion budgets (shared identically by admission & provider reservation)
MODE_COMPLETION_BUDGETS: dict[TutorMode, int] = {
    TutorMode.EXPLAIN_CODE: 1024,
    TutorMode.CONTEXT_QA: 1024,
    TutorMode.ALGORITHM_EXPLANATION: 1024,
    TutorMode.COMPLEXITY_ANALYSIS: 1024,
    TutorMode.DEBUG_ASSISTANCE: 1280,
    TutorMode.CODE_REVIEW: 1280,
    TutorMode.OPTIMIZATION_SUGGESTIONS: 1280,
    TutorMode.PROGRESSIVE_HINTS: 1024,
    TutorMode.DSA_KNOWLEDGE: 1024,
}

HINT_LEVEL_COMPLETION_BUDGETS: dict[int, int] = {
    1: 512,
    2: 768,
    3: 1024,
}


def resolve_completion_budget(
    mode: TutorMode,
    hint_level: int = 1,
    *,
    max_completion_cap: int | None = None,
) -> int:
    """Return the exact completion token reservation for a (mode, hint_level) pair."""
    if mode == TutorMode.PROGRESSIVE_HINTS:
        budget = HINT_LEVEL_COMPLETION_BUDGETS.get(hint_level, 1024)
    else:
        budget = MODE_COMPLETION_BUDGETS.get(mode, 1024)
    cap = max_completion_cap if max_completion_cap is not None else settings.TUTOR_MAX_COMPLETION_TOKENS
    return min(budget, cap)


class TutorModeDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: TutorMode
    enabled: bool
    label_vi: str
    description_vi: str
    requires_source_code: bool
    requires_user_question: bool
    supports_hint_level: bool
    uses_judge_context: bool
    uses_rag_knowledge: bool
    completion_budget: int


class TutorInputLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_source_code_bytes: int = MAX_SOURCE_CODE_BYTES
    max_user_question_chars: int = MAX_USER_QUESTION_CHARS
    max_http_body_bytes: int = MAX_HTTP_BODY_BYTES
    max_admission_tokens: int
    max_completion_tokens: int


class TutorModesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    modes: list[TutorModeDescriptor]
    limits: TutorInputLimits
    rag_integration_status: Literal["not_available", "active"] = "not_available"
    judge_integration_status: Literal["provisional_unavailable", "active"] = "provisional_unavailable"


def get_mode_registry(*, rag_active: bool = False, judge_active: bool = False) -> TutorModesResponse:
    """Build mode registry dynamically from current runtime configuration (C24, 6.6.4B, 6.6.2B)."""
    cap = settings.TUTOR_MAX_COMPLETION_TOKENS
    active_modes = (
        ENABLED_TUTOR_MODES | {TutorMode.DSA_KNOWLEDGE}
        if rag_active
        else ENABLED_TUTOR_MODES
    )
    descriptors = [
        TutorModeDescriptor(
            mode=TutorMode.EXPLAIN_CODE,
            enabled=TutorMode.EXPLAIN_CODE in active_modes,
            label_vi="Giải thích mã nguồn",
            description_vi="Giải thích từng khối lệnh, luồng dữ liệu và cách hoạt động của mã nguồn hiện tại.",
            requires_source_code=True,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=False,
            uses_rag_knowledge=False,
            completion_budget=resolve_completion_budget(TutorMode.EXPLAIN_CODE, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.CONTEXT_QA,
            enabled=TutorMode.CONTEXT_QA in active_modes,
            label_vi="Hỏi đáp theo ngữ cảnh",
            description_vi=(
                "Trả lời câu hỏi cụ thể dựa trên đề bài công khai, mã nguồn hiện tại và tùy chọn Hybrid RAG."
                if rag_active
                else "Trả lời câu hỏi cụ thể dựa trên đề bài công khai và mã nguồn hiện tại (chưa dùng RAG)."
            ),
            requires_source_code=False,
            requires_user_question=True,
            supports_hint_level=False,
            uses_judge_context=judge_active,
            uses_rag_knowledge=rag_active,
            completion_budget=resolve_completion_budget(TutorMode.CONTEXT_QA, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.DEBUG_ASSISTANCE,
            enabled=TutorMode.DEBUG_ASSISTANCE in active_modes,
            label_vi="Hỗ trợ gỡ lỗi",
            description_vi=(
                "Gỡ lỗi dựa trên phân tích tĩnh và kết quả chấm công khai đã xác thực từ Judge (không lộ hidden testcases)."
                if judge_active
                else "Phân tích tĩnh nghi vấn lỗi cú pháp, logic, trường hợp biên, tràn số và lỗi thường gặp Python/C++ (chưa tích hợp Judge)."
            ),
            requires_source_code=True,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=judge_active,
            uses_rag_knowledge=False,
            completion_budget=resolve_completion_budget(TutorMode.DEBUG_ASSISTANCE, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.CODE_REVIEW,
            enabled=TutorMode.CODE_REVIEW in active_modes,
            label_vi="Đánh giá mã nguồn",
            description_vi="Đánh giá tổng quan mã nguồn, điểm hợp lý, vấn đề cần lưu ý, nghi vấn lỗi, dòng liên quan và gợi ý cải thiện.",
            requires_source_code=True,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=judge_active,
            uses_rag_knowledge=False,
            completion_budget=resolve_completion_budget(TutorMode.CODE_REVIEW, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.PROGRESSIVE_HINTS,
            enabled=TutorMode.PROGRESSIVE_HINTS in active_modes,
            label_vi="Gợi ý từng bước",
            description_vi="Gợi ý theo 3 cấp độ (L1 hướng tiếp cận, L2 cấu trúc/bất biến, L3 khung mã giả từng phần) không đưa lời giải hoàn chỉnh.",
            requires_source_code=False,
            requires_user_question=False,
            supports_hint_level=True,
            uses_judge_context=False,
            uses_rag_knowledge=rag_active,
            completion_budget=resolve_completion_budget(TutorMode.PROGRESSIVE_HINTS, hint_level=3, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.ALGORITHM_EXPLANATION,
            enabled=TutorMode.ALGORITHM_EXPLANATION in active_modes,
            label_vi="Giải thích thuật toán",
            description_vi=(
                "Giải thích nguyên lý thuật toán, điều kiện áp dụng, cấu trúc dữ liệu, bất biến và ví dụ minh họa (hỗ trợ Hybrid RAG)."
                if rag_active
                else "Giải thích nguyên lý thuật toán, điều kiện áp dụng, cấu trúc dữ liệu, bất biến và ví dụ minh họa (chưa dùng RAG)."
            ),
            requires_source_code=False,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=False,
            uses_rag_knowledge=rag_active,
            completion_budget=resolve_completion_budget(TutorMode.ALGORITHM_EXPLANATION, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.COMPLEXITY_ANALYSIS,
            enabled=TutorMode.COMPLEXITY_ANALYSIS in active_modes,
            label_vi="Phân tích độ phức tạp",
            description_vi=(
                "Phân tích độ phức tạp tiệm cận (Time/Auxiliary Space) kết hợp số đo công khai từ Judge khi có."
                if judge_active
                else "Phân tích độ phức tạp tiệm cận (Time/Auxiliary Space Complexity) từ mã nguồn tĩnh, không giả lập kết quả runtime Judge."
            ),
            requires_source_code=True,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=judge_active,
            uses_rag_knowledge=False,
            completion_budget=resolve_completion_budget(TutorMode.COMPLEXITY_ANALYSIS, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.OPTIMIZATION_SUGGESTIONS,
            enabled=TutorMode.OPTIMIZATION_SUGGESTIONS in active_modes,
            label_vi="Đề xuất tối ưu",
            description_vi="Chỉ ra nút thắt hiệu năng, đề xuất thuật toán/cấu trúc dữ liệu thay thế, đánh đổi Time/Space và rủi ro tính đúng đắn.",
            requires_source_code=True,
            requires_user_question=False,
            supports_hint_level=False,
            uses_judge_context=judge_active,
            uses_rag_knowledge=rag_active,
            completion_budget=resolve_completion_budget(TutorMode.OPTIMIZATION_SUGGESTIONS, max_completion_cap=cap),
        ),
        TutorModeDescriptor(
            mode=TutorMode.DSA_KNOWLEDGE,
            enabled=TutorMode.DSA_KNOWLEDGE in active_modes,
            label_vi="Kiến thức DSA (Hybrid RAG)",
            description_vi=(
                "Truy xuất lý thuyết DSA có trích dẫn từ kho tri thức hệ thống Hybrid RAG đã được phê duyệt."
                if rag_active
                else "Truy xuất lý thuyết DSA có trích dẫn từ tài liệu học tập (chưa kích hoạt Hybrid RAG)."
            ),
            requires_source_code=False,
            requires_user_question=True,
            supports_hint_level=False,
            uses_judge_context=False,
            uses_rag_knowledge=rag_active,
            completion_budget=resolve_completion_budget(TutorMode.DSA_KNOWLEDGE, max_completion_cap=cap),
        ),
    ]
    return TutorModesResponse(
        modes=descriptors,
        limits=TutorInputLimits(
            max_source_code_bytes=MAX_SOURCE_CODE_BYTES,
            max_user_question_chars=MAX_USER_QUESTION_CHARS,
            max_http_body_bytes=MAX_HTTP_BODY_BYTES,
            max_admission_tokens=settings.TUTOR_MAX_ADMISSION_TOKENS,
            max_completion_tokens=settings.TUTOR_MAX_COMPLETION_TOKENS,
        ),
        rag_integration_status="active" if rag_active else "not_available",
        judge_integration_status="active" if judge_active else "provisional_unavailable",
    )


class TutorAssistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    problem_id: UUID
    problem_version_id: UUID
    language: SupportedLanguage
    source_code: str = Field(default="")
    mode: TutorMode
    hint_level: StrictInt = Field(default=1, ge=1, le=3)
    user_question: str | None = Field(default=None)
    submission_id: UUID | None = Field(default=None)
    include_rag_knowledge: bool = Field(default=False)
    study_session_token: str | None = Field(default=None)

    @field_validator("source_code")
    @classmethod
    def validate_source_code(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("source_code must not contain null bytes")
        if len(value.encode("utf-8")) > MAX_SOURCE_CODE_BYTES:
            raise ValueError("source_code_too_large")
        return value

    @field_validator("user_question")
    @classmethod
    def validate_user_question(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise ValueError("user_question must not contain null bytes")
        cleaned = value.strip()
        if len(cleaned) > MAX_USER_QUESTION_CHARS:
            raise ValueError("user_question exceeds maximum length")
        return cleaned or None

    @field_validator("study_session_token")
    @classmethod
    def validate_study_session_token(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise ValueError("study_session_token must not contain null bytes")
        cleaned = value.strip()
        return cleaned or None


# ---------------------------------------------------------------------------
# Strict LLM Output Schemas (separated from API Response)
# ---------------------------------------------------------------------------

AllowedProvenance663 = Literal["ai_inferred", "problem_statement"]
DiagnosticCategory = Literal["compilation", "runtime", "logic", "edge_case", "performance", "style"]
DiagnosticSeverity = Literal["high", "medium", "low"]
ComplexityConfidence = Literal["high", "medium", "low"]


class LLMTutorSection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=160)
    content_md: str = Field(min_length=1, max_length=4000)
    source_basis: AllowedProvenance663 = "ai_inferred"


class LLMTutorDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category: DiagnosticCategory
    severity: DiagnosticSeverity
    line_range: list[StrictInt] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
        description="Null or exactly two 1-based integers [start_line, end_line] (use [k, k] for a single line).",
    )
    message: str = Field(min_length=1, max_length=600)
    suggestion: str = Field(min_length=1, max_length=600)


class LLMComplexityEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    time_complexity: str = Field(min_length=1, max_length=120)
    space_complexity: str = Field(min_length=1, max_length=120)
    meets_problem_limits: bool | None = None
    confidence: ComplexityConfidence
    reasoning: str = Field(min_length=1, max_length=600)


class LLMTutorPayload(BaseModel):
    """Schema strictly enforced on raw LLM JSON output (no server-owned metadata)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    summary: str = Field(min_length=1, max_length=600)
    sections: list[LLMTutorSection] = Field(min_length=1, max_length=6)
    diagnostics: list[LLMTutorDiagnostic] = Field(default_factory=list, max_length=10)
    complexity: LLMComplexityEstimate | None = None
    next_steps: list[str] = Field(min_length=1, max_length=4)

    @field_validator("next_steps")
    @classmethod
    def validate_next_steps(cls, steps: list[str]) -> list[str]:
        cleaned = [step.strip() for step in steps]
        if any(not step or len(step) > 300 for step in cleaned):
            raise ValueError("Each next_step must be 1..300 non-whitespace characters")
        return cleaned


# ---------------------------------------------------------------------------
# Public API Response Schemas (server-controlled provenance & identifiers)
# ---------------------------------------------------------------------------

ServerProvenance = Literal["ai_inferred", "problem_statement", "rag_grounded", "judge_confirmed"]


class TutorSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    content_md: str
    source_basis: ServerProvenance


class TutorDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: DiagnosticCategory
    severity: DiagnosticSeverity
    source: Literal["ai_inferred", "judge_confirmed"] = "ai_inferred"
    line_range: tuple[int, int] | None = None
    message: str
    suggestion: str


class ComplexityEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time_complexity: str
    space_complexity: str
    meets_problem_limits: bool | None = None
    confidence: ComplexityConfidence
    reasoning: str


class TutorAssistResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    problem_id: UUID
    problem_version_id: UUID
    language: SupportedLanguage
    mode: TutorMode
    hint_level: int
    generation_mode: Literal["llm", "abstained"] = "llm"
    generation_error: str | None = None
    judge_context_status: Literal["not_provided", "attached_verified"] = "not_provided"
    submission_id: UUID | None = None
    judge_verdict: str | None = None
    summary: str
    sections: list[TutorSection]
    diagnostics: list[TutorDiagnostic]
    complexity: ComplexityEstimate | None = None
    next_steps: list[str]
    citations: list[Citation] = Field(default_factory=list)
    disclaimer: str = DEFAULT_TUTOR_DISCLAIMER
