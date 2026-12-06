"""Regression tests for State 2 Corrective Round 2 defects D-01 through D-09."""
from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.generation import llm_client, rag_engine
from app.generation.study_planner import build_curriculum, curriculum_dependencies, order_topics
from app.main import app
from app.orchestration.chat_retrieval import retrieve_chat_evidence
from app.orchestration.intent_router import MAX_CHAT_RETRIEVALS, plan_chat_query
from app.orchestration.study_evidence import roadmap_topic_filter
from app.schemas.contracts import QuizRequest


# ── D-01 & D-02: Complexity target preservation and time/space facet ─────────


@pytest.mark.parametrize("query,expected_targets,expected_complexity,expected_facet", [
    ("What is the time complexity of Quick Sort?", ["Quick Sort"], True, "time"),
    ("What is Big-O notation?", ["Big O"], False, None),
    ("Compare the time complexity of Merge Sort and Quick Sort", ["Merge Sort", "Quick Sort"], True, "time"),
    ("What is the running time of heap sort?", ["Heap Sort"], True, "time"),
    ("Quick Sort có độ phức tạp thời gian là bao nhiêu?", ["Quick Sort"], True, "time"),
    ("Độ phức tạp không gian của Merge Sort là gì?", ["Merge Sort"], True, "space"),
    ("What is the auxiliary space complexity of Merge Sort?", ["Merge Sort"], True, "space"),
    ("Phân tích độ phức tạp thời gian và không gian của BFS", ["BFS"], True, "both"),
    ("Độ phức tạp của thuật toán X là gì?", ["X"], True, None),
])
def test_d01_d02_complexity_targets_and_facets(query, expected_targets, expected_complexity, expected_facet):
    plan = plan_chat_query(query)
    assert [t.name for t in plan.targets] == expected_targets
    assert plan.complexity is expected_complexity
    assert plan.complexity_facet == expected_facet


def test_d02_space_complexity_not_rewritten_to_time_and_neutral_stays_neutral():
    space_plan = plan_chat_query("Độ phức tạp không gian của Merge Sort là gì?")
    assert "space complexity" in space_plan.targets[0].query.lower()
    assert "time complexity" not in space_plan.targets[0].query.lower()

    neutral_plan = plan_chat_query("Độ phức tạp của thuật toán X là gì?")
    assert "time complexity" not in neutral_plan.targets[0].query.lower()
    assert "space complexity" not in neutral_plan.targets[0].query.lower()


def test_d01_d02_missing_complexity_facet_is_reported_on_what_is_query():
    async def retrieve(_q):
        return [{
            "chunk_id": "qs-1", "filename": "sort.pdf", "page": 2,
            "text": "Quick Sort selects a pivot element and partitions the array recursively.",
            "score": 0.91, "workspace_id": "w1", "corpus_id": "c1",
        }], "hybrid_rerank"

    plan = plan_chat_query("What is the time complexity of Quick Sort?")
    ev = asyncio.run(retrieve_chat_evidence(plan, retrieve, "w1", "c1"))
    assert ev.covered == {"Quick Sort": (1,)}
    assert ev.missing_facets == ("độ phức tạp của Quick Sort (thời gian)",)


# ── D-03: Generalization beyond initial alias table ──────────────────────────


@pytest.mark.parametrize("query,expected_targets,expected_intent", [
    ("Explain how Trie works for prefix search", ["Trie"], "explanation"),
    ("Compare Kruskal and Prim algorithms for Minimum Spanning Tree", ["Kruskal", "Prim"], "comparison"),
    ("How does Topological Sort work on a DAG?", ["Topological Sort"], "explanation"),
    ("Giải thích thuật toán Floyd-Warshall tìm đường đi ngắn nhất", ["Floyd Warshall", "Shortest Path"], "explanation"),
    ("Cây khung nhỏ nhất là gì?", ["Minimum Spanning Tree"], "explanation"),
    ("Explain how Z-Algorithm works for pattern matching", ["Z-Algorithm"], "explanation"),
])
def test_d03_generalization_dsa_and_unknown_concepts(query, expected_targets, expected_intent):
    plan = plan_chat_query(query)
    assert [t.name for t in plan.targets] == expected_targets
    assert plan.intent == expected_intent
    assert len(plan.targets) <= MAX_CHAT_RETRIEVALS


