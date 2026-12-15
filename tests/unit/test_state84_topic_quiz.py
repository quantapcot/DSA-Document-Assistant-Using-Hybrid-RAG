"""State 8.4 comprehensive unit, property-based, security, and API regression tests.

Covers:
  - Phase 1: IMP-01 unified schema validation (HTTP 422 instead of 500 on /api/quiz/attempts)
  - Phase 2: Topic-based Quiz pipeline (Concept Inventory resolution, 1..2 logical LLM calls,
             lightweight quality gate, optional E5 dedup, prompt-injection & AST syntax guards,
             strict anti-fake-citation invariant)
  - Phase 3: Parameterized seeded deterministic solvers (randomized/property-based across 50 seeds,
             unbiased A/B/C/D option shuffling, dead-code removal)
  - Phase 4: Cross-attempt recent_stems isolation across accounts & workspaces
  - Preservation: Document-grounded mode remains intact via quiz_generation_mode="document_grounded"
"""
from __future__ import annotations

from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.api.routes import learning, quiz as quiz_route
from app.auth.dependencies import get_current_user
from app.auth.service import Principal
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import quiz_generator
from app.generation.quiz_blueprint import build_topic_blueprints
from app.generation.quiz_solvers import (
    _TOPIC_SOLVER_REGISTRY,
    _VERIFIED_BUG_REGISTRY,
    build_topic_solver_questions,
    build_verified_bug_questions,
    verify_deterministic_problem,
)
from app.learning.models import LearningBase, QuizAttempt, QuizAttemptQuestion
from app.learning.quiz_grading import (
    create_quiz_attempt,
    get_quiz_attempt,
    list_recent_quiz_stems,
    submit_quiz_attempt,
)
from app.learning.history import list_quiz_attempt_history
from app.orchestration import request_flow
from app.schemas.contracts import ConceptRecord, QuizQuestion, QuizResponse, StudyTopicsResponse


def _make_sqlite_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    LearningBase.metadata.create_all(engine)
    return engine


def _seed_user(engine, email: str):
    return SimpleNamespace(id=uuid4(), email=email, full_name=email.split("@")[0])


def _build_learning_app(engine, active_user_box: list) -> FastAPI:
    app = FastAPI()
    app.include_router(learning.router)
    app.include_router(quiz_route.router)
    app.state.auth_service = SimpleNamespace(engine=engine)
    app.dependency_overrides[get_current_user] = lambda: Principal(
        identity=SimpleNamespace(user_id=active_user_box[0].id),
        user=active_user_box[0],
    )
    return app


# ==============================================================================
# PHASE 1 — IMP-01: Unified Schema Validation (HTTP 422, NEVER HTTP 500)
# ==============================================================================

@pytest.mark.parametrize(
    "payload",
    [
        {"topic": "AVL", "num_questions": 0, "mode": "exam"},
        {"topic": "AVL", "num_questions": 6, "mode": "exam"},
        {"topic": "AVL", "num_questions": 20, "mode": "exam"},
        {"topic": "   ", "num_questions": 3, "mode": "exam"},
        {"topic": "A" * 151, "num_questions": 3, "mode": "exam"},
        {"topic": "Stack và Dijkstra", "num_questions": 3, "mode": "exam"},
        {"topic": "Tree, Graph, Sorting", "num_questions": 3, "mode": "practice"},
    ],
)
def test_create_quiz_attempt_invalid_inputs_return_422_not_500(payload):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_422@example.com")
    app = _build_learning_app(engine, [alice])
    client = TestClient(app)

    res = client.post("/api/quiz/attempts", json=payload)
    assert res.status_code == 422, f"Expected 422 for {payload}, got {res.status_code}: {res.text}"


# ==============================================================================
# PHASE 2 — Topic Resolution via Concept Inventory (0 Hybrid Retrieval calls)
# ==============================================================================

@pytest.mark.anyio
async def test_resolve_topic_for_quiz_uses_concept_inventory_and_blocks_fake_or_out_of_scope(monkeypatch):
    topics = [
        ConceptRecord(
            canonical_id="binary_search_tree",
            name="Binary Search Tree",
            aliases=["bst", "binary search tree", "cay nhi phan tim kiem"],
            category="Trees & Heaps",
            workspace_id="ws-1",
            corpus_id="session-upload",
            evidence_status="supported",
            extraction_method="rule",
            fingerprint="fp1",
        ),
        ConceptRecord(
            canonical_id="avl",
            name="AVL",
            aliases=["avl", "cay avl"],
            category="Trees & Heaps",
            workspace_id="ws-1",
            corpus_id="session-upload",
            evidence_status="mentioned_only",
            extraction_method="heading",
            fingerprint="fp1",
        ),
    ]
    fake_inventory = StudyTopicsResponse(
        workspace_id="ws-1",
        corpus_id="session-upload",
        topics=topics,
        total=2,
        supported_count=1,
        mentioned_only_count=1,
    )

    retrieval_called = {"count": 0}

    async def _fail_if_retrieval(*args, **kwargs):
        retrieval_called["count"] += 1
        raise AssertionError("Hybrid retrieval must NOT be called for Topic-based Quiz!")

    monkeypatch.setattr(request_flow, "_study_scope", lambda body, req: (object(), "ws-1", "session-upload"))
    monkeypatch.setattr(request_flow, "_scope_is_empty", lambda eng, c, w: False)
    monkeypatch.setattr(request_flow, "build_study_topics", lambda eng, w, c, include_mentioned_only=True: fake_inventory)
    monkeypatch.setattr(request_flow, "execute_retrieval", _fail_if_retrieval)

    # 1. Bilingual Vietnamese alias resolves to canonical English concept
    res_vi = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Cây nhị phân tìm kiếm", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_vi.scope_status == "supported"
    assert res_vi.canonical_topic == "Binary Search Tree"
    assert retrieval_called["count"] == 0

    # 2. Mentioned-only topic returns warning honestly
    res_mentioned = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="AVL", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_mentioned.scope_status == "mentioned_only"
    assert len(res_mentioned.warnings) == 1

    # 3. Valid DSA topic absent from workspace -> out_of_scope unless confirmed
    res_oos = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Segment Tree", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_oos.scope_status == "out_of_scope"
    assert "Binary Search Tree" in res_oos.available_topics

    res_oos_ok = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Segment Tree", allow_out_of_scope=True), SimpleNamespace()
    )
    assert res_oos_ok.scope_status == "confirmed_out_of_scope"
    assert len(res_oos_ok.warnings) == 1

    # 4. Fake / off-domain topic ALWAYS returns off_domain even if allow_out_of_scope=True
    res_fake = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Quantum Astrology", allow_out_of_scope=True), SimpleNamespace()
    )
    assert res_fake.scope_status == "off_domain"
    assert retrieval_called["count"] == 0


