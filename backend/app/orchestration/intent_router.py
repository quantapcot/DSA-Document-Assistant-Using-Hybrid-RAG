"""Lightweight query planning for scoped Chat retrieval."""
from dataclasses import dataclass
import re
import unicodedata

MAX_CHAT_RETRIEVALS = 4

# Domain aliases expand known terms. Syntax and the free-form fallback also
# work for concepts outside this vocabulary.
_ALIASES = (
    ("Graph traversal", "duyệt đồ thị", "duyệt đồthị", "graph traversals", "traversing a graph", "traversing graphs"),
    ("Graph", "đồ thị", "đồthị", "graphs", "graph theory", "lý thuyết đồ thị"),
    ("BFS", "breadth first search", "duyệt theo chiều rộng", "tìm kiếm theo chiều rộng"),
    ("DFS", "depth first search", "duyệt theo chiều sâu", "tìm kiếm theo chiều sâu"),
    ("Binary Search Tree", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân", "BST", "binary search trees"),
    ("Quick Sort", "quicksort", "sắp xếp nhanh"),
    ("Merge Sort", "mergesort", "sắp xếp trộn", "sắp xếp hòa nhập"),
    ("AVL", "cây AVL", "AVL tree", "AVL trees"),
    ("Sorting", "sắp xếp", "sorting algorithms", "thuật toán sắp xếp"),
    ("Dynamic Array", "dynamic arrays", "mảng động"),
    ("Array", "arrays", "mảng"),
    ("Doubly Linked List", "doubly linked lists", "danh sách liên kết đôi", "danh sách liên kết kép"),
    ("Singly Linked List", "singly linked lists", "danh sách liên kết đơn"),
    ("Linked List", "linked lists", "danh sách liên kết", "danh sách móc nối"),
    ("Deque", "deques", "double ended queue", "double ended queues", "hàng đợi hai đầu"),
    ("Priority Queue", "priority queues", "hàng đợi ưu tiên"),
    ("Queue", "queues", "hàng đợi", "FIFO"),
    ("Stack", "stacks", "ngăn xếp", "LIFO"),
    ("Binary Tree", "binary trees", "cây nhị phân"),
    ("red black tree", "red black trees", "cây đỏ đen"),
    ("splay tree", "splay trees"),
    ("2-3 Tree", "2 3 trees", "cây tìm kiếm 2 3"),
    ("Tree", "trees", "cây", "tree fundamentals", "cấu trúc cây"),
    ("Heap", "heaps", "min heap", "max heap", "cấu trúc đống"),
    ("Binary Search", "binary search algorithm", "tìm kiếm nhị phân"),
    ("Linear Search", "sequential search", "tìm kiếm tuyến tính", "tìm kiếm tuần tự"),
    ("Searching", "searching algorithms", "search algorithms", "tìm kiếm"),
    ("Insertion Sort", "insertionsort", "sắp xếp chèn"),
    ("Selection Sort", "selectionsort", "sắp xếp chọn"),
    ("Bubble Sort", "bubblesort", "sắp xếp nổi bọt"),
    ("Heap Sort", "heapsort", "sắp xếp vun đống"),
    ("Counting Sort", "countingsort", "sắp xếp đếm"),
    ("Radix Sort", "radixsort", "sắp xếp cơ số"),
    ("Dijkstra", "Djikstra"),
    ("Bellman Ford", "bellman ford algorithm"),
    ("Shortest Path", "shortest paths", "đường đi ngắn nhất"),
    ("Hash Table", "hash tables", "hashing", "bảng băm", "băm kép", "double hashing", "universal hashing"),
    ("Linear Probing", "dò tuyến tính"),
    ("Quadratic Probing", "dò bậc hai"),
    ("Complexity", "time complexity", "space complexity", "độ phức tạp", "độ phức tạp không gian", "độ phức tạp thời gian"),
    ("Big O", "big oh"), ("Big Omega",), ("Big Theta",),
    ("Recursion", "recursive", "đệ quy"),
    ("Dynamic Programming", "quy hoạch động"),
    ("Divide and Conquer", "chia để trị"),
    ("Greedy", "greedy algorithms", "tham lam"),
    ("Algorithm Design", "algorithm design techniques", "kỹ thuật thiết kế thuật toán"),
    ("Convex Hull Trick", "bao lồi"),
    ("Longest Common Subsequence", "LCS", "dãy con chung dài nhất"),
    ("Longest Increasing Subsequence", "LIS", "dãy con tăng dài nhất"),
    ("Minimum Spanning Tree", "MST", "cây khung nhỏ nhất", "cây bao trùm nhỏ nhất", "spanning tree"),
    ("Kruskal", "kruskal algorithm", "thuật toán kruskal"),
    ("Prim", "prim algorithm", "thuật toán prim"),
    ("Floyd Warshall", "floyd warshall algorithm", "thuật toán floyd warshall"),
    ("Topological Sort", "topological sorting", "sắp xếp topo", "sắp xếp tô pô"),
    ("Trie", "tries", "prefix tree", "cây tiền tố"),
    ("Segment Tree", "cây phân đoạn"),
    ("Fenwick Tree", "binary indexed tree"),
    ("Skip List", "skip lists"),
    ("B Tree", "B-Tree", "B+ Tree", "cây B"),
    ("Backtracking", "quay lui"),
    ("Branch and Bound", "nhánh cận"),
    ("Chaining", "separate chaining", "nối kết"),
    ("Open Addressing", "địa chỉ mở"),
    ("Amortized Analysis", "phân tích khấu hao"),
    ("A* Search", "a star search", "a star", "thuật toán a star", "tìm kiếm a star"),
    (
        "Disjoint Set",
        "disjoint sets",
        "disjoint set union",
        "disjoint-set union",
        "disjoint-set-union",
        "DSU",
        "union find",
        "union-find",
        "tập hợp không giao nhau",
        "tập không giao nhau",
        "tập hợp rời nhau",
        "hệ thống các tập không giao nhau",
    ),
    ("Pseudopolynomial Time", "pseudopolynomial", "pseudo-polynomial", "thời gian giả đa thức"),
    ("Subset Sum", "bài toán tổng tập con"),
)
_COMPARISON = re.compile(
    r"^(?:please\s+|hãy\s+)?(?:so sánh|phân biệt|compare|khác nhau giữa|"
    r"(?:what is the )?difference between|what are the differences between)\s+", re.I,
)
_STRONG_SEPARATORS = re.compile(r"\s+(?:với|with|vs\.?|versus)\s+|\s*[;,]\s*", re.I)
_WEAK_SEPARATORS = re.compile(r"\s+(?:và|and)\s+", re.I)
_VERSUS = re.compile(r"\s+(?:vs\.?|versus)\s+", re.I)
_COMPARISON_FACET = re.compile(r"\s+(?:về|xét theo|in terms of|with respect to)\s+", re.I)
_COMPARISON_CONTEXT = re.compile(r"\s+(?:for|cho|trong bài toán)\s+", re.I)
_OVERVIEW = re.compile(
    r"^(?:các\s+)?(?:tổng quan(?: về)?|liệt kê|phân loại|phương pháp|các loại|loại|overview of|list|types of|methods of)\s+", re.I,
)
_EXPLANATION = re.compile(
    r"^(?:hãy\s+)?(?:giải thích|trình bày|phân tích|nguyên lý(?: của)?|cách hoạt động(?: của)?|"
    r"ví dụ(?: về)?|explain|how does|examples? of|what is)\s+", re.I,
)
_COMPLEXITY = re.compile(r"^(?:độ phức tạp(?: (?:thời gian|không gian))?(?: của)?|(?:(?:auxiliary )?(?:time|space) )?complexity of)\s+", re.I)
_SUBJECT_PREFIX = re.compile(
    r"^(?:how\s+(?:does\s+|do\s+|a\s+|an\s+|the\s+)?|(?:thuật toán|cấu trúc dữ liệu|data structure|algorithm|an?|the)\s+)", re.I
)
_DEFINITION_END = re.compile(r"\s+(?:là gì|hoạt động(?: như thế nào| ra sao)?|works?(?:\s+for\s+.+)?|work)$", re.I)
_COMPARISON_END = re.compile(r"\s+(?:khác nhau(?: như thế nào)?|are different)$", re.I)


@dataclass(frozen=True)
class SearchTarget:
    name: str
    query: str
    aliases: tuple[str, ...]
    alternate: str | None = None


@dataclass(frozen=True)
class ChatQueryPlan:
    query: str
    intent: str
    targets: tuple[SearchTarget, ...]
    followups: tuple[SearchTarget, ...] = ()
    unsearched: tuple[str, ...] = ()
    complexity: bool = False
    complexity_facet: str | None = None


def _complexity_request(bare: str) -> tuple[bool, str | None]:
    norm = match_text(bare)
    has_time = bool(re.search(
        r"\b(?:time complexity|running time|thoi gian chay|do phuc tap thoi gian|thoi gian va khong gian)\b", norm
    ))
    has_space = bool(re.search(
        r"\b(?:space complexity|auxiliary space|auxiliary memory|do phuc tap khong gian|khong gian phu|bo nho phu|thoi gian va khong gian)\b", norm
    ))
    requested = has_time or has_space or bool(re.search(r"\b(?:complexity|do phuc tap)\b", norm))
    facet = "both" if (has_time and has_space) else "time" if has_time else "space" if has_space else None
    return requested, facet


def _fold_keep_underscore(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("đ", "d").replace("\u00ad", "")
    text = re.sub(r"\ba\*(?!\w)", "a star", text)
    text = re.sub(r"\bb\+(?!\w)", "b plus", text)
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


def match_text(text: str) -> str:
    # Match accents and layout variants without changing documents or index terms.
    text = _fold_keep_underscore(text)
    return " ".join(re.findall(r"[^\W_]+", text))


_ALIAS_BY_TERM = {match_text(alias): aliases for aliases in _ALIASES for alias in aliases}
_GENERIC_TARGETS = {"Tree", "Graph", "Sorting", "Searching", "Array", "Linked List", "Queue", "Stack", "Complexity"}
# Two pre-compiled regexes (specific first, then generic) preserve exact specific-over-generic priority at C speed (State 6.8.6)
_ROUTER_SPECIFIC_RE = re.compile(
    r"\b(?:" + "|".join(
        re.escape(alias)
        for alias in sorted(
            (a for a in _ALIAS_BY_TERM if _ALIAS_BY_TERM[a][0] not in _GENERIC_TARGETS),
            key=lambda a: (-len(a), a),
        )
    ) + r")\b"
)
_ROUTER_GENERIC_RE = re.compile(
    r"\b(?:" + "|".join(
        re.escape(alias)
        for alias in sorted(
            (a for a in _ALIAS_BY_TERM if _ALIAS_BY_TERM[a][0] in _GENERIC_TARGETS),
            key=lambda a: (-len(a), a),
        )
    ) + r")\b"
)


_COMPOUND_HEADS = ("tree", "trees", "heap", "heaps", "sort", "search", "graph", "trie", "list", "array")
_COMPOUND_STOP_MODIFIERS = {
    "a", "an", "the", "of", "in", "on", "for", "to", "and", "or", "with", "using", "about", "what",
    "is", "are", "how", "does", "do", "why", "this", "that", "one", "two", "any", "all", "new",
    "data", "structure", "structures", "algorithm", "algorithms", "type", "types", "cua", "va",
    "trong", "la", "mot", "cac", "nhung", "dung", "xay", "xay dung", "su dung", "cho", "ve",
    "tuyen tinh", "linear", "time", "space", "fast", "best", "worst", "average",
}
_NAMED_ALGO_VI = re.compile(r"\b(?:[Tt]huật toán|[Gg]iải thuật)\s+([A-ZÀ-Ỹ][A-Za-zÀ-ỹ0-9*+-]{2,})(?:\s+([A-ZÀ-Ỹ][A-Za-zÀ-ỹ0-9*+-]{2,}))?")
_NAMED_ALGO_EN = re.compile(r"\b([A-Z][a-zA-Z0-9*+-]{2,})(?:'s)?\s+algorithm\b")
_COMPOUND_PHRASE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9+-]{2,})\s+(tree|trees|heap|heaps|sort|search|graph|trie)\b", re.I
)


