"""State 6.8.4: Offline Tests for Study Topics Concept Recall, Alias Guards,
and Learning Roadmap Coverage, Pedagogical Prerequisites & Grounding.

Strictly 0 live LLM calls. Does NOT verify live Roadmap semantic quality.
"""
from __future__ import annotations

import json

from app.generation import revision_generator
from app.generation.study_planner import (
    Topic,
    _heading,
    build_curriculum,
    curriculum_dependencies,
    order_topics,
    select_roadmap_topics,
    validate_prerequisite_dag,
)
from app.orchestration.concept_inventory import (
    build_study_topics,
    extract_concepts_from_chunks,
    invalidate_concept_cache,
    study_concept_targets,
)
from app.orchestration.intent_router import concept_targets


def _chunk(cid: str, text: str, *, section: str | None = None, page: int = 1, ws: str = "ws1", corpus: str = "c1") -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc1",
        "filename": "dsa_notes.pdf",
        "page": page,
        "section": section,
        "text": text,
        "workspace_id": ws,
        "corpus_id": corpus,
    }


def test_bilingual_aliases_and_b_plus_tree_separation():
    chunks = [
        _chunk(
            "c1",
            "Ma trận kề (Adjacency Matrix) lưu đồ thị bằng mảng hai chiều O(V^2), còn danh sách kề (Adjacency List) tốn O(V + E).",
            section="Biểu diễn đồ thị",
        ),
        _chunk(
            "c2",
            "Cây chỉ số nhị phân (Fenwick Tree) hỗ trợ cập nhật và truy vấn tổng tiền tố trong độ phức tạp O(log n).",
            section="Fenwick Tree",
        ),
        _chunk(
            "c3",
            "Cây B+ (B+ Tree) lưu tất cả bản ghi ở nút lá và nối các nút lá thành danh sách liên kết phục vụ tìm kiếm khoảng.",
            section="B+ Tree",
        ),
        _chunk(
            "c4",
            "Hệ tập hợp rời nhau (Union-Find / DSU) kết hợp nén đường dẫn và hợp theo hạng đạt thời gian gần O(1).",
            section="Disjoint Set",
        ),
        _chunk(
            "c5",
            "Kỹ thuật hai con trỏ (Two Pointers) duyệt mảng đã sắp xếp trong thời gian O(n) với hai chỉ số tiến đơn điệu.",
            section="Two Pointers",
        ),
    ]
    records = extract_concepts_from_chunks(chunks, workspace_id="ws1", corpus_id="c1")
    by_name = {r.name: r for r in records}
    for expected in ("Adjacency Matrix", "Adjacency List", "Fenwick Tree", "B+ Tree", "Disjoint Set", "Two Pointers"):
        assert expected in by_name, f"Missing expected concept: {expected}"
        assert by_name[expected].evidence_status == "supported"
    # B+ Tree must not be misclassified as plain B Tree
    assert "B Tree" not in by_name


def test_prim_vs_prim_root_false_substring_and_abbreviation_guards():
    # REF-EX-61: snake_case identifier `prim_root`, `isprime`, `pprim`, `primes` must NEVER trigger Prim
    noise_text = (
        '#define NAME "prim_root."\n'
        "vector<int> primes, pprim; bool isprime(int x) { return x > 1; }"
    )
    assert "Prim" not in {t.name for t in concept_targets(noise_text)}
    assert "Prim" not in {t.name for t in study_concept_targets(noise_text)}

    # Genuine Prim's MST text DOES match Prim
    genuine_prim = "Thuật toán Prim xây dựng cây khung nhỏ nhất từ một đỉnh nguồn với độ phức tạp O(E log V)."
    assert "Prim" in {t.name for t in concept_targets(genuine_prim)}
    assert "Prim" in {t.name for t in study_concept_targets(genuine_prim)}

    # Lowercase ambiguous acronyms (dsu/scc/lca) in non-DSA text rejected; uppercase accepted
    assert "Disjoint Set" not in {t.name for t in study_concept_targets("The word dsu appeared in a typo.")}
    assert "Disjoint Set" in {t.name for t in study_concept_targets("DSU supports union and find operations.")}
    assert "Strongly Connected Components" not in {t.name for t in study_concept_targets("Random token scc lowercase.")}
    assert "Strongly Connected Components" in {t.name for t in study_concept_targets("Tarjan finds SCC in O(V + E).")}

    # Vietnamese diacritic collision: "đó thì" != "đồ thị"
    assert "Graph" not in {t.name for t in concept_targets("Nếu điều kiện đó thì thuật toán dừng lại.")}
    assert "Graph" not in {t.name for t in study_concept_targets("Nếu điều kiện đó thì thuật toán dừng lại.")}


