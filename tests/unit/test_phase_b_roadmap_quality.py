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


def test_tree_traversal_rejects_trie_misgrounding_and_prevents_self_tag_prereq() -> None:
    from app.generation.study_planner import _score_passage_for_concept

    trie_chunk = {
        "section": "Trie",
        "text": "Trie lưu nhãn ký tự của xâu tại các nút; tên gọi xuất phát từ Retrieval để duyệt cây theo ký tự xâu.",
    }
    traversal_chunk = {
        "section": "Tree Traversal",
        "text": "Duyệt cây (Traversal): In-order (Trái-Gốc-Phải), Pre-order (Gốc-Trái-Phải), Post-order (Trái-Phải-Gốc).",
    }
    assert _score_passage_for_concept(traversal_chunk, "Tree Traversal") > _score_passage_for_concept(trie_chunk, "Tree Traversal")

    # Tree Fundamentals must NEVER depend on an arbitrary free-form heading sharing the "cây" tag
    evidence = [
        {"section": "Xử lý truy vấn trên toàn bộ cây", "text": "Bổ sung hai trường cnt và sum để xử lý truy vấn tổng trên cây con."},
        {"section": "Tree Fundamentals", "text": "Cây là cấu trúc dữ liệu phân cấp gồm nút gốc và các nút con."},
        {"section": "Binary Tree", "text": "Cây nhị phân là cây mà mỗi nút có tối đa hai con trái và phải."},
    ]
    catalog, passages = build_curriculum(evidence, "Tree")
    graph = curriculum_dependencies(catalog, passages)
    id_by_title = {t.title: t.id for t in catalog}
    assert graph[id_by_title["Tree Fundamentals"]] == []


def test_roadmap_quote_repair_recovers_verbatim_span_from_noisy_pdf() -> None:
    from app.generation.revision_generator import RoadmapDraft, _repair_support_quote
    from app.generation.study_output import supports_quote

    passages = [
        {
            "text": (
                "lOMoARcPSD|62814109 TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN\n"
                "BFS tính toán đường đi ngắn nhất (ít cạnh nhất) từ s đến tất cả các đỉnh khác trong đồ thị với thời gian O(V + E)."
            )
        }
    ]
    # Slightly paraphrased/normalized quote that fails exact supports_quote
    draft = RoadmapDraft(
        topic_id="T1",
        objective="Hiểu cách BFS tìm đường đi ngắn nhất theo số cạnh trong đồ thị.",
        key_knowledge=["BFS duyệt theo tầng và tìm đường đi ít cạnh nhất trong thời gian O(V + E)."],
        sources=[1],
        support_quote="BFS tính toán đường đi ngắn nhất từ s đến mọi đỉnh khác với thời gian O(V+E).",
    )
    assert not supports_quote(draft.support_quote, passages[0]["text"])
    repaired = _repair_support_quote(draft, passages, {1})
    assert repaired is not None
    assert supports_quote(repaired, passages[0]["text"])
    assert "lOMoARcPSD" not in repaired
