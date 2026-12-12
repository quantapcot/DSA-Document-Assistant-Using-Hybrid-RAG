"""Shared Concept Inventory & Study Topics service (P05 GlossEx adaptation, 0 LLM calls default).

Extracts canonical bilingual DSA concepts from headings, TOC/section metadata, and
chunk content; classifies evidence_status into supported / mentioned_only / uncertain;
never marks TOC-only mentions as supported; never infers prerequisites from slide order;
and caches per (workspace_id, corpus_id, fingerprint) with explicit invalidation.
"""
from __future__ import annotations

from collections import defaultdict
import hashlib
import logging
import re
from threading import Lock
from typing import Any

from app.core.telemetry import study_metrics
from app.generation.study_planner import _heading
from app.orchestration.intent_router import (
    _ALIASES as _ROUTER_ALIASES,
    SearchTarget,
    _fold_keep_underscore,
    match_text,
)
from app.orchestration.study_evidence import normalized_text
from app.retrieval.vector_store import scope_filter
from app.schemas.contracts import ConceptRecord, ConceptSource, StudyTopicsResponse

logger = logging.getLogger(__name__)

EXTRACTION_VERSION = "state6.8.4-v2"
_MAX_SOURCES_PER_CONCEPT = 5

_TOC_INDICATORS = re.compile(
    r"(?:\.{4,}\s*\d+|^\s*(?:table of contents|contents|mục lục)\b|error!\s*bookmark not defined)",
    re.I | re.M,
)
_OUTLINE_OR_REVIEW = re.compile(
    r"\b(?:course review|next steps|lecture schedule|syllabus|extension of 6\.\d+|"
    r"học phần tiếp theo|đề cương môn học)\b",
    re.I,
)
_SUBSTANTIVE_TEACHING = re.compile(
    r"(?:Θ\([^)]+\)|Ω\([^)]+\)|O\([^)]+\)|"
    r"\b(?:is|are|uses?|works?|consists?|requires?|stores?|inserts?|deletes?|searches?|sorts?|"
    r"traverses?|balances?|rotates?|hashes?|computes?|maintains?|represents?|relaxes?|"
    r"time complexity|space complexity|worst[- ]case|average[- ]case|amortized|lower bound|"
    r"algorithm|pseudocode|lifo|fifo|invariant|recurrence|subproblem|theorem|proof|memory|"
    r"là|gồm|bao gồm|sử dụng|hoạt động|nguyên tắc|nguyên lý|thao tác|độ phức tạp|thời gian|không gian|"
    r"duyệt|chèn|xóa|tìm kiếm|sắp xếp|cân bằng|xoay|băm|đệ quy|quy hoạch động|tiệm cận|tồn tại|"
    r"hằng số|ký hiệu|cấu trúc|trường hợp xấu nhất|bộ nhớ|bài toán|công thức|chứng minh|định nghĩa|"
    r"tính chất|giải thuật|thuật toán|trọng số|đụng độ|xung đột|tối ưu|điều kiện)\b)",
    re.I,
)
_BST_PHRASE = re.compile(r"\b(?:binary search trees?|bst|cây (?:nhị phân tìm kiếm|tìm kiếm nhị phân))\b", re.I)

