"""Construct a deduplicated, prerequisite-ordered roadmap from scoped chunks."""
from collections import defaultdict
from dataclasses import dataclass
import re
import logging

from app.core.config import settings
from app.orchestration.study_evidence import TOPIC_PATTERNS, normalized_text, roadmap_topic_filter

_CONCEPTS = {
    "Binary Search Tree": r"binary search trees?|bst|cây (?:nhị phân tìm kiếm|tìm kiếm nhị phân)",
    "AVL Tree": r"avl(?: trees?)?|cây(?: cân đối| cân bằng)? avl",
    "B-Tree": r"cây b tree|cây 2 3|\bb tree\b",
    "Balanced Tree": r"balanced (?:binary search )?trees?|red[ -]?black trees?|cây cân bằng|cây đỏ[ -]?đen",
    "Binary Tree": r"binary trees?|cây nhị phân",
    "Tree Traversal": r"tree traversals?|(?:pre|in|post)\s?order traversals?|duyệt cây|phép duyệt cây",
    "Tree Fundamentals": r"trees? fundamentals|(?:tree|trees|cây|cấu trúc cây)",
    "Heap": r"heaps?|min heap|max heap|cấu trúc đống|thao tác heapify|\bđống\b",
    "Priority Queue": r"priority queues?|hàng đợi ưu tiên",
    "Graph Representations": r"graph representations?|biểu diễn đồ thị|adjacency (?:list|matrix)|danh sách kề|ma trận kề|danh sách cạnh",
    "Directed Graph": r"directed graphs?|digraphs?|đồ thị có hướng",
    "Undirected Graph": r"undirected graphs?|đồ thị vô hướng",
    "Strongly Connected Component": r"strongly connected components?|\bscc\b|thành phần liên thông mạnh",
    "Shortest Path": r"shortest paths?|đường đi ngắn nhất",
    "Bellman Ford": r"bellman[ -]?ford(?: algorithm)?",
    "Floyd Warshall": r"floyd[ -]?warshall(?: algorithm)?",
    "Topological Sort": r"topological sort(?:ing)?|sắp xếp tô ?pô",
    "Minimum Spanning Tree": r"minimum spanning trees?|\bmst\b|cây khung nhỏ nhất|cây khung cực tiểu",
    "Kruskal": r"\bkruskal(?:'?s)?(?: algorithm)?",
    "Prim": r"\bprim(?:'?s)?(?: algorithm)?",
    "Fibonacci Heap": r"fibonacci heaps?|đống fibonacci",
    "Độ phức tạp": r"big[ -]?o|(?:time|space) complexity|độ phức tạp",
    "BFS": r"bfs|breadth first search|duyệt theo chiều rộng",
    "DFS": r"dfs|depth first search|duyệt theo chiều sâu",
    "Insertion Sort": r"insertion sort|sắp xếp chèn",
    "Selection Sort": r"selection sort|sắp xếp chọn",
    "Bubble Sort": r"bubble sort|sắp xếp nổi bọt",
    "Heap Sort": r"heap\s?sort|sắp xếp vun đống",
    "Counting Sort": r"counting sort|sắp xếp đếm",
    "Radix Sort": r"radix sort|sắp xếp cơ số",
    **{name: pattern for name, pattern in TOPIC_PATTERNS.items()
       if name not in {"Cây AVL", "Cây nhị phân tìm kiếm", "BFS", "DFS"}},
}

