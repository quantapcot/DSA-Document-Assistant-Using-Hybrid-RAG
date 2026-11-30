"""Quiz topic-list policy, separate from retrieval evidence acceptance."""
import re

from app.orchestration.intent_router import concept_targets, match_text

# These groups describe one teaching unit, not a promise of available evidence.
_GROUPS = (
    {"Array", "Dynamic Array", "Linked List", "Singly Linked List", "Doubly Linked List"},
    {"Stack", "Queue", "Deque", "Priority Queue"},
    {"Tree", "Binary Tree", "Binary Search Tree", "AVL", "Heap", "red black tree", "splay tree", "2-3 Tree"},
    {"Graph", "Graph traversal", "BFS", "DFS", "Dijkstra", "Bellman Ford", "Shortest Path"},
    {"Searching", "Binary Search", "Linear Search", "Sorting", "Quick Sort", "Merge Sort", "Insertion Sort",
     "Selection Sort", "Bubble Sort", "Heap Sort", "Counting Sort", "Radix Sort"},
    {"Complexity", "Big O", "Big Omega", "Big Theta"},
    {"Hash Table", "Linear Probing", "Quadratic Probing"},
    {"Algorithm Design", "Recursion", "Dynamic Programming", "Divide and Conquer", "Greedy",
     "Convex Hull Trick", "Longest Common Subsequence", "Longest Increasing Subsequence"},
)
_CONNECTORS = {"and", "or", "va", "voi", "of", "the", "a", "an", "algorithms", "algorithm",
               "techniques", "fundamentals", "data", "structures", "thuat", "toan", "time", "space"}
_JOIN = re.compile(r"[,;&]|\b(?:and|và)\b", re.I)


def coherent_quiz_topic(topic: str) -> bool:
    """Keep free-form single topics; explicit lists must be wholly recognized.

    Every listed concept must share one group. Unknown list elements and empty
    comma/semicolon elements are rejected rather than silently ignored.
    """
    if not _JOIN.search(topic):
        return True
    parts = re.split(r"[,;]", topic)
    if any(not part.strip() for part in parts):
        return False
    concepts = concept_targets(topic)
    # A conjunction inside a single established alias (Divide and Conquer) is
    # valid; unsupported free-form compound inputs are conservatively rejected.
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