_CATEGORY_BY_CONCEPT: dict[str, str] = {
    "Array": "Linear Structures",
    "Dynamic Array": "Linear Structures",
    "Direct Access Array": "Linear Structures",
    "Linked List": "Linear Structures",
    "Singly Linked List": "Linear Structures",
    "Doubly Linked List": "Linear Structures",
    "Circular Linked List": "Linear Structures",
    "Stack": "Linear Structures",
    "Monotonic Stack": "Linear Structures",
    "Call Stack": "Linear Structures",
    "Queue": "Linear Structures",
    "Deque": "Linear Structures",
    "Two Pointers": "Linear Structures",
    "Sliding Window": "Linear Structures",
    "Prefix Sum": "Linear Structures",
    "Priority Queue": "Trees & Heaps",
    "Tree": "Trees & Heaps",
    "Binary Tree": "Trees & Heaps",
    "Binary Search Tree": "Trees & Heaps",
    "AVL": "Trees & Heaps",
    "Heap": "Trees & Heaps",
    "Fibonacci Heap": "Trees & Heaps",
    "Trie": "Trees & Heaps",
    "x-fast Trie": "Trees & Heaps",
    "Treap": "Trees & Heaps",
    "Subtree Augmentation": "Trees & Heaps",
    "Least Common Ancestor": "Trees & Heaps",
    "Segment Tree": "Trees & Heaps",
    "Fenwick Tree": "Trees & Heaps",
    "B Tree": "Trees & Heaps",
    "B+ Tree": "Trees & Heaps",
    "2-3 Tree": "Trees & Heaps",
    "red black tree": "Trees & Heaps",
    "splay tree": "Trees & Heaps",
    "Graph": "Graphs",
    "Adjacency Matrix": "Graphs",
    "Adjacency List": "Graphs",
    "Directed Acyclic Graph": "Graphs",
    "DAG Relaxation": "Graphs",
    "Strongly Connected Components": "Graphs",
    "Johnson's Algorithm": "Graphs",
    "Disjoint Set": "Graphs",
    "Bridges and Articulation Points": "Graphs",
    "Eulerian Path": "Graphs",
    "Hamiltonian Path": "Graphs",
    "Graph traversal": "Graphs",
    "BFS": "Graphs",
    "DFS": "Graphs",
    "Dijkstra": "Graphs",
    "Bellman Ford": "Graphs",
    "Floyd Warshall": "Graphs",
    "Shortest Path": "Graphs",
    "Minimum Spanning Tree": "Graphs",
    "Kruskal": "Graphs",
    "Prim": "Graphs",
    "Topological Sort": "Graphs",
    "A* Search": "Graphs",
    "Sorting": "Sorting & Searching",
    "Quick Sort": "Sorting & Searching",
    "Merge Sort": "Sorting & Searching",
    "Insertion Sort": "Sorting & Searching",
    "Selection Sort": "Sorting & Searching",
    "Bubble Sort": "Sorting & Searching",
    "Heap Sort": "Sorting & Searching",
    "Counting Sort": "Sorting & Searching",
    "Radix Sort": "Sorting & Searching",
    "Shell Sort": "Sorting & Searching",
    "Bucket Sort": "Sorting & Searching",
    "Comparison Sorting Lower Bound": "Sorting & Searching",
    "Binary Search": "Sorting & Searching",
    "Linear Search": "Sorting & Searching",
    "Searching": "Sorting & Searching",
    "KMP": "Strings",
    "Rabin-Karp": "Strings",
    "Suffix Array": "Strings",
    "Suffix Tree": "Strings",
    "Hash Table": "Hashing",
    "Universal Hashing": "Hashing",
    "Hash Function & Collision": "Hashing",
    "Linear Probing": "Hashing",
    "Quadratic Probing": "Hashing",
    "Chaining": "Hashing",
    "Open Addressing": "Hashing",
    "Complexity": "Algorithm Design & Complexity",
    "Big O": "Algorithm Design & Complexity",
    "Big Omega": "Algorithm Design & Complexity",
    "Big Theta": "Algorithm Design & Complexity",
    "Pseudopolynomial Time": "Algorithm Design & Complexity",
    "Master Theorem": "Algorithm Design & Complexity",
    "Amortized Analysis": "Algorithm Design & Complexity",
    "Recursion": "Algorithm Design & Complexity",
    "Dynamic Programming": "Algorithm Design & Complexity",
    "Memoization": "Algorithm Design & Complexity",
    "Rod Cutting": "Algorithm Design & Complexity",
    "Subset Sum": "Algorithm Design & Complexity",
    "Knapsack": "Algorithm Design & Complexity",
    "Divide and Conquer": "Algorithm Design & Complexity",
    "Fast Exponentiation": "Algorithm Design & Complexity",
    "Greedy": "Algorithm Design & Complexity",
    "Huffman Coding": "Algorithm Design & Complexity",
    "Backtracking": "Algorithm Design & Complexity",
    "Branch and Bound": "Algorithm Design & Complexity",
    "Algorithm Design": "Algorithm Design & Complexity",
    "Longest Common Subsequence": "Algorithm Design & Complexity",
    "Longest Increasing Subsequence": "Algorithm Design & Complexity",
    "Skip List": "Linear Structures",
}

