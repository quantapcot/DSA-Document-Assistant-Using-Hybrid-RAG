"""Unit tests for State 3 S3.4 Quiz Optimization (Topic Gate A02, Blueprints, Compact Digest, Deterministic Solvers)."""
from __future__ import annotations

import pytest

from app.generation.provider_budget import estimate_tokens
from app.generation.quiz_blueprint import build_compact_evidence_digest, build_question_blueprints
from app.generation.quiz_solvers import (
    solve_bfs_order,
    solve_bst_traversal,
    solve_dfs_order,
    solve_linear_probing,
    solve_min_heap_insert,
    verify_deterministic_problem,
)
from app.schemas.quiz_topics import coherent_quiz_topic


def test_s34_topic_gate_a02_rejects_invalid_connectors_and_keeps_coherent_groups() -> None:
    assert coherent_quiz_topic("Tree, BST & AVL") is True
    assert coherent_quiz_topic("Array & Linked List") is True
    assert coherent_quiz_topic("Stack & Queue") is True
    assert coherent_quiz_topic("Tree or Graph") is False
    assert coherent_quiz_topic("Tree / Graph / Sorting") is False
    assert coherent_quiz_topic("Tree &") is False
    assert coherent_quiz_topic("& Stack") is False
    assert coherent_quiz_topic("Tree, Graph, Sorting") is False


def test_s34_blueprint_diversifies_slots_and_compact_digest_reduces_tokens() -> None:
    # 12 long evidence passages simulating full Quiz retrieval
    evidence = [
        {
            "filename": f"doc{i}.pdf",
            "page": i,
            "section": "Tree & BST & AVL",
            "text": (
                f"Cây nhị phân tìm kiếm (BST) và cây AVL mục {i}: "
                + ("Thao tác chèn, xóa và xoay cân bằng giữ chiều cao O(log n). " * 25)
            ),
        }
        for i in range(1, 13)
    ]
    bps = build_question_blueprints("Tree, BST & AVL", evidence, [1, 2, 3, 4, 5])
    assert len(bps) == 5
    # All 5 slots must have distinct DSA attributes
    assert len({bp.dsa_attribute for bp in bps}) == 5

    compact = build_compact_evidence_digest(evidence, bps, max_chars_per_source=450)
    full_tokens = estimate_tokens([{"content": "\n".join(e["text"] for e in evidence)}])
    compact_tokens = estimate_tokens([{"content": "\n".join(e["text"] for e in compact.values())}])
    reduction_pct = (1.0 - compact_tokens / full_tokens) * 100.0
    assert reduction_pct >= 50.0, f"Expected >=50% context token reduction, got {reduction_pct:.1f}%"


def test_s34_deterministic_dsa_solvers_known_answers_and_no_arbitrary_code() -> None:
    assert solve_linear_probing([10, 17, 24, 3], 7) == [None, None, None, 10, 17, 24, 3]
    assert solve_bst_traversal([5, 3, 7, 1, 4], "inorder") == [1, 3, 4, 5, 7]
    assert solve_bst_traversal([5, 3, 7, 1, 4], "preorder") == [5, 3, 1, 4, 7]
    assert solve_min_heap_insert([10, 4, 15, 1, 8]) == [1, 4, 15, 10, 8]
    adj = {"A": ["C", "B"], "B": ["D"], "C": ["D", "E"], "D": [], "E": []}
    assert solve_bfs_order(adj, "A") == ["A", "B", "C", "D", "E"]
    assert solve_dfs_order(adj, "A") == ["A", "B", "D", "C", "E"]

    res = verify_deterministic_problem({"solver_kind": "complexity_fact", "algorithm": "merge_sort", "facet": "worst_time"})
    assert res["supported"] is True and res["answer"] == "O(n log n)"

    # Arbitrary/unsupported solver MUST be rejected safely without code execution
    bad = verify_deterministic_problem({"solver_kind": "eval_python", "code": "__import__('os').system('echo pwn')"})
    assert bad["supported"] is False