def _unregistered_specific_targets(text: str, *, has_specific_known: bool = False) -> tuple[SearchTarget, ...]:
    """Detect specific named algorithms or compound structures absent from _ALIASES.

    Prevents generic aliases like 'Tree' from swallowing specific unindexed entities
    such as 'Suffix Tree' or 'Ukkonen', ensuring answerability is verified before generation.
    """
    norm_full = match_text(text)
    found: dict[str, SearchTarget] = {}
    for m in _COMPOUND_PHRASE.finditer(text):
        mod, head = m.group(1), m.group(2)
        mod_norm = match_text(mod)
        phrase = f"{mod} {head}"
        phrase_norm = match_text(phrase)
        if not mod_norm or mod_norm in _COMPOUND_STOP_MODIFIERS:
            continue
        if phrase_norm in _ALIAS_BY_TERM or mod_norm in _ALIAS_BY_TERM:
            continue
        # Skip if this phrase is part of a longer known alias (e.g., "black tree" inside "red black tree")
        if any(
            phrase_norm in known and re.search(rf"\b{re.escape(known)}\b", norm_full)
            for known in _ALIAS_BY_TERM
            if len(known) > len(phrase_norm)
        ):
            continue
        # When a specific known concept is already present (e.g., "Trie"), ignore lowercase descriptive phrases
        if has_specific_known and not mod[0].isupper():
            continue
        singular = phrase_norm[:-1] if phrase_norm.endswith("s") else phrase_norm
        aliases = tuple(dict.fromkeys((phrase_norm, singular)))
        found.setdefault(singular, SearchTarget(phrase, phrase, aliases))

    for pat in (_NAMED_ALGO_VI, _NAMED_ALGO_EN):
        for m in pat.finditer(text):
            name = m.group(1)
            norm = match_text(name)
            if not norm or norm in _COMPOUND_STOP_MODIFIERS or norm in _ALIAS_BY_TERM:
                continue
            if any(norm in t.aliases or any(norm in a.split() for a in t.aliases) for t in found.values()):
                continue
            found.setdefault(norm, SearchTarget(name, name, (norm,)))
    return tuple(found.values())


