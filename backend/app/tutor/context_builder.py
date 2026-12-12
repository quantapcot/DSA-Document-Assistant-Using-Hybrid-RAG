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
class SanitizedJudgeContext:
    """Provisional read-only Judge context placeholder for State 6.6.2B (unused in 6.6.2A)."""

    submission_id: UUID
    kind: str
    status: str
    verdict: str | None = None
    compilation_error: str | None = None
    runtime_ms: int | None = None
    memory_kib: int | None = None


class JudgeResultProvider(Protocol):
    """Minimal provisional interface for future State 6.6.2B Judge integration."""

    def get_sanitized_result(
        self,
        *,
        user_id: UUID,
        submission_id: UUID,
        problem_version_id: UUID,
    ) -> SanitizedJudgeContext | None: ...


@dataclass(frozen=True)
class TutorPublicContext:
    """Trusted server-assembled context containing only public catalog data and user inputs."""

    problem: ProblemDetail
    language: SupportedLanguage
    source_code: str
    source_line_count: int
    user_question: str | None
    mode: TutorMode
    hint_level: int
    static_syntax_note: str | None = None


def _safe_python_syntax_note(source_code: str) -> str | None:
    """Deterministic, non-executing Python AST syntax check (never executes user code)."""
    if not source_code.strip():
        return None
    try:
        ast.parse(source_code)
        return None
    except SyntaxError as exc:
        line = exc.lineno if exc.lineno is not None else "?"
        msg = exc.msg or "invalid syntax"
        return f"Phát hiện nghi vấn lỗi cú pháp Python tại dòng {line}: {msg}"
    except (RecursionError, ValueError):
        return "Mã nguồn Python vượt giới hạn phân tích cú pháp tĩnh an toàn."


class TutorContextBuilder:
    """Load and verify public problem context strictly from CatalogService (dsa_practice_api)."""

    def build(self, catalog: CatalogService, request: TutorAssistRequest) -> TutorPublicContext:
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
        )
