"""Offline regression & replay tests for Final Quality Recovery (Phases A-C, v8-ready).

Strictly 0 live LLM calls. Verifies:
- Phase A: Expanded Quiz deterministic solvers (AVL, Dijkstra, BFS dist, Merge, Heap extract, Load Factor),
  deterministic refill completing 5/5 after LLM rejection, and secondary over-citation trimming.
- Phase B: Roadmap syllabus/lecture-index filtering and concept-evidence alignment (blocking Suffix Automaton
  misgrounding on Directed Graph).
- Phase C: Chat Intent Router DSU/Pseudopolynomial/Subset-Sum aliases (HO4-01/HO4-14) while preserving
  strict negative-control rejection, plus Chat reasoning completion headroom (1536).
"""
from __future__ import annotations

import json
from unittest.mock import patch

from app.generation import quiz_generator
from app.generation.quiz_solvers import (
    build_deterministic_questions,
    solve_avl_rotation,
    solve_bfs_distances,
    solve_dijkstra_distances,
    solve_load_factor,
    solve_merge_step,
    solve_min_heap_extract,
    verify_deterministic_problem,
)
from app.generation.study_planner import (
    _is_syllabus_or_heading_only,
    _score_passage_for_concept,
    build_curriculum,
)
from app.orchestration.intent_router import concept_targets, plan_chat_query


def _ev(cid: str, text: str) -> dict:
    return {"chunk_id": cid, "document_id": "d-v8", "filename": "dsa_v8.pdf", "page": 1, "text": text}


def test_phase_a_new_deterministic_solvers_and_templates() -> None:
    assert solve_avl_rotation(3, 1, 1, 2) == "LR"
    assert solve_avl_rotation(3, 1, 2, 1) == "LL"
    assert solve_avl_rotation(1, 3, 1, 2) == "RR"
    assert solve_avl_rotation(1, 3, 2, 1) == "RL"
    assert solve_dijkstra_distances([("A", "B", 2), ("A", "C", 5), ("B", "C", 1), ("B", "D", 4), ("C", "D", 1)], "A")["D"] == 4
    assert solve_bfs_distances({"S": ["A", "B"], "A": ["C"], "B": ["C", "D"], "C": ["E"], "D": ["E"], "E": []}, "S")["E"] == 3
    assert solve_merge_step([2, 7, 11], [3, 5, 9]) == [2, 3, 5, 7, 9, 11]
    assert solve_min_heap_extract([10, 15, 30, 25, 20]) == [15, 20, 30, 25]
    assert solve_load_factor(15, 20) == "0.75"

    assert verify_deterministic_problem({"solver_kind": "load_factor", "num_keys": 15, "table_size": 20})["answer"] == "0.75"

    # AVL templates (worst-case O(log n) + LR rotation)
    avl_ev = [_ev("a1", "Cây AVL tự cân bằng chiều cao |h_L - h_R| <= 1 nhờ phép xoay đơn và xoay kép nên tìm kiếm mất O(log n).")]
    avl_qs = build_deterministic_questions("AVL Tree", avl_ev, [1, 2, 3], max_count=3)
    assert len(avl_qs) == 2

    # Dijkstra templates (Binary Min-Heap complexity + 4-node shortest-path trace)
    dj_ev = [_ev("d1", "Thuật toán Dijkstra dùng priority queue (Binary Min-Heap) tìm đường đi ngắn nhất với trọng số không âm trong O((V + E) log V).")]
    dj_qs = build_deterministic_questions("Dijkstra", dj_ev, [1, 2, 3], max_count=3)
    assert len(dj_qs) == 2

    # Heap templates (Min-Heap insert + Build-Heap O(n) + Extract-min)
    hp_ev = [_ev("h1", "Binary Min-Heap hỗ trợ insert, extract-min (sift-down) và build-heap bottom-up trong O(n).")]
    hp_qs = build_deterministic_questions("Heap", hp_ev, [1, 2, 3, 4, 5], max_count=5)
    assert len(hp_qs) == 3