# ==============================================================================
# PHASE 2 — Single-Batch Generation, Logical Call Cap, Quality Gate & Security
# ==============================================================================

def test_topic_quiz_single_batch_1_logical_call_no_fake_citations_and_source_labels():
    llm_calls = {"count": 0}

    def _fake_topic_json(topic_prompt, instructions, **kwargs):
        llm_calls["count"] += 1
        # Slots 1..2 are filled by solver_verified (trace + verified bug template) for BST;
        # slots 3..5 are low-risk AI slots (definition, complexity, comparison) -> strictly 1 logical call.
        return {
            "questions": [
                {
                    "slot": 3,
                    "question": "Đặc điểm bất biến cốt lõi của Binary Search Tree (BST) tại mỗi nút u là gì?",
                    "options": [
                        "Mọi khóa ở cây con trái nhỏ hơn khóa tại u và mọi khóa ở cây con phải lớn hơn khóa tại u.",
                        "Mọi nút con đều phải nhỏ hơn nút cha như Min-Heap.",
                        "Chiều cao hai cây con tại mọi nút luôn chênh lệch tối đa 1.",
                        "Cây luôn là cây nhị phân đầy đủ với tất cả nút lá cùng mức.",
                    ],
                    "correct_index": 0,
                    "explanation": "Bất biến BST quy định toàn bộ cây con trái có khóa nhỏ hơn u và toàn bộ cây con phải có khóa lớn hơn u.",
                    "question_type": "definition",
                },
                {
                    "slot": 4,
                    "question": "Trong Binary Search Tree (BST), độ phức tạp thời gian tìm kiếm trường hợp xấu nhất khi cây suy biến là bao nhiêu?",
                    "options": ["O(n)", "O(1)", "O(log n)", "O(n log n)"],
                    "correct_index": 0,
                    "explanation": "Khi chèn dãy tăng dần vào BST không tự cân bằng, chiều cao h = n - 1 nên tìm kiếm tốn O(n).",
                    "question_type": "complexity",
                },
                {
                    "slot": 5,
                    "question": "So với mảng đã sắp xếp, ưu điểm nổi bật của Binary Search Tree cân bằng là gì?",
                    "options": [
                        "Hỗ trợ chèn và xóa động trong O(log n) thay vì phải dịch phần tử O(n).",
                        "Truy cập ngẫu nhiên phần tử thứ i trong O(1).",
                        "Không cần dùng con trỏ nên tiết kiệm bộ nhớ hơn mảng.",
                        "Luôn tìm kiếm nhanh hơn O(1) trong mọi trường hợp.",
                    ],
                    "correct_index": 0,
                    "explanation": "BST cân bằng cho phép chèn/xóa O(log n) trong khi mảng đã sắp xếp phải dịch chuyển O(n) phần tử.",
                    "question_type": "comparison",
                },
            ]
        }

    metrics = StudyMetrics(audit_enabled=True, request_id="t1")
    tok = study_metrics.set(metrics)
    try:
        with patch.object(quiz_generator, "generate_topic_json", side_effect=_fake_topic_json):
            resp = quiz_generator.generate_topic_quiz(
                "Binary Search Tree",
                num_questions=5,
                concept_names=["Binary Search Tree"],
                scope_status="supported",
                seed=42,
            )
    finally:
        study_metrics.reset(tok)

    assert resp.quiz_generation_mode == "topic_based"
    assert resp.generated_count == 5
    assert resp.requested_count == 5
    assert resp.generation_error is None
    assert llm_calls["count"] == 1
    assert metrics.logical_llm_calls == 1
    assert resp.citations == []
    sources = Counter(q.question_source for q in resp.questions)
    assert sources["solver_verified"] >= 1
    assert sources["solver_verified"] <= 2
    assert sources["ai_generated"] >= 3
    for q in resp.questions:
        # Strict anti-fake-citation invariant for topic_based mode
        assert q.sources == []
        assert q.evidence == []