_STUDY_EXTRA_ALIASES: tuple[tuple[str, ...], ...] = (
    ("Universal Hashing", "băm phổ quát", "hàm băm phổ quát"),
    ("Hash Function & Collision", "hash function", "hash functions", "hash collision", "hash collisions", "collision resolution", "hàm băm", "xung đột băm", "đụng độ băm", "xử lý đụng độ"),
    ("Pseudopolynomial Time", "pseudopolynomial", "pseudo polynomial", "thời gian giả đa thức"),
    ("Master Theorem", "định lý thợ", "định lý master"),
    ("Comparison Sorting Lower Bound", "decision tree", "decision trees", "comparison model", "comparison sort lower bound", "cây quyết định", "cận dưới sắp xếp so sánh"),
    ("Memoization", "memoized", "memoize", "đệ quy có nhớ"),
    ("Rod Cutting", "rod cutting problem", "bài toán cắt thanh"),
    ("Subset Sum", "subset sum problem", "tổng tập con"),
    ("Knapsack", "knapsack problem", "bài toán cái túi", "bài toán ba lô"),
    ("Fast Exponentiation", "binary exponentiation", "exponentiation by squaring", "lũy thừa nhanh", "lũy thừa nhị phân"),
    ("Huffman Coding", "huffman tree", "mã hóa huffman", "cây huffman"),
    ("Two Pointers", "two pointer", "hai con trỏ", "kỹ thuật hai con trỏ"),
    ("Sliding Window", "cửa sổ trượt"),
    ("Prefix Sum", "prefix sums", "mảng cộng dồn"),
    ("Monotonic Stack", "ngăn xếp đơn điệu"),
    ("Call Stack", "stack vs heap memory", "stack and heap memory", "stack frame", "ngăn xếp gọi hàm", "bộ nhớ stack và heap"),
    ("Direct Access Array", "direct access arrays", "direct address table", "mảng truy cập trực tiếp"),
    ("Circular Linked List", "circular linked lists", "danh sách liên kết vòng"),
    ("Adjacency Matrix", "adjacency matrices", "ma trận kề"),
    ("Adjacency List", "adjacency lists", "danh sách kề"),
    ("Directed Acyclic Graph", "directed acyclic graphs", "DAG", "đồ thị có hướng không chu trình"),
    ("DAG Relaxation", "dag shortest path", "thư giãn trên dag"),
    ("Strongly Connected Components", "strongly connected component", "SCC", "thành phần liên thông mạnh", "liên thông mạnh"),
    ("Johnson's Algorithm", "johnson algorithm", "johnson's algorithm", "thuật toán johnson"),
    ("Disjoint Set", "disjoint sets", "disjoint set union", "union find", "union-find", "DSU", "tập hợp rời nhau", "hệ tập hợp rời nhau"),
    ("Bridges and Articulation Points", "articulation points", "cut vertices", "cầu và khớp", "đỉnh khớp", "cạnh cầu"),
    ("Eulerian Path", "eulerian circuit", "eulerian cycle", "chu trình euler", "đường đi euler"),
    ("Hamiltonian Path", "hamiltonian cycle", "chu trình hamilton", "đường đi hamilton"),
    ("KMP", "knuth morris pratt", "string matching", "khớp chuỗi", "thuật toán kmp"),
    ("Rabin-Karp", "rabin karp", "thuật toán rabin karp"),
    ("Suffix Array", "suffix arrays", "mảng hậu tố"),
    ("Suffix Tree", "suffix trees", "cây hậu tố"),
    ("Shell Sort", "shellsort", "sắp xếp shell"),
    ("Bucket Sort", "bucketsort", "sắp xếp theo thùng", "sắp xếp xô"),
    ("x-fast Trie", "x fast trie", "x-fast tries"),
    ("Treap", "treaps", "cây treap"),
    ("Subtree Augmentation", "augmented tree", "augmented binary search tree", "augmented bst", "subtree property", "tăng cường cây con"),
    ("Least Common Ancestor", "lowest common ancestor", "LCA", "tổ tiên chung gần nhất"),
    ("Fibonacci Heap", "fibonacci heaps", "đống fibonacci"),
    ("Fenwick Tree", "binary indexed tree", "binary indexed trees", "cây chỉ số nhị phân", "cây fenwick"),
    ("B+ Tree", "b+ trees", "cây b+"),
)


