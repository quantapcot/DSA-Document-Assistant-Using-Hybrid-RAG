"""State 6.7.6: Account-Scoped Coding Practice Progress Aggregation (0 LLM calls, zero duplicate schema).

Security & Governance guarantees:
- Read-only aggregation strictly over State 6.3 public catalog (`CatalogService`) and State 6.5
  least-privilege `practice_execution.history(owner_id, problem_id, ...)` RPC (`ExecutionStore.history`).
- ZERO duplicate tables, ZERO new database privileges, ZERO access to hidden testcases or source code.
- Enforces strict account isolation via verified server-side `user_id`.
- Fails gracefully (`status="unavailable"`) when Practice catalog or Execution API is disabled/unconfigured.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.practice.execution_api_database import ExecutionUnavailable
from app.practice.schemas import ProblemListItem, ProblemListQuery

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

_MAX_CATALOG_PAGES = 10
_MAX_HISTORY_PAGES_PER_PROBLEM = 5
_HISTORY_PAGE_SIZE = 100


class CatalogListReader(Protocol):
    def list_problems(self, query: ProblemListQuery) -> Any: ...


class ExecutionHistoryReader(Protocol):
    def history(
        self,
        account: UUID,
        problem: UUID,
        cursor: tuple[datetime, UUID] | None = None,
        page_size: int = 20,
    ) -> list[Any]: ...


def unavailable_coding_progress(
    *,
    reason: str = "execution_disabled",
    message: str = "Hệ thống thực thi & chấm bài (State 6.5) chưa được kích hoạt trong môi trường hiện tại.",
) -> dict[str, Any]:
    return {
        "status": "unavailable",
        "reason": reason,
        "message": message,
        "total_problems_available": 0,
        "problems_attempted": 0,
        "problems_accepted": 0,
        "total_submissions": 0,
        "accepted_submissions": 0,
        "acceptance_rate": None,
        "verdict_breakdown": {},
        "by_difficulty": {
            "easy": {"attempted": 0, "accepted": 0},
            "medium": {"attempted": 0, "accepted": 0},
            "hard": {"attempted": 0, "accepted": 0},
        },
        "problem_statuses": [],
        "recent_submissions": [],
    }


def _normalize_verdict(raw: str | None) -> str | None:
    if raw is None:
        return None
    return _VERDICT_MAP.get(str(raw), str(raw).lower())


def _iter_published_problems(catalog: CatalogListReader) -> list[ProblemListItem]:
    problems: list[ProblemListItem] = []
    for page_num in range(1, _MAX_CATALOG_PAGES + 1):
        page = catalog.list_problems(ProblemListQuery(page=page_num, page_size=50))
        items = list(getattr(page, "items", []) or [])
        if not items:
            break
        problems.extend(items)
        if len(problems) >= int(getattr(page, "total", len(problems))):
            break
    return problems


def _read_problem_submissions(
    store: ExecutionHistoryReader,
    *,
    user_id: UUID,
    problem_id: UUID,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cursor: tuple[datetime, UUID] | None = None
    for _ in range(_MAX_HISTORY_PAGES_PER_PROBLEM):
        batch = store.history(user_id, problem_id, cursor=cursor, page_size=_HISTORY_PAGE_SIZE)
        if not batch:
            break
        for row in batch:
            rows.append(dict(row))
        if len(batch) < _HISTORY_PAGE_SIZE:
            break
        last = batch[-1]
        cursor = (last["accepted_at"], last["id"])
    return rows


def aggregate_coding_practice_progress(
    *,
    user_id: UUID,
    catalog: CatalogListReader,
    execution_store: ExecutionHistoryReader,
    recent_limit: int = 10,
) -> dict[str, Any]:
    """Aggregate account-scoped coding practice progress strictly from State 6.3 + 6.5 sources."""
    try:
        problems = _iter_published_problems(catalog)
    except SQLAlchemyError:
        return unavailable_coding_progress(
            reason="catalog_unavailable",
            message="Không thể đọc danh mục bài tập công khai lúc này.",
        )

    by_difficulty: dict[str, dict[str, int]] = {
        "easy": {"attempted": 0, "accepted": 0},
        "medium": {"attempted": 0, "accepted": 0},
        "hard": {"attempted": 0, "accepted": 0},
    }
    verdict_breakdown: dict[str, int] = {}
    problem_statuses: list[dict[str, Any]] = []
    all_recent: list[dict[str, Any]] = []

    total_submissions = 0
    accepted_submissions = 0
    problems_attempted = 0
    problems_accepted = 0

    for prob in problems:
        try:
            submissions = _read_problem_submissions(
                execution_store, user_id=user_id, problem_id=prob.id
            )
        except (ExecutionUnavailable, SQLAlchemyError):
            return unavailable_coding_progress(
                reason="execution_store_unavailable",
                message="Không thể đọc lịch sử nộp bài từ hệ thống thực thi lúc này.",
            )

        if not submissions:
            continue

        problems_attempted += 1
        diff_key = str(getattr(prob.difficulty, "value", prob.difficulty)).lower()
        if diff_key not in by_difficulty:
            by_difficulty[diff_key] = {"attempted": 0, "accepted": 0}
        by_difficulty[diff_key]["attempted"] += 1

        prob_accepted = False
        best_runtime_ms: int | None = None
        last_verdict: str | None = None
        last_submitted_at: datetime | None = None

        for sub in submissions:
            total_submissions += 1
            verdict = _normalize_verdict(sub.get("verdict"))
            state = str(sub.get("state") or "")
            rt = sub.get("runtime_ms") if isinstance(sub.get("runtime_ms"), int) else None
            mem = sub.get("memory_kib") if isinstance(sub.get("memory_kib"), int) else None
            acc_at = sub.get("accepted_at")

            if verdict:
                verdict_breakdown[verdict] = verdict_breakdown.get(verdict, 0) + 1
            if state == "completed" and verdict == "accepted":
                accepted_submissions += 1
                prob_accepted = True
                if rt is not None and (best_runtime_ms is None or rt < best_runtime_ms):
                    best_runtime_ms = rt

            if last_submitted_at is None or (isinstance(acc_at, datetime) and acc_at > last_submitted_at):
                last_submitted_at = acc_at if isinstance(acc_at, datetime) else last_submitted_at
                last_verdict = verdict or state

            all_recent.append(
                {
                    "submission_id": str(sub["id"]),
                    "problem_id": str(prob.id),
                    "problem_slug": prob.slug,
                    "problem_title": prob.title,
                    "difficulty": diff_key,
                    "language": str(sub.get("language") or ""),
                    "status": state,
                    "verdict": verdict,
                    "runtime_ms": rt,
                    "memory_kib": mem,
                    "accepted_at": acc_at.isoformat() if isinstance(acc_at, datetime) else str(acc_at or ""),
                    "_sort_key": (acc_at.timestamp() if isinstance(acc_at, datetime) else 0.0, str(sub["id"])),
                }
            )

        if prob_accepted:
            problems_accepted += 1
            by_difficulty[diff_key]["accepted"] += 1

        problem_statuses.append(
            {
                "problem_id": str(prob.id),
                "slug": prob.slug,
                "title": prob.title,
                "difficulty": diff_key,
                "topics": [t.label for t in (prob.topics or [])],
                "status": "accepted" if prob_accepted else "attempted",
                "attempts_count": len(submissions),
                "best_runtime_ms": best_runtime_ms,
                "last_verdict": last_verdict,
                "last_submitted_at": (
                    last_submitted_at.isoformat() if isinstance(last_submitted_at, datetime) else None
                ),
            }
        )

    all_recent.sort(key=lambda r: r["_sort_key"], reverse=True)
    recent_trimmed = [
        {k: v for k, v in row.items() if k != "_sort_key"}
        for row in all_recent[: max(1, recent_limit)]
    ]

    acceptance_rate = (
        round((accepted_submissions / total_submissions) * 100.0, 1)
        if total_submissions > 0
        else None
    )

    return {
        "status": "active",
        "reason": None,
        "message": "Đã tích hợp tiến độ Coding Practice & Judge từ lịch sử nộp bài thực tế của tài khoản.",
        "total_problems_available": len(problems),
        "problems_attempted": problems_attempted,
        "problems_accepted": problems_accepted,
        "total_submissions": total_submissions,
        "accepted_submissions": accepted_submissions,
        "acceptance_rate": acceptance_rate,
        "verdict_breakdown": verdict_breakdown,
        "by_difficulty": by_difficulty,
        "problem_statuses": problem_statuses,
        "recent_submissions": recent_trimmed,
    }
