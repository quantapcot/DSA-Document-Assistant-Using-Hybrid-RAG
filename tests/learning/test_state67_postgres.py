"""Real PostgreSQL 16 verification tests for State 6.7.1 & 6.7.2 (0 live LLM calls).

Uses the isolated `postgres_database` fixture (`AUTH_TEST_POSTGRES_URL`) so production
and shared databases are never touched.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.auth.database import auth_engine
from app.auth.models import AccountStatus, Role, User
from app.auth.security import hash_password
from app.learning.models import LearningWorkspace, QuizAttempt, QuizAttemptAnswer
from app.learning.quiz_grading import (
    QuizAttemptForbiddenError,
    create_quiz_attempt,
    submit_quiz_attempt,
)
from app.learning.schema import (
    LEARNING_TABLES,
    downgrade_learning_schema,
    learning_schema_ready,
    upgrade_learning_schema,
)
from app.learning.workspaces import ACCOUNT_CORPUS, account_workspace_id, ensure_account_workspace
from app.schemas.contracts import Citation, QuizQuestion, QuizResponse
from tests.auth.conftest import migrate, postgres_database  # noqa: F401


def _alembic_cfg(db_url: str) -> Config:
    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _seed_pg_user(engine, email: str) -> User:
    user = User(
        id=uuid4(),
        email=email.lower(),
        password_hash=hash_password("ValidPass#2026!"),
        role=Role.USER,
        status=AccountStatus.ACTIVE,
        verified_at=datetime.now(UTC),
    )
    with Session(engine) as db:
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def _sample_quiz() -> QuizResponse:
    questions = [
        QuizQuestion(
            topic="Graphs",
            question=f"Câu hỏi BFS số {i + 1}?",
            options=["O(V)", "O(V + E)", "O(V^2)", "O(E log V)"],
            correct_index=1,
            explanation=f"BFS duyệt mỗi đỉnh và cạnh tối đa một lần: O(V + E) (#{i + 1}).",
            sources=[1],
            evidence=[
                Citation(
                    label=1,
                    filename="graphs.md",
                    page=1,
                    section="BFS",
                    snippet="BFS time complexity is O(V + E).",
                )
            ],
        )
        for i in range(3)
    ]
    return QuizResponse(
        query="Graphs",
        answer="",
        confidence_score=0.95,
        generation_mode="llm",
        questions=questions,
        requested_count=3,
        generated_count=3,
    )


def test_postgres_migration_6c01_upgrade_downgrade_upgrade(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        # Base State 6.1/6.3 Alembic chain remains cleanly at 6a03
        migrate(engine)

        # 1. Independent learning schema upgrade (6c01)
        upgrade_learning_schema(engine)
        assert learning_schema_ready(engine)
        tables_up = set(inspect(engine).get_table_names(schema="public"))
        expected = set(LEARNING_TABLES)
        assert expected.issubset(tables_up)
        assert inspect(engine).has_schema("practice")

        # 2. Clean downgrade without touching auth or practice
        downgrade_learning_schema(engine)
        assert not learning_schema_ready(engine)
        tables_down = set(inspect(engine).get_table_names(schema="public"))
        assert expected.isdisjoint(tables_down)
        assert "auth_users" in tables_down
        assert inspect(engine).has_schema("practice")

        # 3. Idempotent re-upgrade
        upgrade_learning_schema(engine)
        upgrade_learning_schema(engine)
        assert learning_schema_ready(engine)
    finally:
        engine.dispose()


def test_postgres_account_workspace_persistence_and_fk_cascade(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        upgrade_learning_schema(engine)
        alice = _seed_pg_user(engine, "alice_pg@example.com")
        first = ensure_account_workspace(engine, alice.id)
        second = ensure_account_workspace(engine, alice.id)
        assert first.id == second.id
        assert first.workspace_id == account_workspace_id(alice.id)
        assert first.corpus_id == ACCOUNT_CORPUS

        # Cascade delete when user is deleted (enforced by PostgreSQL FK ON DELETE CASCADE)
        with Session(engine) as db:
            u = db.get(User, alice.id)
            db.delete(u)
            db.commit()

        with Session(engine) as db:
            rem = db.scalar(select(func.count()).select_from(LearningWorkspace))
            assert rem == 0
    finally:
        engine.dispose()


def test_postgres_concurrent_quiz_submission_atomicity_and_idempotency(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        upgrade_learning_schema(engine)
        alice = _seed_pg_user(engine, "alice_quiz@example.com")
        bob = _seed_pg_user(engine, "bob_quiz@example.com")
        ws = ensure_account_workspace(engine, alice.id)

        created = create_quiz_attempt(
            engine,
            user_id=alice.id,
            workspace_id=ws.workspace_id,
            topic="Graphs",
            quiz=_sample_quiz(),
            mode="exam",
        )
        attempt_id = UUID(created["attempt_id"])
        assert all(q["correct_index"] is None for q in created["questions"])

        # Cross-account denied
        try:
            submit_quiz_attempt(
                engine,
                user_id=bob.id,
                attempt_id=attempt_id,
                submitted_answers=[{"question_index": 0, "selected_index": 1}],
            )
            raise AssertionError("Expected QuizAttemptForbiddenError")
        except QuizAttemptForbiddenError:
            pass

        # 8 concurrent submissions with varying answers -> SELECT FOR UPDATE ensures exact 1 commit + 7 replays
        def _worker(idx: int):
            ans = [
                {"question_index": 0, "selected_index": 1 if idx % 2 == 0 else 0},
                {"question_index": 1, "selected_index": 1},
                {"question_index": 2, "selected_index": 2},
            ]
            return submit_quiz_attempt(
                engine,
                user_id=alice.id,
                attempt_id=attempt_id,
                submitted_answers=ans,
            )

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_worker, range(8)))

        non_replays = [r for r in results if not r["idempotent_replay"]]
        replays = [r for r in results if r["idempotent_replay"]]
        assert len(non_replays) == 1
        assert len(replays) == 7

        winning_score = non_replays[0]["score_percent"]
        winning_correct = non_replays[0]["correct_count"]
        assert all(r["score_percent"] == winning_score for r in results)
        assert all(r["correct_count"] == winning_correct for r in results)

        with Session(engine) as db:
            answer_rows = db.scalar(
                select(func.count())
                .select_from(QuizAttemptAnswer)
                .where(QuizAttemptAnswer.attempt_id == attempt_id)
            )
            assert answer_rows == 3
    finally:
        engine.dispose()