def test_d03_kruskal_prim_preserves_mst_context_and_never_uses_tree():
    plan = plan_chat_query("Compare Kruskal and Prim algorithms for Minimum Spanning Tree")
    assert [t.name for t in plan.targets] == ["Kruskal", "Prim"]
    assert all("Minimum Spanning Tree" in t.query for t in plan.targets)


# ── D-04: Binary Search must not accept BST-only passage ─────────────────────


def test_d04_binary_search_rejects_bst_only_passage_even_with_high_score():
    async def retrieve(_q):
        return [{
            "chunk_id": "bst-only", "filename": "tree.pdf", "page": 5,
            "text": "A binary search tree stores keys so that left children are smaller than the root.",
            "score": 0.98, "workspace_id": "w1", "corpus_id": "c1",
        }], "hybrid_rerank"

    ev = asyncio.run(retrieve_chat_evidence(plan_chat_query("Explain Binary Search"), retrieve, "w1", "c1"))
    assert not ev.passages
    assert ev.reason == "off_topic"


def test_d04_binary_search_keeps_valid_and_mixed_bst_binary_search_passages():
    async def retrieve(_q):
        return [
            {
                "chunk_id": "bs-only", "filename": "search.pdf", "page": 1,
                "text": "Binary search repeatedly divides a sorted array in half to locate a target key.",
                "score": 0.9, "workspace_id": "w1", "corpus_id": "c1",
            },
            {
                "chunk_id": "mixed", "filename": "compare.pdf", "page": 2,
                "text": "Unlike a binary search tree, binary search operates directly on a sorted array.",
                "score": 0.85, "workspace_id": "w1", "corpus_id": "c1",
            },
        ], "hybrid_rerank"

    ev = asyncio.run(retrieve_chat_evidence(plan_chat_query("Explain Binary Search"), retrieve, "w1", "c1"))
    assert [p["chunk_id"] for p in ev.passages] == ["bs-only", "mixed"]


# ── D-05: Out-of-range citations rejected with extractive fallback ───────────


@pytest.mark.parametrize("llm_answer", [
    "Quick Sort uses divide and conquer [1] and is optimal [99].",
    "Quick Sort starts at index [0] and uses [1].",
    "This claim only cites [5].",
])
def test_d05_invalid_citations_fall_back_to_grounded_extractive(monkeypatch, llm_answer):
    passage = "Quick Sort uses divide and conquer by partitioning around a pivot."
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: llm_answer)
    resp = rag_engine.build_chat_response(
        "Explain Quick Sort",
        [{"filename": "sort.pdf", "page": 2, "text": passage, "score": 0.9}],
        "explanation",
    )
    assert resp.generation_mode == "extractive"
    assert resp.generation_error == "invalid_output"
    assert "[99]" not in resp.answer and "[0]" not in resp.answer and "[5]" not in resp.answer
    assert [c.label for c in resp.citations] == [1]


def test_d05_valid_citations_and_code_indexing_preserved(monkeypatch):
    passage = "Quick Sort partitions the array around a pivot element."
    answer = "Quick Sort partitions `arr[0]` and `arr[99]` in place [1].\n```python\nx = a[0] + a[99]\n```"
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: answer)
    resp = rag_engine.build_chat_response(
        "Explain Quick Sort",
        [{"filename": "sort.pdf", "page": 2, "text": passage, "score": 0.9}],
        "explanation",
    )
    assert resp.generation_mode == "llm"
    assert resp.generation_error is None
    assert [c.label for c in resp.citations] == [1]


# ── D-06: Fail-closed when live quota limits are unconfigured (0/0/0) ────────


def test_d06_live_call_fails_closed_when_quota_unconfigured(monkeypatch):
    sdk = MagicMock()
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=sdk))
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY=SecretStr("live-key"),
        GROQ_REQUESTS_PER_MINUTE=0, GROQ_TOKENS_PER_MINUTE=0, GROQ_REQUESTS_PER_DAY=0,
    ))
    with pytest.raises(llm_client.LLMError) as error:
        llm_client.generate_answer("system", "prompt", raise_errors=True)
    assert error.value.code == "not_configured"
    assert llm_client.generate_answer("system", "prompt", raise_errors=False) == ""
    sdk.assert_not_called()


