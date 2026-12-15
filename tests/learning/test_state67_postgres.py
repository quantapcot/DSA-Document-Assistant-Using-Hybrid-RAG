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


def test_postgres_state673_675_full_e2e_workflows_and_cross_account_isolation(postgres_database, migrate):
    """Real PostgreSQL 16 verification of all 6 mandatory Phase 7 workflows (0 live LLM calls)."""
    from app.learning.dashboard import get_personal_dashboard
    from app.learning.history import (
        HistoryForbiddenError,
        append_chat_message,
        create_conversation,
        get_conversation,
        list_quiz_attempt_history,
        record_tutor_interaction,
    )
    from app.learning.progress import get_learning_progress
    from app.learning.roadmaps import (
        RoadmapForbiddenError,
        get_roadmap,
        save_roadmap,
        update_roadmap_item_completion,
    )
    from app.learning.schema import learning_schema_status

    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        upgrade_learning_schema(engine)
        st = learning_schema_status(engine)
        assert st["ready"] is True
        from app.learning.schema import EXPECTED_LEARNING_SCHEMA_VERSION
        assert st["current_version"] == EXPECTED_LEARNING_SCHEMA_VERSION

        alice = _seed_pg_user(engine, "alice_e2e@example.com")
        bob = _seed_pg_user(engine, "bob_e2e@example.com")
        ws_a = ensure_account_workspace(engine, alice.id)
        ws_b = ensure_account_workspace(engine, bob.id)
        assert ws_a.workspace_id != ws_b.workspace_id

        # Workflow 2: Exam quiz -> submit -> server score -> history & weak topic
        att = create_quiz_attempt(
            engine,
            user_id=alice.id,
            workspace_id=ws_a.workspace_id,
            topic="Graphs",
            quiz=_sample_quiz(),
            mode="exam",
        )
        assert all(q["correct_index"] is None and q["evidence"] == [] for q in att["questions"])
        graded = submit_quiz_attempt(
            engine,
            user_id=alice.id,
            attempt_id=UUID(att["attempt_id"]),
            submitted_answers=[
                {"question_index": 0, "selected_index": 1},  # correct
                {"question_index": 1, "selected_index": 0},  # wrong
                {"question_index": 2, "selected_index": 0},  # wrong
            ],
        )
        assert graded["score_percent"] == 33.33
        # Replay does not double-count progress
        replay = submit_quiz_attempt(
            engine,
            user_id=alice.id,
            attempt_id=UUID(att["attempt_id"]),
            submitted_answers=[{"question_index": 0, "selected_index": 1}],
        )
        assert replay["idempotent_replay"] is True
        hist = list_quiz_attempt_history(engine, user_id=alice.id)
        assert hist["total"] == 1
        prog = get_learning_progress(engine, user_id=alice.id)
        assert prog["summary"]["total_exam_attempts"] == 1
        assert prog["summary"]["total_questions_graded"] == 3
        assert prog["summary"]["weak_topics_count"] == 1

        # Workflow 3: Persist & reopen Chat conversation + Tutor history (no raw source code)
        conv = create_conversation(engine, user_id=alice.id, workspace_id=ws_a.workspace_id, title="BFS & DFS")
        append_chat_message(
            engine,
            user_id=alice.id,
            conversation_id=UUID(conv["conversation_id"]),
            role="user",
            content="BFS khác DFS thế nào?",
        )
        append_chat_message(
            engine,
            user_id=alice.id,
            conversation_id=UUID(conv["conversation_id"]),
            role="assistant",
            content="BFS dùng Queue, DFS dùng Stack [1].",
            citations=[{"filename": "removed.md", "label": 1, "snippet": "BFS uses Queue"}],
            generation_mode="llm",
            provenance="rag_chat",
            topic_hint="BFS",
        )
        reopened = get_conversation(
            engine,
            user_id=alice.id,
            conversation_id=UUID(conv["conversation_id"]),
            active_filenames=set(),
        )
        assert len(reopened["messages"]) == 2
        assert reopened["messages"][1]["citations"][0]["source_deleted"] is True

        ti = record_tutor_interaction(
            engine,
            user_id=alice.id,
            workspace_id=ws_a.workspace_id,
            mode="progressive_hints",
            problem_slug="shortest-path",
            question_summary="Gợi ý BFS?",
            response_summary="Dùng hàng đợi FIFO.",
        )
        assert ti["source_code_stored"] is False

        # Workflow 4: Save Roadmap v1 -> complete item -> save v2 -> v1 progress intact
        rm1 = save_roadmap(
            engine,
            user_id=alice.id,
            workspace_id=ws_a.workspace_id,
            topic="Graphs",
            title="Lộ trình Đồ thị",
            items=[
                {"id": "bfs", "title": "BFS", "objective": "Học BFS", "prerequisites": []},
                {"id": "dijkstra", "title": "Dijkstra", "objective": "Học Dijkstra", "prerequisites": ["bfs"]},
            ],
        )
        rm1_done = update_roadmap_item_completion(
            engine,
            user_id=alice.id,
            roadmap_id=UUID(rm1["roadmap_id"]),
            item_key="bfs",
            completed=True,
        )
        assert rm1_done["completion_percent"] == 50.0
        rm2 = save_roadmap(
            engine,
            user_id=alice.id,
            workspace_id=ws_a.workspace_id,
            topic="Graphs",
            title="Lộ trình Đồ thị v2",
            items=[{"id": "topo", "title": "Topological Sort", "objective": "Học Topo", "prerequisites": []}],
        )
        assert rm2["version"] == 2
        assert get_roadmap(engine, user_id=alice.id, roadmap_id=UUID(rm1["roadmap_id"]))["completed_items"] == 1

        # Workflow 5: Personal Dashboard reflects real metrics & rule-based recommendations
        dash_a = get_personal_dashboard(engine, user_id=alice.id)
        assert dash_a["is_empty"] is False
        assert dash_a["overview"]["saved_roadmaps_count"] == 2
        assert dash_a["overview"]["conversations_count"] == 1
        assert dash_a["overview"]["tutor_interactions_count"] == 1
        rule_codes = {r["rule_code"] for r in dash_a["recommendations"]}
        assert "weak_quiz_topic" in rule_codes
        assert "roadmap_next_prerequisite" in rule_codes

        # Workflow 6: Bob cannot access Alice's data & Bob's dashboard is cleanly empty
        dash_b = get_personal_dashboard(engine, user_id=bob.id)
        assert dash_b["is_empty"] is True
        assert dash_b["recommendations"] == []
        try:
            get_conversation(engine, user_id=bob.id, conversation_id=UUID(conv["conversation_id"]))
            raise AssertionError("Expected HistoryForbiddenError")
        except HistoryForbiddenError:
            pass
        try:
            get_roadmap(engine, user_id=bob.id, roadmap_id=UUID(rm1["roadmap_id"]))
            raise AssertionError("Expected RoadmapForbiddenError")
        except RoadmapForbiddenError:
            pass
    finally:
        engine.dispose()


