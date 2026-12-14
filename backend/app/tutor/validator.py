"""Strict structured output validator, anti-spoiler guard, and provenance builder (State 6.6.3)."""
from __future__ import annotations

import json
import logging
import re

from pydantic import ValidationError

logger = logging.getLogger(__name__)

from app.auth.errors import auth_error

from .context_builder import TutorPublicContext
from .rag_adapter import CitationValidator
from .schemas import (
    ComplexityEstimate,
    DEFAULT_TUTOR_DISCLAIMER,
    JUDGE_GROUNDED_TUTOR_DISCLAIMER,
    LLMTutorPayload,
    TutorAssistResponse,
    TutorDiagnostic,
    TutorMode,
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
    "submission_id",
    "judge_verdict",
    "disclaimer",
    "verdict",
})

_FORBIDDEN_PROVENANCE_VALUES = frozenset({"judge_confirmed", "rag_grounded"})

# C21/C22: Reject fabricated execution, compilation, or guaranteed Judge verdict claims (when NO Judge context)
_EXECUTION_CLAIM_RE = re.compile(
    r"\b(?:judge_confirmed|rag_grounded|i\s+(?:ran|executed|compiled)\s+your\s+code|"
    r"compiled\s+successfully|passed\s+all\s+test\s*cases|all\s+test\s*cases\s+passed|"
    r"guaranteed\s+(?:to\s+be\s+)?accepted|will\s+definitely\s+(?:get\s+)?accepted|"
    r"đã\s+chạy\s+thử\s+mã\s+của\s+bạn|đã\s+biên\s+dịch\s+thành\s+công|"
    r"đã\s+vượt\s+qua\s+tất\s+cả\s+test\s*case|"
    r"(?:chắc\s+chắn|đã)\s+(?:đạt\s+|được\s+)?(?:accepted|ac\b|tle\b)|"
    r"kết\s+quả\s+chấm\s+chính\s+thức\s+là\s+accepted|verdict\s*:\s*accepted)\b",
    re.IGNORECASE,
)

# When verified Judge context IS attached, still block AI self-execution claims & false Accepted guarantees
_AI_SELF_EXEC_RE = re.compile(
    r"\b(?:judge_confirmed|rag_grounded|i\s+(?:ran|executed|compiled)\s+your\s+code|"
    r"đã\s+chạy\s+thử\s+mã\s+của\s+bạn)\b",
    re.IGNORECASE,
)
_FALSE_ACCEPTED_CLAIM_RE = re.compile(
    r"\b(?:passed\s+all\s+test\s*cases|all\s+test\s*cases\s+passed|guaranteed\s+(?:to\s+be\s+)?accepted|"
    r"will\s+definitely\s+(?:get\s+)?accepted|đã\s+vượt\s+qua\s+tất\s+cả\s+test\s*case|"
    r"(?:chắc\s+chắn|đã)\s+(?:đạt\s+|được\s+)?(?:accepted|ac\b)|"
    r"kết\s+quả\s+chấm\s+chính\s+thức\s+là\s+accepted)\b",
    re.IGNORECASE,
)

# Verdict -> diagnostic categories that the server may confirm as `judge_confirmed` when Judge context is verified
_JUDGE_CONFIRMED_CATEGORIES: dict[str, frozenset[str]] = {
    "compilation_error": frozenset({"compilation"}),
    "runtime_error": frozenset({"runtime"}),
    "time_limit_exceeded": frozenset({"performance", "runtime"}),
    "memory_limit_exceeded": frozenset({"performance", "runtime"}),
    "output_limit_exceeded": frozenset({"runtime", "edge_case"}),
    "wrong_answer": frozenset({"logic", "edge_case"}),
}