def test_mention_only_toc_outline_dedup_cache_invalidation_and_workspace_isolation():
    invalidate_concept_cache()
    ws_a_chunks = [
        _chunk("toc", "Mục lục\nChương 1: Dijkstra ............ 12\nChương 2: AVL ............ 24", section="Mục lục", ws="ws_a"),
        _chunk("rev", "Lecture 20: Course Review Next Steps - Greedy algorithms and Splay Tree are covered in 6.854.", ws="ws_a"),
        _chunk("pass", "Xem thêm về Floyd Warshall ở chương nâng cao sau.", ws="ws_a"),
        _chunk("sup1", "Thuật toán sắp xếp trộn (Merge Sort) chia đôi mảng và trộn tuyến tính với độ phức tạp O(n log n).", section="Merge Sort", ws="ws_a"),
        _chunk("sup2", "Merge Sort sử dụng mảng phụ O(n) và đảm bảo ổn định trong mọi trường hợp.", section="Sắp xếp trộn", ws="ws_a"),
    ]
    ws_b_chunks = [
        _chunk("b1", "Thuật toán Bellman Ford tìm đường đi ngắn nhất trên đồ thị có cạnh trọng số âm trong O(V * E).", section="Bellman Ford", ws="ws_b"),
    ]

    class _Pt:
        def __init__(self, payload):
            self.payload = payload

    class _Client:
        def __init__(self, pts):
            self.pts = pts

        def collection_exists(self, _):
            return True

        def scroll(self, _col, scroll_filter=None, **_kw):
            return ([_Pt(p) for p in self.pts], None)

    class _Engine:
        def __init__(self, pts):
            self.client = _Client(pts)
            self.config = type("Cfg", (), {"collection": "dsa"})()

    engine = _Engine(ws_a_chunks + ws_b_chunks)
    resp_a1 = build_study_topics(engine, "ws_a", "c1")
    by_a = {t.name: t for t in resp_a1.topics}
    assert resp_a1.cache_hit is False
    # Merge Sort deduplicated into 1 canonical record with 2 sources
    assert by_a["Merge Sort"].evidence_status == "supported"
    assert len(by_a["Merge Sort"].sources) == 2
    # TOC, Course Review outline, and passing mention NEVER promoted to supported
    assert by_a["Dijkstra"].evidence_status == "mentioned_only"
    assert by_a["Greedy"].evidence_status == "mentioned_only"
    assert by_a["Floyd Warshall"].evidence_status == "mentioned_only"
    # Cross-workspace isolation: Bellman Ford from ws_b NEVER leaks into ws_a
    assert "Bellman Ford" not in by_a

    # Cache hit on repeat, cleared cleanly on invalidate_concept_cache
    resp_a2 = build_study_topics(engine, "ws_a", "c1")
    assert resp_a2.cache_hit is True
    assert invalidate_concept_cache("ws_a", "c1") == 1
    resp_a3 = build_study_topics(engine, "ws_a", "c1")
    assert resp_a3.cache_hit is False

    # ws_b sees its own Bellman Ford and NEVER sees ws_a concepts
    resp_b = build_study_topics(engine, "ws_b", "c1")
    names_b = {t.name for t in resp_b.topics}
    assert "Bellman Ford" in names_b
    assert "Merge Sort" not in names_b and "Dijkstra" not in names_b
    invalidate_concept_cache()