def concept_targets(text: str) -> tuple[SearchTarget, ...]:
    """Find boundary-delimited aliases, preferring the most specific span.

    Shared by study topic gates. Never use incidental query words as an OR gate.
    """
    normalized = match_text(text)
    selected = [(m.start(), m.end(), m.group(0)) for m in _ROUTER_SPECIFIC_RE.finditer(normalized)]
    for m in _ROUTER_GENERIC_RE.finditer(normalized):
        start, end = m.start(), m.end()
        if not any(start < o_end and end > o_start for o_start, o_end, _ in selected):
            selected.append((start, end, m.group(0)))

    has_specific_known = any(_ALIAS_BY_TERM[alias][0] not in _GENERIC_TARGETS for _, _, alias in selected)
    specific_unregistered = _unregistered_specific_targets(text, has_specific_known=has_specific_known)
    # Track generic heads shadowed by unregistered specific compounds (e.g., "Suffix Tree" shadows "Tree")
    shadowed_generics = set()
    head_to_generic = {
        "tree": "Tree", "trees": "Tree", "heap": "Heap", "heaps": "Heap",
        "sort": "Sorting", "search": "Searching", "graph": "Graph",
    }
    for st in specific_unregistered:
        parts = match_text(st.name).split()
        if len(parts) >= 2 and parts[-1] in head_to_generic:
            shadowed_generics.add(head_to_generic[parts[-1]])

    targets = {}
    for st in specific_unregistered:
        targets.setdefault(st.name, st)
    folded_us = _fold_keep_underscore(text)
    for _, _, alias in sorted(selected):
        # Guard against snake_case code-identifier false positives (e.g. `prim_root` must NEVER match `Prim`).
        if " " not in alias and not re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", folded_us):
            continue
        # Guard against Vietnamese diacritic collision: "đó thì" != "đồ thị" (Graph)
        if alias == "do thi" and re.search(r"\bđó\s+thì\b", text, re.I) and not re.search(r"\bđồ\s*thị\b|\bgraphs?\b", text, re.I):
            continue
        # Guard short ambiguous acronyms when lowercase in non-DSA prose
        if alias in {"dsu", "scc", "lca"} and not re.search(rf"(?<!\w){alias.upper()}(?!\w)", text):
            continue
        canonical = _ALIAS_BY_TERM[alias][0]
        if canonical in shadowed_generics:
            continue
        target = _target(canonical)
        targets.setdefault(target.name, target)
    return tuple(targets.values())


