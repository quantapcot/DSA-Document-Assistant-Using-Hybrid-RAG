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
from app.orchestration.intent_router import concept_targets, match_text
from app.orchestration.study_evidence import normalized_text
from app.retrieval.vector_store import scope_filter
from app.schemas.contracts import ConceptRecord, ConceptSource, StudyTopicsResponse

logger = logging.getLogger(__name__)

EXTRACTION_VERSION = "state3-v1"
_MAX_SOURCES_PER_CONCEPT = 5

_TOC_INDICATORS = re.compile(
    r"(?:\.{4,}\s*\d+|^\s*(?:table of contents|contents|mục lục)\b|error!\s*bookmark not defined)",
    re.I | re.M,
)
_SUBSTANTIVE_TEACHING = re.compile(
    r"\b(?:is|are|uses?|works?|consists?|requires?|stores?|inserts?|deletes?|searches?|sorts?|"
    r"traverses?|balances?|rotates?|hashes?|time complexity|space complexity|worst[- ]case|"
    r"average[- ]case|amortized|algorithm|pseudocode|lifo|fifo|o\([^)]+\)|"
    r"là|gồm|bao gồm|sử dụng|hoạt động|nguyên tắc|thao tác|độ phức tạp|thời gian|không gian|"
    r"duyệt|chèn|xóa|tìm kiếm|sắp xếp|cân bằng|xoay|băm|đệ quy|quy hoạch động)\b",
    re.I,
)
_BST_PHRASE = re.compile(r"\b(?:binary search trees?|bst|cây (?:nhị phân tìm kiếm|tìm kiếm nhị phân))\b", re.I)

_CATEGORY_BY_CONCEPT: dict[str, str] = {
    "Array": "Linear Structures",
    "Dynamic Array": "Linear Structures",
    "Linked List": "Linear Structures",
    "Singly Linked List": "Linear Structures",
    "Doubly Linked List": "Linear Structures",
    "Stack": "Linear Structures",
    "Queue": "Linear Structures",
    "Deque": "Linear Structures",
    "Priority Queue": "Trees & Heaps",
    "Tree": "Trees & Heaps",
    "Binary Tree": "Trees & Heaps",
    "Binary Search Tree": "Trees & Heaps",
    "AVL": "Trees & Heaps",
    "Heap": "Trees & Heaps",
    "Trie": "Trees & Heaps",
    "Segment Tree": "Trees & Heaps",
    "Fenwick Tree": "Trees & Heaps",
    "B Tree": "Trees & Heaps",
    "2-3 Tree": "Trees & Heaps",
    "red black tree": "Trees & Heaps",
    "splay tree": "Trees & Heaps",
    "Graph": "Graphs",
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
    "Binary Search": "Sorting & Searching",
    "Linear Search": "Sorting & Searching",
    "Searching": "Sorting & Searching",
    "Hash Table": "Hashing",
    "Linear Probing": "Hashing",
    "Quadratic Probing": "Hashing",
    "Chaining": "Hashing",
    "Open Addressing": "Hashing",
    "Complexity": "Algorithm Design & Complexity",
    "Big O": "Algorithm Design & Complexity",
    "Big Omega": "Algorithm Design & Complexity",
    "Big Theta": "Algorithm Design & Complexity",
    "Amortized Analysis": "Algorithm Design & Complexity",
    "Recursion": "Algorithm Design & Complexity",
    "Dynamic Programming": "Algorithm Design & Complexity",
    "Divide and Conquer": "Algorithm Design & Complexity",
    "Greedy": "Algorithm Design & Complexity",
    "Backtracking": "Algorithm Design & Complexity",
    "Branch and Bound": "Algorithm Design & Complexity",
    "Algorithm Design": "Algorithm Design & Complexity",
    "Longest Common Subsequence": "Algorithm Design & Complexity",
    "Longest Increasing Subsequence": "Algorithm Design & Complexity",
    "Skip List": "Linear Structures",
}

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
    """Verify that THIS specific concept is taught substantively, not merely mentioned in passing."""
    if _is_toc_only(text, section):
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
    for sent in _SENTENCE_SPLIT.split(text):
        sent = sent.strip()
        if not sent or _PASSING_MENTION.search(sent):
            continue
        sent_norm = f" {match_text(sent)} "
        if any(f" {a} " in sent_norm for a in norm_aliases):
            if len(sent_norm.split()) >= 8 and _SUBSTANTIVE_TEACHING.search(sent):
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
            h_targets = [t for t in concept_targets(clean_h) if t.alternate]
            for t in h_targets:
                c_supported = (
                    h_method != "toc"
                    and not is_toc
                    and _is_concept_substantively_supported(text, section or clean_h, t.aliases)
                )
                _register(t.name, t.aliases, h_method, item, c_supported, is_toc or h_method == "toc")

        # 2. Content bilingual multi-word concept extraction (extract ALL concepts in chunk, not just first!)
        # Guard Binary Search vs Binary Search Tree cleanly
        content_targets = [t for t in concept_targets(text) if t.alternate]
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
        tf_targets = {t.name for t in concept_targets(topic_filter)}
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