FOUNDATIONS = {
    "Binary Tree": ("Tree Fundamentals",),
    "Tree Traversal": ("Binary Tree", "Tree Fundamentals"),
    "Binary Search Tree": ("Binary Tree", "Tree Fundamentals"),
    "Balanced Tree": ("Binary Search Tree", "Binary Tree"),
    "AVL Tree": ("Binary Search Tree", "Balanced Tree", "Binary Tree"),
    "B-Tree": ("Binary Search Tree", "Balanced Tree", "Tree Fundamentals"),
    "Heap": ("Binary Tree", "Tree Fundamentals"),
    "Priority Queue": ("Heap",),
    "Fibonacci Heap": ("Heap", "Priority Queue"),
    "Graph Representations": ("Đồ thị",),
    "Directed Graph": ("Đồ thị",),
    "Undirected Graph": ("Đồ thị",),
    "BFS": ("Graph Representations", "Đồ thị", "Hàng đợi"),
    "DFS": ("Graph Representations", "Đồ thị", "Ngăn xếp", "Đệ quy"),
    "Strongly Connected Component": ("Directed Graph", "DFS", "Đồ thị"),
    "Shortest Path": ("Graph Representations", "Đồ thị", "BFS"),
    "Dijkstra": ("Graph Representations", "Đồ thị", "Shortest Path", "BFS", "Priority Queue", "Heap"),
    "Bellman Ford": ("Graph Representations", "Đồ thị", "Shortest Path"),
    "Floyd Warshall": ("Graph Representations", "Đồ thị", "Shortest Path", "Quy hoạch động"),
    "Topological Sort": ("Directed Graph", "DFS", "Đồ thị", "BFS"),
    "Minimum Spanning Tree": ("Graph Representations", "Undirected Graph", "Đồ thị"),
    "Kruskal": ("Đồ thị", "Minimum Spanning Tree"),
    "Prim": ("Đồ thị", "Minimum Spanning Tree", "Heap"),
    "Merge sort": ("Mảng", "Đệ quy"),
    "Quick sort": ("Mảng", "Đệ quy"),
    "Heap Sort": ("Mảng", "Heap"),
    "Counting Sort": ("Mảng",),
    "Radix Sort": ("Counting Sort", "Mảng"),
    "Tìm kiếm nhị phân": ("Mảng",),
    "Quy hoạch động": ("Đệ quy",),
}

# Explicit pedagogical anti-dependencies (never allow child to depend on these unrelated siblings)
_FORBIDDEN_PREREQS: dict[str, frozenset[str]] = {
    "Heap": frozenset({"Binary Search Tree", "AVL Tree", "B-Tree"}),
    "Binary Search Tree": frozenset({"Heap", "Priority Queue"}),
}

_PEDAGOGICAL_TIER: dict[str, int] = {
    "Mảng": 0, "Danh sách liên kết": 0, "Ngăn xếp": 0, "Hàng đợi": 0,
    "Đệ quy": 0, "Độ phức tạp": 0, "Tree Fundamentals": 0, "Đồ thị": 0,
    "Directed Graph": 0, "Undirected Graph": 0, "Graph Representations": 1,
    "Binary Tree": 1, "Tree Traversal": 1, "Tìm kiếm nhị phân": 1, "Bảng băm": 1,
    "BFS": 1, "DFS": 1, "Insertion Sort": 1, "Selection Sort": 1, "Bubble Sort": 1,
    "Binary Search Tree": 2, "Balanced Tree": 2, "Heap": 2, "Priority Queue": 2, "Merge sort": 2,
    "Quick sort": 2, "Heap Sort": 2, "Counting Sort": 2, "Radix Sort": 2,
    "Shortest Path": 2, "Topological Sort": 2, "Minimum Spanning Tree": 2,
    "Strongly Connected Component": 2,
    "AVL Tree": 3, "B-Tree": 3, "Dijkstra": 3, "Bellman Ford": 3, "Floyd Warshall": 3,
    "Kruskal": 3, "Prim": 3, "Quy hoạch động": 3, "Fibonacci Heap": 4,
}