def _target(topic: str, *, search: str | None = None) -> SearchTarget:
    normalized = match_text(topic)
    equivalents = _ALIAS_BY_TERM.get(normalized)
    if equivalents is None:
        return SearchTarget(topic, search or topic, (normalized,))
    canonical, *variants = equivalents
    # Preserve acronyms and exact keywords on the quick path.
    alternate = " / ".join((canonical, *variants[:2]))
    return SearchTarget(canonical, search or canonical,
                        tuple(dict.fromkeys(map(match_text, equivalents))), alternate)


def _natural_target(subject: str) -> SearchTarget:
    exact = _target(subject)
    if exact.alternate:
        return exact
    concepts = concept_targets(subject)
    if len(concepts) == 1:
        return SearchTarget(concepts[0].name, subject, concepts[0].aliases, concepts[0].alternate)
    # A question can start with a named topic and continue with a qualifier.
    normalized = match_text(subject)
    starts = [alias for alias in _ALIAS_BY_TERM if normalized.startswith(f"{alias} ")]
    if starts:
        name = _ALIAS_BY_TERM[max(starts, key=len)][0]
        return _target(name, search=subject)
    return exact


def _comparison(query: str) -> ChatQueryPlan | None:
    prefix = _COMPARISON.match(query)
    if not prefix and not _VERSUS.search(query) and not _COMPARISON_END.search(query):
        return None
    text = query[prefix.end():] if prefix else query
    # Criteria can precede the compared entities in natural VI/EN questions.
    text = re.split(r"\b(?:giữa|between)\s+", text, maxsplit=1, flags=re.I)[-1]
    text = _COMPARISON_FACET.split(_COMPARISON_END.sub("", text), maxsplit=1)[0]
    context_clause = ""
    if ctx_parts := _COMPARISON_CONTEXT.split(text, maxsplit=1):
        if len(ctx_parts) == 2:
            head_concepts = tuple(t for t in concept_targets(ctx_parts[0]) if t.name != "Complexity")
            if len(head_concepts) >= 2:
                text, context_clause = ctx_parts[0], ctx_parts[1].strip()
    parts = _STRONG_SEPARATORS.split(text)
    if len(parts) == 1:
        parts = _WEAK_SEPARATORS.split(text)
    elif re.search(r"[;,]", text):
        # A final conjunction can follow a comma-delimited list.
        parts = [part for entry in parts for part in _WEAK_SEPARATORS.split(entry)]
    entities = {}
    known = tuple(t for t in concept_targets(text) if t.name != "Complexity")
    for part in parts:
        part = _SUBJECT_PREFIX.sub("", part.strip(' \t.,?!:;”"'))
        if part and match_text(part):
            found = concept_targets(part)
            if len(found) > 1 or (found and known):
                found = tuple(t for t in found if t.name != "Complexity") or found
            if not found and len(known) >= 2 and re.search(
                r"\b(?:memory|runtime|usage|stability|complexity|bo nho|do phuc tap|tinh on dinh)\b", match_text(part)
            ):
                continue
            for target in found or (_target(part),):
                if context_clause:
                    target = SearchTarget(target.name, f"{target.query} {context_clause}", target.aliases, target.alternate)
                entities.setdefault(match_text(target.name), target)
    if len(entities) < 2:
        return None
    targets = tuple(entities.values())
    return ChatQueryPlan(query, "comparison", targets[:MAX_CHAT_RETRIEVALS],
                         unsearched=tuple(target.name for target in targets[MAX_CHAT_RETRIEVALS:]))


