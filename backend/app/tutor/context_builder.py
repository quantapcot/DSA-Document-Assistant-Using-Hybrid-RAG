"""Public-only context builder for AI Code Tutor (State 6.6.1)."""
from __future__ import annotations

from dataclasses import dataclass

from app.auth.errors import auth_error
from app.practice.catalog import CatalogService
from app.practice.schemas import ProblemDetail, SupportedLanguage

from .schemas import TutorAssistRequest, TutorMode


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
        return TutorPublicContext(
            problem=problem,
            language=request.language,
            source_code=request.source_code,
            source_line_count=line_count,
            user_question=request.user_question,
            mode=request.mode,
            hint_level=request.hint_level,
        )