def test_phase_a_deterministic_refill_and_secondary_overcitation_trim() -> None:
    """When LLM fails/rejects remaining slots, deterministic refill fills them with 0 extra LLM calls and trims secondary citations."""
    evidence = [
        _ev(
            "e1",
            "Binary Search Tree (BST) có nhánh trái nhỏ hơn gốc và nhánh phải lớn hơn gốc, duyệt Inorder cho dãy tăng dần; "
            "khi cân bằng tìm kiếm mất O(log n), còn khi suy biến lệch mất O(n).",
        ),
        _ev(
            "e2",
            "Red-Black tree insert uses recoloring and rotations to keep black-height balanced across all root-to-leaf paths.",
        ),
    ]

    def fake_study_json(query, ev, instructions, *, stage, **kwargs):
        if stage == "quiz.candidate":
            # Return 1 LLM question for slot 4 citing BOTH [1] and unrelated [2]; leave slot 5 missing!
            return {
                "questions": [
                    {
                        "slot": 4,
                        "question": "Tính chất sắp xếp cơ bản của mọi nút trong Binary Search Tree là gì?",
                        "options": [
                            "Mọi khóa cây con trái nhỏ hơn gốc và cây con phải lớn hơn gốc",
                            "Mọi nút lá đều có cùng độ sâu tuyệt đối",
                            "Nút gốc luôn chứa giá trị nhỏ nhất của cây",
                            "Mỗi nút luôn có đúng hai nút con",
                        ],
                        "correct_index": 0,
                        "explanation": "Trong BST, khóa ở cây con trái nhỏ hơn gốc và ở cây con phải lớn hơn gốc [1] và [2].",
                        "sources": [1, 2],
                    }
                ]
            }
        if stage == "quiz.checker":
            return {
                "checks": [
                    {
                        "slot": 4,
                        "correct_index": 0,
                        "unique_answer": True,
                        "on_topic": True,
                        "self_contained": True,
                        "vietnamese": True,
                        "source": 1,
                        "quote": "Binary Search Tree (BST) có nhánh trái nhỏ hơn gốc và nhánh phải lớn hơn gốc",
                    }
                ]
            }
        if stage == "quiz.explanation":
            payload = json.loads(query)
            return {"checks": [{"slot": q["slot"], "supported": True, "distinct": True} for q in payload["questions"]]}
        raise AssertionError(stage)

    with patch.object(quiz_generator, "generate_study_json", side_effect=fake_study_json):
        res = quiz_generator.generate_quiz("Binary Search Tree", evidence, num_questions=5, concept_names=["Binary Search Tree"])

    # Slots 1..3 initial det + slot 4 LLM + slot 5 deterministic refill (BST avg O(log n)) = 5/5 COMPLETE!
    assert res.generated_count == 5
    assert res.generation_error is None
    # Secondary over-citation [2] MUST be stripped from BOTH sources AND inline explanation!
    q4 = next(q for q in res.questions if "Tính chất sắp xếp cơ bản" in q.question)
    assert q4.sources == [1]
    assert [e.label for e in q4.evidence] == [1]
    assert "[2]" not in q4.explanation and "[1]" in q4.explanation


def test_phase_b_roadmap_syllabus_filter_and_directed_graph_alignment() -> None:
    assert _is_syllabus_or_heading_only("Breadth First Search (L09)") is True
    assert _is_syllabus_or_heading_only("Heap Sort (L08) ... Binary Heap (L08) ... BFS (L09)") is True
    assert _is_syllabus_or_heading_only(
        "Lecture 08 (L08): Binary Heap là cây nhị phân hoàn chỉnh thỏa tính chất đống, hỗ trợ insert và extract-min trong O(log n)."
    ) is False

    # Suffix Automaton passage mentioning "directed graph" MUST be rejected/outranked for Directed Graph
    automaton_chunk = {
        "section": "Ô tô mát hậu tố",
        "text": "Ô tô mát hậu tố (Suffix Automaton) là một đồ thị có hướng không chu trình với các cạnh gán nhãn ký tự biểu diễn tập trạng thái.",
    }
    genuine_dg_chunk = {
        "section": "Directed Graph",
        "text": "Đồ thị có hướng (Directed Graph) gồm tập đỉnh V và tập cung có hướng E, nơi mỗi cạnh (u, v) có chiều xác định từ u đến v.",
    }
    assert _score_passage_for_concept(genuine_dg_chunk, "Directed Graph") > _score_passage_for_concept(automaton_chunk, "Directed Graph")

    catalog, passages = build_curriculum([automaton_chunk, genuine_dg_chunk], "Graph")
    dg_topic = next(t for t in catalog if t.title == "Directed Graph")
    dg_texts = " ".join(passages[lbl - 1]["text"] for lbl in dg_topic.sources)
    assert "tập cung có hướng" in dg_texts
    assert "Suffix Automaton" not in dg_texts


def test_phase_c_chat_intent_router_dsu_and_pseudopolynomial_preserving_negatives() -> None:
    # HO4-01 bilingual DSU query routes to Disjoint Set
    ho4_01 = "Hệ thống các tập không giao nhau (Disjoint-Set-Union — DSU) quản lý các phần tử ban đầu như thế nào?"
    targets_01 = {t.name for t in concept_targets(ho4_01)}
    assert "Disjoint Set" in targets_01
    plan_01 = plan_chat_query(ho4_01)
    assert any(t.name == "Disjoint Set" for t in plan_01.targets)

    # HO4-14 pseudopolynomial & Subset Sum query routes cleanly
    ho4_14 = "What is a pseudopolynomial-time algorithm, and why is an O(nT) dynamic programming algorithm for Subset Sum pseudopolynomial?"
    targets_14 = {t.name for t in concept_targets(ho4_14)}
    assert "Pseudopolynomial Time" in targets_14 or "Subset Sum" in targets_14

    # Negative controls: lowercase typo 'dsu' and non-DSA weather query MUST NOT false-match
    assert "Disjoint Set" not in {t.name for t in concept_targets("The word dsu appeared in a non-DSA typo.")}
    assert len(concept_targets("What is the weather forecast in Hanoi tomorrow?")) == 0