def test_postgres_c66_concurrency_and_toggle_integrity(postgres_database, migrate):
    """C66: Verify Complete->Uncomplete->Complete, roadmap delete, concurrent saves, and first-insert quiz race on PG16."""
    from app.learning.progress import canonicalize_topic, get_learning_progress
    from app.learning.roadmaps import delete_roadmap, save_roadmap, update_roadmap_item_completion

    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        upgrade_learning_schema(engine)
        alice = _seed_pg_user(engine, "alice_c66@example.com")
        ws = ensure_account_workspace(engine, alice.id)

        # 1. Bilingual Vietnamese/English canonical normalization
        cid_vi, _ = canonicalize_topic("Cây AVL")
        cid_en, _ = canonicalize_topic("AVL Tree")
        assert cid_vi == cid_en

        # 2. Complete -> Uncomplete -> Complete -> Duplicate -> Delete roadmap consistency
        rm = save_roadmap(
            engine,
            user_id=alice.id,
            workspace_id=ws.workspace_id,
            topic="Trees",
            title="Lộ trình AVL",
            items=[{"id": "avl", "title": "AVL Tree", "objective": "Hiểu AVL", "prerequisites": []}],
        )
        rm_id = UUID(rm["roadmap_id"])
        update_roadmap_item_completion(engine, user_id=alice.id, roadmap_id=rm_id, item_key="avl", completed=True)
        update_roadmap_item_completion(engine, user_id=alice.id, roadmap_id=rm_id, item_key="avl", completed=False)
        update_roadmap_item_completion(engine, user_id=alice.id, roadmap_id=rm_id, item_key="avl", completed=True)
        # Duplicate completion request is a no-op
        update_roadmap_item_completion(engine, user_id=alice.id, roadmap_id=rm_id, item_key="avl", completed=True)

        p1 = get_learning_progress(engine, user_id=alice.id)
        avl_row = next(t for t in p1["topics"] if t["canonical_topic"] == cid_en)
        assert avl_row["engagement"]["roadmap_items_completed"] == 1

        # Deleting the roadmap resets active completed items to 0 without erasing historical engagement
        delete_roadmap(engine, user_id=alice.id, roadmap_id=rm_id)
        p2 = get_learning_progress(engine, user_id=alice.id)
        avl_after_del = next(t for t in p2["topics"] if t["canonical_topic"] == cid_en)
        assert avl_after_del["engagement"]["roadmap_items_completed"] == 0
        assert avl_after_del["engagement"]["study_activities_count"] >= 1

        # 3. 6 concurrent roadmap saves for same (user, topic) -> strictly unique versions 1..6
        def _save_worker(i: int):
            return save_roadmap(
                engine,
                user_id=alice.id,
                workspace_id=ws.workspace_id,
                topic="ConcurrentTopic",
                title=f"Roadmap {i}",
                items=[{"id": "s1", "title": "Step 1", "objective": "Obj", "prerequisites": []}],
            )["version"]

        with ThreadPoolExecutor(max_workers=6) as pool:
            versions = sorted(pool.map(_save_worker, range(6)))
        assert versions == [1, 2, 3, 4, 5, 6]

        # 4. Two concurrent quiz submissions for DIFFERENT attempts on the SAME brand-new topic (first-insert race!)
        q_vi = _sample_quiz()
        for q in q_vi.questions:
            q.topic = "Đồ thị BFS"
        q_en = _sample_quiz()
        for q in q_en.questions:
            q.topic = "Do thi BFS"
        att1 = create_quiz_attempt(engine, user_id=alice.id, workspace_id=ws.workspace_id, topic="Đồ thị BFS", quiz=q_vi, mode="exam")
        att2 = create_quiz_attempt(engine, user_id=alice.id, workspace_id=ws.workspace_id, topic="Do thi BFS", quiz=q_en, mode="exam")

        def _submit_att(aid: str):
            return submit_quiz_attempt(
                engine,
                user_id=alice.id,
                attempt_id=UUID(aid),
                submitted_answers=[{"question_index": 0, "selected_index": 1}],
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_submit_att, att1["attempt_id"])
            f2 = pool.submit(_submit_att, att2["attempt_id"])
            f1.result()
            f2.result()

        p3 = get_learning_progress(engine, user_id=alice.id)
        bfs_cid, _ = canonicalize_topic("Do thi BFS")
        bfs_row = next(t for t in p3["topics"] if t["canonical_topic"] == bfs_cid)
        assert bfs_row["assessment"]["quiz_attempts_count"] == 2
        assert bfs_row["assessment"]["questions_graded"] == 6
        assert bfs_row["assessment"]["questions_correct"] == 2
    finally:
        engine.dispose()