_FAMILY_CORE_SUBTOPICS: dict[str, tuple[str, ...]] = {
    "Tree Fundamentals": (
        "Tree Fundamentals", "Binary Tree", "Tree Traversal",
        "Binary Search Tree", "Balanced Tree", "AVL Tree", "B-Tree", "Heap",
    ),
    "Đồ thị": (
        "Đồ thị", "Graph Representations", "Directed Graph", "Undirected Graph",
        "BFS", "DFS", "Shortest Path", "Dijkstra", "Bellman Ford",
        "Minimum Spanning Tree", "Strongly Connected Component", "Topological Sort",
    ),
    "Sorting": ("Insertion Sort", "Merge sort", "Quick sort", "Heap Sort", "Counting Sort", "Radix Sort"),
}
_DEPENDENCY = re.compile(
    r"\b(?:prerequisites?|requires?|builds on|extends|(?:is|are) (?:a|an|the)|"
    r"tiên quyết|dựa trên|cần nắm|cần|là một)[:\s]+([^.!?\n]{1,180})", re.I
)
_CLAUSE_BREAK = re.compile(r"\b(?:but|however|while|whereas|nhưng|tuy nhiên)\b|[,;]", re.I)
_NEGATION = re.compile(
    r"\b(?:not|no|never|without|neither|nor|doesn't|don't|didn't|isn't|aren't|cannot|can't|không|chưa|chẳng)\b", re.I
)
_HEADING_PREFIX = re.compile(r"^(?:(?:chapter|section|chương|mục)\s+)?\d+(?:\.\d+)*[.)\s:–-]+", re.I)
_PLACEHOLDERS = {
    "overview", "summary", "introduction", "tổng quan", "giới thiệu", "tóm tắt",
    "nội dung", "references", "tài liệu tham khảo", "data structures and algorithms",
    "cấu trúc dữ liệu và giải thuật", "cấu trúc dữliệu và giải thuật",
    "chương trình", "chương trình minh họa", "định nghĩa", "xử lý", "giải thuật", "gải thuật",
    "giải thuật tầm thường", "phần còn lại", "tổ chức dữ liệu", "các bước giải thuật",
    "khởi tạo", "khởi tạo giá trị đầu", "ví dụ", "ví dụ input", "bài toán", "solution", "example",
    "examples", "exercise", "exercises", "practice", "implementation", "pseudocode",
    "đổi cơ số", "đếm số lượng bên trái", "liệu", "thuật", "giải", "mở đầu", "bổ đề",
    "các khái niệm", "các khái niệm cơ bản", "các khái niệm liên quan", "trong thực tế",
    "subproblems", "node", "đánh số", "mở rộng nhiều chiều",
    "table of contents", "contents", "mục lục", "tips", "goal", "base", "time",
    "outline", "agenda", "course review", "next steps", "bibliography", "studeersnel",
    "studocu", "course hero", "all rights reserved", "become a better developer",
}
_BOILERPLATE_HEADING = re.compile(
    r"^(?:(?:chapter|section|lecture|lesson|week|unit|part|phase|chương|mục|bài|phần|tuần|giai đoạn)\s+\d+\b|"
    r"phase\s+\d+\s*:|lecture\s+\d+\s*:|memory management\b|quản lý bộ nhớ\b|"
    r"(?:downloaded by|scan to open|faculty of|department of|university of|copyright|studeersnel|studocu|"
    r"trường đại học|khoa cntt|đhqg|đỗ\s*bích|ban học tập|kết quả duyệt|tương tự bước|ứng dụng\s*\(đang)\b|"
    r"(?:chương trình\s+\d+|demo\b|bài tập\b|solve hard computational))", re.I,
)
_OCR_CORRUPTED_HEADING = re.compile(
    r"^(?:Ồ\s+THỊ|G\s+NGHỆ|[A-ZÀ-Ỹ]\s+[A-ZÀ-Ỹ]{3,})|^\w+\s*\(\w+$|"
    r"[∈∀∃∑∏]|^(?:Và|Hoặc|Nhưng|Nếu|Khi)\s+|"
    r"\b(?:có|của|là|và|hoặc|nào|từ|cho)\s*$|^[A-Z]\s+và\s+",
)
_TOC_CHUNK = re.compile(
    r"(?:\.{4,}\s*\d+|^\s*(?:table of contents|contents|mục lục)\b|error!\s*bookmark not defined)",
    re.I | re.M,
)
_LECTURE_INDEX_TAG_RE = re.compile(r"\(L\d{1,2}\)", re.I)
_SUBSTANTIVE_EXPLANATION_RE = re.compile(
    r"(?:\b(?:definition|algorithm|complexity|property|properties|operation|operations|invariant|"
    r"travers|insert|delete|search|sort|shortest|spanning|queue|stack|heap|balance|rotation|"
    r"định nghĩa|thuật toán|giải thuật|độ phức tạp|tính chất|thao tác|duyệt|chèn|xóa|tìm kiếm|cân bằng)\b|O\s*\()",
    re.I,
)
_SPECIALIZED_AUTOMATA_RE = re.compile(r"(?:suffix\s+automaton|ô\s*tô\s*mát\s+hậu\s*tố|automaton|finite\s+state)", re.I)