def _build_study_alias_map() -> dict[str, tuple[str, ...]]:
    merged: dict[str, tuple[str, ...]] = {}
    for group in _ROUTER_ALIASES:
        canonical = group[0]
        # Keep Universal Hashing and B+ Tree distinct from Hash Table / B Tree in Study Inventory
        cleaned = tuple(a for a in group if match_text(a) not in {"universal hashing", "b plus tree"})
        for alias in cleaned:
            merged[match_text(alias)] = cleaned
    for group in _STUDY_EXTRA_ALIASES:
        for alias in group:
            merged[match_text(alias)] = group
    return merged


_STUDY_ALIAS_BY_TERM = _build_study_alias_map()
_STUDY_GENERIC = {"Tree", "Graph", "Sorting", "Searching", "Array", "Linked List", "Queue", "Stack", "Complexity"}
# Two pre-compiled alternation regexes (specific first, then generic) preserve exact priority at C speed (State 6.8.6).
_STUDY_SPECIFIC_RE = re.compile(
    r"\b(?:" + "|".join(
        re.escape(alias)
        for alias in sorted(
            (a for a in _STUDY_ALIAS_BY_TERM if _STUDY_ALIAS_BY_TERM[a][0] not in _STUDY_GENERIC),
            key=lambda a: (-len(a), a),
        )
    ) + r")\b"
)
_STUDY_GENERIC_RE = re.compile(
    r"\b(?:" + "|".join(
        re.escape(alias)
        for alias in sorted(
            (a for a in _STUDY_ALIAS_BY_TERM if _STUDY_ALIAS_BY_TERM[a][0] in _STUDY_GENERIC),
            key=lambda a: (-len(a), a),
        )
    ) + r")\b"
)


def study_concept_targets(text: str) -> tuple[SearchTarget, ...]:
    """Extract canonical bilingual DSA concepts for Study Topics with strict identifier & acronym guards."""
    normalized = match_text(text)
    if not normalized:
        return ()
    folded_us = _fold_keep_underscore(text)
    selected = [(m.start(), m.end(), m.group(0)) for m in _STUDY_SPECIFIC_RE.finditer(normalized)]
    for m in _STUDY_GENERIC_RE.finditer(normalized):
        start, end = m.start(), m.end()
        if not any(start < o_end and end > o_start for o_start, o_end, _ in selected):
            selected.append((start, end, m.group(0)))
    if not selected:
        return ()

    targets: dict[str, SearchTarget] = {}
    for _, _, alias in sorted(selected):
        # Guard snake_case code identifiers (e.g. prim_root must NEVER match Prim)
        if " " not in alias and not re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", folded_us):
            continue
        # Guard Vietnamese diacritic collision ("đó thì" != "đồ thị")
        if alias == "do thi" and re.search(r"\bđó\s+thì\b", text, re.I) and not re.search(r"\bđồ\s*thị\b|\bgraphs?\b", text, re.I):
            continue
        # Guard short ambiguous acronyms when lowercase in non-DSA prose
        if alias in {"dsu", "scc", "lca"} and not re.search(rf"(?<!\w){alias.upper()}(?!\w)", text):
            continue
        group = _STUDY_ALIAS_BY_TERM[alias]
        canonical, *variants = group
        alternate = " / ".join((canonical, *variants[:2]))
        targets.setdefault(
            canonical,
            SearchTarget(canonical, canonical, tuple(dict.fromkeys(map(match_text, group))), alternate),
        )
    return tuple(targets.values())


_CACHE_LOCK = Lock()
_CONCEPT_CACHE: dict[tuple[str, str], tuple[str, list[ConceptRecord]]] = {}