def test_d06_live_call_succeeds_when_quota_is_configured(monkeypatch):
    sdk = MagicMock()
    sdk.return_value.__enter__.return_value.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="OK [1]"))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=sdk))
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY=SecretStr("live-key"),
        GROQ_REQUESTS_PER_MINUTE=30, GROQ_TOKENS_PER_MINUTE=8000, GROQ_REQUESTS_PER_DAY=1000,
    ))
    assert llm_client.generate_answer("system", "prompt", raise_errors=True) == "OK [1]"
    assert sdk.return_value.__enter__.return_value.chat.completions.create.call_count == 1


# ── D-07: Quiz topic validation bypasses, Vietnamese phrases, C++ & 422 ──────


@pytest.mark.parametrize("topic", [
    "Tree or Graph",
    "Tree / Graph",
    "Tree + Sorting",
    "BFS hoặc Quick Sort",
    "Tree, Graph, Sorting",
    "Cấu trúc dữ liệu và giải thuật",
])
def test_d07_mixed_or_course_wide_quiz_topics_rejected(topic):
    with pytest.raises(ValidationError, match="chỉ nhận một chủ đề"):
        QuizRequest(topic=topic)


@pytest.mark.parametrize("topic", [
    "Tree, BST & AVL",
    "Độ phức tạp thời gian và không gian",
    "Time & Space Complexity",
    "Triển khai Stack trong C++",
    "C++ Linked List",
])
def test_d07_valid_single_and_same_group_quiz_topics_accepted(topic):
    assert QuizRequest(topic=topic).topic


def test_d07_rejected_quiz_topic_returns_422_with_zero_retrieval(monkeypatch):
    retrieve = Mock(return_value=[])
    monkeypatch.setattr(app.state, "retrieval_engine", SimpleNamespace(retrieve=retrieve), raising=False)
    client = TestClient(app)
    for bad in ("Tree or Graph", "Tree / Graph", "Tree + Sorting", "BFS hoặc Quick Sort"):
        resp = client.post("/api/quiz", json={"topic": bad, "workspace_id": "alice"})
        assert resp.status_code == 422
    retrieve.assert_not_called()


# ── D-08: Roadmap short Tree goal retains Heap but excludes heap memory ──────


def test_d08_short_tree_goal_retains_heap_and_excludes_heap_memory():
    matches = roadmap_topic_filter("Tree")
    heap_no_tree = "A min-heap supports extract-min in O(log n) and stores elements in an array."
    heap_with_tree = "A heap is a complete binary tree storing keys according to heap order."
    heap_vi = "Cấu trúc đống hỗ trợ lấy phần tử nhỏ nhất trong O(log n)."
    heap_memory = "Heap memory is allocated dynamically by malloc and freed manually."

    assert matches(heap_no_tree)
    assert matches(heap_with_tree)
    assert matches(heap_vi)
    assert not matches(heap_memory)

    catalog, _ = build_curriculum([
        {"text": heap_no_tree, "filename": "heap1.pdf", "page": 1},
        {"text": heap_with_tree, "filename": "heap2.pdf", "page": 2},
        {"text": heap_memory, "filename": "mem.pdf", "page": 3},
    ], "Tree")
    assert "Heap" in {topic.title for topic in catalog}

    bst_matches = roadmap_topic_filter("BST")
    assert not bst_matches(heap_no_tree)


# ── D-09: Negated prerequisites must not create dependency edges ─────────────


def test_d09_negated_prerequisites_do_not_create_false_edges():
    ev = [
        {"text": "AVL Tree is a balanced tree. An AVL Tree does not require Graph traversal.", "filename": "a.pdf", "page": 1},
        {"text": "AVL Tree requires knowledge of Binary Search Tree, but does not require Graph.", "filename": "b.pdf", "page": 2},
        {"text": "AVL không cần duyệt đồ thị.", "filename": "c.pdf", "page": 3},
        {"text": "Binary Search Tree stores ordered keys in nodes.", "filename": "d.pdf", "page": 4},
        {"text": "Graph consists of vertices and edges.", "filename": "e.pdf", "page": 5},
    ]
    catalog, passages = build_curriculum(ev, "Tree and Graph")
    deps = curriculum_dependencies(catalog, passages)
    id_to_title = {t.id: t.title for t in catalog}
    avl_id = next(t.id for t in catalog if t.title == "AVL Tree")
    avl_prereq_titles = {id_to_title[p] for p in deps[avl_id]}
    assert "Binary Search Tree" in avl_prereq_titles
    assert "Đồ thị" not in avl_prereq_titles
    ordered = order_topics(catalog, deps)
    assert len(ordered) == len(catalog)
