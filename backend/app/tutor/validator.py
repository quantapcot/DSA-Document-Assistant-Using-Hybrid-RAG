"""Strict structured output validator and server-controlled provenance builder (State 6.6.1)."""
from __future__ import annotations

import json
import re

from pydantic import ValidationError

from app.auth.errors import auth_error

from .context_builder import TutorPublicContext
from .schemas import (
    ComplexityEstimate,
    DEFAULT_TUTOR_DISCLAIMER,
    LLMTutorPayload,
    TutorAssistResponse,
    TutorDiagnostic,
    TutorSection,
)

# Forbidden fields that must NEVER be accepted from untrusted LLM JSON output
_FORBIDDEN_TOP_LEVEL_KEYS = frozenset({
    "citations",
    "request_id",
    "problem_id",
    "problem_version_id",
    "language",
    "mode",
    "hint_level",
    "generation_mode",
    "generation_error",
    "judge_context_status",
    "disclaimer",
    "verdict",
})

_FORBIDDEN_PROVENANCE_VALUES = frozenset({"judge_confirmed", "rag_grounded"})

# Detect explicit LLM claims of having executed/compiled code or confirmed a Judge verdict
_EXECUTION_CLAIM_RE = re.compile(
    r"\b(?:judge_confirmed|i\s+(?:ran|executed|compiled)\s+your\s+code|"
    r"compiled\s+successfully|passed\s+all\s+test\s*cases|"
    r"đã\s+chạy\s+thử\s+mã\s+của\s+bạn|đã\s+biên\s+dịch\s+thành\s+công|"
    r"đã\s+vượt\s+qua\s+tất\s+cả\s+test\s*case|"
    r"kết\s+quả\s+chấm\s+chính\s+thức\s+là\s+accepted|verdict\s*:\s*accepted)\b",
    re.IGNORECASE,
)


class StructuredResponseValidator:
    """Validate raw LLM JSON output strictly and build server-owned TutorAssistResponse."""

    def validate_and_build(
        self,
        raw_output: str,
        *,
        context: TutorPublicContext,
        request_id: str,
    ) -> TutorAssistResponse:
        if not isinstance(raw_output, str) or not raw_output.strip():
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor bị trống. Vui lòng thử lại.",
            )

        try:
            parsed = json.loads(raw_output)
        except json.JSONDecodeError:
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor không phải JSON hợp lệ.",
            ) from None

        if not isinstance(parsed, dict):
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor không đúng định dạng đối tượng JSON.",
            )

        # Reject server-owned or forbidden keys explicitly (e.g. forged citations or verdict)
        forbidden_present = _FORBIDDEN_TOP_LEVEL_KEYS.intersection(parsed.keys())
        if forbidden_present:
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor chứa trường metadata không được phép.",
            )

        # Explicitly reject forged provenance labels before Pydantic validation
        for section in parsed.get("sections") or ():
            if isinstance(section, dict) and section.get("source_basis") in _FORBIDDEN_PROVENANCE_VALUES:
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor chứa nhãn nguồn chưa được kích hoạt.",
                )
        for diag in parsed.get("diagnostics") or ():
            if isinstance(diag, dict) and diag.get("source") in _FORBIDDEN_PROVENANCE_VALUES:
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor giả mạo nguồn xác nhận từ Judge.",
                )

        try:
            payload = LLMTutorPayload.model_validate(parsed)
        except ValidationError:
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor không vượt qua kiểm tra cấu trúc.",
            ) from None

        # Reject explicit claims of code execution or confirmed Judge verdict
        combined_text = "\n".join(
            [payload.summary, *(s.content_md for s in payload.sections), *(d.message for d in payload.diagnostics)]
        )
        if _EXECUTION_CLAIM_RE.search(combined_text):
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor vi phạm quy tắc không tự xác nhận kết quả thực thi/Judge.",
            )

        # Validate diagnostic line ranges against actual source_code line count
        validated_diagnostics: list[TutorDiagnostic] = []
        for diag in payload.diagnostics:
            validated_range: tuple[int, int] | None = None
            if diag.line_range is not None:
                start_line, end_line = diag.line_range[0], diag.line_range[1]
                if context.source_line_count == 0 or start_line < 1 or end_line < start_line or end_line > context.source_line_count:
                    raise auth_error(
                        503,
                        "tutor_invalid_output",
                        "Phản hồi từ AI Code Tutor chứa phạm vi dòng mã nguồn không hợp lệ.",
                    )
                validated_range = (start_line, end_line)
            validated_diagnostics.append(
                TutorDiagnostic(
                    category=diag.category,
                    severity=diag.severity,
                    source="ai_inferred",  # Server-enforced provenance (C05)
                    line_range=validated_range,
                    message=diag.message,
                    suggestion=diag.suggestion,
                )
            )

        validated_sections = [
            TutorSection(
                title=section.title,
                content_md=section.content_md,
                source_basis=section.source_basis,
            )
            for section in payload.sections
        ]

        complexity = (
            ComplexityEstimate(
                time_complexity=payload.complexity.time_complexity,
                space_complexity=payload.complexity.space_complexity,
                meets_problem_limits=payload.complexity.meets_problem_limits,
                confidence=payload.complexity.confidence,
                reasoning=payload.complexity.reasoning,
            )
            if payload.complexity is not None
            else None
        )

        # Server builds ALL trusted identifiers, provenance, citations=[], and disclaimer
        return TutorAssistResponse(
            request_id=request_id,
            problem_id=context.problem.id,
            problem_version_id=context.problem.version_id,
            language=context.language,
            mode=context.mode,
            hint_level=context.hint_level,
            generation_mode="llm",
            generation_error=None,
            judge_context_status="not_provided",
            summary=payload.summary,
            sections=validated_sections,
            diagnostics=validated_diagnostics,
            complexity=complexity,
            next_steps=payload.next_steps,
            citations=[],  # C10: always empty in 6.6.1 (RAG not integrated)
            disclaimer=DEFAULT_TUTOR_DISCLAIMER,
        )
