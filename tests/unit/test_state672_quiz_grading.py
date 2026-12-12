"""State 6.7.2: Server-side Quiz Attempt persistence & deterministic grading tests (0 live LLM calls)."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import learning
from app.auth.dependencies import get_current_user
from app.auth.models import AccountStatus, Role, User
from app.auth.service import Principal
from app.learning.models import (
    LearningWorkspace,
    QuizAttempt,
    QuizAttemptAnswer,
    QuizAttemptQuestion,
)
from app.learning.workspaces import ACCOUNT_CORPUS, account_workspace_id
from app.schemas.contracts import Citation, QuizQuestion, QuizResponse


def _make_sqlite_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE auth_users (id CHAR(32) PRIMARY KEY, email VARCHAR(254) UNIQUE NOT NULL)"
        )
    LearningWorkspace.__table__.create(engine)
    QuizAttempt.__table__.create(engine)
    QuizAttemptQuestion.__table__.create(engine)
    QuizAttemptAnswer.__table__.create(engine)
    return engine


def _seed_user(engine, email: str) -> User:
    user = User(
        id=uuid4(),
        email=email.lower(),
        password_hash="not-a-real-hash",
        role=Role.USER,
        status=AccountStatus.ACTIVE,
        verified_at=datetime.now(timezone.utc),
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO auth_users (id, email) VALUES (?, ?)",
            (user.id.hex, user.email),
        )
    return user


def _sample_quiz_response(*, requested_count: int = 5, generated_count: int = 3) -> QuizResponse:
    questions = []
    for i in range(generated_count):
        questions.append(
            QuizQuestion(
                topic="Binary Search",
                difficulty="easy" if i == 0 else "medium",
                question=f"Câu hỏi số {i + 1} về Binary Search?",
                options=["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                correct_index=1,
                explanation=f"Giải thích chi tiết cho câu {i + 1}: Binary Search chia đôi không gian tìm kiếm.",
                sources=[1],
                evidence=[
                    Citation(
                        label=1,
                        chunk_id=f"chunk-{i}",
                        filename="dsa_search.md",
                        page=1,
                        section="Binary Search",
                        snippet="Binary Search runs in O(log n) on sorted arrays.",
                    )
                ],
            )
        )
    return QuizResponse(
        query="Binary Search",
        answer="Partial set" if generated_count < requested_count else "",
        confidence_score=0.9 if generated_count > 0 else 0.0,
        generation_mode="llm" if generated_count > 0 else "abstained",
        questions=questions,
        requested_count=requested_count,
        generated_count=generated_count,
    )


def _build_test_app(engine, active_user_box: list[User]):
    app = FastAPI()
    app.include_router(learning.router)
    app.state.auth_service = SimpleNamespace(engine=engine)
    app.dependency_overrides[get_current_user] = lambda: Principal(
        identity=SimpleNamespace(user_id=active_user_box[0].id),
        user=active_user_box[0],
    )
    return app


def test_exam_mode_hides_answers_before_submit_and_grades_deterministically(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice@example.com")
    active_user = [alice]
    app = _build_test_app(engine, active_user)

    llm_calls = {"count": 0}

    async def _fake_retrieve(req, request):
        return (req.topic, [SimpleNamespace(chunk_id="c1")], False)

    async def _fake_concepts(req, request):
        return ["Binary Search"]

    def _fake_generate(topic, evidence, *, num_questions, workspace_empty, concept_names):
        llm_calls["count"] += 1
        return _sample_quiz_response(requested_count=num_questions, generated_count=3)

    monkeypatch.setattr(learning, "retrieve_for_quiz", _fake_retrieve)
    monkeypatch.setattr(learning, "resolve_quiz_concepts", _fake_concepts)
    monkeypatch.setattr(learning, "generate_quiz", _fake_generate)

    client = TestClient(app)

    # 1. Create exam attempt (requested 5, partial generated 3)
    res_create = client.post(
        "/api/quiz/attempts",
        json={"topic": "Binary Search", "num_questions": 5, "mode": "exam"},
    )
    assert res_create.status_code == 200
    created = res_create.json()
    assert created["attempt_id"] is not None
    assert created["mode"] == "exam"
    assert created["status"] == "created"
    assert created["requested_count"] == 5
    assert created["generated_count"] == 3
    assert len(created["questions"]) == 3
    # Exam mode MUST NOT leak correct_index or explanation before submit!
    for q in created["questions"]:
        assert q["correct_index"] is None
        assert q["explanation"] is None
        assert q["selected_index"] is None
        assert q["is_correct"] is None

    attempt_id = created["attempt_id"]

    # 2. GET before submit still hides answers
    res_get = client.get(f"/api/quiz/attempts/{attempt_id}")
    assert res_get.status_code == 200
    for q in res_get.json()["questions"]:
        assert q["correct_index"] is None
        assert q["explanation"] is None

    # 3. Client attempting to inject score/is_correct -> 422
    res_tamper = client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={"answers": [{"question_index": 0, "selected_index": 0}], "score_percent": 100.0},
    )
    assert res_tamper.status_code == 422

    # 4. Submit partial answers: Q0 correct (1), Q1 wrong (2), Q2 unanswered (omitted)
    calls_before_submit = llm_calls["count"]
    res_submit = client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={
            "answers": [
                {"question_index": 0, "selected_index": 1},
                {"question_index": 1, "selected_index": 2},
            ]
        },
    )
    assert res_submit.status_code == 200
    # Strictly 0 LLM calls during grading!
    assert llm_calls["count"] == calls_before_submit

    graded = res_submit.json()
    assert graded["status"] == "submitted"
    assert graded["idempotent_replay"] is False
    assert graded["answered_count"] == 2
    assert graded["correct_count"] == 1
    assert graded["score_percent"] == 33.33
    assert graded["submitted_at"] is not None

    q0, q1, q2 = graded["questions"]
    assert q0["selected_index"] == 1 and q0["correct_index"] == 1 and q0["is_correct"] is True
    assert q1["selected_index"] == 2 and q1["correct_index"] == 1 and q1["is_correct"] is False
    assert q2["selected_index"] is None and q2["correct_index"] == 1 and q2["is_correct"] is False
    assert all(q["explanation"] for q in graded["questions"])

    # 5. Idempotent replay: submitting again with ALL-correct answers does NOT mutate score!
    res_replay = client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={
            "answers": [
                {"question_index": 0, "selected_index": 1},
                {"question_index": 1, "selected_index": 1},
                {"question_index": 2, "selected_index": 1},
            ]
        },
    )
    assert res_replay.status_code == 200
    replayed = res_replay.json()
    assert replayed["idempotent_replay"] is True
    assert replayed["correct_count"] == 1
    assert replayed["score_percent"] == 33.33

    # Verify DB has exact 3 answer rows (no duplicates!)
    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(QuizAttemptAnswer).where(
                QuizAttemptAnswer.attempt_id == UUID(attempt_id)
            )
        )
        assert count == 3


def test_practice_mode_reveals_answers_and_cross_account_is_forbidden(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice@example.com")
    bob = _seed_user(engine, "bob@example.com")
    active_user = [alice]
    app = _build_test_app(engine, active_user)

    async def _fake_retrieve(req, request):
        return (req.topic, [SimpleNamespace(chunk_id="c1")], False)

    async def _fake_concepts(req, request):
        return ["Binary Search"]

    def _fake_generate(topic, evidence, *, num_questions, workspace_empty, concept_names):
        return _sample_quiz_response(requested_count=num_questions, generated_count=2)

    monkeypatch.setattr(learning, "retrieve_for_quiz", _fake_retrieve)
    monkeypatch.setattr(learning, "resolve_quiz_concepts", _fake_concepts)
    monkeypatch.setattr(learning, "generate_quiz", _fake_generate)

    client = TestClient(app)

    # Practice mode reveals answers upfront and is clearly labeled mode='practice'
    res_practice = client.post(
        "/api/quiz/attempts",
        json={"topic": "Binary Search", "num_questions": 2, "mode": "practice"},
    )
    assert res_practice.status_code == 200
    practice_data = res_practice.json()
    assert practice_data["mode"] == "practice"
    assert all(q["correct_index"] == 1 and q["explanation"] for q in practice_data["questions"])
    attempt_id = practice_data["attempt_id"]

    # Cross-account access & submission -> 403
    active_user[0] = bob
    assert client.get(f"/api/quiz/attempts/{attempt_id}").status_code == 403
    assert client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={"answers": [{"question_index": 0, "selected_index": 1}]},
    ).status_code == 403

    # Missing attempt -> 404
    assert client.get(f"/api/quiz/attempts/{uuid4()}").status_code == 404

    # Cross-workspace create spoofing -> 403
    res_spoof = client.post(
        "/api/quiz/attempts",
        json={
            "topic": "Binary Search",
            "num_questions": 2,
            "workspace_id": account_workspace_id(alice.id),
        },
    )
    assert res_spoof.status_code == 403


def test_submit_validation_errors_and_empty_quiz(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice@example.com")
    active_user = [alice]
    app = _build_test_app(engine, active_user)

    async def _fake_retrieve(req, request):
        return (req.topic, [SimpleNamespace(chunk_id="c1")], False)

    async def _fake_concepts(req, request):
        return []

    def _fake_generate_empty(topic, evidence, *, num_questions, workspace_empty, concept_names):
        return _sample_quiz_response(requested_count=num_questions, generated_count=0)

    monkeypatch.setattr(learning, "retrieve_for_quiz", _fake_retrieve)
    monkeypatch.setattr(learning, "resolve_quiz_concepts", _fake_concepts)
    monkeypatch.setattr(learning, "generate_quiz", _fake_generate_empty)

    client = TestClient(app)

    # Empty quiz -> status='empty', attempt_id=None
    res_empty = client.post("/api/quiz/attempts", json={"topic": "Unknown", "num_questions": 3})
    assert res_empty.status_code == 200
    assert res_empty.json()["status"] == "empty"
    assert res_empty.json()["attempt_id"] is None

    # Create valid 2-question attempt for validation error tests
    def _fake_generate_two(topic, evidence, *, num_questions, workspace_empty, concept_names):
        return _sample_quiz_response(requested_count=2, generated_count=2)

    monkeypatch.setattr(learning, "generate_quiz", _fake_generate_two)
    attempt_id = client.post("/api/quiz/attempts", json={"topic": "Sorting", "num_questions": 2}).json()["attempt_id"]

    # Out-of-range selected_index -> 422
    assert client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={"answers": [{"question_index": 0, "selected_index": 4}]},
    ).status_code == 422
    assert client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={"answers": [{"question_index": 0, "selected_index": -1}]},
    ).status_code == 422

    # Out-of-range question_index -> 422
    assert client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={"answers": [{"question_index": 5, "selected_index": 1}]},
    ).status_code == 422

    # Duplicate question_index -> 422
    assert client.post(
        f"/api/quiz/attempts/{attempt_id}/submit",
        json={
            "answers": [
                {"question_index": 0, "selected_index": 1},
                {"question_index": 0, "selected_index": 2},
            ]
        },
    ).status_code == 422
