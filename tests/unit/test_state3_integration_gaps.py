"""Integration and unit tests for State 3 gap closures (S3-G02, S3-G03, S3-G04, S3-G05)."""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.core.telemetry import StudyMetrics, study_metrics
from app.generation.quiz_blueprint import build_question_blueprints
from app.generation.quiz_generator import (
    _cited_passages,
    generate_quiz,
)
from app.orchestration.chat_retrieval import _near_duplicate, _pack
from app.orchestration.concept_inventory import (
    _compute_fingerprint,
    _is_concept_substantively_supported,
    build_study_topics,
    invalidate_concept_cache,
)


# ---------------------------------------------------------------------------
# S3-G04: Concept-specific evidence classification & content-aware cache
# ---------------------------------------------------------------------------

def test_concept_specific_evidence_classification_in_same_chunk():
    """A substantive chunk teaching AVL Tree that only mentions Dijkstra in passing
    must classify AVL Tree as supported and Dijkstra as mentioned_only."""
    section = "Chương 4: Cây AVL (AVL Tree)"
    text = (
        "Cây AVL là một cây nhị phân tìm kiếm tự cân bằng, trong đó độ chênh lệch chiều cao "
        "giữa cây con trái và cây con phải không vượt quá 1. Độ phức tạp tìm kiếm, chèn và xóa "
        "trong cây AVL luôn là O(log n). "
        "Tương tự như trong bài toán đường đi ngắn nhất sẽ xem sau với Dijkstra, "
        "việc duy trì bất biến cân bằng giúp đảm bảo hiệu năng ổn định."
    )
    assert _is_concept_substantively_supported(text, section, ("cây avl", "avl tree", "avl")) is True
    assert _is_concept_substantively_supported(text, section, ("dijkstra",)) is False


def test_content_aware_fingerprint_detects_text_change():
    """Changing chunk text with identical chunk_id must change the inventory fingerprint."""
    chunks_v1 = [
        {"chunk_id": "c1", "document_id": "d1", "page": 1, "text": "Cây AVL là cây nhị phân cân bằng O(log n)."}
    ]
    chunks_v2 = [
        {"chunk_id": "c1", "document_id": "d1", "page": 1, "text": "Cây AVL là cây nhị phân cân bằng. Bổ sung phép quay kép LR và RL."}
    ]
    assert _compute_fingerprint(chunks_v1) != _compute_fingerprint(chunks_v2)


def test_concept_cache_invalidation_and_thread_safety():
    """Cache invalidation clears target scope without breaking concurrent readers."""
    ws, cp = "ws-cache-test", "cp-cache-test"

    def _make_engine(text_payload: str, section: str = "Cây AVL"):
        point = SimpleNamespace(
            id="p1",
            payload={
                "chunk_id": "c1",
                "document_id": "doc1",
                "filename": "avl.pdf",
                "page": 3,
                "section": section,
                "workspace_id": ws,
                "corpus_id": cp,
                "text": text_payload,
            },
        )
        client = MagicMock()
        client.collection_exists.return_value = True
        client.scroll.return_value = ([point], None)
        return SimpleNamespace(client=client, config=SimpleNamespace(collection="test_col"))

    invalidate_concept_cache(ws, cp)

    eng1 = _make_engine(
        "Cây AVL là cây nhị phân tìm kiếm tự cân bằng với độ phức tạp tìm kiếm O(log n) "
        "nhờ các phép quay đơn và quay kép để duy trì hệ số cân bằng.",
        section="Cây AVL",
    )
    resp1 = build_study_topics(eng1, ws, cp)
    assert any(t.name == "AVL" and t.evidence_status == "supported" for t in resp1.topics)

    # Concurrent reads on cached scope should succeed cleanly
    errors = []
    def _reader():
        try:
            res = build_study_topics(eng1, ws, cp)
            assert len(res.topics) == len(resp1.topics)
            assert res.cache_hit is True
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=_reader) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors

    # Explicit invalidation + updated corpus content
    invalidate_concept_cache(ws, cp)
    eng2 = _make_engine(
        "Thuật toán Dijkstra dùng hàng đợi ưu tiên (Priority Queue) để tìm đường đi ngắn nhất "
        "trên đồ thị có trọng số không âm với độ phức tạp O((V + E) log V).",
        section="Thuật toán Dijkstra",
    )
    resp2 = build_study_topics(eng2, ws, cp)
    assert any(t.name == "Dijkstra" and t.evidence_status == "supported" for t in resp2.topics)
    assert not any(t.name == "AVL" for t in resp2.topics)
    invalidate_concept_cache(ws, cp)