def _is_syllabus_or_heading_only(text: str) -> bool:
    """Reject lecture-schedule indexes (e.g., multiple '(L08)/(L09)' tags) or heading-only stubs."""
    stripped = re.sub(r"\s+", " ", text or "").strip()
    if len(stripped) < 20 or len(stripped.split()) < 4:
        return True
    lecture_tags = _LECTURE_INDEX_TAG_RE.findall(stripped)
    if len(lecture_tags) >= 2 and len(stripped) < 420:
        return True
    if len(lecture_tags) == 1 and len(stripped.split()) <= 8:
        return True
    return False


_WATERMARK_NOISE_RE = re.compile(r"(?:lOMoARcPSD\|\d+|Scan to open on Studeersnel|Downloaded by\s+\w+)", re.I)
_TRIE_TEXT_RE = re.compile(r"\b(?:trie|retrieval|ký tự của xâu|xâu ký tự)\b", re.I)
_BINARY_TRAVERSAL_RE = re.compile(
    r"\b(?:pre-?order|in-?order|post-?order|level-?order|duyệt trước|duyệt giữa|duyệt sau|nlr|lnr|lrn)\b",
    re.I,
)


def _score_passage_for_concept(item: dict, title: str) -> int:
    """Rank candidate passages by direct concept-evidence alignment (Phase B2)."""
    text = str(item.get("text") or "")
    section = str(item.get("section") or "")
    first_line = text.strip().partition("\n")[0]
    score = 0
    if _heading(section) == title or _heading(first_line) == title:
        score += 4
    concept_pat = _CONCEPTS.get(title)
    if concept_pat:
        pat_re = re.compile(rf"\b(?:{concept_pat})\b", re.I)
        if pat_re.search(section) or pat_re.search(first_line):
            score += 3
        hits = len(pat_re.findall(text))
        if hits >= 2:
            score += 2
        elif hits == 0:
            score -= 3
    if _SUBSTANTIVE_EXPLANATION_RE.search(text):
        score += 2
    if len(text.strip()) >= 120:
        score += 1
    if _LECTURE_INDEX_TAG_RE.search(text) and len(text.strip()) < 300:
        score -= 3
    if _WATERMARK_NOISE_RE.search(text):
        score -= 2
    # Prevent Trie string-matching passages from misgrounding Binary Tree Traversal
    if title == "Tree Traversal" and _TRIE_TEXT_RE.search(text) and not _BINARY_TRAVERSAL_RE.search(text):
        score -= 6
    # Penalize unrelated specialized automata passages when grounding general graph/tree concepts
    if _SPECIALIZED_AUTOMATA_RE.search(text) and not _SPECIALIZED_AUTOMATA_RE.search(title):
        score -= 6
    return score
_CODE_OR_FRAGMENT = re.compile(
    r"(?://|#pragma|->|::|==|!=|<=|>=|[\[\]{}=<>]|"
    r"\b(?:int|void|char|bool|float|double|vector|def|return|if|for|while|else|import|include)\s+[A-Za-z_]\w*\s*[(\[<]|"
    r"\b(?:int|void|char|bool|float|double|vector|def|return|if|for|while|else|import|include)\s*[(\[<]|"
    r"\b[a-z_]\w*\([A-Za-z_]\w*(?:,\s*[A-Za-z_]\w*)*\)|"
    r"\b[A-Za-z]\s*\([^)]*\)|,\s*$|[–-]\s*$|\(\s*$)"
)
_SENTENCE = re.compile(
    r"[.!?;]|\b(?:this|we|you|is|are|was|were|can|will|has|have|uses?|represents?|"
    r"works?|requires?|allows?|stores?|finds?|returns?|includes?|supports?|visits?|"
    r"organizes?|contains?|describes?|explains?|là|có thể|được|cần|lưu|với mọi|ta có|xét bài toán)\b", re.I
)
_BASIC = re.compile(r"\b(?:fundamentals|basics|introduction|cơ bản|nhập môn)\b", re.I)
_ADVANCED = re.compile(r"\b(?:advanced|optimization|nâng cao|tối ưu)\b", re.I)
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
_PASSAGE_CHARS = 700
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    sources: tuple[int, ...]


