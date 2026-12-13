"""Public-only context builder and provisional Judge interface for AI Code Tutor (State 6.6.2A)."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.auth.errors import auth_error
from app.practice.catalog import CatalogService
from app.practice.schemas import ProblemDetail, SupportedLanguage

from .schemas import TutorAssistRequest, TutorMode


@dataclass(frozen=True)
class SanitizedPublicCase:
    """Bounded, public-only testcase outcome from State 6.5 (never contains hidden testcases)."""

    position: int
    verdict: str
    stdout_preview: str | None = None
    runtime_ms: int | None = None
    memory_kib: int | None = None


@dataclass(frozen=True)
class SanitizedJudgeContext:
    """Trusted server-side sanitized Judge context for State 6.6.2B (public-only, zero hidden cases)."""

    submission_id: UUID
    kind: str
    status: str
    language: str | None = None
    verdict: str | None = None
    compilation_error: str | None = None
    runtime_ms: int | None = None
    memory_kib: int | None = None
    public_testcases: tuple[SanitizedPublicCase, ...] = ()


class JudgeResultProvider(Protocol):
    """Trusted server-side interface for State 6.6.2B Judge integration."""

    def get_sanitized_result(
        self,
        *,
        user_id: UUID,
        submission_id: UUID,
        problem_id: UUID,
        problem_version_id: UUID,
    ) -> SanitizedJudgeContext | None: ...


@dataclass(frozen=True)
class TutorPublicContext:
    """Trusted server-assembled context containing only public catalog data, user inputs, and optional verified Judge context."""

    problem: ProblemDetail
    language: SupportedLanguage
    source_code: str
    source_line_count: int
    user_question: str | None
    mode: TutorMode
    hint_level: int
    static_syntax_note: str | None = None
    judge_context: SanitizedJudgeContext | None = None


_MAX_STATIC_PARSE_LINES = 1500
_MAX_STATIC_BRACKET_DEPTH = 64


def _exceeds_nesting_cap(source_code: str, max_depth: int = _MAX_STATIC_BRACKET_DEPTH) -> bool:
    """Fast O(n) bracket-depth pre-check to guard ast.parse against pathological nesting (C19)."""
    depth = 0
    for ch in source_code:
        if ch in "([{":
            depth += 1
            if depth > max_depth:
                return True
        elif ch in ")]}":
            depth = max(0, depth - 1)
    return False


def _safe_python_syntax_note(source_code: str) -> str | None:
    """Deterministic, bounded, non-executing Python AST syntax check (C19)."""
    if not source_code.strip():
        return None
    if len(source_code.encode("utf-8")) > 32 * 1024:
        return "Mã nguồn Python vượt giới hạn phân tích cú pháp tĩnh an toàn."
    if source_code.count("\n") + 1 > _MAX_STATIC_PARSE_LINES or _exceeds_nesting_cap(source_code):
        return "Mã nguồn Python có độ sâu lồng nhau hoặc số dòng vượt giới hạn phân tích tĩnh."
    try:
        ast.parse(source_code)
        return None
    except SyntaxError as exc:
        line = exc.lineno if exc.lineno is not None else "?"
        msg = exc.msg or "invalid syntax"
        return f"Phát hiện nghi vấn lỗi cú pháp Python tại dòng {line}: {msg}"
    except (RecursionError, MemoryError, ValueError, TypeError):
        return "Mã nguồn Python vượt giới hạn phân tích cú pháp tĩnh an toàn."


class TutorContextBuilder:
    """Load and verify public problem context strictly from CatalogService (dsa_practice_api)."""

    def build(
        self,
        catalog: CatalogService,
        request: TutorAssistRequest,
        *,
        judge_context: SanitizedJudgeContext | None = None,
    ) -> TutorPublicContext:
        problem = catalog.get_problem_by_id_and_version(request.problem_id, request.problem_version_id)
        if problem is None:
            raise auth_error(
                404,
                "problem_not_found",
                "Practice problem or published version was not found.",
            )

        supported_languages = {starter.language for starter in problem.languages}
        if request.language not in supported_languages:
            raise auth_error(
                422,
                "unsupported_language",
                "Selected programming language is not available for this problem version.",
            )

        line_count = len(request.source_code.splitlines()) if request.source_code else 0
        syntax_note = (
            _safe_python_syntax_note(request.source_code)
            if request.language == SupportedLanguage.PYTHON3
            and request.mode in {TutorMode.DEBUG_ASSISTANCE, TutorMode.CODE_REVIEW}
            else None
        )
        return TutorPublicContext(
            problem=problem,
            language=request.language,
            source_code=request.source_code,
            source_line_count=line_count,
            user_question=request.user_question,
            mode=request.mode,
            hint_level=request.hint_level,
            static_syntax_note=syntax_note,
            judge_context=judge_context,
        )