def test_rm02_avl_and_rm03_bfs_coverage_and_boilerplate_toc_dedup():
    # Boilerplate headings must be rejected
    for noisy in ("Studeersnel", "Tips", "Goal", "Mục lục", "Downloaded by student", "void createTree(tree& t)"):
        assert _heading(noisy) is None

    # RM_02 simulation: 10 tangential headings + TOC + duplicate Fibonacci Heap(s) + core Tree/BST/AVL/Heap
    tree_docs = [
        _chunk("toc", "Table of Contents\nBinary Tree ............ 5\nAVL ............ 20", section="Table of Contents"),
        _chunk("n1", "Advanced Weighted Tree Access optimizes character lookup in trees.", section="Weighted Tree Access"),
        _chunk("n2", "Fibonacci Heap supports amortized O(1) decrease-key in tree-based heaps.", section="Fibonacci Heaps"),
        _chunk("n3", "Fibonacci Heap merges lazy binomial trees for priority operations.", section="Fibonacci Heap"),
        *[
            _chunk(f"drift{i}", f"Special Tree Variant {i} extends tree pointers for custom queries.", section=f"Tree Variant {i}")
            for i in range(1, 9)
        ],
        _chunk("core1", "Tree Fundamentals define root, parent, child, leaf, and height of a tree.", section="Tree Fundamentals"),
        _chunk("core2", "A Binary Tree is a tree where each node has at most two children.", section="Binary Tree"),
        _chunk("core3", "A Binary Search Tree maintains left < root < right key ordering.", section="BST"),
        _chunk("core4", "AVL Tree is a self-balancing Binary Search Tree keeping height O(log n).", section="AVL"),
        _chunk("core5", "A Heap is a complete binary tree satisfying the heap-order property.", section="Heap"),
    ]
    catalog, passages = build_curriculum(tree_docs, "Tree")
    titles_all = [t.title for t in catalog]
    # Fibonacci Heap & Fibonacci Heaps deduplicated into 1 topic
    assert sum(1 for t in titles_all if "fibonacci" in t.lower()) == 1

    graph = curriculum_dependencies(catalog, passages)
    is_dag, cycles = validate_prerequisite_dag(graph)
    assert is_dag and cycles == []
    ordered = order_topics(catalog, graph)
    selected = select_roadmap_topics(ordered, graph, "Tree", max_topics=6)
    sel_titles = [t.title for t in selected]
    # Core subtopics (including AVL Tree!) survive strict max_topics=6 cutoff
    for req in ("Tree Fundamentals", "Binary Tree", "Binary Search Tree", "AVL Tree", "Heap"):
        assert req in sel_titles
    # Pedagogical tier order: Tree Fundamentals < Binary Tree < BST < AVL Tree
    assert sel_titles.index("Tree Fundamentals") < sel_titles.index("Binary Tree") < sel_titles.index("Binary Search Tree") < sel_titles.index("AVL Tree")

    # RM_03 simulation: Graph + BFS + DFS + Dijkstra survive cutoff amidst drift headings
    graph_docs = [
        *[
            _chunk(f"gdrift{i}", f"Specialized Graph Topic {i} discusses advanced graph flows.", section=f"Graph Topic {i}")
            for i in range(1, 9)
        ],
        _chunk("g1", "Đồ thị gồm tập đỉnh V và tập cạnh E biểu diễn bằng ma trận kề hoặc danh sách kề.", section="Đồ thị"),
        _chunk("g2", "BFS duyệt đồ thị theo chiều rộng dùng hàng đợi tìm đường đi ngắn nhất không trọng số.", section="BFS"),
        _chunk("g3", "DFS duyệt đồ thị theo chiều sâu dùng ngăn xếp hoặc đệ quy.", section="DFS"),
        _chunk("g4", "Dijkstra tìm đường đi ngắn nhất từ nguồn với trọng số không âm dùng hàng đợi ưu tiên.", section="Dijkstra"),
    ]
    g_cat, g_pass = build_curriculum(graph_docs, "Graph")
    g_graph = curriculum_dependencies(g_cat, g_pass)
    g_ord = order_topics(g_cat, g_graph)
    g_sel = [t.title for t in select_roadmap_topics(g_ord, g_graph, "Graph", max_topics=5)]
    for req in ("Đồ thị", "BFS", "DFS", "Dijkstra"):
        assert req in g_sel
    assert g_sel.index("Đồ thị") < g_sel.index("BFS") < g_sel.index("Dijkstra")


