"""Quiz topic-list policy, separate from retrieval evidence acceptance."""
import re

from app.orchestration.intent_router import concept_targets, match_text

# These groups describe one teaching unit, not a promise of available evidence.
_GROUPS = (
    {"Array", "Dynamic Array", "Linked List", "Singly Linked List", "Doubly Linked List", "Skip List"},
    {"Stack", "Queue", "Deque", "Priority Queue"},
    {"Tree", "Binary Tree", "Binary Search Tree", "AVL", "Heap", "red black tree", "splay tree", "2-3 Tree",
     "Trie", "Segment Tree", "Fenwick Tree", "B Tree"},
    {"Graph", "Graph traversal", "BFS", "DFS", "Dijkstra", "Bellman Ford", "Floyd Warshall",
     "Shortest Path", "Minimum Spanning Tree", "Kruskal", "Prim", "Topological Sort"},
    {"Searching", "Binary Search", "Linear Search", "Sorting", "Quick Sort", "Merge Sort", "Insertion Sort",
     "Selection Sort", "Bubble Sort", "Heap Sort", "Counting Sort", "Radix Sort"},
    {"Complexity", "Big O", "Big Omega", "Big Theta", "Amortized Analysis"},
    {"Hash Table", "Linear Probing", "Quadratic Probing", "Chaining", "Open Addressing"},
    {"Algorithm Design", "Recursion", "Dynamic Programming", "Divide and Conquer", "Greedy",
     "Backtracking", "Branch and Bound", "Convex Hull Trick",
     "Longest Common Subsequence", "Longest Increasing Subsequence"},
)
_CONNECTORS = {"and", "or", "va", "hoac", "voi", "of", "the", "a", "an", "algorithms", "algorithm",
               "techniques", "fundamentals", "data", "structures", "thuat", "toan", "time", "space",
               "thoi", "gian", "khong"}
# Treat +, /, comma, semicolon, &, and/or/và/hoặc as list joins, while preserving C++ tokens.
_JOIN = re.compile(r"[,;&/]|(?<!c)(?<!\+)\+(?!\+)|\b(?:and|or|và|hoặc)\b", re.I)
_PART_SPLIT = re.compile(r"[,;/]|(?<!c)(?<!\+)\+(?!\+)")


_EDGE_CONNECTOR = re.compile(
    r"^(?:[&,;/]|(?<!c)(?<!\+)\+(?!\+)|(?:and|or|và|hoặc)\b)|"
    r"(?:[&,;/]|(?<!c)(?<!\+)\+(?!\+)|\b(?:and|or|và|hoặc))$",
    re.I,
)


def coherent_quiz_topic(topic: str) -> bool:
    """Keep free-form single topics; explicit lists must be wholly recognized.

    Every listed concept must share one group. Unknown list elements and empty
    delimited elements (including trailing/leading '&', 'or', '/') are rejected.
    """
    stripped = topic.strip()
    if _EDGE_CONNECTOR.search(stripped):
        return False
    if not _JOIN.search(stripped):
        return True
    parts = _PART_SPLIT.split(stripped)
    if any(not part.strip() for part in parts):
        return False
    concepts = concept_targets(topic)
    # A conjunction inside a single established alias (Divide and Conquer) is
    # valid; unsupported free-form compound inputs (e.g. course-wide titles) are rejected.
    if not concepts:
        return False
    for part in parts:
        found = concept_targets(part)
        if not found:
            return False
        remainder = match_text(part)
        for alias in sorted({alias for target in found for alias in target.aliases}, key=len, reverse=True):
            remainder = re.sub(rf"\b{re.escape(alias)}\b", " ", remainder)
        if set(remainder.split()) - _CONNECTORS:
            return False
    names = {concept.name for concept in concepts}
    return any(names <= group for group in _GROUPS)