def plan_chat_query(query: str) -> ChatQueryPlan:
    query = " ".join(unicodedata.normalize("NFC", query).split())
    bare = query.strip(" ?!.,")
    complexity_requested, complexity_facet = _complexity_request(bare)
    if plan := _comparison(bare):
        return ChatQueryPlan(query, plan.intent, plan.targets, unsearched=plan.unsearched,
                             complexity=complexity_requested, complexity_facet=complexity_facet)

    concepts = concept_targets(bare)
    # Complexity is usually a requested facet of the named algorithm.
    if len(concepts) > 1:
        concepts = tuple(target for target in concepts if target.name != "Complexity")
    if len(concepts) > 1:
        comparison = bool(re.search(r"\b(?:compare|comparison|differ|difference|versus|vs|so sanh|phan biet|khac)\b", match_text(bare)))
        targets = tuple(SearchTarget(t.name, f"{t.query} {bare}", t.aliases, t.alternate) for t in concepts)
        return ChatQueryPlan(query, "comparison" if comparison else "explanation",
                             targets[:MAX_CHAT_RETRIEVALS],
                             unsearched=tuple(t.name for t in targets[MAX_CHAT_RETRIEVALS:]),
                             complexity=complexity_requested, complexity_facet=complexity_facet)

    overview = _OVERVIEW.match(bare)
    explanation = _EXPLANATION.match(bare)
    complexity = _COMPLEXITY.match(bare)
    prefix = overview or explanation or complexity
    subject = _DEFINITION_END.sub("", bare[prefix.end():] if prefix else bare).strip() or bare
    target = _natural_target(_SUBJECT_PREFIX.sub("", subject))
    if len(concepts) == 1 and concepts[0].name != "Complexity" and (not target.alternate or target.name == "Complexity"):
        target = SearchTarget(concepts[0].name, bare, concepts[0].aliases, concepts[0].alternate)
    if complexity:
        if match_text(bare).startswith("do phuc tap"):
            suffix = {
                "time": "time complexity",
                "space": "space complexity",
                "both": "time space complexity",
                None: "complexity",
            }[complexity_facet]
            search = f"{target.name} {suffix}"
        else:
            search = bare
        return ChatQueryPlan(query, "explanation",
                             (SearchTarget(target.name, search, target.aliases, target.query),),
                             complexity=True, complexity_facet=complexity_facet)

    if target.name == "Graph traversal" and match_text(subject) in target.aliases:
        bfs, dfs = _target("BFS"), _target("DFS")
        traversal = SearchTarget(target.name, "phép duyệt đồthị graph traversal BFS DFS",
                                 target.aliases + bfs.aliases + dfs.aliases)
        return ChatQueryPlan(query, "overview", (traversal,), (bfs, dfs),
                             complexity=complexity_requested, complexity_facet=complexity_facet)
    if target.name == "Graph" and match_text(subject) in target.aliases:
        bfs, dfs = _target("BFS"), _target("DFS")
        related = SearchTarget("Graph traversal", "phép duyệt đồthị graph traversal BFS DFS",
                               _target("Graph traversal").aliases + bfs.aliases + dfs.aliases)
        search = "đồthị đồ thị graph đỉnh cạnh định nghĩa"
        if overview and "phuong phap" in match_text(overview[0]):
            search = "biểu diễn đồthị ma trận kề danh sách kề phép duyệt đồthị"
        main = SearchTarget(target.name, search, target.aliases, "định nghĩa đồthị đồthịG đỉnh cạnh")
        definition_only = (subject != bare and not overview and
                           ("la gi" in match_text(bare) or match_text(bare).startswith("what is ")))
        return ChatQueryPlan(query, "overview", (main,), () if definition_only else (related,),
                             complexity=complexity_requested, complexity_facet=complexity_facet)

    if overview or target.name == "Sorting":
        primary = SearchTarget(target.name, f"{target.query} definition types methods", target.aliases,
                               target.alternate)
        return ChatQueryPlan(query, "overview", (primary,),
                             complexity=complexity_requested, complexity_facet=complexity_facet)
    intent = "explanation" if explanation or subject != bare else "simple"
    if intent == "explanation":
        primary = SearchTarget(target.name, bare, target.aliases, target.alternate or target.query)
    else:
        primary = target
    return ChatQueryPlan(query, intent, (primary,),
                         complexity=complexity_requested, complexity_facet=complexity_facet)