# ---------------------------------------------------------------------------
# S3-G02: Token-budget-aware context packing & near-duplicate filtering
# ---------------------------------------------------------------------------

def test_near_duplicate_detection():
    a = "Cây AVL là cây nhị phân tìm kiếm tự cân bằng với độ phức tạp tìm kiếm O(log n) nhờ phép quay."
    b = "Cây AVL là cây nhị phân tìm kiếm tự cân bằng với độ phức tạp tìm kiếm O(log n) nhờ phép quay đơn."
    c = "Thuật toán Quick Sort chia để trị dựa trên phần tử chốt pivot với trung bình O(n log n)."
    a_words = set(a.lower().split())
    assert _near_duplicate(b, [a_words]) is True
    assert _near_duplicate(c, [a_words]) is False


def test_token_budget_aware_pack_respects_budget_and_deduplicates():
    # Each chunk ~90-110 words (~130-160 tokens)
    base_sentence = "Cây nhị phân tìm kiếm BST hỗ trợ chèn xóa và tìm kiếm theo thứ tự khóa tăng dần. "
    groups = {
        "BST": [
            {"chunk_id": "bst-1", "filename": "ch3.pdf", "page": 1, "score": 0.95, "text": "Khái niệm BST: " + base_sentence * 6},
            # Near-duplicate of bst-1 with slightly different chunk_id
            {"chunk_id": "bst-1-dup", "filename": "ch3.pdf", "page": 2, "score": 0.90, "text": "Khái niệm BST: " + base_sentence * 6},
            {"chunk_id": "bst-2", "filename": "ch3.pdf", "page": 3, "score": 0.85, "text": "Duyệt Inorder trên BST tạo ra dãy tăng dần. " * 10},
            {"chunk_id": "bst-3", "filename": "ch3.pdf", "page": 4, "score": 0.80, "text": "Trường hợp xấu nhất BST suy biến thành danh sách liên kết O(n). " * 10},
        ],
        "AVL": [
            {"chunk_id": "avl-1", "filename": "ch4.pdf", "page": 1, "score": 0.92, "text": "Cây AVL tự cân bằng với chiều cao O(log n) bằng phép quay LL, RR, LR, RL. " * 8},
            {"chunk_id": "avl-2", "filename": "ch4.pdf", "page": 2, "score": 0.82, "text": "Hệ số cân bằng của mỗi nút AVL nằm trong tập {-1, 0, 1}. " * 9},
            {"chunk_id": "avl-3", "filename": "ch4.pdf", "page": 3, "score": 0.78, "text": "Phép quay phải và quay trái tốn O(1) con trỏ sau khi chèn nút mới. " * 9},
        ],
    }

    # Tight budget (700 tokens) packs fewer passages than generous budget (2048 tokens)
    packed_tight = _pack(groups, max_context_tokens=700, max_passages=10)
    packed_large = _pack(groups, max_context_tokens=2048, max_passages=10)

    # Near-duplicate must be excluded in both
    assert "bst-1-dup" not in [p["chunk_id"] for p in packed_large]
    assert len(packed_large) > len(packed_tight)
    # Both concepts covered
    assert any(p["chunk_id"].startswith("bst-") for p in packed_tight)
    assert any(p["chunk_id"].startswith("avl-") for p in packed_tight)


# ---------------------------------------------------------------------------
# S3-G03: Runtime Quiz integration (Blueprint + Deterministic Solver + Stage Trimming)
# ---------------------------------------------------------------------------