def _heading(raw):
    cleaned = raw.strip().lstrip("#").strip()
    title = _HEADING_PREFIX.sub("", cleaned).rstrip(":").strip()
    words = normalized_text(title)
    if not words or words in _PLACEHOLDERS or len(title) > 85 or len(words.split()) > 10:
        return None
    if _OCR_CORRUPTED_HEADING.search(title) or title.count("(") != title.count(")"):
        return None
    if _SENTENCE.search(title) or _BOILERPLATE_HEADING.match(title) or _CODE_OR_FRAGMENT.search(title):
        return None
    # Check canonical concept match first (guard B+ Tree against colliding with B-Tree after punctuation stripping)
    for name, pattern in _CONCEPTS.items():
        if name == "B-Tree" and "+" in title:
            continue
        if words == normalized_text(name) or not re.sub(rf"\b(?:{pattern})\b", "", words).strip():
            return name
    # Collapse bilingual/parenthetical wrapper headings (e.g. "Phương pháp DFS (Depth-first search)",
    # "Đồ thị có hướng (directed graph hoặc digraph)", "Trees & Binary Search Trees (BST)") to canonical concept
    # while preserving descriptive subtopic headings like "Các thao tác cơ bản trên stack".
    has_wrapper = ("(" in title and ")" in title) or "&" in title or title.lower().startswith("phương pháp ")
    mentions = list(dict.fromkeys(_concept_mentions(title)))
    if has_wrapper and title[0].isupper():
        if len(mentions) == 1 and mentions[0] not in {"Tree Fundamentals", "Đồ thị"}:
            return mentions[0]
        if len(mentions) == 2 and "Tree Fundamentals" in mentions:
            return next(m for m in mentions if m != "Tree Fundamentals")
        if len(mentions) == 2 and "Đồ thị" in mentions:
            return next(m for m in mentions if m != "Đồ thị")
    # Reject broken mid-word/mid-sentence PDF cuts starting with lowercase or pure digits / tiny fragments
    if not title[0].isupper() or len(words) < 4 or words.isdigit():
        return None
    if "," in title and not re.search(r"\b(?:and|và|&)\b", title, re.I):
        return None
    return title


