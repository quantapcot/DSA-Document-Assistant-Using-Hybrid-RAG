"""State 6.6.2B: Real least-privilege JudgeResultAdapter bound to State 6.5 ExecutionStore.

Security guarantees:
- Reads ONLY through `practice_execution.read_execution(owner_id, execution_id)` (via ExecutionStore.read),
  enforcing verified server-side account ownership inside PostgreSQL.
- Verifies exact `(problem_id, problem_version_id)` binding — fails closed (returns None -> 404) on mismatch.
- Rejects in-flight (`queued`/`running`) executions with HTTP 409 `execution_not_completed`.
- Exposes ONLY sanitized public execution summaries and bounded public example outputs (<= 512 chars, max 5).
- NEVER queries or returns hidden testcases, hidden expected outputs, reference solutions, or Judge0 tokens.
"""
from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.auth.errors import auth_error
from app.practice.execution_api_database import ExecutionUnavailable

from .context_builder import JudgeResultProvider, SanitizedJudgeContext, SanitizedPublicCase

_MAX_PUBLIC_CASES = 5
_MAX_PUBLIC_OUTPUT_CHARS = 512

_VERDICT_MAP: dict[str, str] = {
    "AC": "accepted",
    "WA": "wrong_answer",
    "CE": "compilation_error",
    "RE": "runtime_error",
    "TLE": "time_limit_exceeded",
    "MLE": "memory_limit_exceeded",
    "OLE": "output_limit_exceeded",
    "RESOURCE_LIMIT": "resource_limit_exceeded",
    "INTERNAL_ERROR": "internal_error",
    # Already-normalized lowercase values (for in-memory/test stores)
    "accepted": "accepted",
    "wrong_answer": "wrong_answer",
    "compilation_error": "compilation_error",
    "runtime_error": "runtime_error",
    "time_limit_exceeded": "time_limit_exceeded",
    "memory_limit_exceeded": "memory_limit_exceeded",
    "output_limit_exceeded": "output_limit_exceeded",
    "resource_limit_exceeded": "resource_limit_exceeded",
    "internal_error": "internal_error",
}


class ExecutionReadStore(Protocol):
    """Minimal read-only slice of State 6.5 ExecutionStore."""

    def read(self, account: UUID, job: UUID) -> Any: ...


def normalize_judge_verdict(raw: str | None) -> str | None:
    if raw is None:
        return None
    return _VERDICT_MAP.get(str(raw), "internal_error")


def sanitize_public_output(raw: str | None, *, max_chars: int = _MAX_PUBLIC_OUTPUT_CHARS) -> str | None:
    """Bound and sanitize public example stdout so untrusted program output cannot break prompt budget."""
    if raw is None:
        return None
    cleaned = str(raw).replace("\x00", "").replace("\r\n", "\n")
    cleaned = "".join(ch for ch in cleaned if ch.isprintable() or ch in "\n\t")
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "... [truncated]"
    return cleaned


class ExecutionStoreJudgeAdapter(JudgeResultProvider):
    """Trusted server-side adapter translating State 6.5 execution rows into SanitizedJudgeContext."""

    def __init__(self, store: ExecutionReadStore):
        self._store = store

    def get_sanitized_result(
        self,
        *,
        user_id: UUID,
        submission_id: UUID,
        problem_id: UUID,
        problem_version_id: UUID,
    ) -> SanitizedJudgeContext | None:
        try:
            row = self._store.read(user_id, submission_id)
        except (ExecutionUnavailable, SQLAlchemyError):
            raise auth_error(
                503,
                "judge_integration_unavailable",
                "Không thể đọc kết quả chấm từ hệ thống thực thi lúc này.",
            ) from None

        if row is None:
            return None

        # Strict problem + version binding (fail-closed without leaking existence of other problems' jobs)
        row_problem_id = row.get("problem_id")
        row_version_id = row.get("version_id")
        if str(row_problem_id) != str(problem_id) or str(row_version_id) != str(problem_version_id):
            return None

        state = str(row.get("state") or "")
        if state in {"queued", "running"}:
            raise auth_error(
                409,
                "execution_not_completed",
                "Lần chạy/nộp bài này vẫn đang xử lý. Vui lòng chờ hoàn tất trước khi hỏi AI Code Tutor.",
            )
        if state not in {"completed", "failed"}:
            return None

        raw_examples = row.get("examples") or []
        public_cases: list[SanitizedPublicCase] = []
        if isinstance(raw_examples, list):
            for entry in raw_examples[:_MAX_PUBLIC_CASES]:
                if not isinstance(entry, dict):
                    continue
                pos = entry.get("position")
                if not isinstance(pos, int) or pos < 1:
                    continue
                public_cases.append(
                    SanitizedPublicCase(
                        position=pos,
                        verdict=normalize_judge_verdict(entry.get("verdict")) or "internal_error",
                        stdout_preview=sanitize_public_output(entry.get("output")),
                        runtime_ms=entry.get("runtime_ms") if isinstance(entry.get("runtime_ms"), int) else None,
                        memory_kib=entry.get("memory_kib") if isinstance(entry.get("memory_kib"), int) else None,
                    )
                )

        return SanitizedJudgeContext(
            submission_id=UUID(str(row["id"])),
            kind=str(row.get("kind") or "submit"),
            status=state,
            language=str(row.get("language")) if row.get("language") else None,
            verdict=normalize_judge_verdict(row.get("verdict")),
            runtime_ms=row.get("runtime_ms") if isinstance(row.get("runtime_ms"), int) else None,
            memory_kib=row.get("memory_kib") if isinstance(row.get("memory_kib"), int) else None,
            public_testcases=tuple(public_cases),
        )