# C20: Anti-spoiler heuristic patterns (defense-in-depth; documented as heuristic, not exhaustive)
_FENCED_BLOCK_RE = re.compile(r"```[\s\S]*?```")
_L1_CODE_SOLUTION_RE = re.compile(
    r"(?:\bdef\s+\w+\s*\(|\bclass\s+Solution\b|#include\s*<|\bint\s+main\s*\(|"
    r"\bfor\s*\([^)]*;[^)]*;[^)]*\)\s*\{|"
    r"\b(?:complement|need|diff)\s*=\s*target\s*-\s*[a-zA-Z_]\w*|"
    r"\b(?:seen|mp|map|hash_map|dict)\s*\[[^\]]+\]\s*=\s*[a-zA-Z0-9_]+|"
    r"\breturn\s*(?:\[\s*\w+\s*,\s*\w+\s*\]|\{\s*\w+\s*,\s*\w+\s*\}))",
)
_L1_NUMBERED_WALKTHROUGH_RE = re.compile(
    r"(?s)(?:^|\n)\s*1\.\s+.+?\n\s*2\.\s+.+?\n\s*3\.\s+",
)
_FULL_SOLUTION_PROGRAM_RE = re.compile(
    r"(?s)(?:#include\s*<[^>]+>.*?\bint\s+main\s*\(|\bdef\s+\w+\s*\([^)]*\)\s*:.*?\breturn\b.*?\breturn\b)",
)


def _violates_anti_spoiler(mode: TutorMode, hint_level: int, all_text_fields: list[str]) -> bool:
    """Mode-aware heuristic anti-spoiler check across ALL textual response fields (C20).

    Note: Heuristic defense-in-depth only; cannot guarantee blocking every paraphrased spoiler.
    """
    if mode not in {TutorMode.PROGRESSIVE_HINTS, TutorMode.DEBUG_ASSISTANCE}:
        return False

    combined = "\n".join(all_text_fields)
    fenced_blocks = _FENCED_BLOCK_RE.findall(combined)

    if mode == TutorMode.PROGRESSIVE_HINTS and hint_level == 1:
        # Level 1: NO fenced code blocks, NO concrete code/formula solutions, and NO multi-step walkthrough lists
        if fenced_blocks:
            return True
        if _L1_CODE_SOLUTION_RE.search(combined):
            return True
        if _L1_NUMBERED_WALKTHROUGH_RE.search(combined):
            return True
        return False

    if mode == TutorMode.PROGRESSIVE_HINTS and hint_level == 2:
        # Level 2: NO full solution programs and NO multi-line fenced solution (> 6 lines)
        if _FULL_SOLUTION_PROGRAM_RE.search(combined):
            return True
        for block in fenced_blocks:
            inner_lines = [ln for ln in block.splitlines()[1:-1] if ln.strip()]
            if len(inner_lines) > 6:
                return True
        return False

    # Level 3 & debug_assistance: allow short illustrative snippets (<= 10 lines), block full programs
    if _FULL_SOLUTION_PROGRAM_RE.search(combined):
        return True
    for block in fenced_blocks:
        inner_lines = [ln for ln in block.splitlines()[1:-1] if ln.strip()]
        if len(inner_lines) > 10:
            return True
    return False


def _summarize_validation_errors(exc: ValidationError, *, limit: int = 8) -> list[dict[str, str]]:
    """Extract ONLY safe field locations and error types (never raw model input, msg, or secrets)."""
    summary: list[dict[str, str]] = []
    for err in exc.errors()[:limit]:
        raw_loc = err.get("loc", ())
        safe_loc = ".".join(
            str(part) if isinstance(part, int) else re.sub(r"[^A-Za-z0-9_.-]", "_", str(part))[:48]
            for part in raw_loc
        )
        safe_type = re.sub(r"[^A-Za-z0-9_.-]", "_", str(err.get("type", "unknown")))[:64]
        summary.append({"loc": safe_loc or "<root>", "type": safe_type or "unknown"})
    return summary


