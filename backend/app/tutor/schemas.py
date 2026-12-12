"""Pydantic request/response schemas and mode registry for AI Code Tutor (State 6.6.1)."""
from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.practice.schemas import SupportedLanguage
from app.schemas.contracts import Citation


MAX_SOURCE_CODE_BYTES = 32 * 1024  # 32 KiB UTF-8
MAX_USER_QUESTION_CHARS = 1000
MAX_HTTP_BODY_BYTES = 64 * 1024  # 64 KiB raw HTTP request body
MAX_ADMISSION_TOKENS = 3800
MAX_COMPLETION_TOKENS = 1500

DEFAULT_TUTOR_DISCLAIMER = (
    "Nhận định này do AI Code Tutor suy luận từ mã nguồn hiện tại và đề bài công khai; "
    "kết quả chấm bài chính thức luôn thuộc về hệ thống Judge."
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


ENABLED_TUTOR_MODES: frozenset[TutorMode] = frozenset({
    TutorMode.EXPLAIN_CODE,
    TutorMode.CONTEXT_QA,
    TutorMode.DEBUG_ASSISTANCE,
    TutorMode.CODE_REVIEW,
})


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


class TutorInputLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_source_code_bytes: int = MAX_SOURCE_CODE_BYTES
    max_user_question_chars: int = MAX_USER_QUESTION_CHARS
    max_http_body_bytes: int = MAX_HTTP_BODY_BYTES
    max_admission_tokens: int = MAX_ADMISSION_TOKENS
    max_completion_tokens: int = MAX_COMPLETION_TOKENS


class TutorModesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    modes: list[TutorModeDescriptor]
    limits: TutorInputLimits
    rag_integration_status: Literal["not_available", "active"] = "not_available"
    judge_integration_status: Literal["provisional_unavailable", "active"] = "provisional_unavailable"


_MODE_REGISTRY: tuple[TutorModeDescriptor, ...] = (
    TutorModeDescriptor(
        mode=TutorMode.EXPLAIN_CODE,
        enabled=True,
        label_vi="Giải thích mã nguồn",
        description_vi="Giải thích từng khối lệnh, luồng dữ liệu và cách hoạt động của mã nguồn hiện tại.",
        requires_source_code=True,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.CONTEXT_QA,
        enabled=True,
        label_vi="Hỏi đáp theo ngữ cảnh",
        description_vi="Trả lời câu hỏi cụ thể dựa trên đề bài công khai và mã nguồn hiện tại.",
        requires_source_code=False,
        requires_user_question=True,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.DEBUG_ASSISTANCE,
        enabled=True,
        label_vi="Hỗ trợ gỡ lỗi",
        description_vi="Phân tích tĩnh nghi vấn lỗi cú pháp, logic, trường hợp biên, tràn số và lỗi thường gặp Python/C++ (chưa tích hợp Judge).",
        requires_source_code=True,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.PROGRESSIVE_HINTS,
        enabled=False,
        label_vi="Gợi ý từng bước",
        description_vi="Gợi ý theo 3 cấp độ từ hướng tiếp cận đến cấu trúc thuật toán (dự kiến State 6.6.3).",
        requires_source_code=False,
        requires_user_question=False,
        supports_hint_level=True,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.ALGORITHM_EXPLANATION,
        enabled=False,
        label_vi="Giải thích thuật toán",
        description_vi="Giải thích nguyên lý thuật toán phù hợp với bài tập (dự kiến State 6.6.3).",
        requires_source_code=False,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=True,
    ),
    TutorModeDescriptor(
        mode=TutorMode.COMPLEXITY_ANALYSIS,
        enabled=False,
        label_vi="Phân tích độ phức tạp",
        description_vi="Ước lượng độ phức tạp Big-O thời gian và không gian theo ràng buộc đề bài (dự kiến State 6.6.3).",
        requires_source_code=True,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.CODE_REVIEW,
        enabled=True,
        label_vi="Đánh giá mã nguồn",
        description_vi="Đánh giá tổng quan mã nguồn, điểm hợp lý, vấn đề cần lưu ý, nghi vấn lỗi, dòng liên quan và gợi ý cải thiện.",
        requires_source_code=True,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=False,
    ),
    TutorModeDescriptor(
        mode=TutorMode.OPTIMIZATION_SUGGESTIONS,
        enabled=False,
        label_vi="Đề xuất tối ưu",
        description_vi="Đề xuất cải tiến thuật toán hoặc cấu trúc dữ liệu (dự kiến State 6.6.3).",
        requires_source_code=True,
        requires_user_question=False,
        supports_hint_level=False,
        uses_judge_context=True,
        uses_rag_knowledge=True,
    ),
    TutorModeDescriptor(
        mode=TutorMode.DSA_KNOWLEDGE,
        enabled=False,
        label_vi="Kiến thức DSA (Hybrid RAG)",
        description_vi="Truy xuất lý thuyết DSA có trích dẫn từ tài liệu học tập (dự kiến State 6.6.4).",
        requires_source_code=False,
        requires_user_question=True,
        supports_hint_level=False,
        uses_judge_context=False,
        uses_rag_knowledge=True,
    ),
)


def get_mode_registry() -> TutorModesResponse:
    return TutorModesResponse(
        modes=list(_MODE_REGISTRY),
        limits=TutorInputLimits(),
        rag_integration_status="not_available",
        judge_integration_status="provisional_unavailable",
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

AllowedProvenance661 = Literal["ai_inferred", "problem_statement"]
DiagnosticCategory = Literal["compilation", "runtime", "logic", "edge_case", "performance", "style"]
DiagnosticSeverity = Literal["high", "medium", "low"]
ComplexityConfidence = Literal["high", "medium", "low"]


class LLMTutorSection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=160)
    content_md: str = Field(min_length=1, max_length=4000)
    source_basis: AllowedProvenance661 = "ai_inferred"


class LLMTutorDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category: DiagnosticCategory
    severity: DiagnosticSeverity
    line_range: list[StrictInt] | None = Field(default=None, min_length=2, max_length=2)
    message: str = Field(min_length=1, max_length=600)
    suggestion: str = Field(min_length=1, max_length=600)


class LLMComplexityEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    time_complexity: str = Field(min_length=1, max_length=80)
    space_complexity: str = Field(min_length=1, max_length=80)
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

class TutorSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    content_md: str
    source_basis: AllowedProvenance661


class TutorDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: DiagnosticCategory
    severity: DiagnosticSeverity
    source: Literal["ai_inferred"] = "ai_inferred"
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
    generation_mode: Literal["llm"] = "llm"
    generation_error: str | None = None
    judge_context_status: Literal["not_provided"] = "not_provided"
    summary: str
    sections: list[TutorSection]
    diagnostics: list[TutorDiagnostic]
    complexity: ComplexityEstimate | None = None
    next_steps: list[str]
    citations: list[Citation] = Field(default_factory=list)
    disclaimer: str = DEFAULT_TUTOR_DISCLAIMER