def invalidate_concept_cache(workspace_id: str | None = None, corpus_id: str | None = None) -> int:
    """Invalidate cached ConceptRecord inventories on upload, delete, or session cleanup."""
    with _CACHE_LOCK:
        if workspace_id is None and corpus_id is None:
            n = len(_CONCEPT_CACHE)
            _CONCEPT_CACHE.clear()
            return n
        keys = [
            k for k in _CONCEPT_CACHE
            if (workspace_id is None or k[0] == workspace_id)
            and (corpus_id is None or k[1] == corpus_id)
        ]
        for k in keys:
            _CONCEPT_CACHE.pop(k, None)
        return len(keys)


def _is_toc_only(text: str, section: str | None = None) -> bool:
    if _TOC_INDICATORS.search(text):
        return True
    if section and re.search(r"\b(?:contents|mục lục)\b", section, re.I):
        return True
    return False


def _is_substantive(text: str, section: str | None = None) -> bool:
    if _is_toc_only(text, section):
        return False
    words = normalized_text(text).split()
    return len(words) >= 14 and bool(_SUBSTANTIVE_TEACHING.search(text))


def _canonical_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", match_text(name)).strip("_")
    return slug or "concept"


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_PASSING_MENTION = re.compile(
    r"\b(?:see also|refer to|mentioned in|covered later|outside the scope|"
    r"xem thêm|tham khảo thêm|sẽ học sau|sẽ xem sau|nhắc đến|tương tự như|xem ở chương)\b",
    re.I,
)


def _is_concept_substantively_supported(text: str, section: str | None, aliases: tuple[str, ...]) -> bool:
    """Verify that THIS specific concept is taught substantively, not merely mentioned in passing or a course outline."""
    if _is_toc_only(text, section) or _OUTLINE_OR_REVIEW.search(text):
        return False
    norm_aliases = tuple(a for a in aliases if a)
    if not norm_aliases:
        return False
    # Case 1: Concept is the section/heading subject AND chunk body is substantive
    if section:
        sec_norm = f" {match_text(section)} "
        if any(f" {a} " in sec_norm for a in norm_aliases) and _is_substantive(text, section):
            return True
    # Case 2: At least one non-passing sentence mentioning THIS concept has substantive teaching content
    # (or pairs directly with an adjacent definition/complexity sentence inside a substantive chunk).
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(text) if s.strip()]
    for idx, sent in enumerate(sentences):
        if _PASSING_MENTION.search(sent):
            continue
        sent_norm = f" {match_text(sent)} "
        if any(f" {a} " in sent_norm for a in norm_aliases):
            if len(sent_norm.split()) >= 7 and _SUBSTANTIVE_TEACHING.search(sent):
                return True
            # Check direct short heading/definition label followed by substantive explanation sentence
            if (
                len(sent_norm.split()) <= 6
                and idx + 1 < len(sentences)
                and not _PASSING_MENTION.search(sentences[idx + 1])
            ):
                next_sent = sentences[idx + 1]
                if len(match_text(next_sent).split()) >= 8 and _SUBSTANTIVE_TEACHING.search(next_sent):
                    return True
    return False


def _compute_fingerprint(chunks: list[dict[str, Any]]) -> str:
    """Content- and version-aware fingerprint so text updates invalidate cache even if chunk_ids match."""
    h = hashlib.sha256()
    for ch in sorted(chunks, key=lambda c: (str(c.get("filename", "")), int(c.get("page", 1)), str(c.get("chunk_id", "")))):
        meta = ch.get("metadata") or {}
        rev = meta.get("upload_revision") or ""
        text_hash = hashlib.sha256(str(ch.get("text") or "").encode("utf-8")).hexdigest()[:16]
        h.update(f"{ch.get('chunk_id')}|{ch.get('document_id')}|{rev}|{ch.get('filename')}|{ch.get('page')}|{text_hash}\n".encode("utf-8"))
    return h.hexdigest()[:16]