def filter_meaningful_uncovered_topics(uncovered: list[str]) -> list[str]:
    """Filter raw uncovered headings down to clean, deduplicated DSA learning concepts."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in uncovered or []:
        h = _heading(str(raw))
        if not h:
            continue
        key = _canonical_topic_key(h)
        if key not in seen:
            seen.add(key)
            cleaned.append(h)
    return cleaned


def _concept_mentions(text):
    text = normalized_text(text)
    matches = sorted((found.start(), -len(found[0]), name)
                     for name, pattern in _CONCEPTS.items()
                     for found in re.finditer(rf"\b(?:{pattern})\b", text))
    # A generic term inside a more specific alias is not a second concept.
    end = -1
    for start, length, name in matches:
        if start >= end:
            yield name
            end = start - length


def _titles(item, topic, matches):
    titles = []
    first_line, boundary, _ = item["text"].strip().partition("\n")
    for raw in (item.get("section") or "", first_line if boundary else ""):
        title = _heading(raw)
        if not title:
            continue
        mentioned = list(_concept_mentions(title))
        # Allow legitimate free-form subtopic headings (no off-topic _CONCEPTS) or on-topic headings
        if (not mentioned and title not in _CONCEPTS) or matches(title):
            titles.append(title)
            break
    for sentence in _SENTENCE_BREAK.split(item["text"]):
        concept = next(_concept_mentions(sentence), None)
        if concept and matches(concept):
            titles.append(concept)
    if not titles and (fallback := _heading(topic)):
        titles.append(fallback)
    return list(dict.fromkeys(titles))


def pedagogical_tier(title: str) -> int:
    """Return pedagogical difficulty tier (0=foundational .. 4=advanced/specialized)."""
    if title in _PEDAGOGICAL_TIER:
        return _PEDAGOGICAL_TIER[title]
    if _BASIC.search(title):
        return 0
    if _ADVANCED.search(title) or re.search(r"\b(?:weighted|treap|splay|fibonacci|amortized|persistent)\b", title, re.I):
        return 4
    mentioned = list(_concept_mentions(title))
    if mentioned:
        return max(_PEDAGOGICAL_TIER.get(m, 2) for m in mentioned)
    return 3


def explicit_goal_subtopics(topic: str) -> tuple[str, ...]:
    """Extract explicitly requested canonical subtopics from a compound user goal (e.g. 'BST, AVL, Heap')."""
    mentions = list(dict.fromkeys(_concept_mentions(topic)))
    # Single broad word (e.g. 'Tree' or 'BFS') is handled directly; compound goals enumerate >=2 subtopics.
    return tuple(mentions) if len(mentions) >= 2 else ()


def priority_subtopics_for_goal(topic: str) -> tuple[str, ...]:
    """Return prioritized subtopics that MUST NOT be pruned before ROADMAP_MAX_TOPICS cutoff."""
    explicit = list(dict.fromkeys(_concept_mentions(topic)))
    ordered_priority: list[str] = list(explicit)
    for name in explicit:
        for core in _FAMILY_CORE_SUBTOPICS.get(name, ()):
            if core not in ordered_priority:
                ordered_priority.append(core)
    if re.search(r"\b(?:sort|sorting|sắp xếp)\b", topic, re.I):
        for core in _FAMILY_CORE_SUBTOPICS["Sorting"]:
            if core not in ordered_priority:
                ordered_priority.append(core)
    return tuple(ordered_priority)


def _canonical_topic_key(title: str) -> str:
    """Normalize singular/plural and canonical variants to prevent duplicate topics (e.g. Fibonacci Heap(s))."""
    norm = normalized_text(title)
    if norm.endswith("s") and len(norm) > 4 and not norm.endswith(("ss", "bfs", "dfs", "us", "is")):
        return norm[:-1]
    return norm


def build_curriculum(evidence, topic):
    matches = roadmap_topic_filter(topic)
    is_pure_graph_goal = bool(re.search(r"\b(?:graph|đồ thị)\b", topic or "", re.I)) and not bool(
        re.search(r"\b(?:fibonacci|heap)\b", topic or "", re.I)
    )
    grouped = defaultdict(list)
    titles, seen = {}, set()
    for item in evidence:
        raw_text = item.get("text") or ""
        section = item.get("section") or ""
        if _TOC_CHUNK.search(raw_text) or (section and re.search(r"\b(?:table of contents|contents|mục lục)\b", section, re.I)):
            continue
        if _is_syllabus_or_heading_only(raw_text):
            continue
        if not matches(raw_text):
            continue
        fingerprint = normalized_text(raw_text)
        if not fingerprint or fingerprint in seen:
            continue
        seen.add(fingerprint)
        for title in _titles(item, topic, matches):
            if is_pure_graph_goal and re.search(r"\bfibonacci\b", title, re.I):
                continue
            key = _canonical_topic_key(title)
            titles.setdefault(key, title)
            grouped[key].append((fingerprint, item))
    catalog, passages, labels = [], [], {}
    for key, raw_items in grouped.items():
        concept_title = titles[key]
        ranked = sorted(
            raw_items,
            key=lambda pair: _score_passage_for_concept(pair[1], concept_title),
            reverse=True,
        )
        # Drop passages with strongly negative concept alignment (e.g., Suffix Automaton for Directed Graph)
        aligned = [pair for pair in ranked if _score_passage_for_concept(pair[1], concept_title) >= 0]
        chosen_items = (aligned or ranked)[:2]
        if not aligned and _SPECIALIZED_AUTOMATA_RE.search(str(chosen_items[0][1].get("text") or "")):
            continue
        sources = []
        for fingerprint, item in chosen_items:
            if fingerprint not in labels:
                passages.append({**item, "text": item["text"][:_PASSAGE_CHARS]})
                labels[fingerprint] = len(passages)
            sources.append(labels[fingerprint])
        catalog.append(Topic(f"T{len(catalog) + 1}", concept_title, tuple(sources)))
    logger.info("roadmap catalog input=%d topics=%d passages=%d", len(evidence), len(catalog), len(passages))
    return catalog, passages


def _matching_topics(text):
    return set(_concept_mentions(text))


def curriculum_dependencies(catalog, passages):
    """Infer edges only when a related foundation is present in this material."""
    tags = {topic.id: ({topic.title} if topic.title in _CONCEPTS else _matching_topics(topic.title))
            for topic in catalog}
    by_tag = defaultdict(list)
    graph = {topic.id: [] for topic in catalog}
    for topic_id, names in tags.items():
        for name in sorted(names):
            by_tag[name].append(topic_id)
    # Prefer exact canonical-title node first for each tag
    title_by_id = {topic.id: topic.title for topic in catalog}
    for name, ids in by_tag.items():
        ids.sort(key=lambda tid: (title_by_id[tid] != name, tid))

    def reaches(start, target):
        pending, seen = [start], set()
        while pending:
            parent = pending.pop()
            if parent == target:
                return True
            if parent not in seen:
                seen.add(parent)
                pending.extend(graph[parent])
        return False

    tier_by_id = {topic.id: pedagogical_tier(topic.title) for topic in catalog}

    def can_depend(child_id: str, parent_id: str) -> bool:
        if child_id == parent_id or parent_id in graph[child_id]:
            return False
        # Explicit pedagogical anti-dependency guard (e.g. Heap must NEVER depend on BST)
        child_tags = tags.get(child_id, set())
        parent_tags = tags.get(parent_id, set())
        for ctag in child_tags:
            if parent_tags & _FORBIDDEN_PREREQS.get(ctag, frozenset()):
                return False
        # Pedagogical invariant: an advanced/specialized topic NEVER precedes a foundational topic (RM_02 fix)
        if tier_by_id[parent_id] > tier_by_id[child_id]:
            return False
        return not reaches(parent_id, child_id)

    for topic in catalog:
        text = " ".join(passages[label - 1]["text"] for label in topic.sources)
        relevant_sentences = []
        for sentence in _SENTENCE_BREAK.split(text):
            subject = next(_concept_mentions(sentence), None)
            if subject == topic.title or subject not in by_tag:
                relevant_sentences.append(sentence)
        references = [
            match.group(1)
            for sentence in relevant_sentences
            for clause in _CLAUSE_BREAK.split(sentence)
            for match in _DEPENDENCY.finditer(clause)
            if not _NEGATION.search(clause[max(0, match.start() - 32):match.start()])
        ]
        explicit = set().union(*(_matching_topics(part) for part in references)) - tags[topic.id]
        # Free-form chapter titles can be prerequisites too.
        direct = {other.id for other in catalog if other.id != topic.id and any(
            f" {normalized_text(other.title)} " in f" {normalized_text(part)} " for part in references
        )}
        # Include canonical foundations whenever that foundation is genuinely taught in the catalog
        related = {parent for tag in tags[topic.id] for parent in FOUNDATIONS.get(tag, ()) if parent in by_tag} - tags[topic.id]
        for name in sorted(explicit | related):
            parent = next((candidate for candidate in by_tag[name] if can_depend(topic.id, candidate)), None)
            if parent:
                graph[topic.id].append(parent)
        for parent in sorted(direct):
            if can_depend(topic.id, parent):
                graph[topic.id].append(parent)
    return graph


def validate_prerequisite_dag(graph: dict[str, list[str]]) -> tuple[bool, list[str]]:
    """Detect prerequisite cycles via 3-color DFS; returns (is_dag, cycle_nodes)."""
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    cycle_nodes: list[str] = []

    def dfs(node: str) -> bool:
        state[node] = 1
        for dep in graph.get(node, ()):
            if dep not in graph:
                continue
            st = state.get(dep, 0)
            if st == 1:
                cycle_nodes.append(dep)
                return False
            if st == 0 and not dfs(dep):
                return False
        state[node] = 2
        return True

    for nid in graph:
        if state.get(nid, 0) == 0:
            if not dfs(nid):
                return False, cycle_nodes
    return True, []


def order_topics(catalog, graph):
    """Topologically sort topics with foundational-first tier priority and defensive cycle breaking."""
    pending = sorted(
        catalog,
        key=lambda topic: (
            pedagogical_tier(topic.title),
            bool(_ADVANCED.search(topic.title)) - bool(_BASIC.search(topic.title)),
        ),
    )
    completed, order = set(), []
    while pending:
        ready = next((candidate for candidate in pending if set(graph.get(candidate.id, ())) <= completed), None)
        if ready is None:
            # Defensive break in case a caller passed an externally constructed cyclic graph
            logger.warning("roadmap order_topics detected cycle; breaking deterministically at %s", pending[0].id)
            ready = pending[0]
        pending.remove(ready)
        completed.add(ready.id)
        order.append(ready)
    return order


def select_roadmap_topics(ordered, graph, topic: str | None = None, *, max_topics: int | None = None):
    """Prioritize exact canonical goal subtopics and their prerequisites before applying ROADMAP_MAX_TOPICS cutoff."""
    cap = max_topics if max_topics is not None else settings.ROADMAP_MAX_TOPICS
    if not topic:
        return list(ordered[:cap])
    canonical_in_ordered = [t for t in ordered if t.title in _CONCEPTS]
    if len(ordered) <= cap and len(canonical_in_ordered) < 6:
        return list(ordered[:cap])
    priority_names = set(priority_subtopics_for_goal(topic))
    by_id = {t.id: t for t in ordered}
    selected_ids: set[str] = set()

    def include_with_ancestors(tid: str) -> None:
        stack = [tid]
        while stack:
            cur = stack.pop()
            if cur in selected_ids or cur not in by_id:
                continue
            selected_ids.add(cur)
            for dep in graph.get(cur, ()):
                if dep not in selected_ids:
                    stack.append(dep)

    # Priority 0: Exact canonical goal subtopics + their prerequisite ancestors
    for entry in ordered:
        if entry.title in priority_names:
            include_with_ancestors(entry.id)

    # Priority 1: Remaining canonical DSA concepts (with their prerequisite ancestors)
    ranked_canonical = sorted(
        (t for t in canonical_in_ordered if t.id not in selected_ids),
        key=lambda t: pedagogical_tier(t.title),
    )
    for entry in ranked_canonical:
        if len(selected_ids) >= cap:
            break
        include_with_ancestors(entry.id)
    # Priority 2: Free-form headings ONLY when canonical concepts are scarce (< min(6, cap)),
    # preventing granular slide fragments (e.g. "Tạo một cây rỗng") from diluting concept-driven roadmaps.
    if len(selected_ids) < min(6, cap):
        ranked_freeform = sorted(
            (t for t in ordered if t.id not in selected_ids and t.title not in _CONCEPTS),
            key=lambda t: pedagogical_tier(t.title),
        )
        for entry in ranked_freeform:
            if len(selected_ids) >= min(6, cap):
                break
            selected_ids.add(entry.id)
    # Preserve strict topological order; if must_keep itself exceeds cap, prioritize priority_names first
    chosen = [entry for entry in ordered if entry.id in selected_ids]
    if len(chosen) > cap:
        chosen = sorted(chosen, key=lambda t: (t.title not in priority_names, ordered.index(t)))[:cap]
        chosen.sort(key=ordered.index)
    return chosen


def roadmap_batches(ordered, passages, *, graph=None, topic: str | None = None):
    """Batch roadmap topics so each draft/review call fits comfortably inside the TPM quota."""
    max_batch_topics = 4
    budget = min(settings.ROADMAP_SOURCE_BUDGET, 6500)
    chosen = select_roadmap_topics(ordered, graph or {}, topic)
    batch, batch_labels, cost = [], set(), 0
    for topic_entry in chosen:
        new_labels = [label for label in topic_entry.sources if label not in batch_labels]
        size = sum(len(passages[label - 1]["text"].encode("utf-8")) + 200 for label in new_labels)
        if batch and (len(batch) >= max_batch_topics or cost + size > budget):
            yield batch
            batch, batch_labels, cost = [], set(), 0
            new_labels = list(topic_entry.sources)
            size = sum(len(passages[label - 1]["text"].encode("utf-8")) + 200 for label in new_labels)
        batch.append(topic_entry)
        batch_labels.update(new_labels)
        cost += size
    if batch:
        yield batch