def test_evidence_aware_blueprint_selects_matching_sources():
    evidence = [
        {"filename": "sort.pdf", "page": 2, "section": "Quick Sort", "text": "Quick Sort chia mảng quanh pivot, trung bình O(n log n)."},
        {"filename": "sort.pdf", "page": 5, "section": "Merge Sort", "text": "Merge Sort luôn có độ phức tạp O(n log n) và cần bộ nhớ phụ O(n)."},
        {"filename": "tree.pdf", "page": 9, "section": "AVL Tree", "text": "Cây AVL cân bằng chiều cao O(log n) bằng phép quay."},
    ]
    blueprints = build_question_blueprints(
        "Sorting",
        evidence,
        [1, 2],
        concept_names=["Quick Sort", "Merge Sort"],
    )
    assert len(blueprints) == 2
    assert blueprints[0].concept_name == "Quick Sort"
    assert 1 in blueprints[0].source_labels
    assert blueprints[1].concept_name == "Merge Sort"
    assert 2 in blueprints[1].source_labels


def test_cited_passages_stage_trimming_preserves_verified_quote():
    long_text = (
        "Mở đầu về thuật toán sắp xếp và các khái niệm cơ bản. " * 15
        + "Định lý quan trọng: Merge Sort luôn đạt độ phức tạp O(n log n) trong mọi trường hợp."
    )
    evidence = [{"filename": "sort.pdf", "page": 4, "text": long_text}]
    cand = SimpleNamespace(sources=[1])
    trimmed = _cited_passages(
        evidence,
        [cand],
        max_chars=200,
        required_quotes={1: ["Merge Sort luôn đạt độ phức tạp O(n log n)"]},
    )
    assert "Merge Sort luôn đạt độ phức tạp O(n log n)" in trimmed[1]["text"]
    assert len(trimmed[1]["text"]) < len(long_text)


def test_generate_quiz_uses_deterministic_solver_and_skips_llm_checker():
    """When a candidate includes a supported problem_spec, generate_quiz must verify it
    via quiz_solvers.py, increment study_metrics.deterministic_verified, skip _check_answers
    for that candidate, and still run _review_explanations."""
    evidence = [
        {
            "filename": "bst.pdf",
            "page": 10,
            "section": "Binary Search Tree",
            "text": (
                "Cây nhị phân tìm kiếm (BST) chèn khóa nhỏ hơn vào nhánh trái và khóa lớn hơn vào nhánh phải. "
                "Duyệt Inorder (LNR) cho ra dãy khóa tăng dần, còn duyệt Preorder (NLR) thăm gốc trước."
            ),
            "score": 0.91,
            "retrieval_method": "hybrid_rerank",
        }
    ]
    draft_payload = {
        "questions": [
            {
                "slot": 1,
                "question": "Chèn lần lượt các khóa [5, 3, 7, 1, 4] vào BST rỗng. Kết quả duyệt Inorder là gì?",
                "options": [
                    "[1, 3, 4, 5, 7]",
                    "[5, 3, 1, 4, 7]",
                    "[1, 4, 3, 7, 5]",
                    "[7, 5, 4, 3, 1]",
                ],
                "correct_index": 0,
                "explanation": "Duyệt Inorder trên BST luôn cho dãy tăng dần [1, 3, 4, 5, 7].",
                "sources": [1],
                "problem_spec": {
                    "solver_kind": "bst_traversal",
                    "keys": [5, 3, 7, 1, 4],
                    "order": "inorder",
                },
            }
        ]
    }
    explanation_review_payload = {
        "checks": [
            {"slot": 1, "supported": True, "distinct": True}
        ]
    }

    called_stages: list[str] = []

    def _fake_ask(calls, stage, *args, **kwargs):
        called_stages.append(stage)
        calls[stage] += 1
        if stage == "quiz.candidate":
            return draft_payload
        if stage == "quiz.explanation":
            return explanation_review_payload
        raise AssertionError(f"Unexpected LLM stage called: {stage}")

    metrics = StudyMetrics()
    token = study_metrics.set(metrics)
    try:
        with patch("app.generation.quiz_generator._ask", side_effect=_fake_ask):
            resp = generate_quiz(
                "Binary Search Tree",
                evidence,
                num_questions=1,
                concept_names=["Binary Search Tree"],
            )
    finally:
        study_metrics.reset(token)

    assert resp.generated_count == 1
    assert metrics.deterministic_verified == 1
    assert "quiz.candidate" in called_stages
    assert "quiz.checker" not in called_stages  # skipped because deterministic solver verified it!
    assert "quiz.explanation" in called_stages  # explanation grounding still audited!
    assert not hasattr(resp.questions[0], "problem_spec")