def extract_concepts_from_chunks(
    chunks: list[dict[str, Any]],
    *,
    workspace_id: str,
    corpus_id: str,
) -> list[ConceptRecord]:
    """Build deduplicated ConceptRecords from scoped chunks (0 LLM calls)."""
    if not chunks:
        return []
    fingerprint = _compute_fingerprint(chunks)
    # Track per canonical_id: name, aliases, methods, supported_sources, mention_sources, doc_id, filename
    buckets: dict[str, dict[str, Any]] = {}

    def _register(
        name: str,
        aliases: tuple[str, ...],
        method: str,
        item: dict[str, Any],
        is_supported: bool,
        is_toc: bool,
    ) -> None:
        cid = _canonical_id(name)
        slot = buckets.setdefault(
            cid,
            {
                "name": name,
                "aliases": set(),
                "methods": set(),
                "supported_sources": [],
                "mention_sources": [],
                "seen_chunks": set(),
                "document_id": item.get("document_id"),
                "filename": item.get("filename"),
            },
        )
        slot["aliases"].update(a for a in aliases if a)
        slot["methods"].add(method)
        chunk_id = str(item.get("chunk_id") or f"{item.get('filename')}:{item.get('page', 1)}")
        if chunk_id in slot["seen_chunks"]:
            return
        slot["seen_chunks"].add(chunk_id)
        src = ConceptSource(
            chunk_id=chunk_id,
            filename=str(item.get("filename") or "unknown"),
            page=max(1, int(item.get("page") or 1)),
            section=(item.get("section") or None),
            snippet=" ".join(str(item.get("text") or "").split())[:240],
        )
        if is_supported and not is_toc:
            slot["supported_sources"].append(src)
        else:
            slot["mention_sources"].append(src)

    for item in chunks:
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        section = (item.get("section") or "").strip() or None
        meta = item.get("metadata") or {}
        is_toc = _is_toc_only(text, section) or bool(meta.get("is_toc"))
        substantive = _is_substantive(text, section)

        # 1. TOC / Bookmark / Section heading signals (registered, but NEVER supported if TOC-only)
        heading_sources: list[tuple[str, str]] = []
        if section:
            heading_sources.append((section, "heading"))
        for bm in (meta.get("bookmarks") or meta.get("toc") or []):
            if isinstance(bm, str) and bm.strip():
                heading_sources.append((bm.strip(), "toc"))
        first_line, sep, _ = text.partition("\n")
        if sep and first_line.strip():
            heading_sources.append((first_line.strip(), "heading"))

        for raw_h, h_method in heading_sources:
            clean_h = _heading(raw_h)
            if not clean_h:
                continue
            h_targets = [t for t in study_concept_targets(clean_h) if t.alternate]
            for t in h_targets:
                c_supported = (
                    h_method != "toc"
                    and not is_toc
                    and _is_concept_substantively_supported(text, section or clean_h, t.aliases)
                )
                _register(t.name, t.aliases, h_method, item, c_supported, is_toc or h_method == "toc")

        # 2. Content bilingual multi-word concept extraction (extract ALL concepts in chunk, not just first!)
        # Guard Binary Search vs Binary Search Tree cleanly
        content_targets = [t for t in study_concept_targets(text) if t.alternate]
        text_no_bst = _BST_PHRASE.sub(" ", text)
        for t in content_targets:
            if t.name == "Binary Search" and not re.search(r"\bbinary search\b|tìm kiếm nhị phân", text_no_bst, re.I):
                continue
            c_supported = not is_toc and _is_concept_substantively_supported(text, section, t.aliases)
            _register(t.name, t.aliases, "rule", item, c_supported, is_toc)

    records: list[ConceptRecord] = []
    for cid, slot in buckets.items():
        sup = slot["supported_sources"]
        men = slot["mention_sources"]
        if sup:
            status = "supported"
            chosen = sup[:_MAX_SOURCES_PER_CONCEPT]
        elif men:
            status = "mentioned_only"
            chosen = men[:_MAX_SOURCES_PER_CONCEPT]
        else:
            status = "uncertain"
            chosen = []
        methods = slot["methods"]
        method = "hybrid" if len(methods) > 1 else next(iter(methods), "rule")
        records.append(
            ConceptRecord(
                canonical_id=cid,
                name=slot["name"],
                aliases=sorted(slot["aliases"])[:8],
                category=_CATEGORY_BY_CONCEPT.get(slot["name"], "Other DSA"),
                workspace_id=workspace_id,
                corpus_id=corpus_id,
                document_id=slot["document_id"],
                filename=slot["filename"],
                sources=chosen,
                evidence_status=status,
                extraction_method=method,  # type: ignore[arg-type]
                fingerprint=fingerprint,
            )
        )

    # Sort deterministically: supported first, then by source coverage desc, then name (NOT slide order!)
    status_rank = {"supported": 0, "uncertain": 1, "mentioned_only": 2}
    records.sort(key=lambda r: (status_rank[r.evidence_status], -len(r.sources), r.name.casefold()))
    return records


