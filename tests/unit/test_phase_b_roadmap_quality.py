"""Phase B regression tests: Roadmap concept normalization, prerequisite DAG, anti-dependencies & generalization."""
from __future__ import annotations

from app.generation.study_planner import (
    _heading,
    build_curriculum,
    curriculum_dependencies,
    filter_meaningful_uncovered_topics,
    order_topics,
    validate_prerequisite_dag,
)


def test_heading_normalization_rejects_noise_ocr_and_collapses_vi_en_duplicates() -> None:
    # Noisy/OCR/boilerplate headings rejected
    for noisy in [
        "Scan to open on Studeersnel",
        "ĐỗBích Diệp - Khoa CNTT",
        "G NGHỆ THÔNG TIN - ĐHQG-HCM",
        "Ồ THỊ MA TRẬN THƯA",
        "Chương trình",
        "Kết quả duyệt và tách đỉnh cho 2 cây",
        "Các khái niệm cơ bản",
        "Become A Better Developer",
        "Subproblems",
        "B in permutations(A)",
    ]:
        assert _heading(noisy) is None, f"Expected noisy heading rejected: {noisy}"

    # Bilingual / wrapper variants collapse to canonical concepts
    assert _heading("Phương pháp DFS (Depth-first search)") == "DFS"
    assert _heading("Đồ thị có hướng (directed graph hoặc digraph)") == "Directed Graph"
    assert _heading("Trees & Binary Search Trees (BST)") == "Binary Search Tree"
    assert _heading("Cây cân đối AVL") == "AVL Tree"
    assert _heading("Cây B-Tree") == "B-Tree"
    assert _heading("Danh sách kề (Adjacency list)") == "Graph Representations"


def test_tree_roadmap_forbids_heap_depending_on_bst_and_builds_valid_dag() -> None:
    evidence = [
        {"section": "Tree Fundamentals", "text": "Tree Fundamentals: root, height, leaf nodes and tree hierarchy."},
        {"section": "Binary Tree", "text": "Binary Tree has at most two children per node."},
        {"section": "Tree Traversal", "text": "Tree Traversal includes preorder, inorder, and postorder."},
        {"section": "Trees & Binary Search Trees (BST)", "text": "Binary Search Tree keeps left < root < right."},
        {"section": "AVL Tree", "text": "AVL Tree is a self-balancing Binary Search Tree."},
        {"section": "Heap", "text": "Heap is a complete Binary Tree satisfying the heap property."},
        {"section": "Scan to open on Studeersnel", "text": "Tree exercise noise only."},
    ]
    catalog, passages = build_curriculum(evidence, "Tree")
    titles = [t.title for t in catalog]
    assert len(titles) == len(set(titles)), f"Duplicate nodes detected: {titles}"
    assert "Binary Search Tree" in titles and "Heap" in titles and "AVL Tree" in titles

    graph = curriculum_dependencies(catalog, passages)
    is_dag, cycles = validate_prerequisite_dag(graph)
    assert is_dag is True and cycles == []

    id_by_title = {t.title: t.id for t in catalog}
    # Heap MUST NOT depend on Binary Search Tree
    assert id_by_title["Binary Search Tree"] not in graph[id_by_title["Heap"]]
    # Heap depends on Binary Tree or Tree Fundamentals
    assert any(p in graph[id_by_title["Heap"]] for p in (id_by_title["Binary Tree"], id_by_title["Tree Fundamentals"]))
    # AVL depends on BST
    assert id_by_title["Binary Search Tree"] in graph[id_by_title["AVL Tree"]]


def test_graph_roadmap_builds_nonempty_pedagogical_prerequisites() -> None:
    evidence = [
        {"section": "Đồ thị", "text": "Đồ thị gồm tập đỉnh V và tập cạnh E."},
        {"section": "Biểu diễn đồ thị trên máy tính", "text": "Danh sách kề và ma trận kề biểu diễn đồ thị."},
        {"section": "Đồ thị có hướng (directed graph hoặc digraph)", "text": "Đồ thị có hướng có các cạnh định hướng."},
        {"section": "Đồ thị có hướng", "text": "Đồ thị có hướng khác đồ thị vô hướng ở chiều cạnh."},
        {"section": "Phương pháp DFS (Depth-first search)", "text": "DFS duyệt đồ thị theo chiều sâu."},
        {"section": "BFS", "text": "BFS duyệt đồ thị theo chiều rộng dùng hàng đợi."},
        {"section": "Dijkstra", "text": "Thuật toán Dijkstra tìm đường đi ngắn nhất trên đồ thị trọng số không âm."},
        {"section": "Topological Sort", "text": "Topological Sort sắp xếp đỉnh của DAG dựa trên DFS."},
        {"section": "Fibonacci", "text": "Fibonacci Heap đôi khi được dùng trong phân tích Dijkstra trên đồ thị."},
    ]
    catalog, passages = build_curriculum(evidence, "Graph")
    titles = [t.title for t in catalog]
    # Duplicate "Đồ thị có hướng" collapsed to single canonical "Directed Graph"
    assert titles.count("Directed Graph") == 1
    assert "BFS" in titles and "DFS" in titles and "Dijkstra" in titles
    # Off-topic Fibonacci excluded from pure Graph roadmap
    assert all("fibonacci" not in t.lower() for t in titles)

    graph = curriculum_dependencies(catalog, passages)
    total_edges = sum(len(v) for v in graph.values())
    assert total_edges >= 5, f"Expected non-empty pedagogical Graph DAG, got {total_edges} edges"
    is_dag, _ = validate_prerequisite_dag(graph)
    assert is_dag is True

    ordered_titles = [t.title for t in order_topics(catalog, graph)]
    assert ordered_titles.index("Đồ thị") < ordered_titles.index("DFS")
    assert ordered_titles.index("DFS") < ordered_titles.index("Topological Sort")


def test_sorting_roadmap_generalization_fixture_and_uncovered_filter() -> None:
    # New non-RM_02/RM_03 fixture verifying generalization to Sorting + missing evidence handling
    evidence = [
        {"section": "Mảng", "text": "Mảng lưu trữ tuần tự các phần tử trong bộ nhớ."},
        {"section": "Counting Sort", "text": "Counting Sort sắp xếp mảng khóa nguyên trong O(n + u)."},
        {"section": "Radix Sort", "text": "Radix Sort sử dụng Counting Sort theo từng chữ số."},
    ]
    catalog, passages = build_curriculum(evidence, "Sorting")
    titles = [t.title for t in catalog]
    # Must NOT fabricate Quick Sort or Merge Sort when absent from source evidence
    assert "Quick sort" not in titles and "Merge sort" not in titles
    assert "Counting Sort" in titles and "Radix Sort" in titles
    graph = curriculum_dependencies(catalog, passages)
    id_by_title = {t.title: t.id for t in catalog}
    assert id_by_title["Counting Sort"] in graph[id_by_title["Radix Sort"]]

    # Uncovered filter strips noise while keeping genuine DSA concepts
    filtered = filter_meaningful_uncovered_topics([
        "Scan to open on Studeersnel",
        "ĐỗBích Diệp - Khoa CNTT",
        "AVL Tree",
        "Cây cân đối AVL",
        "BFS",
        "G NGHỆ THÔNG TIN - ĐHQG-HCM",
    ])
    assert filtered == ["AVL Tree", "BFS"]
