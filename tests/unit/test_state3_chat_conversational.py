"""Unit and API tests for State 3 S3.2 Conversational & Semantic Chat RAG."""
from __future__ import annotations

from app.orchestration.chat_retrieval import _anchors
from app.orchestration.intent_router import plan_chat_query
from app.orchestration.query_rewriter import resolve_conversational_query
from app.schemas.contracts import ChatTurn


def test_s32_standalone_query_triggers_zero_rewrites() -> None:
    res = resolve_conversational_query("So sánh BFS và DFS về độ phức tạp?", history=[])
    assert res.triggered is False
    assert res.mode == "none"
    assert res.retrieval_query == "So sánh BFS và DFS về độ phức tạp?"


def test_s32_follow_up_pronouns_resolved_bilingually_without_llm() -> None:
    hist_vi = [
        ChatTurn(role="user", content="Cây AVL là gì?"),
        ChatTurn(role="assistant", content="Cây AVL là cây BST tự cân bằng [1]."),
    ]
    r1 = resolve_conversational_query("Còn thuật toán đó thì sao? Tại sao nó phải xoay?", hist_vi)
    assert r1.triggered is True
    assert r1.mode == "rule"
    assert "AVL" in r1.retrieval_query
    plan = plan_chat_query(r1.retrieval_query)
    assert any(t.name == "AVL" for t in plan.targets)
    assert "Graph" not in {t.name for t in plan.targets}

    hist_en = [ChatTurn(role="user", content="Explain Dijkstra algorithm.")]
    r2 = resolve_conversational_query("What is its time complexity?", hist_en)
    assert r2.triggered is True
    assert "Dijkstra" in r2.retrieval_query


def test_s32_topic_switch_does_not_bleed_previous_history() -> None:
    hist = [ChatTurn(role="user", content="Cây AVL hoạt động thế nào?")]
    res = resolve_conversational_query("So sánh BFS và DFS", hist)
    assert res.triggered is False
    assert "AVL" not in res.retrieval_query


def test_s32_conditional_semantic_filter_accepts_paraphrase_and_blocks_negatives() -> None:
    # Paraphrased Dynamic Array passage using "table doubling" / "amortized" / "resizing"
    para_q = (
        "Why does halving a dynamic array's capacity as soon as it becomes 50% full "
        "cause thrashing under alternating push/pop operations?"
    )
    plan = plan_chat_query(para_q)
    target = plan.targets[0]
    assert target.name == "Dynamic Array"

    paraphrase_chunk = {
        "text": "Table doubling gives O(1) amortized cost during resizing. Shrinking at 50% capacity causes thrashing; shrink at 25% instead.",
        "score": 0.85,
        "retrieval_method": "hybrid_rerank",
    }
    assert _anchors(paraphrase_chunk, target, plan) is True

    # Low-score passage must STILL be rejected
    weak_chunk = {**paraphrase_chunk, "score": 0.30}
    assert _anchors(weak_chunk, target, plan) is False

    # Binary Search vs BST negative guard MUST remain strict
    bs_plan = plan_chat_query("Binary Search hoạt động thế nào?")
    bst_only = {
        "text": "Binary Search Tree (BST) stores left keys smaller than root and right keys larger than root.",
        "score": 0.95,
        "retrieval_method": "hybrid_rerank",
    }
    assert _anchors(bst_only, bs_plan.targets[0], bs_plan) is False

    # Unregistered specific algorithm (Ukkonen / Suffix Tree) MUST remain strictly rejected on generic Tree
    unans_plan = plan_chat_query("Thuật toán Ukkonen xây dựng Suffix Tree tuyến tính O(n) ra sao?")
    generic_tree = {
        "text": "Cây nhị phân (Binary Tree) gồm nút gốc và tối đa hai nút con trái phải.",
        "score": 0.95,
        "retrieval_method": "hybrid_rerank",
    }
    assert all(not _anchors(generic_tree, t, unans_plan) for t in unans_plan.targets)