def test_postgres_c67_separate_migration_and_least_privilege_runtime_roles(postgres_database, migrate):
    """C67: Verify least-privilege runtime role has ZERO DDL rights yet executes all learning operations."""
    from sqlalchemy import text
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import ProgrammingError

    from app.learning.dashboard import get_personal_dashboard
    from app.learning.schema import grant_learning_runtime_role, learning_schema_status

    admin_engine = auth_engine(postgres_database)
    role_name = f"learning_rt_{uuid4().hex[:10]}"
    role_pass = "RuntimePass#2026!"
    runtime_engine = None
    try:
        migrate(admin_engine)
        assert not learning_schema_ready(admin_engine)

        # Create non-superuser role with ZERO DDL privileges on public schema
        with admin_engine.begin() as conn:
            conn.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
            conn.execute(text(f"CREATE ROLE {role_name} LOGIN PASSWORD '{role_pass}' NOSUPERUSER NOCREATEDB NOCREATEROLE"))

        # Migration role upgrades schema and grants DML-only privileges
        upgrade_learning_schema(admin_engine)
        grant_learning_runtime_role(admin_engine, role_name)
        alice = _seed_pg_user(admin_engine, "alice_c67@example.com")

        # Connect as least-privilege runtime role
        rt_url = make_url(postgres_database).set(username=role_name, password=role_pass)
        runtime_engine = auth_engine(rt_url.render_as_string(hide_password=False))

        # Runtime role MUST NOT be able to execute DDL (CREATE/DROP TABLE)
        for ddl in ("CREATE TABLE learning_ddl_blocked (id int)", "DROP TABLE learning_workspaces"):
            try:
                with runtime_engine.begin() as conn:
                    conn.execute(text(ddl))
                raise AssertionError(f"Runtime role should not execute DDL: {ddl}")
            except ProgrammingError:
                pass

        # Yet runtime role CAN read schema status and execute all State 6.7 runtime operations!
        st = learning_schema_status(runtime_engine)
        assert st["ready"] is True
        from app.learning.schema import EXPECTED_LEARNING_SCHEMA_VERSION
        assert st["current_version"] == EXPECTED_LEARNING_SCHEMA_VERSION

        ws = ensure_account_workspace(runtime_engine, alice.id)
        att = create_quiz_attempt(
            runtime_engine,
            user_id=alice.id,
            workspace_id=ws.workspace_id,
            topic="Graphs",
            quiz=_sample_quiz(),
            mode="exam",
        )
        graded = submit_quiz_attempt(
            runtime_engine,
            user_id=alice.id,
            attempt_id=UUID(att["attempt_id"]),
            submitted_answers=[{"question_index": 0, "selected_index": 1}],
        )
        assert graded["status"] == "submitted"
        dash = get_personal_dashboard(runtime_engine, user_id=alice.id)
        assert dash["is_empty"] is False
    finally:
        if runtime_engine is not None:
            runtime_engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text(f"DROP OWNED BY {role_name} CASCADE"))
            conn.execute(text(f"DROP ROLE IF EXISTS {role_name}"))
        admin_engine.dispose()
