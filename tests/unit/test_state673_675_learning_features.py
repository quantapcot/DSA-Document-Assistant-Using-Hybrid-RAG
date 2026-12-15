"""State 6.7.3–6.7.5 unit & API tests: History, Progress, Roadmaps, Dashboard & Security (0 live LLM calls)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import learning
from app.auth.dependencies import get_current_user
from app.auth.models import AccountStatus, Role, User
from app.auth.service import Principal
from app.learning.dashboard import cleanup_account_external_data
from app.learning.models import LearningActivityRecord
from app.learning.schema import learning_schema_status, upgrade_learning_schema
from app.learning.workspaces import ACCOUNT_CORPUS, account_upload_dir, account_workspace_id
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
    upgrade_learning_schema(engine)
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


def _build_app(engine, active_user_box: list[User]):
    app = FastAPI()
    app.include_router(learning.router)
    app.state.auth_service = SimpleNamespace(engine=engine)
    app.dependency_overrides[get_current_user] = lambda: Principal(
        identity=SimpleNamespace(user_id=active_user_box[0].id),
        user=active_user_box[0],
    )
    return app


def _sample_quiz(topic: str, *, count: int = 3) -> QuizResponse:
    return QuizResponse(
        query=topic,
        answer="",
        confidence_score=0.95,
        generation_mode="llm",
        requested_count=count,
        generated_count=count,
        questions=[
            QuizQuestion(
                topic=topic,
                question=f"{topic} question #{i + 1}?",
                options=["A", "B", "C", "D"],
                correct_index=1,
                explanation=f"Explanation for {topic} #{i + 1}.",
                sources=[1],
                evidence=[
                    Citation(
                        label=1,
                        filename="lecture.md",
                        page=1,
                        section=topic,
                        snippet=f"Key fact about {topic}.",
                    )
                ],
            )
            for i in range(count)
        ],
    )


def test_c64_schema_status_and_state673_conversations_and_deleted_citations(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice@example.com")
    bob = _seed_user(engine, "bob@example.com")
    active = [alice]
    app = _build_app(engine, active)
    client = TestClient(app)

    # C64: Schema status reports expected version (6c03) & ready=True
    from app.learning.schema import EXPECTED_LEARNING_SCHEMA_VERSION
    st = client.get("/api/learning/schema-status").json()
    assert st["ready"] is True
    assert st["current_version"] == EXPECTED_LEARNING_SCHEMA_VERSION
    assert st["missing_tables"] == []

    # Create 2 conversations & verify pagination
    c1 = client.post("/api/learning/conversations", json={"title": "Hỏi về AVL"}).json()
    c2 = client.post("/api/learning/conversations", json={"title": "Hỏi về Dijkstra"}).json()
    page1 = client.get("/api/learning/conversations?limit=1&offset=0").json()
    assert page1["total"] == 2
    assert len(page1["items"]) == 1

    # Append user + answered assistant + abstained assistant message
    cid = c1["conversation_id"]
    client.post(f"/api/learning/conversations/{cid}/messages", json={"role": "user", "content": "AVL cân bằng thế nào?"})
    client.post(
        f"/api/learning/conversations/{cid}/messages",
        json={
            "role": "assistant",
            "content": "AVL dùng phép xoay đơn và xoay kép [1][2].",
            "citations": [
                {"filename": "alive_doc.md", "label": 1, "snippet": "AVL rotation"},
                {"filename": "deleted_doc.md", "label": 2, "snippet": "Old notes"},
            ],
            "generation_mode": "llm",
            "provenance": "rag_chat",
            "topic_hint": "AVL Tree",
        },
    )
    client.post(
        f"/api/learning/conversations/{cid}/messages",
        json={
            "role": "assistant",
            "content": "Không đủ bằng chứng trong tài liệu.",
            "generation_mode": "abstained",
            "generation_error": "no_evidence",
            "provenance": "rag_chat",
            "topic_hint": "AVL Tree",
        },
    )

    # Verify abstained message did NOT create a second learning activity
    with Session(engine) as db:
        acts = db.scalar(
            select(func.count())
            .select_from(LearningActivityRecord)
            .where(LearningActivityRecord.activity_type == "chat_turn")
        )
        assert acts == 1

    # Mock active workspace filenames -> deleted_doc.md flagged source_deleted=True
    monkeypatch.setattr(learning, "_active_account_filenames", lambda _req, _ws: {"alive_doc.md"})
    detail = client.get(f"/api/learning/conversations/{cid}").json()
    assert len(detail["messages"]) == 3
    assistant_cits = detail["messages"][1]["citations"]
    assert assistant_cits[0]["source_deleted"] is False
    assert assistant_cits[1]["source_deleted"] is True
    assert detail["messages"][2]["is_abstained"] is True

    # Rename conversation
    renamed = client.patch(f"/api/learning/conversations/{cid}", json={"title": "AVL & Phép xoay"}).json()
    assert renamed["title"] == "AVL & Phép xoay"

    # Cross-account isolation -> 403
    active[0] = bob
    assert client.get(f"/api/learning/conversations/{cid}").status_code == 403
    assert client.patch(f"/api/learning/conversations/{cid}", json={"title": "Hack"}).status_code == 403
    assert client.delete(f"/api/learning/conversations/{cid}").status_code == 403

    # Owner deletes conversation -> 200, then 404
    active[0] = alice
    assert client.delete(f"/api/learning/conversations/{cid}").status_code == 200
    assert client.get(f"/api/learning/conversations/{cid}").status_code == 404
    assert client.delete(f"/api/learning/conversations/{c2['conversation_id']}").status_code == 200


def test_state673_tutor_history_forbids_raw_source_code():
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_tutor@example.com")
    bob = _seed_user(engine, "bob_tutor@example.com")
    active = [alice]
    app = _build_app(engine, active)
    client = TestClient(app)

    # Raw source_code field is rejected with 422!
    res_bad = client.post(
        "/api/learning/tutor-history",
        json={"mode": "explain_code", "source_code": "def solve(): return 42"},
    )
    assert res_bad.status_code == 422

    # Valid Tutor interaction stores metadata with source_code_stored=False
    res_ok = client.post(
        "/api/learning/tutor-history",
        json={
            "mode": "complexity_analysis",
            "problem_slug": "two-sum",
            "question_summary": "Độ phức tạp của giải pháp dùng hash map?",
            "response_summary": "Thời gian trung bình O(n), bộ nhớ O(n).",
            "provenance": "ai_analysis",
            "generation_status": "ok",
            "topic_hint": "Hash Table",
        },
    )
    assert res_ok.status_code == 200
    body = res_ok.json()
    assert body["source_code_stored"] is False

    # Failed Tutor call does not log engagement achievement
    client.post(
        "/api/learning/tutor-history",
        json={"mode": "dsa_knowledge", "generation_status": "abstained", "topic_hint": "Hash Table"},
    )
    hist = client.get("/api/learning/tutor-history").json()
    assert hist["total"] == 2

    # Cross-account delete -> 403
    active[0] = bob
    assert client.delete(f"/api/learning/tutor-history/{body['interaction_id']}").status_code == 403


def test_state674_progress_engagement_vs_mastery_and_replay_idempotency(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_prog@example.com")
    active = [alice]
    app = _build_app(engine, active)

    async def _fake_retrieve(req, request):
        return (req.topic, [SimpleNamespace(chunk_id="c1")], False)

    async def _fake_concepts(req, request):
        return [req.topic]

    def _fake_generate(topic, evidence, *, num_questions, workspace_empty, concept_names):
        return _sample_quiz(topic, count=num_questions)

    monkeypatch.setattr(learning, "retrieve_for_quiz", _fake_retrieve)
    monkeypatch.setattr(learning, "resolve_quiz_concepts", _fake_concepts)
    monkeypatch.setattr(learning, "generate_quiz", _fake_generate)

    client = TestClient(app)

    # 1. Chat engagement on "Dijkstra" NEVER upgrades mastery!
    conv = client.post("/api/learning/conversations", json={"title": "Dijkstra"}).json()
    client.post(
        f"/api/learning/conversations/{conv['conversation_id']}/messages",
        json={"role": "assistant", "content": "Dijkstra dùng min-heap.", "generation_mode": "llm", "topic_hint": "Dijkstra"},
    )
    prog1 = client.get("/api/learning/progress").json()
    assert prog1["summary"]["total_study_activities"] == 1
    assert prog1["summary"]["total_questions_graded"] == 0
    assert prog1["topics"][0]["estimated_mastery_level"] == "insufficient_evidence"

    # 2. Practice quiz does NOT count toward exam mastery (C62)!
    prac = client.post("/api/quiz/attempts", json={"topic": "Dijkstra", "num_questions": 3, "mode": "practice"}).json()
    client.post(
        f"/api/quiz/attempts/{prac['attempt_id']}/submit",
        json={"answers": [{"question_index": i, "selected_index": 1} for i in range(3)]},
    )
    prog2 = client.get("/api/learning/progress").json()
    assert prog2["summary"]["total_questions_graded"] == 0
    assert prog2["topics"][0]["estimated_mastery_level"] == "insufficient_evidence"

    # 3. Exam quiz hides evidence & answers before submit (C62), grades 1/3 -> weak topic!
    exam = client.post("/api/quiz/attempts", json={"topic": "Dijkstra", "num_questions": 3, "mode": "exam"}).json()
    assert all(q["correct_index"] is None and q["explanation"] is None and q["evidence"] == [] for q in exam["questions"])
    sub = client.post(
        f"/api/quiz/attempts/{exam['attempt_id']}/submit",
        json={
            "answers": [
                {"question_index": 0, "selected_index": 1},  # correct
                {"question_index": 1, "selected_index": 0},  # wrong
                {"question_index": 2, "selected_index": 2},  # wrong
            ]
        },
    ).json()
    assert sub["score_percent"] == 33.33
    assert all(len(q["evidence"]) == 1 for q in sub["questions"])

    # 4. Replay submission MUST NOT double-count progress!
    replay = client.post(
        f"/api/quiz/attempts/{exam['attempt_id']}/submit",
        json={"answers": [{"question_index": i, "selected_index": 1} for i in range(3)]},
    ).json()
    assert replay["idempotent_replay"] is True

    prog3 = client.get("/api/learning/progress").json()
    assert prog3["summary"]["total_exam_attempts"] == 1
    assert prog3["summary"]["total_questions_graded"] == 3
    assert prog3["summary"]["total_questions_correct"] == 1
    assert prog3["summary"]["weak_topics_count"] == 1
    assert prog3["weak_topics"][0]["estimated_mastery_level"] == "needs_review"

    # Quiz history lists both attempts
    qhist = client.get("/api/learning/quiz-history").json()
    assert qhist["total"] == 2


def test_state675_roadmaps_dashboard_recommendations_and_cleanup(tmp_path: Path):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_dash@example.com")
    bob = _seed_user(engine, "bob_dash@example.com")
    active = [alice]
    app = _build_app(engine, active)
    client = TestClient(app)

    # New account dashboard is cleanly empty (zero fake data)
    dash_empty = client.get("/api/learning/dashboard").json()
    assert dash_empty["is_empty"] is True
    assert dash_empty["recommendations"] == []

    # Save roadmap v1 for Trees -> all items start completed=False
    rm1 = client.post(
        "/api/learning/roadmaps",
        json={
            "topic": "Trees",
            "title": "Lộ trình Cây",
            "items": [
                {"id": "bst", "title": "Binary Search Tree", "objective": "Hiểu BST", "prerequisites": []},
                {"id": "avl", "title": "AVL Tree", "objective": "Hiểu cân bằng AVL", "prerequisites": ["bst"]},
            ],
        },
    ).json()
    assert rm1["version"] == 1
    assert rm1["completion_percent"] == 0.0
    assert all(not i["completed"] for i in rm1["items"])

    # Complete "bst" -> completion 50%, unlocks "avl" recommendation!
    rm1_upd = client.patch(
        f"/api/learning/roadmaps/{rm1['roadmap_id']}/items/bst",
        json={"completed": True},
    ).json()
    assert rm1_upd["completed_items"] == 1
    assert rm1_upd["completion_percent"] == 50.0

    # Save roadmap v2 for Trees -> version=2 created, v1 progress preserved!
    rm2 = client.post(
        "/api/learning/roadmaps",
        json={
            "topic": "Trees",
            "items": [{"id": "heap", "title": "Binary Heap", "objective": "Hiểu Heap", "prerequisites": []}],
        },
    ).json()
    assert rm2["version"] == 2
    rm1_check = client.get(f"/api/learning/roadmaps/{rm1['roadmap_id']}").json()
    assert rm1_check["completed_items"] == 1

    # Dashboard reflects real data & rule-based recommendation for unlocked "AVL Tree"
    dash = client.get("/api/learning/dashboard").json()
    assert dash["is_empty"] is False
    assert dash["overview"]["saved_roadmaps_count"] == 2
    assert any(
        r["rule_code"] == "roadmap_next_prerequisite" and r["topic"] == "AVL Tree"
        for r in dash["recommendations"]
    )

    # Cross-account isolation on roadmaps -> 403
    active[0] = bob
    assert client.get(f"/api/learning/roadmaps/{rm1['roadmap_id']}").status_code == 403
    assert client.patch(
        f"/api/learning/roadmaps/{rm1['roadmap_id']}/items/avl", json={"completed": True}
    ).status_code == 403
    assert client.delete(f"/api/learning/roadmaps/{rm1['roadmap_id']}").status_code == 403

    # Phase 6: External cleanup removes ONLY Alice's physical files, preserving Bob's
    alice_dir = account_upload_dir(tmp_path, account_workspace_id(alice.id))
    bob_dir = account_upload_dir(tmp_path, account_workspace_id(bob.id))
    alice_dir.mkdir(parents=True, exist_ok=True)
    bob_dir.mkdir(parents=True, exist_ok=True)
    (alice_dir / "a.md").write_text("alice", encoding="utf-8")
    (bob_dir / "b.md").write_text("bob", encoding="utf-8")

    cleanup_res = cleanup_account_external_data(
        user_id=alice.id,
        qdrant_client=None,
        collection=None,
        runtime_root=tmp_path,
    )
    assert cleanup_res["files_deleted"] is True
    assert not (alice_dir / "a.md").exists()
    assert (bob_dir / "b.md").exists()