def build_study_topics(
    engine: Any,
    workspace_id: str,
    corpus_id: str,
    *,
    topic_filter: str | None = None,
    include_mentioned_only: bool = True,
) -> StudyTopicsResponse:
    """Read scoped chunks from Qdrant, build/reuse cached ConceptRecords (0 LLM calls)."""
    client, config = getattr(engine, "client", None), getattr(engine, "config", None)
    if client is None or config is None or not client.collection_exists(config.collection):
        return StudyTopicsResponse(
            workspace_id=workspace_id,
            corpus_id=corpus_id,
            topic_filter=topic_filter,
            warnings=["Chưa có tài liệu nào trong phiên hiện tại."],
            extraction_version=EXTRACTION_VERSION,
            llm_calls=0,
            cache_hit=False,
        )

    scope = scope_filter(corpus_id, workspace_id)
    chunks: list[dict[str, Any]] = []
    offset = None
    while True:
        points, offset = client.scroll(
            config.collection,
            scroll_filter=scope,
            limit=256,
            offset=offset,
            with_payload=["chunk_id", "document_id", "filename", "page", "section", "text", "metadata", "workspace_id", "corpus_id"],
            with_vectors=False,
        )
        for pt in points:
            p = pt.payload or {}
            if p.get("workspace_id") == workspace_id and p.get("corpus_id") == corpus_id and p.get("filename"):
                chunks.append(p)
        if offset is None:
            break

    if not chunks:
        return StudyTopicsResponse(
            workspace_id=workspace_id,
            corpus_id=corpus_id,
            topic_filter=topic_filter,
            warnings=["Chưa có tài liệu nào trong phiên hiện tại."],
            extraction_version=EXTRACTION_VERSION,
            llm_calls=0,
            cache_hit=False,
        )

    fingerprint = _compute_fingerprint(chunks)
    cache_key = (workspace_id, corpus_id)
    cache_hit = False
    with _CACHE_LOCK:
        cached = _CONCEPT_CACHE.get(cache_key)
        if cached and cached[0] == fingerprint:
            all_records = cached[1]
            cache_hit = True
        else:
            all_records = extract_concepts_from_chunks(chunks, workspace_id=workspace_id, corpus_id=corpus_id)
            _CONCEPT_CACHE[cache_key] = (fingerprint, all_records)

    filtered = all_records
    if not include_mentioned_only:
        filtered = [r for r in filtered if r.evidence_status != "mentioned_only"]
    if topic_filter and topic_filter.strip():
        tf_norm = match_text(topic_filter)
        tf_targets = {t.name for t in study_concept_targets(topic_filter)}
        filtered = [
            r for r in filtered
            if r.name in tf_targets
            or tf_norm in match_text(r.name)
            or (r.category and tf_norm in match_text(r.category))
            or any(tf_norm in a for a in r.aliases)
        ]

    if metrics := study_metrics.get():
        metrics.study_topics_llm_calls = 0
        metrics.study_topics_cache_hit = cache_hit

    return StudyTopicsResponse(
        workspace_id=workspace_id,
        corpus_id=corpus_id,
        topic_filter=topic_filter,
        topics=filtered,
        total=len(filtered),
        supported_count=sum(1 for r in filtered if r.evidence_status == "supported"),
        mentioned_only_count=sum(1 for r in filtered if r.evidence_status == "mentioned_only"),
        uncertain_count=sum(1 for r in filtered if r.evidence_status == "uncertain"),
        warnings=[] if filtered else ["Không tìm thấy chủ đề phù hợp với bộ lọc trong tài liệu hiện tại."],
        extraction_version=EXTRACTION_VERSION,
        llm_calls=0,
        cache_hit=cache_hit,
    )