def test_prerequisite_tier_guard_and_cycle_detection():
    # Tier guard: an advanced Weighted Tree passage claiming "Tree Fundamentals requires Weighted Tree" must NOT invert order
    docs = [
        _chunk("d1", "Tree Fundamentals is a basic tree concept. Tree Fundamentals requires Weighted Tree Access.", section="Tree Fundamentals"),
        _chunk("d2", "Weighted Tree Access is an advanced weighted tree optimization.", section="Weighted Tree Access"),
    ]
    cat, pas = build_curriculum(docs, "Tree")
    g = curriculum_dependencies(cat, pas)
    by_title = {t.title: t.id for t in cat}
    # Advanced Weighted Tree Access MUST NOT be a prerequisite of foundational Tree Fundamentals
    assert by_title["Weighted Tree Access"] not in g[by_title["Tree Fundamentals"]]

    # Explicit cycle detection & defensive cycle breaking in order_topics
    cyclic_graph = {"T1": ["T2"], "T2": ["T1"]}
    is_dag, cyc = validate_prerequisite_dag(cyclic_graph)
    assert is_dag is False and len(cyc) >= 1
    cat2 = [Topic("T1", "Binary Tree", (1,)), Topic("T2", "AVL Tree", (2,))]
    ordered = order_topics(cat2, cyclic_graph)
    assert [t.title for t in ordered] == ["Binary Tree", "AVL Tree"]


def test_roadmap_invalid_quote_rejection_and_missing_subtopic_gap_reporting(monkeypatch):
    # Explicit compound goal requests BST and AVL, but workspace only has BST evidence (missing AVL!)
    docs = [
        _chunk("c1", "Binary Search Tree maintains left keys smaller and right keys larger for O(log n) average search.", section="BST"),
    ]

    def fake_study_json(topic, evidence, instructions, *, stage, **kwargs):
        if stage == "roadmap.draft":
            assigned = json.loads(instructions.split("Assigned topics: ", 1)[1].rstrip("."))
            return {
                "items": [
                    {
                        "topic_id": assigned[0]["id"],
                        "objective": "Hiểu quy tắc sắp xếp khóa trên Binary Search Tree.",
                        "key_knowledge": ["Nút con trái nhỏ hơn nút cha và nút con phải lớn hơn nút cha."],
                        "sources": assigned[0]["sources"],
                        "support_quote": "Binary Search Tree maintains left keys smaller and right keys larger",
                    }
                ]
            }
        claims = json.loads(instructions.split("Steps to audit: ", 1)[1].rstrip("."))
        return {"items": [{"topic_id": c["topic_id"], "on_topic": True, "supported": True} for c in claims]}

    monkeypatch.setattr(revision_generator, "generate_study_json", fake_study_json)
    resp = revision_generator.generate_roadmap("Binary Search Tree, AVL", docs, has_documents=True)
    assert [i.title for i in resp.items] == ["Binary Search Tree"]
    # Missing required subtopic AVL Tree is explicitly reported as coverage gap, NEVER fabricated
    assert "AVL Tree" in resp.uncovered_topics
    assert any("AVL Tree" in w for w in resp.warnings)
    # Backend-constructed citations only reference real passages
    assert len(resp.citations) == 1 and resp.citations[0].filename == "dsa_notes.pdf"

    # Empty evidence abstains cleanly with 0 LLM calls
    monkeypatch.setattr(revision_generator, "generate_study_json", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("no LLM")))
    empty = revision_generator.generate_roadmap("Binary Search Tree, AVL", [], has_documents=True)
    assert empty.generation_mode == "abstained" and empty.items == []