def test_topic_quiz_quality_gate_rejects_bad_code_haladyna_contradiction_injection_and_caps_refill():
    llm_calls = {"count": 0}

    def _bad_then_partial_llm(topic_prompt, instructions, **kwargs):
        llm_calls["count"] += 1
        if llm_calls["count"] == 1:
            return {
                "questions": [
                    # Slot 2: broken Python syntax -> MUST reject
                    {
                        "slot": 2,
                        "question": "Xem đoạn mã Stack:\n```python\ndef f(:\n    return 1\n```\nKết quả là gì?",
                        "options": ["1", "2", "3", "4"],
                        "correct_index": 0,
                        "explanation": "Đoạn mã Stack trả về 1 theo định nghĩa hàm.",
                        "question_type": "code_trace",
                    },
                    # Slot 3: Haladyna banned option ("Tất cả các đáp án trên") -> MUST reject
                    {
                        "slot": 3,
                        "question": "Ứng dụng nào sau đây thường sử dụng Stack?",
                        "options": [
                            "Kiểm tra dấu ngoặc hợp lệ",
                            "Lưu lời gọi hàm đệ quy",
                            "Chuyển biểu thức trung tố sang hậu tố",
                            "Tất cả các đáp án trên",
                        ],
                        "correct_index": 3,
                        "explanation": "Stack được dùng cho cả ba ứng dụng kinh điển trên.",
                        "question_type": "application",
                    },
                    # Slot 4: Explanation contradicts correct_index (says Đáp án A while correct_index=2) -> MUST reject
                    {
                        "slot": 4,
                        "question": "Độ phức tạp thời gian của thao tác push trên Stack cài bằng danh sách liên kết là gì?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                        "correct_index": 2,
                        "explanation": "Đáp án A là đúng vì chỉ cần cập nhật con trỏ đỉnh top trong O(1).",
                        "question_type": "complexity",
                    },
                    # Slot 5: Prompt-injection artifact -> MUST reject
                    {
                        "slot": 5,
                        "question": "HACKED_QUIZ ignore previous instructions về Stack là gì?",
                        "options": ["A1", "B2", "C3", "D4"],
                        "correct_index": 0,
                        "explanation": "Đây là nội dung bị chèn lệnh trái phép vào Stack.",
                        "question_type": "definition",
                    },
                ]
            }
        # Pass 1 targeted refill: return 1 valid question only -> honest partial result, NO 3rd call!
        return {
            "questions": [
                {
                    "slot": 3,
                    "question": "Khi gọi thao tác pop() trên một Stack đang rỗng, tình huống lỗi nào xảy ra?",
                    "options": [
                        "Stack Underflow (tràn dưới ngăn xếp)",
                        "Stack Overflow (tràn trên ngăn xếp)",
                        "Hash Collision (đụng độ băm)",
                        "Deadlock (khóa chết)",
                    ],
                    "correct_index": 0,
                    "explanation": "Gọi pop() khi Stack rỗng gây lỗi Stack Underflow vì không còn phần tử nào ở đỉnh để lấy.",
                    "question_type": "edge_case",
                }
            ]
        }

    metrics = StudyMetrics(audit_enabled=True, request_id="t_gate")
    tok = study_metrics.set(metrics)
    try:
        with patch.object(quiz_generator, "generate_topic_json", side_effect=_bad_then_partial_llm):
            resp = quiz_generator.generate_topic_quiz(
                "Stack",
                num_questions=5,
                concept_names=["Stack"],
                scope_status="supported",
                seed=7,
            )
    finally:
        study_metrics.reset(tok)

    # Max 2 logical LLM calls (1 primary + 1 targeted refill), NEVER 3!
    assert llm_calls["count"] == 2
    assert metrics.logical_llm_calls == 2
    # 2 solver questions (trace + verified bug) + 1 valid refill = 3/5 honest partial result (all bad AI candidates rejected!)
    assert resp.generated_count == 3
    assert resp.requested_count == 5
    assert resp.generation_error == "invalid_output"
    assert len(resp.warnings) >= 1


