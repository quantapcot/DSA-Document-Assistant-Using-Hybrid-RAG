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
    build_topic_solver_questions,
    verify_deterministic_problem,
)
from app.learning.models import LearningBase
from app.learning.quiz_grading import create_quiz_attempt, list_recent_quiz_stems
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
        # Slot 1 is filled by solver_verified for BST; slots 2..5 are drafted by single-batch LLM
        return {
            "questions": [
                {
                    "slot": 2,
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
                    "slot": 3,
                    "question": "Trong Binary Search Tree (BST), trường hợp nào làm độ phức tạp tìm kiếm suy biến thành O(n)?",
                    "options": [
                        "Các khóa được chèn theo thứ tự tăng dần tạo cây lệch hoàn toàn.",
                        "Cây có số nút bằng lũy thừa của 2 trừ 1.",
                        "Mỗi nút đều có đủ hai con trái và phải.",
                        "Khóa cần tìm nằm ở nút gốc của cây.",
                    ],
                    "correct_index": 0,
                    "explanation": "Khi chèn dãy tăng dần vào BST không tự cân bằng, chiều cao h = n - 1 nên tìm kiếm tốn O(n).",
                    "question_type": "edge_case",
                },
                {
                    "slot": 4,
                    "question": (
                        "Cho đoạn mã Python tìm khóa nhỏ nhất trong BST khác rỗng:\n"
                        "```python\ndef find_min(node):\n    while node.left is not None:\n        node = node.left\n    return node.val\n```\n"
                        "Độ phức tạp không gian phụ của hàm find_min là bao nhiêu?"
                    ),
                    "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                    "correct_index": 0,
                    "explanation": "Hàm dùng vòng lặp while chỉ lưu một con trỏ node nên không gian phụ là O(1).",
                    "question_type": "code_trace",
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
                    "slot": 2,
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
    # 1 solver question + 1 valid refill = 2/5 honest partial result (all 4 bad candidates rejected!)
    assert resp.generated_count == 2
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
