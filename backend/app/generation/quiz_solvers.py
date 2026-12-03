"""Safe, pure-Python deterministic DSA solvers for quiz verification.

Explicitly supported problem formats only; NEVER executes arbitrary generated code.
"""
from __future__ import annotations

from collections import deque
import heapq
from typing import Any, Mapping, Sequence


def solve_linear_probing(keys: Sequence[int], table_size: int) -> list[int | None]:
    """Insert integer keys into a hash table of size `table_size` using h(k) = k mod M with linear probing."""
    if table_size <= 0 or len(keys) > table_size:
        raise ValueError("Invalid table_size or too many keys for linear probing.")
    table: list[int | None] = [None] * table_size
    for k in keys:
        idx = int(k) % table_size
        while table[idx] is not None:
            idx = (idx + 1) % table_size
        table[idx] = int(k)
    return table


def solve_bst_traversal(keys: Sequence[int], order: str = "inorder") -> list[int]:
    """Insert keys sequentially into a standard BST (duplicates ignored) and return requested traversal."""
    if order not in {"inorder", "preorder", "postorder"}:
        raise ValueError(f"Unsupported BST traversal order: {order}")

    class _Node:
        __slots__ = ("val", "left", "right")

        def __init__(self, val: int):
            self.val = val
            self.left: _Node | None = None
            self.right: _Node | None = None

    root: _Node | None = None
    for raw_k in keys:
        k = int(raw_k)
        if root is None:
            root = _Node(k)
            continue
        cur = root
        while True:
            if k < cur.val:
                if cur.left is None:
                    cur.left = _Node(k)
                    break
                cur = cur.left
            elif k > cur.val:
                if cur.right is None:
                    cur.right = _Node(k)
                    break
                cur = cur.right
            else:
                break

    out: list[int] = []

    def _walk(node: _Node | None) -> None:
        if node is None:
            return
        if order == "preorder":
            out.append(node.val)
        _walk(node.left)
        if order == "inorder":
            out.append(node.val)
        _walk(node.right)
        if order == "postorder":
            out.append(node.val)

    _walk(root)
    return out


def solve_min_heap_insert(keys: Sequence[int]) -> list[int]:
    """Return the array representation of a binary min-heap after sequential insertions."""
    heap: list[int] = []
    for k in keys:
        heapq.heappush(heap, int(k))
    return heap


def solve_bfs_order(adj: Mapping[str, Sequence[str]], start: str) -> list[str]:
    """Deterministic BFS traversal order (neighbors visited in sorted order)."""
    if start not in adj:
        raise ValueError(f"Start vertex {start!r} not in adjacency list.")
    visited = {start}
    q = deque([start])
    order: list[str] = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in sorted(adj.get(u, ())):
            if v not in visited:
                visited.add(v)
                q.append(v)
    return order


def solve_dfs_order(adj: Mapping[str, Sequence[str]], start: str) -> list[str]:
    """Deterministic recursive DFS traversal order (neighbors visited in sorted order)."""
    if start not in adj:
        raise ValueError(f"Start vertex {start!r} not in adjacency list.")
    visited: set[str] = set()
    order: list[str] = []

    def _dfs(u: str) -> None:
        visited.add(u)
        order.append(u)
        for v in sorted(adj.get(u, ())):
            if v not in visited:
                _dfs(v)

    _dfs(start)
    return order


_CANONICAL_COMPLEXITY: dict[tuple[str, str], str] = {
    ("binary_search", "worst_time"): "O(log n)",
    ("merge_sort", "worst_time"): "O(n log n)",
    ("merge_sort", "space"): "O(n)",
    ("quick_sort", "average_time"): "O(n log n)",
    ("quick_sort", "worst_time"): "O(n^2)",
    ("heap_sort", "worst_time"): "O(n log n)",
    ("heap_sort", "space"): "O(1)",
    ("bfs", "time"): "O(V + E)",
    ("dfs", "time"): "O(V + E)",
    ("avl_search", "worst_time"): "O(log n)",
}


def verify_complexity_fact(algorithm_key: str, facet: str) -> str | None:
    return _CANONICAL_COMPLEXITY.get((algorithm_key.strip().lower(), facet.strip().lower()))


SUPPORTED_SOLVERS = {
    "linear_probing",
    "bst_traversal",
    "min_heap_insert",
    "bfs_order",
    "dfs_order",
    "complexity_fact",
}


def _edges_to_adj(edges: Sequence[Sequence[str]], start: str) -> dict[str, list[str]]:
    adj: dict[str, list[str]] = {start: []}
    for pair in edges:
        if len(pair) >= 2:
            u, v = str(pair[0]), str(pair[1])
            adj.setdefault(u, []).append(v)
            adj.setdefault(v, [])
    return adj


def verify_deterministic_problem(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Dispatch ONLY to whitelisted deterministic DSA solvers (never exec/eval)."""
    kind = str(spec.get("solver_kind") or "").strip().lower()
    if kind not in SUPPORTED_SOLVERS:
        return {"supported": False, "error": f"Unsupported solver_kind: {kind!r}"}
    try:
        if kind == "linear_probing":
            ans = solve_linear_probing(spec["keys"], int(spec["table_size"]))
        elif kind == "bst_traversal":
            ans = solve_bst_traversal(spec["keys"], str(spec.get("order") or "inorder"))
        elif kind == "min_heap_insert":
            ans = solve_min_heap_insert(spec["keys"])
        elif kind == "bfs_order":
            start = str(spec["start"])
            adj = spec["adj"] if spec.get("adj") is not None else _edges_to_adj(spec["edges"], start)
            ans = solve_bfs_order(adj, start)
        elif kind == "dfs_order":
            start = str(spec["start"])
            adj = spec["adj"] if spec.get("adj") is not None else _edges_to_adj(spec["edges"], start)
            ans = solve_dfs_order(adj, start)
        else:
            ans = verify_complexity_fact(str(spec["algorithm"]), str(spec["facet"]))
            if ans is None:
                return {"supported": False, "error": "Unknown complexity fact key"}
    except (KeyError, TypeError, ValueError) as exc:
        return {"supported": False, "error": f"Invalid solver spec: {exc}"}
    return {"supported": True, "solver_kind": kind, "answer": ans}
