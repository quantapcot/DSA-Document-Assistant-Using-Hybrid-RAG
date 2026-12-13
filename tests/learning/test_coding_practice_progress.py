"""State 6.7.6: Account-Scoped Coding Practice Progress & Dashboard Integration tests (0 live LLM calls)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

from sqlalchemy import create_engine

from app.learning.coding_progress import (
    aggregate_coding_practice_progress,
    unavailable_coding_progress,
)
from app.learning.dashboard import get_personal_dashboard
from app.learning.models import LearningBase
from app.practice.schemas import Difficulty, ProblemListItem, ProblemPage, ProblemTopic


class _FakeCatalog:
    def __init__(self, items: list[ProblemListItem]):
        self._items = items

    def list_problems(self, query):
        start = (query.page - 1) * query.page_size
        end = start + query.page_size
        return ProblemPage(
            items=self._items[start:end],
            total=len(self._items),
            page=query.page,
            page_size=query.page_size,
        )


class _FakeExecutionHistoryStore:
    def __init__(self, by_key: dict[tuple[UUID, UUID], list[dict]]):
        self._by_key = by_key

    def history(self, account: UUID, problem: UUID, cursor=None, page_size: int = 20):
        rows = sorted(
            self._by_key.get((account, problem), []),
            key=lambda r: (r["accepted_at"], r["id"]),
            reverse=True,
        )
        if cursor is not None:
            ts, jid = cursor
            rows = [r for r in rows if (r["accepted_at"], r["id"]) < (ts, jid)]
        return rows[:page_size]


def test_coding_practice_progress_aggregation_and_account_isolation():
    user_a = uuid4()
    user_b = uuid4()
    p1 = ProblemListItem(
        id=uuid4(),
        slug="two-sum",
        title="Two Sum",
        difficulty=Difficulty.EASY,
        topics=[ProblemTopic(slug="hashing", label="Bảng băm")],
    )
    p2 = ProblemListItem(
        id=uuid4(),
        slug="shortest-path",
        title="Dijkstra Shortest Path",
        difficulty=Difficulty.MEDIUM,
        topics=[ProblemTopic(slug="graph", label="Đồ thị")],
    )
    p3 = ProblemListItem(
        id=uuid4(),
        slug="segment-tree",
        title="Segment Tree RMQ",
        difficulty=Difficulty.HARD,
        topics=[ProblemTopic(slug="tree", label="Cây")],
    )
    catalog = _FakeCatalog([p1, p2, p3])
    now = datetime.now(timezone.utc)

    store = _FakeExecutionHistoryStore(
        {
            (user_a, p1.id): [
                {
                    "id": uuid4(),
                    "language": "cpp17",
                    "accepted_at": now - timedelta(minutes=10),
                    "state": "completed",
                    "verdict": "WA",
                    "runtime_ms": 20,
                    "memory_kib": 4096,
                },
                {
                    "id": uuid4(),
                    "language": "cpp17",
                    "accepted_at": now - timedelta(minutes=5),
                    "state": "completed",
                    "verdict": "AC",
                    "runtime_ms": 14,
                    "memory_kib": 4096,
                },
                {
                    "id": uuid4(),
                    "language": "python3",
                    "accepted_at": now - timedelta(minutes=2),
                    "state": "completed",
                    "verdict": "AC",
                    "runtime_ms": 38,
                    "memory_kib": 8192,
                },
            ],
            (user_a, p2.id): [
                {
                    "id": uuid4(),
                    "language": "python3",
                    "accepted_at": now - timedelta(minutes=1),
                    "state": "completed",
                    "verdict": "TLE",
                    "runtime_ms": 1000,
                    "memory_kib": 16384,
                },
            ],
            # User B solved p3 — MUST NEVER leak into User A's progress!
            (user_b, p3.id): [
                {
                    "id": uuid4(),
                    "language": "cpp17",
                    "accepted_at": now,
                    "state": "completed",
                    "verdict": "AC",
                    "runtime_ms": 30,
                    "memory_kib": 12000,
                },
            ],
        }
    )

    prog_a = aggregate_coding_practice_progress(user_id=user_a, catalog=catalog, execution_store=store)
    assert prog_a["status"] == "active"
    assert prog_a["total_problems_available"] == 3
    assert prog_a["problems_attempted"] == 2
    assert prog_a["problems_accepted"] == 1
    assert prog_a["total_submissions"] == 4
    assert prog_a["accepted_submissions"] == 2
    assert prog_a["acceptance_rate"] == 50.0
    assert prog_a["verdict_breakdown"] == {"wrong_answer": 1, "accepted": 2, "time_limit_exceeded": 1}
    assert prog_a["by_difficulty"]["easy"] == {"attempted": 1, "accepted": 1}
    assert prog_a["by_difficulty"]["medium"] == {"attempted": 1, "accepted": 0}
    assert prog_a["by_difficulty"]["hard"] == {"attempted": 0, "accepted": 0}
    assert len(prog_a["recent_submissions"]) == 4
    # Most recent first -> p2 TLE
    assert prog_a["recent_submissions"][0]["problem_slug"] == "shortest-path"
    assert prog_a["recent_submissions"][0]["verdict"] == "time_limit_exceeded"
    by_slug = {row["slug"]: row for row in prog_a["problem_statuses"]}
    assert by_slug["two-sum"]["status"] == "accepted"
    assert by_slug["two-sum"]["best_runtime_ms"] == 14
    assert by_slug["shortest-path"]["status"] == "attempted"
    assert "segment-tree" not in by_slug

    # User B sees only p3
    prog_b = aggregate_coding_practice_progress(user_id=user_b, catalog=catalog, execution_store=store)
    assert prog_b["problems_attempted"] == 1
    assert prog_b["problems_accepted"] == 1
    assert prog_b["by_difficulty"]["hard"] == {"attempted": 1, "accepted": 1}
    assert prog_b["problem_statuses"][0]["slug"] == "segment-tree"


def test_dashboard_integrates_coding_progress_and_unsolved_recommendation():
    engine = create_engine("sqlite:///:memory:")
    LearningBase.metadata.create_all(engine)
    user_a = uuid4()

    # 1. With execution disabled -> empty dashboard & unavailable coding progress
    dash_empty = get_personal_dashboard(engine, user_id=user_a)
    assert dash_empty["is_empty"] is True
    assert dash_empty["coding_practice_progress"]["status"] == "unavailable"
    assert dash_empty["coding_practice_integration"]["status"] == "unavailable"

    # 2. With active coding progress (1 attempted unsolved problem) -> dashboard non-empty + recommendation generated
    coding = {
        **unavailable_coding_progress(),
        "status": "active",
        "reason": None,
        "message": "Active",
        "total_problems_available": 8,
        "problems_attempted": 1,
        "problems_accepted": 0,
        "total_submissions": 2,
        "accepted_submissions": 0,
        "acceptance_rate": 0.0,
        "problem_statuses": [
            {
                "problem_id": str(uuid4()),
                "slug": "shortest-path",
                "title": "Dijkstra Shortest Path",
                "difficulty": "medium",
                "topics": ["Đồ thị"],
                "status": "attempted",
                "attempts_count": 2,
                "best_runtime_ms": None,
                "last_verdict": "time_limit_exceeded",
                "last_submitted_at": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }
    dash_active = get_personal_dashboard(engine, user_id=user_a, coding_progress=coding)
    assert dash_active["is_empty"] is False
    assert dash_active["overview"]["coding_problems_attempted"] == 1
    assert dash_active["overview"]["coding_problems_accepted"] == 0
    assert dash_active["overview"]["coding_total_submissions"] == 2
    assert any(r["rule_code"] == "unsolved_coding_problem" for r in dash_active["recommendations"])