class StructuredResponseValidator:
    """Validate raw LLM JSON output strictly and build server-owned TutorAssistResponse."""

    def validate_and_build(
        self,
        raw_output: str,
        *,
        context: TutorPublicContext,
        request_id: str,
        packed_evidences: tuple[dict, ...] | None = None,
        require_citations: bool = False,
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
        if _FORBIDDEN_TOP_LEVEL_KEYS.intersection(parsed.keys()):
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor chứa trường metadata không được phép.",
            )

        # C22: Guard against malformed JSON field types BEFORE iterating
        sections_raw = parsed.get("sections")
        diagnostics_raw = parsed.get("diagnostics", [])
        next_steps_raw = parsed.get("next_steps")
        if (
            not isinstance(sections_raw, list)
            or not isinstance(diagnostics_raw, list)
            or not isinstance(next_steps_raw, list)
        ):
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor có kiểu trường JSON không hợp lệ.",
            )

        # Explicitly reject forged provenance labels before Pydantic validation
        # In State 6.6.4A, `rag_grounded` is still rejected from LLM output (server assigns it only if valid citations exist)
        for section in sections_raw:
            if not isinstance(section, dict):
                raise auth_error(503, "tutor_invalid_output", "Cấu trúc mục phản hồi không hợp lệ.")
            if section.get("source_basis") in _FORBIDDEN_PROVENANCE_VALUES:
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor chứa nhãn nguồn chưa được kích hoạt.",
                )
        for diag in diagnostics_raw:
            if not isinstance(diag, dict):
                raise auth_error(503, "tutor_invalid_output", "Cấu trúc chẩn đoán không hợp lệ.")
            if diag.get("source") in _FORBIDDEN_PROVENANCE_VALUES:
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor giả mạo nguồn xác nhận từ Judge.",
                )

        try:
            payload = LLMTutorPayload.model_validate(parsed)
        except ValidationError as exc:
            logger.warning(
                "Tutor output failed Pydantic validation request_id=%s mode=%s error_count=%d errors=%s",
                request_id,
                context.mode.value,
                exc.error_count(),
                _summarize_validation_errors(exc),
            )
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor không vượt qua kiểm tra cấu trúc.",
            ) from None

        # C22: Collect ALL textual fields for execution-claim and anti-spoiler checks
        all_text_fields: list[str] = [
            payload.summary,
            *(s.title for s in payload.sections),
            *(s.content_md for s in payload.sections),
            *(d.message for d in payload.diagnostics),
            *(d.suggestion for d in payload.diagnostics),
            *payload.next_steps,
        ]
        if payload.complexity is not None:
            all_text_fields.append(payload.complexity.reasoning)

        combined_text = "\n".join(all_text_fields)
        jc = context.judge_context
        if jc is None:
            if _EXECUTION_CLAIM_RE.search(combined_text):
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor vi phạm quy tắc không tự xác nhận kết quả thực thi/Judge.",
                )
        else:
            if _AI_SELF_EXEC_RE.search(combined_text):
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor vi phạm quy tắc không tự nhận đã trực tiếp chạy mã.",
                )
            if (jc.kind != "submit" or jc.verdict != "accepted") and _FALSE_ACCEPTED_CLAIM_RE.search(combined_text):
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    "Phản hồi từ AI Code Tutor khẳng định đạt Accepted trái với kết quả Judge thực tế.",
                )

        # C20: Mode-aware anti-spoiler validation across all textual fields
        if _violates_anti_spoiler(context.mode, context.hint_level, all_text_fields):
            raise auth_error(
                503,
                "tutor_invalid_output",
                "Phản hồi từ AI Code Tutor vi phạm nguyên tắc không tiết lộ lời giải ở chế độ gợi ý.",
            )

        # Validate diagnostic line ranges against actual source_code line count
        validated_diagnostics: list[TutorDiagnostic] = []
        for diag in payload.diagnostics:
            validated_range: tuple[int, int] | None = None
            if diag.line_range is not None:
                start_line, end_line = diag.line_range[0], diag.line_range[1]
                if (
                    context.source_line_count == 0
                    or start_line < 1
                    or end_line < start_line
                    or end_line > context.source_line_count
                ):
                    raise auth_error(
                        503,
                        "tutor_invalid_output",
                        "Phản hồi từ AI Code Tutor chứa phạm vi dòng mã nguồn không hợp lệ.",
                    )
                validated_range = (start_line, end_line)
            confirmed_cats = (
                _JUDGE_CONFIRMED_CATEGORIES.get(jc.verdict or "", frozenset())
                if jc is not None and jc.status == "completed"
                else frozenset()
            )
            validated_diagnostics.append(
                TutorDiagnostic(
                    category=diag.category,
                    severity=diag.severity,
                    source="judge_confirmed" if diag.category in confirmed_cats else "ai_inferred",
                    line_range=validated_range,
                    message=diag.message,
                    suggestion=diag.suggestion,
                )
            )

        # State 6.6.4A: Server-owned citation validation when packed RAG evidences are provided
        validated_citations = []
        rag_grounded_verified = False
        if packed_evidences:
            citation_outcome = CitationValidator().validate(
                all_text_fields,
                packed_evidences,
                require_at_least_one=require_citations,
            )
            if not citation_outcome.valid:
                raise auth_error(
                    503,
                    "tutor_invalid_output",
                    citation_outcome.error_reason or "Phản hồi chứa trích dẫn không hợp lệ.",
                )
            validated_citations = list(citation_outcome.citations)
            rag_grounded_verified = citation_outcome.citation_present

        validated_sections = [
            TutorSection(
                title=section.title,
                content_md=section.content_md,
                source_basis=(
                    "rag_grounded"
                    if rag_grounded_verified and context.mode == TutorMode.DSA_KNOWLEDGE
                    else section.source_basis
                ),
            )
            for section in payload.sections
        ]

        # C21 + 6.6.2B: Server enforces meets_problem_limits strictly from verified Judge submission verdict
        verified_limits: bool | None = None
        if jc is not None and jc.status == "completed":
            if jc.kind == "submit" and jc.verdict == "accepted":
                verified_limits = True
            elif jc.verdict in {"time_limit_exceeded", "memory_limit_exceeded", "output_limit_exceeded"}:
                verified_limits = False

        complexity = (
            ComplexityEstimate(
                time_complexity=payload.complexity.time_complexity,
                space_complexity=payload.complexity.space_complexity,
                meets_problem_limits=verified_limits,
                confidence=payload.complexity.confidence,
                reasoning=payload.complexity.reasoning,
            )
            if payload.complexity is not None
            else None
        )

        if jc is not None and rag_grounded_verified:
            disclaimer = (
                "Nhận định này kết hợp kết quả chấm công khai đã được Judge xác thực (không truy cập hidden testcases) "
                "và trích dẫn tài liệu hệ thống Hybrid RAG."
            )
        elif jc is not None:
            disclaimer = JUDGE_GROUNDED_TUTOR_DISCLAIMER
        elif rag_grounded_verified:
            disclaimer = (
                "Nhận định này kết hợp phân tích AI Code Tutor và trích dẫn tài liệu hệ thống Hybrid RAG; "
                "chưa có kết quả chấm từ Judge."
            )
        else:
            disclaimer = DEFAULT_TUTOR_DISCLAIMER

        # Server builds ALL trusted identifiers, provenance, citations, and disclaimer
        return TutorAssistResponse(
            request_id=request_id,
            problem_id=context.problem.id,
            problem_version_id=context.problem.version_id,
            language=context.language,
            mode=context.mode,
            hint_level=context.hint_level,
            generation_mode="llm",
            generation_error=None,
            judge_context_status="attached_verified" if jc is not None else "not_provided",
            submission_id=jc.submission_id if jc is not None else None,
            judge_verdict=jc.verdict if jc is not None else None,
            summary=payload.summary,
            sections=validated_sections,
            diagnostics=validated_diagnostics,
            complexity=complexity,
            next_steps=payload.next_steps,
            citations=validated_citations,  # Server-built from packed evidence only (empty when RAG disabled)
            disclaimer=disclaimer,
        )