def test_generate_quiz_rejects_mismatched_deterministic_answer():
    """If the drafted correct_index contradicts the deterministic solver, the candidate must be rejected."""
    evidence = [
        {
            "filename": "bst.pdf",
            "page": 10,
            "section": "Binary Search Tree",
            "text": "Cây nhị phân tìm kiếm (BST) chèn khóa nhỏ hơn vào nhánh trái và khóa lớn hơn vào nhánh phải.",
            "score": 0.91,
            "retrieval_method": "hybrid_rerank",
        }
    ]
    wrong_draft_payload = {
        "questions": [
            {
                "slot": 1,
                "question": "Chèn lần lượt các khóa [5, 3, 7] vào BST rỗng. Kết quả duyệt Inorder là gì?",
                "options": [
                    "[3, 5, 7]",
                    "[5, 3, 7]",
                    "[7, 5, 3]",
                    "[3, 7, 5]",
                ],
                "correct_index": 1,  # WRONG! Inorder is [3, 5, 7] (index 0)
                "explanation": "Duyệt Inorder cho [5, 3, 7].",
                "sources": [1],
                "problem_spec": {
                    "solver_kind": "bst_traversal",
                    "keys": [5, 3, 7],
                    "order": "inorder",
                },
            }
        ]
    }

    def _fake_ask(calls, stage, *args, **kwargs):
        calls[stage] += 1
        if stage == "quiz.candidate":
            return wrong_draft_payload
        raise AssertionError(f"Should not reach {stage} when all candidates rejected by deterministic solver")

    with patch("app.generation.quiz_generator._ask", side_effect=_fake_ask):
        resp = generate_quiz("Binary Search Tree", evidence, num_questions=1)

    assert resp.generated_count == 0


# ---------------------------------------------------------------------------
# S3-G05: Minimal frontend API client integration
# ---------------------------------------------------------------------------

def test_frontend_api_client_history_and_study_topics():
    frontend_dir = str(Path(__file__).resolve().parents[2] / "frontend")
    if frontend_dir not in sys.path:
        sys.path.insert(0, frontend_dir)
    import api_client

    raw_messages = [
        {"role": "user", "content": f"Turn {i}"} if i % 2 == 0 else {"role": "assistant", "content": f"Answer {i}"}
        for i in range(10)
    ]
    raw_messages.append({"role": "assistant", "content": "Error msg", "error": True})
    bounded = api_client.build_bounded_history(raw_messages)
    assert len(bounded) == api_client.MAX_HISTORY_MESSAGES
    assert all("Error msg" not in m["content"] for m in bounded)

    fake_resp = MagicMock()
    fake_resp.ok = True
    fake_resp.json.return_value = {"answer": "ok", "topics": []}
    fake_resp.headers = {"X-Process-Time-MS": "12.3"}

    with patch.object(api_client.requests, "post", return_value=fake_resp) as mock_post:
        ok, data = api_client.ask_question(
            "Còn độ phức tạp thì sao?",
            workspace_id="ws1",
            corpus_id="cp1",
            history=bounded,
        )
        assert ok is True
        sent_json = mock_post.call_args.kwargs["json"]
        assert sent_json["query"] == "Còn độ phức tạp thì sao?"
        assert len(sent_json["history"]) == api_client.MAX_HISTORY_MESSAGES

        ok2, _ = api_client.get_study_topics("Tree", workspace_id="ws1", corpus_id="cp1")
        assert ok2 is True
        assert mock_post.call_args.args[0].endswith("/api/study-topics")
        assert mock_post.call_args.kwargs["json"]["topic"] == "Tree"