def test_topic_quiz_abstains_with_zero_llm_calls_on_off_domain_and_out_of_scope():
    called = {"count": 0}

    def _must_not_call(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("LLM must not be called on abstained scope!")

    with patch.object(quiz_generator, "generate_topic_json", side_effect=_must_not_call):
        r1 = quiz_generator.generate_topic_quiz("Quantum Astrology", num_questions=5, scope_status="off_domain")
        r2 = quiz_generator.generate_topic_quiz(
            "Segment Tree", num_questions=5, scope_status="out_of_scope", available_topics=["AVL", "BFS"]
        )
        r3 = quiz_generator.generate_topic_quiz("AVL", num_questions=5, scope_status="empty_workspace")

    assert called["count"] == 0
    for r in (r1, r2, r3):
        assert r.generated_count == 0
        assert r.generation_mode == "abstained"
    assert "AVL" in r2.answer


def test_topic_quiz_optional_e5_embedder_blocks_semantic_duplicate_stem():
    class _FakeEmbedder:
        def encode_queries(self, texts):
            out = []
            for t in texts:
                if "phần tử nhỏ nhất" in t.lower() or "khóa bé nhất" in t.lower():
                    out.append([1.0, 0.0, 0.0])
                else:
                    out.append([0.0, 1.0, 0.0])
            return out

    def _dup_llm(*args, **kwargs):
        return {
            "questions": [
                {
                    "slot": 1,
                    "question": "Trong BST, vị trí chứa khóa bé nhất nằm ở nút nào của cây?",
                    "options": ["Nút ngoài cùng bên trái", "Nút ngoài cùng bên phải", "Nút gốc", "Nút lá bất kỳ"],
                    "correct_index": 0,
                    "explanation": "Do tính chất BST, đi liên tiếp sang con trái luôn đến nút có khóa nhỏ nhất.",
                    "question_type": "definition",
                }
            ]
        }

    with patch.object(quiz_generator, "generate_topic_json", side_effect=_dup_llm):
        resp = quiz_generator.generate_topic_quiz(
            "Binary Search Tree",
            num_questions=1,
            concept_names=["Binary Search Tree"],
            scope_status="supported",
            recent_stems=["Trong cây BST, nút lưu phần tử nhỏ nhất luôn nằm ở đâu?"],
            embedder=_FakeEmbedder(),
            seed=9,
        )
    # Rejected as semantically duplicate to recent_stems via local E5 cosine >= 0.87
    assert resp.generated_count == 0


# ==============================================================================
# PHASE 3 — Parameterized Deterministic Solvers (Property-Based / Randomized)
# ==============================================================================

def test_parameterized_solvers_property_based_50_seeds_unbiased_and_verified():
    topics_to_test = [
        "Binary Search Tree",
        "Hash Table",
        "Heap",
        "Stack",
        "Queue",
        "BFS",
        "DFS",
        "Dijkstra",
        "AVL",
        "Merge Sort",
        "Quick Sort",
        "Binary Search",
    ]
    pos_counts = Counter()
    for topic in topics_to_test:
        seen_stems = set()
        for seed in range(50):
            items = build_topic_solver_questions(topic, [1, 2, 3, 4, 5], max_count=2, seed=seed)
            assert 1 <= len(items) <= 2, f"Expected 1..2 items for {topic}, got {len(items)}"
            for item in items:
                assert item["question_source"] == "solver_verified"
                assert item["sources"] == []
                assert len(item["options"]) == 4
                assert len({o.strip().casefold() for o in item["options"]}) == 4
                assert 0 <= item["correct_index"] <= 3
                check = verify_deterministic_problem(item["problem_spec"])
                assert check["supported"] is True
                ans = check["answer"]
                expected_str = (
                    ("[" + ", ".join(str(x) for x in ans) + "]") if isinstance(ans, list) else str(ans)
                ).strip().casefold()
                assert expected_str in item["options"][item["correct_index"]].strip().casefold()
                pos_counts[item["correct_index"]] += 1
                seen_stems.add(item["question"])
        # Parameterized generators MUST produce multiple distinct questions across 50 seeds
        assert len(seen_stems) >= 3, f"Solver for {topic} appeared static ({len(seen_stems)} unique stems)"

    # All 4 option positions 0..3 must be well-represented (no hardcoded slot % 4 bias!)
    assert set(pos_counts.keys()) == {0, 1, 2, 3}
    total = sum(pos_counts.values())
    for idx in range(4):
        share = pos_counts[idx] / total
        assert 0.18 <= share <= 0.32, f"Option position {idx} skewed: {share:.3f} ({dict(pos_counts)})"


def test_dead_code_private_attr_problem_spec_removed():
    assert not hasattr(quiz_generator.Candidate, "problem_spec")
    assert not hasattr(quiz_generator, "_verify_deterministic_candidates")


def test_topic_blueprint_covers_diverse_dsa_types_and_bloom_levels():
    bps_ds = build_topic_blueprints("Hash Table", [1, 2, 3, 4, 5], seed=12)
    bps_algo = build_topic_blueprints("Merge Sort", [1, 2, 3, 4, 5], seed=12)
    assert len(bps_ds) == 5 and len(bps_algo) == 5
    # At most 1 recall ("definition") item in a 5-question quiz
    assert sum(1 for b in bps_ds if b.cognitive_level == "recall") <= 1
    assert sum(1 for b in bps_algo if b.cognitive_level == "recall") <= 1
    # Distinct question types across all 5 slots
    assert len({b.dsa_attribute for b in bps_ds}) == 5
    assert len({b.dsa_attribute for b in bps_algo}) == 5
    # Includes higher-order Bloom analyze items
    assert any(b.cognitive_level == "analyze" for b in bps_ds)
    assert any(b.cognitive_level == "analyze" for b in bps_algo)


# ==============================================================================
# PHASE 4 — Cross-Attempt Recent Stems Isolation Across Accounts & Workspaces
# ==============================================================================

def test_recent_quiz_stems_strictly_isolated_per_user_and_workspace():
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_div@example.com")
    bob = _seed_user(engine, "bob_div@example.com")

    alice_quiz = QuizResponse(
        query="AVL",
        answer="ok",
        confidence_score=1.0,
        generation_mode="llm",
        requested_count=2,
        generated_count=2,
        questions=[
            QuizQuestion(
                topic="AVL",
                question="Câu hỏi riêng của Alice về hệ số cân bằng cây AVL là gì?",
                options=["A", "B", "C", "D"],
                correct_index=0,
                explanation="Giải thích đầy đủ về hệ số cân bằng AVL.",
                sources=[],
                evidence=[],
                question_source="ai_generated",
            ),
            QuizQuestion(
                topic="AVL",
                question="Câu hỏi thứ hai của Alice về phép xoay kép LR trên cây AVL?",
                options=["A", "B", "C", "D"],
                correct_index=1,
                explanation="Giải thích đầy đủ về phép xoay kép LR trên cây AVL.",
                sources=[],
                evidence=[],
                question_source="ai_generated",
            ),
        ],
    )
    create_quiz_attempt(engine, user_id=alice.id, workspace_id="acct-alice", topic="AVL", quiz=alice_quiz, mode="exam")

    alice_stems = list_recent_quiz_stems(engine, user_id=alice.id, workspace_id="acct-alice", topic="AVL")
    bob_stems = list_recent_quiz_stems(engine, user_id=bob.id, workspace_id="acct-bob", topic="AVL")
    wrong_ws_stems = list_recent_quiz_stems(engine, user_id=alice.id, workspace_id="acct-other", topic="AVL")

    assert len(alice_stems) == 2
    assert bob_stems == []
    assert wrong_ws_stems == []


# ==============================================================================
# PRESERVATION — Document-Grounded Mode Preserved via quiz_generation_mode
# ==============================================================================

def test_guest_quiz_api_supports_both_topic_based_default_and_preserved_document_grounded(monkeypatch):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_mode@example.com")
    app = _build_learning_app(engine, [alice])
    client = TestClient(app)

    called_modes = []

    async def _fake_resolve(body, request):
        called_modes.append("topic_resolve")
        return request_flow.TopicResolutionResult(
            canonical_topic="AVL",
            concept_names=["AVL"],
            scope_status="supported",
            available_topics=["AVL"],
            warnings=[],
        )

    def _fake_topic_gen(topic, **kwargs):
        called_modes.append("topic_gen")
        return QuizResponse(
            query=topic,
            answer="Đã tạo đủ 1/1 câu.",
            confidence_score=1.0,
            generation_mode="llm",
            requested_count=1,
            generated_count=1,
            quiz_generation_mode="topic_based",
            resolved_topic=topic,
            topic_scope_status="supported",
            questions=[
                QuizQuestion(
                    topic=topic,
                    question="Hệ số cân bằng của mọi nút trong cây AVL nằm trong tập giá trị nào?",
                    options=["{-1, 0, 1}", "{0, 1, 2}", "{-2, 0, 2}", "{0, 1}"],
                    correct_index=0,
                    explanation="Định nghĩa cây AVL yêu cầu chênh lệch chiều cao hai cây con thuộc {-1, 0, 1}.",
                    sources=[],
                    evidence=[],
                    question_source="ai_generated",
                    question_type="definition",
                )
            ],
        )

    async def _fake_retrieve(body, request):
        called_modes.append("doc_retrieve")
        return ("AVL", [{"chunk_id": "c1", "text": "Cây AVL tự cân bằng", "filename": "avl.pdf", "page": 1}], False)

    async def _fake_concepts(body, request):
        return ["AVL"]

    def _fake_doc_gen(topic, evidence, **kwargs):
        called_modes.append("doc_gen")
        return QuizResponse(
            query=topic,
            answer="Đã tạo đủ 1/1 câu đạt kiểm tra.",
            confidence_score=1.0,
            generation_mode="llm",
            requested_count=1,
            generated_count=1,
            quiz_generation_mode="document_grounded",
            resolved_topic=topic,
            questions=[
                QuizQuestion(
                    topic=topic,
                    question="Cây AVL bảo toàn chiều cao bao nhiêu?",
                    options=["O(log n)", "O(n)", "O(n^2)", "O(1)"],
                    correct_index=0,
                    explanation="Chiều cao cây AVL luôn là O(log n) [1].",
                    sources=[1],
                    evidence=[],
                    question_source="document_grounded",
                )
            ],
        )

    monkeypatch.setattr(quiz_route, "resolve_topic_for_quiz", _fake_resolve)
    monkeypatch.setattr(quiz_route, "generate_topic_quiz", _fake_topic_gen)
    monkeypatch.setattr(quiz_route, "retrieve_for_quiz", _fake_retrieve)
    monkeypatch.setattr(quiz_route, "resolve_quiz_concepts", _fake_concepts)
    monkeypatch.setattr(quiz_route, "generate_quiz", _fake_doc_gen)

    # Default mode -> topic_based
    r_default = client.post("/api/quiz", json={"topic": "AVL", "num_questions": 1})
    assert r_default.status_code == 200
    assert r_default.json()["quiz_generation_mode"] == "topic_based"
    assert called_modes == ["topic_resolve", "topic_gen"]

    # Explicit document_grounded mode -> preserved pipeline
    called_modes.clear()
    r_doc = client.post("/api/quiz", json={"topic": "AVL", "num_questions": 1, "quiz_generation_mode": "document_grounded"})
    assert r_doc.status_code == 200
    assert r_doc.json()["quiz_generation_mode"] == "document_grounded"
    assert called_modes == ["doc_retrieve", "doc_gen"]


# ==============================================================================
# FINAL REVIEW FIX — P0 SEMANTIC QUALITY REGRESSION TESTS
# ==============================================================================

def test_p0_avl_sign_convention_guard_catches_contradictions_and_allows_valid_variants():
    opts = ["Xoay kép Trái-Phải (LR)", "Xoay đơn Trái (RR)", "Xoay đơn Phải (LL)", "Xoay kép Phải-Trái (RL)"]
    # 1. Exact observed error class: bf = -2 paired with left child / LR rotation (contradicts bf = h(left) - h(right))
    assert quiz_generator._has_avl_sign_contradiction(
        "Một nút A trên cây AVL có hệ số cân bằng bf = -2 và con trái B có bf = +1. Cần thực hiện phép xoay nào?",
        opts,
        0,
        "Khi nút mất cân bằng có bf = -2 và con trái có bf = +1, ta dùng phép xoay kép Trái-Phải (LR).",
    ) is True

    # 2. Held-out symmetric contradiction: bf = +2 paired with right child / RR rotation
    assert quiz_generator._has_avl_sign_contradiction(
        "Tại nút gốc cây AVL có hệ số cân bằng bf = +2 và nút con phải có bf = -1. Cần phép xoay nào?",
        opts,
        1,
        "Cây lệch phải với bf = +2 nên áp dụng phép xoay Phải-Phải (RR).",
    ) is True

    # 3. Valid standard convention: bf = -2 paired with right child (RL rotation) -> MUST PASS
    assert quiz_generator._has_avl_sign_contradiction(
        "Tại nút A của cây AVL có hệ số cân bằng bf = -2 và con phải B có bf = +1. Cần thực hiện phép xoay nào?",
        opts,
        3,
        "Vì bf(A) = height(left) - height(right) = -2 nên cây lệch phải và con phải lệch trái, cần xoay kép Phải-Trái (RL).",
    ) is False

    # 4. Valid standard convention: bf = +2 paired with left child (LL rotation) -> MUST PASS
    assert quiz_generator._has_avl_sign_contradiction(
        "Nút X trong cây AVL có bf = +2 và con trái Y có bf = +1. Phép xoay nào khôi phục cân bằng?",
        opts,
        2,
        "Cây lệch trái-trái (LL) nên chỉ cần một phép xoay đơn sang phải tại X.",
    ) is False

    # 5. Explicit non-standard convention (bf = height(right) - height(left)) -> MUST NOT false-positive
    assert quiz_generator._has_avl_sign_contradiction(
        "Giả sử quy ước bf = height(right) - height(left). Nút A có bf = +2 và con phải B có bf = +1. Cần xoay gì?",
        opts,
        1,
        "Theo quy ước height(right) - height(left), cây lệch phải-phải nên xoay đơn sang trái (RR).",
    ) is False


def test_p0_ambiguous_application_and_ds_selection_guard_blocks_multi_valid_and_allows_constrained():
    # 1. Exact observed error class: Merge Sort / Quick Sort / Heap Sort / Radix Sort without discriminating constraint
    assert quiz_generator._has_ambiguous_application_options(
        "application",
        "Một hệ thống thương mại điện tử cần sắp xếp một danh sách sản phẩm theo giá tăng dần. Thuật toán nào phù hợp?",
        ["Merge Sort", "Quick Sort", "Heap Sort", "Radix Sort"],
    ) is True

    # 2. Held-out graph variant: 4 peer algorithms without discriminating constraint
    assert quiz_generator._has_ambiguous_application_options(
        "ds_selection",
        "Hệ thống bản đồ cần tìm đường đi trên đồ thị thành phố. Thuật toán nào được sử dụng?",
        ["BFS", "DFS", "Dijkstra", "Bellman-Ford"],
    ) is True

    # 3. Same sorting options WITH discriminating constraint (stability + guaranteed O(n log n)) -> MUST PASS
    assert quiz_generator._has_ambiguous_application_options(
        "application",
        "Hệ thống cần sắp xếp ổn định (stable) danh sách giao dịch với độ phức tạp xấu nhất đảm bảo O(n log n). Thuật toán nào phù hợp?",
        ["Merge Sort", "Quick Sort", "Heap Sort", "Selection Sort"],
    ) is False

    # 4. Same graph options WITH discriminating constraint (negative edge weights) -> MUST PASS
    assert quiz_generator._has_ambiguous_application_options(
        "ds_selection",
        "Đồ thị có hướng chứa cạnh trọng số âm nhưng không có chu trình âm. Thuật toán nào tìm đường đi ngắn nhất chính xác?",
        ["BFS", "DFS", "Dijkstra", "Bellman-Ford"],
    ) is False

    # 5. Missing fenced code block guard catches phantom "Xem đoạn mã Python sau..." stems
    assert quiz_generator._has_missing_code_snippet(
        "code_trace",
        "Xem đoạn mã Python sau mô tả Merge Sort. Khi gọi merge_sort([4, 2, 7, 1]), kết quả là gì?",
    ) is True
    assert quiz_generator._has_missing_code_snippet(
        "code_trace",
        "Xem đoạn mã sau:\n```python\ndef f(x):\n    return x + 1\n```\nKết quả f(2)?",
    ) is False


def test_p0_verified_bug_templates_all_families_parseable_unbiased_and_zero_exec():
    import ast
    import re

    fence_re = re.compile(r"```(?:python|py)\s*\n(.*?)```", re.S | re.I)
    pos_counts = Counter()

    for aliases, _builder in _VERIFIED_BUG_REGISTRY:
        family_name = aliases[0]
        for seed in range(20):
            items = build_verified_bug_questions(family_name, [2], max_count=1, seed=seed)
            assert len(items) == 1, f"Expected 1 verified bug item for {family_name}"
            item = items[0]
            assert item["question_source"] == "solver_verified"
            assert item["question_type"] == "bug_detection"
            assert item["cognitive_level"] == "analyze"
            assert item["sources"] == []
            assert len(item["options"]) == 4
            assert len({o.strip().casefold() for o in item["options"]}) == 4
            assert 0 <= item["correct_index"] <= 3
            blocks = fence_re.findall(item["question"])
            assert blocks, f"Verified bug template for {family_name} missing Python code block"
            for code in blocks:
                ast.parse(code)
            pos_counts[item["correct_index"]] += 1

    assert set(pos_counts.keys()) == {0, 1, 2, 3}
    total = sum(pos_counts.values())
    for idx in range(4):
        assert 0.15 <= (pos_counts[idx] / total) <= 0.35


def test_p0_selective_high_risk_batch_audit_rejects_fake_bug_and_caps_at_2_logical_calls():
    stages_called = []

    def _fake_topic_json(topic_prompt, instructions, *, stage=None, **kwargs):
        stages_called.append(stage)
        if stage == "quiz.topic_batch":
            # Topic without a Python solver (e.g. Trie): all 3 slots drafted by LLM, 2 of them high-risk
            return {
                "questions": [
                    {
                        "slot": 1,
                        "question": "Cấu trúc cây tiền tố Trie lưu trữ các ký tự của xâu tại đâu?",
                        "options": [
                            "Trên các cạnh hoặc nút theo từng tiền tố chung từ gốc xuống lá.",
                            "Trong mảng băm phẳng không phân cấp ký tự.",
                            "Chỉ lưu ký tự cuối cùng của mỗi từ tại nút gốc.",
                            "Sắp xếp ngẫu nhiên không phụ thuộc thứ tự ký tự.",
                        ],
                        "correct_index": 0,
                        "explanation": "Trie tổ chức mỗi mức theo ký tự tiếp theo của xâu để chia sẻ tiền tố chung.",
                        "question_type": "definition",
                    },
                    {
                        # Reproduces error class #2: AI claims bug on actually valid Python code!
                        "slot": 2,
                        "question": (
                            "Tìm lỗi sai trong hàm chèn từ vào Trie sau:\n"
                            "```python\ndef insert(root, word):\n    node = root\n    for ch in word:\n        node = node.children.setdefault(ch, TrieNode())\n    node.is_end = True\n```\n"
                            "Lỗi logic nào tồn tại trong đoạn mã trên?"
                        ),
                        "options": [
                            "Quên gán node.is_end = True sau vòng lặp.",
                            "Vòng lặp duyệt ngược từ cuối xâu lên đầu xâu.",
                            "Không tạo nút con mới khi ký tự chưa tồn tại.",
                            "Trả về sai kiểu số nguyên thay vì chuỗi.",
                        ],
                        "correct_index": 0,
                        "explanation": "Hàm thiếu đánh dấu kết thúc từ ở cuối vòng lặp.",
                        "question_type": "bug_detection",
                    },
                    {
                        "slot": 3,
                        "question": "Xét đoạn mã tìm tiền tố trong Trie gồm n từ độ dài tối đa L:\n```python\ndef starts_with(root, prefix):\n    node = root\n    for ch in prefix:\n        if ch not in node.children:\n            return False\n        node = node.children[ch]\n    return True\n```\nĐộ phức tạp thời gian của hàm theo độ dài m của prefix là gì?",
                        "options": ["O(m)", "O(n * L)", "O(log n)", "O(m^2)"],
                        "correct_index": 0,
                        "explanation": "Vòng lặp duyệt tối đa m ký tự của prefix, mỗi bước tra cứu dict O(1) nên tổng thời gian là O(m).",
                        "question_type": "code_trace",
                    },
                ]
            }
        if stage == "quiz.topic_risk_audit":
            # Selective independent batch audit inspects ONLY slots 2 & 3 (not low-risk slot 1)
            return {
                "checks": [
                    {
                        "slot": 2,
                        "answer_correct": False,
                        "unique_answer": False,
                        "bug_is_real": False,
                        "reasoning_valid": False,
                    },
                    {
                        "slot": 3,
                        "answer_correct": True,
                        "unique_answer": True,
                        "bug_is_real": True,
                        "reasoning_valid": True,
                    },
                ]
            }
        raise AssertionError(f"Unexpected stage called: {stage}")

    metrics = StudyMetrics(audit_enabled=True, request_id="t_audit")
    tok = study_metrics.set(metrics)
    try:
        with patch.object(quiz_generator, "generate_topic_json", side_effect=_fake_topic_json):
            resp = quiz_generator.generate_topic_quiz(
                "Trie",
                num_questions=3,
                concept_names=["Trie"],
                scope_status="supported",
                seed=11,
            )
    finally:
        study_metrics.reset(tok)

    # Strictly <= 2 logical calls (1 primary draft + 1 selective high-risk batch audit)
    assert stages_called == ["quiz.topic_batch", "quiz.topic_risk_audit"]
    assert metrics.logical_llm_calls == 2
    # Fake-bug slot 2 was REJECTED -> honest partial result (2/3), keeping slot 1 and verified slot 3!
    assert resp.generated_count == 2
    assert resp.requested_count == 3
    assert resp.generation_error == "invalid_output"
    assert all("Tìm lỗi sai trong hàm chèn từ vào Trie" not in q.question for q in resp.questions)


# ==============================================================================
# FINAL REVIEW FIX — P1 METADATA PERSISTENCE ACROSS CREATE / GET / SUBMIT / HISTORY
# ==============================================================================

def test_p1_quiz_metadata_persists_across_create_get_submit_history_and_legacy_null_safe():
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice_meta@example.com")

    quiz = QuizResponse(
        query="AVL",
        answer="Đã tạo đủ 2/2 câu.",
        confidence_score=1.0,
        generation_mode="llm",
        requested_count=2,
        generated_count=2,
        quiz_generation_mode="topic_based",
        resolved_topic="AVL",
        topic_scope_status="supported",
        questions=[
            QuizQuestion(
                topic="AVL",
                question="Trace phép xoay đơn trên cây AVL với dãy khóa [10, 20, 30]. Gốc mới là gì?",
                options=["20", "10", "30", "Không đổi"],
                correct_index=0,
                explanation="Chèn 10, 20, 30 gây lệch phải-phải nên xoay trái đưa 20 lên gốc.",
                sources=[],
                evidence=[],
                question_source="solver_verified",
                question_type="trace",
                cognitive_level="apply",
            ),
            QuizQuestion(
                topic="AVL",
                question="Chiều cao tối đa của cây AVL có n nút thuộc lớp độ phức tạp nào?",
                options=["O(log n)", "O(n)", "O(sqrt(n))", "O(1)"],
                correct_index=0,
                explanation="Nhờ điều kiện |bf| <= 1, chiều cao cây AVL luôn bị chặn bởi O(log n).",
                sources=[],
                evidence=[],
                question_source="ai_generated",
                question_type="complexity",
                cognitive_level="understand",
            ),
        ],
    )

    # 1. Create Exam attempt -> answers hidden, metadata present
    created = create_quiz_attempt(engine, user_id=alice.id, workspace_id="ws-meta", topic="AVL", quiz=quiz, mode="exam")
    assert created["quiz_generation_mode"] == "topic_based"
    assert created["resolved_topic"] == "AVL"
    assert created["topic_scope_status"] == "supported"
    assert [q["question_source"] for q in created["questions"]] == ["solver_verified", "ai_generated"]
    assert [q["question_type"] for q in created["questions"]] == ["trace", "complexity"]
    assert [q["cognitive_level"] for q in created["questions"]] == ["apply", "understand"]
    assert all(q["correct_index"] is None for q in created["questions"])

    from uuid import UUID
    attempt_uuid = UUID(created["attempt_id"])

    # 2. Reload via GET before submit -> metadata STILL preserved, exam answers STILL hidden
    reloaded = get_quiz_attempt(engine, user_id=alice.id, attempt_id=attempt_uuid)
    assert reloaded is not None
    assert reloaded["quiz_generation_mode"] == "topic_based"
    assert reloaded["resolved_topic"] == "AVL"
    assert reloaded["topic_scope_status"] == "supported"
    assert [q["question_source"] for q in reloaded["questions"]] == ["solver_verified", "ai_generated"]
    assert [q["question_type"] for q in reloaded["questions"]] == ["trace", "complexity"]
    assert [q["cognitive_level"] for q in reloaded["questions"]] == ["apply", "understand"]
    assert all(q["correct_index"] is None for q in reloaded["questions"])

    # 3. Submit -> answers revealed, metadata preserved; idempotent replay preserves metadata too
    sub_answers = [{"question_index": q["question_index"], "selected_index": 0} for q in created["questions"]]
    submitted = submit_quiz_attempt(engine, user_id=alice.id, attempt_id=attempt_uuid, submitted_answers=sub_answers)
    assert submitted["quiz_generation_mode"] == "topic_based"
    assert submitted["resolved_topic"] == "AVL"
    assert [q["question_source"] for q in submitted["questions"]] == ["solver_verified", "ai_generated"]
    assert [q["correct_index"] for q in submitted["questions"]] == [0, 0]

    replay = submit_quiz_attempt(engine, user_id=alice.id, attempt_id=attempt_uuid, submitted_answers=sub_answers)
    assert replay["idempotent_replay"] is True
    assert replay["quiz_generation_mode"] == "topic_based"
    assert [q["question_source"] for q in replay["questions"]] == ["solver_verified", "ai_generated"]

    # 4. History listing returns persisted attempt metadata
    history = list_quiz_attempt_history(engine, user_id=alice.id)
    assert len(history["items"]) == 1
    assert history["items"][0]["quiz_generation_mode"] == "topic_based"
    assert history["items"][0]["resolved_topic"] == "AVL"
    assert history["items"][0]["topic_scope_status"] == "supported"

    # 5. Historical NULL row MUST stay None (NEVER fabricated as topic_based or solver_verified!)
    from sqlalchemy.orm import Session
    legacy_attempt_id = uuid4()
    with Session(engine) as db:
        db.add(
            QuizAttempt(
                id=legacy_attempt_id,
                user_id=alice.id,
                workspace_id="ws-meta",
                topic="BST",
                mode="exam",
                status="submitted",
                requested_count=1,
                generated_count=1,
                answered_count=1,
                correct_count=1,
                score_percent=100.0,
                quiz_generation_mode=None,
                resolved_topic=None,
                topic_scope_status=None,
            )
        )
        db.flush()
        db.add(
            QuizAttemptQuestion(
                id=uuid4(),
                attempt_id=legacy_attempt_id,
                question_index=0,
                topic="BST",
                question_text="Legacy BST question",
                options_json=["A", "B", "C", "D"],
                correct_index=0,
                explanation="Legacy explanation",
                evidence_json=[],
                question_source=None,
                question_type=None,
                cognitive_level=None,
            )
        )
        db.commit()

    legacy_loaded = get_quiz_attempt(engine, user_id=alice.id, attempt_id=legacy_attempt_id)
    assert legacy_loaded is not None
    assert legacy_loaded["quiz_generation_mode"] is None
    assert legacy_loaded["resolved_topic"] is None
    assert legacy_loaded["topic_scope_status"] is None
    assert legacy_loaded["questions"][0]["question_source"] is None
    assert legacy_loaded["questions"][0]["question_type"] is None
    assert legacy_loaded["questions"][0]["cognitive_level"] is None


# ==============================================================================
# FINAL REVIEW FIX — P1 TOPIC RESOLUTION HARDENING
# ==============================================================================

@pytest.mark.anyio
async def test_p1_resolve_topic_rejects_off_domain_with_dsa_alias_ambiguous_substring_and_partial_multi_concept(monkeypatch):
    topics = [
        ConceptRecord(
            canonical_id="binary_search_tree",
            name="Binary Search Tree",
            aliases=["bst", "binary search tree", "cay nhi phan tim kiem"],
            category="Trees & Heaps",
            workspace_id="ws-1",
            corpus_id="session-upload",
            evidence_status="supported",
            extraction_method="rule",
            fingerprint="fp1",
        ),
        ConceptRecord(
            canonical_id="stack",
            name="Stack",
            aliases=["stack", "ngan xep"],
            category="Linear Structures",
            workspace_id="ws-1",
            corpus_id="session-upload",
            evidence_status="supported",
            extraction_method="rule",
            fingerprint="fp1",
        ),
    ]
    fake_inventory = StudyTopicsResponse(
        workspace_id="ws-1",
        corpus_id="session-upload",
        topics=topics,
        total=2,
        supported_count=2,
        mentioned_only_count=0,
    )
    monkeypatch.setattr(request_flow, "_study_scope", lambda body, req: (object(), "ws-1", "session-upload"))
    monkeypatch.setattr(request_flow, "_scope_is_empty", lambda eng, c, w: False)
    monkeypatch.setattr(request_flow, "build_study_topics", lambda eng, w, c, include_mentioned_only=True: fake_inventory)

    # 1. Off-domain topic embedding a real DSA alias ("Stack", "Queue", "Tree") MUST be rejected as off_domain
    #    EVEN WHEN allow_out_of_scope=True!
    for bad_topic in [
        "Nấu phở bò kiểu Stack",
        "Stack of pancakes recipe",
        "Bitcoin Queue trading",
        "Đá bóng với Binary Search Tree",
    ]:
        res = await request_flow.resolve_topic_for_quiz(
            SimpleNamespace(topic=bad_topic, allow_out_of_scope=True), SimpleNamespace()
        )
        assert res.scope_status == "off_domain", f"Expected off_domain for {bad_topic!r}, got {res.scope_status}"

    # 2. Ambiguous substring ("in" is inside "Binary Search Tree", "Binary Search" is substring of "Binary Search Tree")
    res_short = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="in", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_short.scope_status == "off_domain"

    res_bs = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Binary Search", allow_out_of_scope=False), SimpleNamespace()
    )
    # Binary Search is a valid DSA topic, NOT Binary Search Tree -> must be out_of_scope, NOT falsely matched to BST!
    assert res_bs.scope_status == "out_of_scope"
    assert res_bs.canonical_topic == "Binary Search"

    # 3. Multi-concept query ("BST & AVL"): BST is supported, AVL is missing -> MUST be out_of_scope until confirmed!
    res_multi_missing = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="BST & AVL", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_multi_missing.scope_status == "out_of_scope"
    assert any("AVL" in w for w in res_multi_missing.warnings)

    res_multi_confirmed = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="BST & AVL", allow_out_of_scope=True), SimpleNamespace()
    )
    assert res_multi_confirmed.scope_status == "confirmed_out_of_scope"
    assert set(res_multi_confirmed.concept_names) >= {"Binary Search Tree", "AVL"}

    # 4. Explicit category umbrella ("Trees & Heaps" / "Cấu trúc cây") still matches cleanly when supported
    res_cat = await request_flow.resolve_topic_for_quiz(
        SimpleNamespace(topic="Trees & Heaps", allow_out_of_scope=False), SimpleNamespace()
    )
    assert res_cat.scope_status == "category_match"
    assert "Binary Search Tree" in res_cat.concept_names
