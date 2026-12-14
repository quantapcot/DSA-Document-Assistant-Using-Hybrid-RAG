"""Regression tests for Final Product Refinement (Phases B-E on feat/final-quality-improvement).

Strictly 0 live LLM calls. Covers:
- Phase B: Expanded deterministic Quiz templates, non-overlapping BST stems, topic alignment.
- Phase C: Concept-driven Roadmap selection, deduplicated batch sizing, non-RM_02/RM_03 generalization.
- Phase D: Chat overview/explanation guidance distinguishing general definitions from specific variants.
- Phase E: Tutor L1 programmatic anti-spoiler guard against formula/walkthrough leaks.
"""
from __future__ import annotations

from app.generation.quiz_generator import check_quiz_topic_alignment
from app.generation.quiz_solvers import build_deterministic_questions, verify_complexity_fact
from app.generation.rag_engine import _CHAT_GUIDANCE
from app.generation.study_planner import (
    Topic,
    build_curriculum,
    curriculum_dependencies,
    order_topics,
    roadmap_batches,
    select_roadmap_topics,
    validate_prerequisite_dag,
)
from app.tutor.schemas import TutorMode
from app.tutor.validator import _violates_anti_spoiler


def _ev(cid: str, text: str) -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc-refinement",
        "filename": "dsa_ref.pdf",
        "page": 1,
        "text": text,
    }


def test_phase_b_expanded_deterministic_quiz_templates_and_alignment() -> None:
    assert verify_complexity_fact("bst_search", "worst_time") == "O(n)"
    assert verify_complexity_fact("quick_sort", "space_avg") == "O(log n)"

    # Quick Sort stack space template (fixes historical Q4 misconception)
    qs_ev = [
        _ev(
            "q1",
            "Quick Sort sử dụng chia để trị với phân hoạch tại chỗ; chiều sâu ngăn xếp đệ quy trung bình tốn bộ nhớ phụ O(log n).",
        )
    ]
    qs_items = build_deterministic_questions("Quick Sort", qs_ev, [1, 2], max_count=2)
    assert any("O(log n)" == it["options"][it["correct_index"]] for it in qs_items)

    # Dijkstra Binary Min-Heap explicit assumption (fixes QZ_05:Q1 ambiguity)
    dj_ev = [
        _ev(
            "d1",
            "Thuật toán Dijkstra dùng hàng đợi ưu tiên (Binary Min-Heap) tìm đường đi ngắn nhất với độ phức tạp O((V + E) log V).",
        )
    ]
    dj_items = build_deterministic_questions("Dijkstra", dj_ev, [1, 2], max_count=2)
    assert any(
        "Binary Min-Heap" in it["question"] and it["options"][it["correct_index"]] == "O((V + E) log V)"
        for it in dj_items
    )

    # Hash Table expected O(1) + worst O(n) + Linear Probing
    ht_ev = [
        _ev(
            "h1",
            "Bảng băm (Hash Table) xử lý xung đột bằng Linear Probing đạt tra cứu trung bình O(1) và xấu nhất O(n) khi mọi khóa va chạm.",
        )
    ]
    ht_items = build_deterministic_questions("Hash Table", ht_ev, [1, 2, 3], max_count=3)
    assert len(ht_items) == 3

    # Topic alignment: reject array binary search under BST, allow comparative BST vs Hash Table
    ok_bad, reason_bad = check_quiz_topic_alignment(
        "Binary Search Tree",
        "Thuật toán Binary Search trên mảng đã sắp xếp có độ phức tạp bao nhiêu?",
    )
    assert ok_bad is False and reason_bad == "topic_mismatch_array_binary_search_under_tree_topic"

    ok_cmp, _ = check_quiz_topic_alignment(
        "Binary Search Tree",
        "So với Hash Table, ưu điểm nổi bật của Binary Search Tree là gì?",
    )
    assert ok_cmp is True


def test_phase_c_roadmap_concept_selection_and_batch_efficiency() -> None:
    canonical_titles = [
        "Tree Fundamentals",
        "Binary Tree",
        "Tree Traversal",
        "Binary Search Tree",
        "Balanced Tree",
        "AVL Tree",
        "B-Tree",
        "Heap",
    ]
    noisy_freeform = ["Tạo một cây rỗng", "Hai phép xử lý cấu trúc cây"]
    passages = [{"text": f"Detailed DSA explanation for {t} " * 8} for t in canonical_titles + noisy_freeform]
    ordered = [
        Topic(f"T{i + 1}", title, (i + 1,))
        for i, title in enumerate(canonical_titles + noisy_freeform)
    ]
    graph = {t.id: [] for t in ordered}

    chosen = select_roadmap_topics(ordered, graph, topic="Tree", max_topics=10)
    chosen_titles = [t.title for t in chosen]
    assert set(canonical_titles).issubset(set(chosen_titles))
    assert "Tạo một cây rỗng" not in chosen_titles
    assert "Hai phép xử lý cấu trúc cây" not in chosen_titles

    # Batching should pack 8 topics into <= 2 batches (<= 4 LLM calls instead of 10-12)
    batches = list(roadmap_batches(ordered, passages, graph=graph, topic="Tree"))
    assert len(batches) <= 2


def test_phase_c_roadmap_generalization_dynamic_programming() -> None:
    evidence = [
        {"section": "Đệ quy", "text": "Đệ quy chia bài toán lớn thành các bài toán con cùng dạng với điều kiện dừng."},
        {
            "section": "Quy hoạch động",
            "text": "Quy hoạch động (Dynamic Programming) tối ưu bài toán đệ quy có bài toán con gối nhau bằng ghi nhớ hoặc bảng.",
        },
    ]
    catalog, passages = build_curriculum(evidence, "Quy hoạch động")
    graph = curriculum_dependencies(catalog, passages)
    is_dag, cycles = validate_prerequisite_dag(graph)
    assert is_dag is True and cycles == []
    ordered_titles = [t.title for t in order_topics(catalog, graph)]
    assert "Quy hoạch động" in ordered_titles


def test_phase_d_chat_guidance_distinguishes_general_vs_variant() -> None:
    assert "biến thể" in _CHAT_GUIDANCE["overview"]
    assert "biến thể" in _CHAT_GUIDANCE["explanation"]


def test_phase_e_tutor_l1_programmatic_anti_spoiler_guard() -> None:
    # Blocks explicit solution formula in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Với mỗi phần tử, tính complement = target - nums[i] rồi tra bảng băm."],
    ) is True

    # Blocks explicit hash map assignment / return pair in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Lưu seen[x] = i và trả về return [i, j] khi tìm thấy."],
    ) is True

    # Blocks numbered multi-step full algorithm walkthrough in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Các bước giải:\n1. Khởi tạo hash map rỗng.\n2. Duyệt từng phần tử mảng.\n3. Kiểm tra phần bù và trả về chỉ số."],
    ) is True

    # Allows conceptual L1 hint without spoilers
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        [
            "Hãy nghĩ xem liệu có thể ghi nhớ các giá trị đã đi qua trong một cấu trúc tra cứu nhanh hơn vòng lặp lồng nhau hay không.",
            "Cấu trúc dữ liệu nào hỗ trợ kiểm tra sự tồn tại trong thời gian trung bình O(1)?",
        ],
    ) is False
