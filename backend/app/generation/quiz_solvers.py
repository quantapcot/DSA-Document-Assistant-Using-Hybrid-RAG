"""Safe, pure-Python deterministic DSA solvers for quiz verification.

Explicitly supported problem formats only; NEVER executes arbitrary generated code.
"""
from __future__ import annotations

from collections import deque
import heapq
import re
from typing import Any, Mapping, Sequence


def _require_int(value: Any, name: str = "value") -> int:
    """Strictly require an integer without silently coercing floats or booleans (C54)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {type(value).__name__}: {value!r}")
    return value


def _require_int_seq(values: Sequence[Any], name: str = "values") -> list[int]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ValueError(f"{name} must be a sequence of integers")
    return [_require_int(v, f"{name}[{i}]") for i, v in enumerate(values)]


def solve_linear_probing(keys: Sequence[int], table_size: int) -> list[int | None]:
    """Insert integer keys into a hash table of size `table_size` using h(k) = k mod M with linear probing."""
    size = _require_int(table_size, "table_size")
    int_keys = _require_int_seq(keys, "keys")
    if size <= 0 or len(int_keys) > size:
        raise ValueError("Invalid table_size or too many keys for linear probing.")
    table: list[int | None] = [None] * size
    for k in int_keys:
        idx = k % size
        while table[idx] is not None:
            idx = (idx + 1) % size
        table[idx] = k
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
    for k in _require_int_seq(keys, "keys"):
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
    for k in _require_int_seq(keys, "keys"):
        heapq.heappush(heap, k)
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


def solve_stack_ops(ops: Sequence[Sequence[Any]]) -> list[Any]:
    """Simulate Stack LIFO push/pop operations and return the final stack contents."""
    st: list[Any] = []
    for op in ops:
        if not op:
            raise ValueError("Empty stack operation")
        cmd = str(op[0]).strip().lower()
        if cmd == "push":
            if len(op) < 2:
                raise ValueError("push requires a value")
            st.append(op[1])
        elif cmd == "pop":
            if not st:
                raise ValueError("Stack underflow on pop")
            st.pop()
        else:
            raise ValueError(f"Unsupported stack op: {cmd!r}")
    return st


def solve_queue_ops(ops: Sequence[Sequence[Any]]) -> list[Any]:
    """Simulate Queue FIFO enqueue/dequeue operations and return the final queue contents."""
    q: deque[Any] = deque()
    for op in ops:
        if not op:
            raise ValueError("Empty queue operation")
        cmd = str(op[0]).strip().lower()
        if cmd in {"enqueue", "push"}:
            if len(op) < 2:
                raise ValueError("enqueue requires a value")
            q.append(op[1])
        elif cmd in {"dequeue", "pop"}:
            if not q:
                raise ValueError("Queue underflow on dequeue")
            q.popleft()
        else:
            raise ValueError(f"Unsupported queue op: {cmd!r}")
    return list(q)


def solve_binary_search_trace(arr: Sequence[int], target: int) -> list[int]:
    """Return the exact sequence of `mid` indices checked on [0, n-1] with mid = l + (r - l) // 2."""
    nums = _require_int_seq(arr, "arr")
    tgt = _require_int(target, "target")
    if nums != sorted(nums):
        raise ValueError("Binary Search requires a sorted array")
    l, r = 0, len(nums) - 1
    mids: list[int] = []
    while l <= r:
        mid = l + (r - l) // 2
        mids.append(mid)
        if nums[mid] == tgt:
            break
        if nums[mid] < tgt:
            l = mid + 1
        else:
            r = mid - 1
    return mids


def solve_insertion_sort_pass(arr: Sequence[int], passes: int) -> list[int]:
    """Return the array state after `passes` outer iterations (i = 1..passes) of Insertion Sort."""
    nums = _require_int_seq(arr, "arr")
    pass_count = _require_int(passes, "passes")
    if pass_count < 0 or pass_count >= len(nums):
        raise ValueError("Invalid pass count for Insertion Sort")
    for i in range(1, pass_count + 1):
        key = nums[i]
        j = i - 1
        while j >= 0 and nums[j] > key:
            nums[j + 1] = nums[j]
            j -= 1
        nums[j + 1] = key
    return nums


def solve_avl_rotation(left_height: int, right_height: int, child_left_height: int, child_right_height: int) -> str:
    """Determine the required AVL rebalancing rotation (LL, RR, LR, RL, or Balanced)."""
    lh = _require_int(left_height, "left_height")
    rh = _require_int(right_height, "right_height")
    clh = _require_int(child_left_height, "child_left_height")
    crh = _require_int(child_right_height, "child_right_height")
    bf = lh - rh
    if bf > 1:
        return "LL" if (clh - crh) >= 0 else "LR"
    if bf < -1:
        return "RR" if (clh - crh) <= 0 else "RL"
    return "Balanced"


def solve_dijkstra_distances(edges: Sequence[Sequence[Any]], start: str) -> dict[str, int]:
    """Compute exact shortest-path distances on a non-negative weighted directed graph via Dijkstra."""
    adj: dict[str, list[tuple[str, int]]] = {str(start): []}
    for row in edges:
        if len(row) < 3:
            raise ValueError("Dijkstra edge must be (u, v, w)")
        u, v, w = str(row[0]), str(row[1]), _require_int(row[2], "weight")
        if w < 0:
            raise ValueError("Dijkstra requires non-negative edge weights")
        adj.setdefault(u, []).append((v, w))
        adj.setdefault(v, [])
    dist: dict[str, int] = {str(start): 0}
    pq: list[tuple[int, str]] = [(0, str(start))]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 10**18):
            continue
        for v, w in adj.get(u, ()):
            nd = d + w
            if nd < dist.get(v, 10**18):
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dict(sorted(dist.items()))


def solve_bfs_distances(adj: Mapping[str, Sequence[str]], start: str) -> dict[str, int]:
    """Compute exact shortest unweighted hop counts from `start` via BFS."""
    dist: dict[str, int] = {str(start): 0}
    q: deque[str] = deque([str(start)])
    while q:
        u = q.popleft()
        for v in adj.get(u, ()):
            sv = str(v)
            if sv not in dist:
                dist[sv] = dist[u] + 1
                q.append(sv)
    return dict(sorted(dist.items()))


def solve_merge_step(left: Sequence[int], right: Sequence[int]) -> list[int]:
    """Merge two ascending sorted arrays deterministically."""
    a = _require_int_seq(left, "left")
    b = _require_int_seq(right, "right")
    if a != sorted(a) or b != sorted(b):
        raise ValueError("solve_merge_step requires sorted inputs")
    out: list[int] = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    out.extend(a[i:])
    out.extend(b[j:])
    return out


def solve_min_heap_extract(heap_arr: Sequence[int]) -> list[int]:
    """Return 0-based Min-Heap array after removing the minimum root via sift-down."""
    h = _require_int_seq(heap_arr, "heap_arr")
    if not h:
        raise ValueError("Heap cannot be empty")
    heapq.heapify(h)
    heapq.heappop(h)
    return h


def solve_load_factor(num_keys: int, table_size: int) -> str:
    """Return exact load factor alpha = n / m formatted to 2 decimal places."""
    n = _require_int(num_keys, "num_keys")
    m = _require_int(table_size, "table_size")
    if n < 0 or m <= 0:
        raise ValueError("Invalid load factor parameters")
    return f"{n / m:.2f}"


# Canonical complexity facts under standard textbook assumptions (C54):
# - dijkstra: binary min-heap on non-negative edge weights with adjacency list
# - bellman_ford: adjacency/edge list, V vertices and E edges
# - hash_table expected: simple uniform hashing with bounded load factor (amortized/expected)
# - stack_push_pop / queue_enqueue_dequeue: linked-list or deque O(1) (dynamic array amortized O(1))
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
    ("bst_search", "avg_time"): "O(log n)",
    ("bst_search", "worst_time"): "O(n)",
    ("build_heap", "time"): "O(n)",
    ("quick_sort", "space_avg"): "O(log n)",
    ("dijkstra", "time"): "O((V + E) log V)",
    ("bellman_ford", "time"): "O(V * E)",
    ("hash_table", "expected"): "O(1)",
    ("hash_table", "worst_time"): "O(n)",
    ("stack_push_pop", "time"): "O(1)",
    ("queue_enqueue_dequeue", "time"): "O(1)",
}


def verify_complexity_fact(algorithm_key: str, facet: str) -> str | None:
    return _CANONICAL_COMPLEXITY.get((algorithm_key.strip().lower(), facet.strip().lower()))


SUPPORTED_SOLVERS = {
    "linear_probing",
    "bst_traversal",
    "min_heap_insert",
    "bfs_order",
    "dfs_order",
    "stack_ops",
    "queue_ops",
    "binary_search_trace",
    "insertion_sort_pass",
    "avl_rotation",
    "dijkstra_distances",
    "bfs_distances",
    "merge_step",
    "min_heap_extract",
    "load_factor",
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
            ans = solve_linear_probing(spec["keys"], _require_int(spec["table_size"], "table_size"))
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
        elif kind == "stack_ops":
            ans = solve_stack_ops(spec["ops"])
        elif kind == "queue_ops":
            ans = solve_queue_ops(spec["ops"])
        elif kind == "binary_search_trace":
            ans = solve_binary_search_trace(spec["arr"], _require_int(spec["target"], "target"))
        elif kind == "insertion_sort_pass":
            ans = solve_insertion_sort_pass(spec["arr"], _require_int(spec["passes"], "passes"))
        elif kind == "avl_rotation":
            ans = solve_avl_rotation(
                spec["left_height"], spec["right_height"], spec["child_left_height"], spec["child_right_height"]
            )
        elif kind == "dijkstra_distances":
            dist_map = solve_dijkstra_distances(spec["edges"], str(spec["start"]))
            ans = dist_map[str(spec["target"])] if spec.get("target") is not None else dist_map
        elif kind == "bfs_distances":
            start = str(spec["start"])
            adj = spec["adj"] if spec.get("adj") is not None else _edges_to_adj(spec["edges"], start)
            dist_map = solve_bfs_distances(adj, start)
            ans = dist_map[str(spec["target"])] if spec.get("target") is not None else dist_map
        elif kind == "merge_step":
            ans = solve_merge_step(spec["left"], spec["right"])
        elif kind == "min_heap_extract":
            ans = solve_min_heap_extract(spec["heap"])
        elif kind == "load_factor":
            ans = solve_load_factor(spec["num_keys"], spec["table_size"])
        else:
            ans = verify_complexity_fact(str(spec["algorithm"]), str(spec["facet"]))
            if ans is None:
                return {"supported": False, "error": "Unknown complexity fact key"}
    except (KeyError, TypeError, ValueError) as exc:
        return {"supported": False, "error": f"Invalid solver spec: {exc}"}
    return {"supported": True, "solver_kind": kind, "answer": ans}


# ---------------------------------------------------------------------------
# Evidence-grounded deterministic Python question templates (0 LLM draft/check calls)
# ---------------------------------------------------------------------------

def _extract_grounded_quote(text: str, keyword_re: re.Pattern[str]) -> str | None:
    """Extract a verbatim contiguous substring (>=25 chars) from evidence supporting the template."""
    cleaned = " ".join(text.split())
    if len(cleaned) < 40:
        return None
    m = keyword_re.search(cleaned)
    if not m:
        return None
    start = max(0, m.start() - 30)
    end = min(len(cleaned), m.end() + 70)
    # Expand to word boundaries so quote is strictly contiguous and clean
    while start > 0 and cleaned[start - 1] != " ":
        start -= 1
    while end < len(cleaned) and cleaned[end] != " ":
        end += 1
    quote = cleaned[start:end].strip()
    return quote if len(quote) >= 25 else cleaned[:min(110, len(cleaned))].strip()


def _find_evidence_for_template(
    evidence: Sequence[Mapping[str, Any]],
    required_patterns: Sequence[re.Pattern[str]],
) -> tuple[int, str] | None:
    """Find the first evidence passage (1-based label) that substantively supports all required patterns."""
    for idx, item in enumerate(evidence, start=1):
        text = str(item.get("text") or "")
        if len(text.strip()) < 40:
            continue
        if all(p.search(text) for p in required_patterns):
            quote = _extract_grounded_quote(text, required_patterns[0])
            if quote:
                return idx, quote
    return None


def _format_list(values: Sequence[Any]) -> str:
    return "[" + ", ".join(str(v) for v in values) + "]"


def build_deterministic_questions(
    topic: str,
    evidence: Sequence[Mapping[str, Any]],
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
    max_count: int = 2,
) -> list[dict[str, Any]]:
    """Generate evidence-grounded calculation/trace/complexity questions deterministically in Python.

    Every generated question:
    - Is selected ONLY when retrieved document evidence explicitly supports the concept/fact.
    - Contains all inputs, conventions, and assumptions in the Vietnamese stem.
    - Is independently verified via `verify_deterministic_problem(spec)` (never exec/eval).
    - Carries a verbatim grounded quote from the cited source passage.
    """
    if not pending_slots or not evidence or max_count <= 0:
        return []

    topic_and_concepts = " ".join([topic, *(concept_names or ())]).casefold()
    results: list[dict[str, Any]] = []
    slot_iter = iter(pending_slots)

    def _try_emit(
        *,
        spec: dict[str, Any],
        question: str,
        correct_opt: str,
        distractors: Sequence[str],
        explanation: str,
        source_label: int,
        quote: str,
    ) -> None:
        if len(results) >= max_count:
            return
        # Independent deterministic verification before accepting template output
        check = verify_deterministic_problem(spec)
        if not check.get("supported"):
            return
        expected_str = str(check["answer"]).strip().casefold()
        if expected_str not in correct_opt.strip().casefold():
            return
        unique_distractors = []
        seen = {correct_opt.strip().casefold()}
        for d in distractors:
            dk = d.strip().casefold()
            if dk and dk not in seen and expected_str not in dk:
                seen.add(dk)
                unique_distractors.append(d.strip())
            if len(unique_distractors) == 3:
                break
        if len(unique_distractors) != 3:
            return
        try:
            slot = next(slot_iter)
        except StopIteration:
            return
        # Deterministic option position rotation by slot so correct_index varies across 0..3
        correct_index = slot % 4
        options = list(unique_distractors)
        options.insert(correct_index, correct_opt.strip())
        results.append({
            "slot": slot,
            "question": question,
            "options": options,
            "correct_index": correct_index,
            "explanation": explanation,
            "sources": [source_label],
            "quote": quote,
            "solver_kind": spec["solver_kind"],
        })

    # 1. BST Traversal template (Inorder / Preorder)
    if any(k in topic_and_concepts for k in ("bst", "binary search tree", "nhị phân tìm kiếm", "tree")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:bst|binary search tree|nhị phân tìm kiếm)\b", re.I),
             re.compile(r"\b(?:inorder|preorder|postorder|duyệt|nhỏ hơn|lớn hơn|left|right|trái|phải)\b", re.I)],
        )
        if hit:
            lbl, quote = hit
            keys = [50, 30, 70, 20, 40, 60, 80]
            ans_in = solve_bst_traversal(keys, "inorder")
            ans_pre = solve_bst_traversal(keys, "preorder")
            ans_post = solve_bst_traversal(keys, "postorder")
            _try_emit(
                spec={"solver_kind": "bst_traversal", "keys": keys, "order": "inorder"},
                question=(
                    "Chèn lần lượt các khóa [50, 30, 70, 20, 40, 60, 80] vào một cây nhị phân tìm kiếm (BST) rỗng "
                    "(khóa nhỏ hơn nằm bên trái, khóa lớn hơn nằm bên phải). Kết quả duyệt theo thứ tự giữa (Inorder — LNR) là gì?"
                ),
                correct_opt=_format_list(ans_in),
                distractors=[_format_list(ans_pre), _format_list(ans_post), _format_list(list(reversed(ans_in)))],
                explanation=(
                    f"Trong BST, mọi nút cây con trái nhỏ hơn gốc và cây con phải lớn hơn gốc, "
                    f"nên duyệt Inorder (Trái - Gốc - Phải) luôn thu được dãy khóa tăng dần {_format_list(ans_in)}."
                ),
                source_label=lbl,
                quote=quote,
            )
            keys2 = [40, 20, 60, 10, 30, 50]
            pre2 = solve_bst_traversal(keys2, "preorder")
            in2 = solve_bst_traversal(keys2, "inorder")
            post2 = solve_bst_traversal(keys2, "postorder")
            _try_emit(
                spec={"solver_kind": "bst_traversal", "keys": keys2, "order": "preorder"},
                question=(
                    "Xét một BST được xây dựng bằng cách thêm tuần tự các giá trị 40, 20, 60, 10, 30, 50 "
                    "(nhánh trái nhỏ hơn gốc, nhánh phải lớn hơn gốc). Khi áp dụng phép duyệt tiền tự "
                    "(Preorder: Gốc -> Trái -> Phải), dãy nút thu được là dãy nào?"
                ),
                correct_opt=_format_list(pre2),
                distractors=[_format_list(in2), _format_list(post2), _format_list(list(reversed(pre2)))],
                explanation=(
                    f"Duyệt Preorder (Gốc - Trái - Phải) thăm gốc 40 trước, tiếp theo toàn bộ cây con trái [20, 10, 30] "
                    f"rồi cây con phải [60, 50], cho kết quả {_format_list(pre2)}."
                ),
                source_label=lbl,
                quote=quote,
            )

    # 2. Hash Table Linear Probing template
    if any(k in topic_and_concepts for k in ("hash", "băm", "probing", "chaining")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:hash|bảng băm|hàm băm)\b", re.I),
             re.compile(r"\b(?:linear probing|dò tuyến tính|open addressing|địa chỉ mở|collision|va chạm|xung đột)\b", re.I)],
        )
        if hit:
            lbl, quote = hit
            keys = [10, 22, 31, 4, 15]
            m_size = 7
            ans = solve_linear_probing(keys, m_size)
            _try_emit(
                spec={"solver_kind": "linear_probing", "keys": keys, "table_size": m_size},
                question=(
                    "Cho bảng băm kích thước M = 7 (chỉ số 0..6) dùng hàm băm h(k) = k mod 7 và xử lý xung đột bằng "
                    "dò tuyến tính (Linear Probing). Sau khi chèn lần lượt các khóa [10, 22, 31, 4, 15], "
                    "trạng thái mảng bảng băm (None là ô trống) là gì?"
                ),
                correct_opt=str(ans),
                distractors=[
                    str([None, 22, 31, 10, 4, 15, None]),
                    str([15, 22, None, 10, 31, 4, None]),
                    str([None, 15, 22, 10, 4, 31, None]),
                ],
                explanation=(
                    f"Tính h(10)=3, h(22)=1, h(31)=3 (va chạm -> ô 4), h(4)=4 (va chạm -> ô 5), "
                    f"h(15)=1 (va chạm -> ô 2), thu được bảng {ans}."
                ),
                source_label=lbl,
                quote=quote,
            )

    # 3. Min-Heap Insert template
    if any(k in topic_and_concepts for k in ("heap", "đống", "priority queue", "hàng đợi ưu tiên")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:heap|đống|priority queue|hàng đợi ưu tiên)\b", re.I),
             re.compile(r"\b(?:min[- ]?heap|insert|chèn|gốc|root|cây nhị phân hoàn chỉnh)\b", re.I)],
        )
        if hit:
            lbl, quote = hit
            keys = [25, 15, 30, 10, 20]
            ans = solve_min_heap_insert(keys)
            _try_emit(
                spec={"solver_kind": "min_heap_insert", "keys": keys},
                question=(
                    "Chèn lần lượt các khóa [25, 15, 30, 10, 20] vào một cây đống cực tiểu (Min-Heap) nhị phân rỗng "
                    "theo thứ tự chuẩn (chèn cuối mảng và đẩy lên — sift-up). Biểu diễn mảng 0-based của Min-Heap sau khi chèn là gì?"
                ),
                correct_opt=_format_list(ans),
                distractors=[
                    _format_list(sorted(keys)),
                    _format_list([10, 20, 30, 25, 15]),
                    _format_list([10, 25, 15, 30, 20]),
                ],
                explanation=(
                    f"Sau mỗi phép chèn và đổi chỗ với nút cha khi nhỏ hơn, phần tử nhỏ nhất 10 lên gốc, "
                    f"tạo mảng biểu diễn Min-Heap {_format_list(ans)}."
                ),
                source_label=lbl,
                quote=quote,
            )

    # 3b. Stack & Queue operations trace templates
    if any(k in topic_and_concepts for k in ("stack", "ngăn xếp", "queue", "hàng đợi")):
        st_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:stack|ngăn xếp)\b", re.I), re.compile(r"\b(?:push|pop|lifo)\b", re.I)],
        )
        if st_hit:
            lbl, quote = st_hit
            ops = [["push", 4], ["push", 9], ["pop"], ["push", 7], ["push", 2], ["pop"]]
            ans_st = solve_stack_ops(ops)
            _try_emit(
                spec={"solver_kind": "stack_ops", "ops": ops},
                question=(
                    "Cho một ngăn xếp (Stack LIFO) ban đầu rỗng. Thực hiện lần lượt các thao tác: "
                    "push(4), push(9), pop(), push(7), push(2), pop(). Trạng thái ngăn xếp (từ đáy lên đỉnh) sau cùng là gì?"
                ),
                correct_opt=_format_list(ans_st),
                distractors=[
                    _format_list([9, 7]),
                    _format_list([4, 9, 7]),
                    _format_list([7, 4]),
                ],
                explanation=f"Theo cơ chế LIFO, pop() lần 1 lấy 9 và pop() lần 2 lấy 2, còn lại {_format_list(ans_st)}.",
                source_label=lbl,
                quote=quote,
            )
        q_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:queue|hàng đợi)\b", re.I), re.compile(r"\b(?:enqueue|dequeue|fifo)\b", re.I)],
        )
        if q_hit:
            lbl, quote = q_hit
            ops = [["enqueue", 4], ["enqueue", 9], ["dequeue"], ["enqueue", 7], ["dequeue"]]
            ans_q = solve_queue_ops(ops)
            _try_emit(
                spec={"solver_kind": "queue_ops", "ops": ops},
                question=(
                    "Cho một hàng đợi (Queue FIFO) ban đầu rỗng. Thực hiện lần lượt: "
                    "enqueue(4), enqueue(9), dequeue(), enqueue(7), dequeue(). Trạng thái hàng đợi (từ đầu đến cuối) sau cùng là gì?"
                ),
                correct_opt=_format_list(ans_q),
                distractors=[
                    _format_list([4]),
                    _format_list([9, 7]),
                    _format_list([4, 7]),
                ],
                explanation=f"Theo cơ chế FIFO, hai lần dequeue() lần lượt lấy 4 và 9 ở đầu hàng đợi, còn lại {_format_list(ans_q)}.",
                source_label=lbl,
                quote=quote,
            )

    # 3c. Binary Search trace & Insertion Sort pass templates
    # Guard against substring collision: "binary search" must NOT match "binary search tree".
    _binary_search_only_re = re.compile(
        r"\bbinary\s+search\b(?!\s+tree)|\btìm\s+kiếm\s+nhị\s+phân\b(?!\s+tìm\s+kiếm)",
        re.I,
    )
    if _binary_search_only_re.search(topic_and_concepts):
        bs_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:binary search|tìm kiếm nhị phân)\b", re.I), re.compile(r"\b(?:mid|index|chỉ số|chia đôi|giữa)\b", re.I)],
        )
        if bs_hit:
            lbl, quote = bs_hit
            arr, target = [2, 5, 8, 12, 16, 23, 38], 23
            ans_bs = solve_binary_search_trace(arr, target)
            _try_emit(
                spec={"solver_kind": "binary_search_trace", "arr": arr, "target": target},
                question=(
                    "Cho mảng đã sắp xếp [2, 5, 8, 12, 16, 23, 38] (chỉ số 0-based) và target = 23. "
                    "Với quy ước l=0, r=n-1 và mid = l + (r - l) // 2, dãy chỉ số mid được kiểm tra lần lượt là gì?"
                ),
                correct_opt=_format_list(ans_bs),
                distractors=[
                    _format_list([3, 4, 5]),
                    _format_list([3, 5, 6]),
                    _format_list([4, 5]),
                ],
                explanation=f"Lần 1 kiểm tra mid=3 (12 < 23 -> l=4), lần 2 kiểm tra mid=5 (23 == 23 -> dừng), cho dãy {_format_list(ans_bs)}.",
                source_label=lbl,
                quote=quote,
            )

    if any(k in topic_and_concepts for k in ("insertion sort", "sắp xếp chèn", "sorting", "sắp xếp")):
        ins_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:insertion sort|sắp xếp chèn)\b", re.I), re.compile(r"\b(?:pass|lượt|chèn|dịch|key)\b", re.I)],
        )
        if ins_hit:
            lbl, quote = ins_hit
            arr, passes = [9, 5, 1, 4, 3], 2
            ans_ins = solve_insertion_sort_pass(arr, passes)
            _try_emit(
                spec={"solver_kind": "insertion_sort_pass", "arr": arr, "passes": passes},
                question=(
                    "Cho mảng [9, 5, 1, 4, 3]. Sau đúng 2 lượt lặp ngoài (i = 1 và i = 2) của thuật toán Insertion Sort tăng dần, "
                    "trạng thái mảng là gì?"
                ),
                correct_opt=_format_list(ans_ins),
                distractors=[
                    _format_list([5, 9, 1, 4, 3]),
                    _format_list([1, 4, 5, 9, 3]),
                    _format_list([1, 3, 4, 5, 9]),
                ],
                explanation=f"Sau i=1 được [5, 9, 1, 4, 3], sau i=2 chèn 1 về đầu được {_format_list(ans_ins)}.",
                source_label=lbl,
                quote=quote,
            )

    # 4. BFS & DFS Traversal templates
    if any(k in topic_and_concepts for k in ("bfs", "dfs", "graph", "đồ thị", "duyệt")):
        adj = {"A": ["B", "C"], "B": ["D", "E"], "C": ["F"], "D": [], "E": [], "F": []}
        edges = [["A", "B"], ["A", "C"], ["B", "D"], ["B", "E"], ["C", "F"]]
        bfs_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:bfs|breadth[- ]?first|chiều rộng)\b", re.I),
             re.compile(r"\b(?:queue|hàng đợi|fifo|lớp|tầng|level)\b", re.I)],
        )
        if bfs_hit:
            lbl, quote = bfs_hit
            ans_bfs = solve_bfs_order(adj, "A")
            ans_dfs = solve_dfs_order(adj, "A")
            _try_emit(
                spec={"solver_kind": "bfs_order", "start": "A", "edges": edges},
                question=(
                    "Cho đồ thị có hướng với các cạnh A->B, A->C, B->D, B->E, C->F. "
                    "Bắt đầu từ đỉnh A và ưu tiên xét các đỉnh kề theo thứ tự bảng chữ cái tăng dần, "
                    "thứ tự duyệt theo chiều rộng (BFS) là gì?"
                ),
                correct_opt=_format_list(ans_bfs),
                distractors=[
                    _format_list(ans_dfs),
                    _format_list(["A", "C", "B", "F", "E", "D"]),
                    _format_list(["A", "B", "D", "C", "E", "F"]),
                ],
                explanation=(
                    f"BFS dùng hàng đợi FIFO duyệt hết lớp kề A (B, C) trước khi sang lớp tiếp theo (D, E, F), "
                    f"cho thứ tự {_format_list(ans_bfs)}."
                ),
                source_label=lbl,
                quote=quote,
            )
        dfs_hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:dfs|depth[- ]?first|chiều sâu)\b", re.I),
             re.compile(r"\b(?:stack|ngăn xếp|đệ quy|recursion|quay lui|backtrack)\b", re.I)],
        )
        if dfs_hit:
            lbl, quote = dfs_hit
            ans_dfs = solve_dfs_order(adj, "A")
            ans_bfs = solve_bfs_order(adj, "A")
            _try_emit(
                spec={"solver_kind": "dfs_order", "start": "A", "edges": edges},
                question=(
                    "Cho đồ thị có hướng với các cạnh A->B, A->C, B->D, B->E, C->F. "
                    "Bắt đầu từ đỉnh A và duyệt đệ quy ưu tiên đỉnh kề theo thứ tự bảng chữ cái tăng dần, "
                    "thứ tự duyệt theo chiều sâu (DFS) là gì?"
                ),
                correct_opt=_format_list(ans_dfs),
                distractors=[
                    _format_list(ans_bfs),
                    _format_list(["A", "C", "F", "B", "D", "E"]),
                    _format_list(["A", "B", "E", "D", "C", "F"]),
                ],
                explanation=(
                    f"DFS đi sâu hết nhánh B (B -> D -> E) trước khi quay lui sang nhánh C -> F, "
                    f"cho thứ tự {_format_list(ans_dfs)}."
                ),
                source_label=lbl,
                quote=quote,
            )

    # 5. Grounded Canonical Complexity facts (ONLY when evidence explicitly contains both algorithm & Big-O fact!)
    complexity_templates = [
        (
            ("avl",),
            "avl_search", "worst_time",
            re.compile(r"\bavl\b", re.I),
            re.compile(r"O\s*\(\s*log(?:[_\s₂2]*)\s*n\s*\)", re.I),
            "Độ phức tạp thời gian tìm kiếm trong trường hợp xấu nhất của cây AVL có n nút là bao nhiêu?",
            "O(log n)", ["O(1)", "O(n)", "O(n log n)"],
            "Do cây AVL luôn tự cân bằng chiều cao O(log n) bằng các phép quay, tìm kiếm trường hợp xấu nhất đạt O(log n).",
        ),
        (
            ("merge sort", "sắp xếp trộn"),
            "merge_sort", "worst_time",
            re.compile(r"\bmerge\s*sort\b|sắp xếp trộn", re.I),
            re.compile(r"O\s*\(\s*n\s*log\s*n\s*\)", re.I),
            "Độ phức tạp thời gian trong trường hợp xấu nhất của thuật toán Merge Sort trên mảng n phần tử là bao nhiêu?",
            "O(n log n)", ["O(n^2)", "O(n)", "O(log n)"],
            "Merge Sort luôn chia đôi mảng thành hai nửa bằng nhau và trộn tuyến tính ở mỗi mức, đạt O(n log n) trong mọi trường hợp.",
        ),
        (
            ("merge sort", "sắp xếp trộn"),
            "merge_sort", "space",
            re.compile(r"\bmerge\s*sort\b|sắp xếp trộn", re.I),
            re.compile(r"O\s*\(\s*n\s*\)|mảng phụ|auxiliary", re.I),
            "Độ phức tạp không gian phụ (auxiliary space) của thuật toán Merge Sort tiêu chuẩn trên mảng n phần tử là bao nhiêu?",
            "O(n)", ["O(1)", "O(log n)", "O(n^2)"],
            "Merge Sort tiêu chuẩn cần một mảng phụ kích thước tỉ lệ tuyến tính n để trộn hai mảng con, nên độ phức tạp không gian là O(n).",
        ),
        (
            ("quick sort", "quicksort", "sắp xếp nhanh"),
            "quick_sort", "worst_time",
            re.compile(r"\bquick\s*sort\b|sắp xếp nhanh", re.I),
            re.compile(r"O\s*\(\s*n\s*(?:\^?2|²)\s*\)", re.I),
            "Độ phức tạp thời gian trong trường hợp xấu nhất của thuật toán Quick Sort (khi phân hoạch mất cân bằng hoàn toàn) là bao nhiêu?",
            "O(n^2)", ["O(n log n)", "O(n)", "O(log n)"],
            "Khi phần tử chốt (pivot) luôn là nhỏ nhất hoặc lớn nhất (mảng đã sắp xếp/đảo ngược), Quick Sort suy biến về O(n^2).",
        ),
        (
            ("quick sort", "quicksort", "sắp xếp nhanh"),
            "quick_sort", "average_time",
            re.compile(r"\bquick\s*sort\b|sắp xếp nhanh", re.I),
            re.compile(r"O\s*\(\s*n\s*log\s*n\s*\)", re.I),
            "Độ phức tạp thời gian trung bình của thuật toán Quick Sort trên mảng n phần tử là bao nhiêu?",
            "O(n log n)", ["O(n^2)", "O(n)", "O(1)"],
            "Trong trường hợp trung bình, phân hoạch cân đối cho chiều sâu đệ quy O(log n) với chi phí O(n) mỗi mức, đạt O(n log n).",
        ),
        (
            ("binary search", "tìm kiếm nhị phân"),
            "binary_search", "worst_time",
            re.compile(r"\bbinary\s*search\b|tìm kiếm nhị phân", re.I),
            re.compile(r"O\s*\(\s*log\s*n\s*\)", re.I),
            "Độ phức tạp thời gian trường hợp xấu nhất của thuật toán tìm kiếm nhị phân (Binary Search) trên mảng đã sắp xếp gồm n phần tử là bao nhiêu?",
            "O(log n)", ["O(n)", "O(1)", "O(n log n)"],
            "Mỗi bước tìm kiếm nhị phân loại bỏ một nửa không gian tìm kiếm, nên số phép so sánh tối đa là O(log n).",
        ),
        (
            ("bst", "binary search tree", "nhị phân tìm kiếm"),
            "bst_search", "worst_time",
            re.compile(r"\b(?:bst|binary search tree|nhị phân tìm kiếm)\b", re.I),
            re.compile(r"O\s*\(\s*n\s*\)|suy biến|lệch|skewed", re.I),
            "Độ phức tạp thời gian tìm kiếm trong trường hợp xấu nhất của cây nhị phân tìm kiếm (BST) không cân bằng gồm n nút là bao nhiêu?",
            "O(n)", ["O(log n)", "O(1)", "O(n log n)"],
            "Khi các khóa được chèn theo thứ tự tăng/giảm dần, BST không cân bằng suy biến thành danh sách liên kết có chiều cao O(n), nên tìm kiếm mất O(n).",
        ),
        (
            ("quick sort", "quicksort", "sắp xếp nhanh"),
            "quick_sort", "space_avg",
            re.compile(r"\bquick\s*sort\b|sắp xếp nhanh", re.I),
            re.compile(r"bộ nhớ|memory|space|đệ quy|recursion|in-place", re.I),
            "Độ phức tạp không gian phụ (ngăn xếp đệ quy) trung bình của thuật toán Quick Sort in-place trên mảng n phần tử là bao nhiêu?",
            "O(log n)", ["O(1)", "O(n^2)", "O(n log n)"],
            "Quick Sort in-place không cần mảng phụ O(n) như Merge Sort nhưng vẫn sử dụng ngăn xếp đệ quy có độ sâu trung bình O(log n) (và O(n) trong trường hợp xấu nhất).",
        ),
        (
            ("dijkstra",),
            "dijkstra", "time",
            re.compile(r"\bdijkstra\b", re.I),
            re.compile(r"priority queue|heap|O\s*\(", re.I),
            "Độ phức tạp thời gian của thuật toán Dijkstra trên đồ thị trọng số không âm biểu diễn bằng danh sách kề khi dùng Binary Min-Heap là bao nhiêu?",
            "O((V + E) log V)", ["O(V + E)", "O(V^3)", "O(log V)"],
            "Với Binary Min-Heap và danh sách kề, mỗi đỉnh rút min O(log V) và mỗi cạnh cập nhật khóa O(log V), cho tổng thời gian O((V + E) log V).",
        ),
        (
            ("bfs", "dfs", "breadth", "depth"),
            "bfs", "time",
            re.compile(r"\b(?:bfs|dfs|breadth-?first|depth-?first)\b", re.I),
            re.compile(r"O\s*\(\s*\|?V\|?\s*\+\s*\|?E\|?\s*\)", re.I),
            "Độ phức tạp thời gian của Full-BFS và Full-DFS khi duyệt đồ thị biểu diễn bằng danh sách kề có V đỉnh và E cạnh là bao nhiêu?",
            "O(V + E)", ["O(V * E)", "O(V^2)", "O(E log V)"],
            "Khi dùng danh sách kề, mỗi đỉnh và mỗi cạnh được duyệt tối đa một lần, nên cả Full-BFS và Full-DFS chạy trong O(V + E).",
        ),
        (
            ("hash", "băm"),
            "hash_table", "expected",
            re.compile(r"\b(?:hash\s*table|bảng băm)\b", re.I),
            re.compile(r"O\s*\(\s*1\s*\)", re.I),
            "Với hàm băm phân bố đều và hệ số tải (load factor) bị chặn hằng số, độ phức tạp thời gian trung bình kỳ vọng cho thao tác tìm kiếm/chèn/xóa trên Hash Table là bao nhiêu?",
            "O(1)", ["O(log n)", "O(n)", "O(n log n)"],
            "Dưới giả định hàm băm đều và load factor O(1), độ dài chuỗi va chạm trung bình là hằng số nên tìm kiếm/chèn/xóa đạt kỳ vọng O(1).",
        ),
        (
            ("hash", "băm"),
            "hash_table", "worst_time",
            re.compile(r"\b(?:hash\s*table|bảng băm)\b", re.I),
            re.compile(r"collision|đụng độ|va chạm|O\s*\(\s*n\s*\)", re.I),
            "Độ phức tạp thời gian trường hợp xấu nhất của thao tác tìm kiếm trong Hash Table (khi tất cả n khóa đều bị đụng độ vào cùng một ô) là bao nhiêu?",
            "O(n)", ["O(1)", "O(log n)", "O(n log n)"],
            "Khi mọi khóa băm vào cùng một bucket/chuỗi, việc tìm kiếm phải duyệt tuyến tính qua toàn bộ n phần tử, mất O(n).",
        ),
        (
            ("stack", "ngăn xếp"),
            "stack_push_pop", "time",
            re.compile(r"\b(?:stack|ngăn xếp)\b", re.I),
            re.compile(r"lifo|push|pop|O\s*\(\s*1\s*\)", re.I),
            "Độ phức tạp thời gian của các thao tác push và pop trên Stack (cài đặt bằng danh sách liên kết hoặc mảng cố định) là bao nhiêu?",
            "O(1)", ["O(log n)", "O(n)", "O(n log n)"],
            "Thao tác push và pop chỉ cập nhật trực tiếp phần tử ở đỉnh ngăn xếp (top), nên tốn thời gian hằng số O(1).",
        ),
        (
            ("heap", "đống", "priority queue", "hàng đợi ưu tiên"),
            "build_heap", "time",
            re.compile(r"\b(?:heap|đống|build[_ -]?heap|heapify)\b", re.I),
            re.compile(r"O\s*\(\s*n\s*\)|bottom[- ]?up|tuyến tính|linear", re.I),
            "Độ phức tạp thời gian xây dựng một Binary Heap từ mảng n phần tử chưa sắp xếp theo phương pháp bottom-up (build-heap dùng sift-down) là bao nhiêu?",
            "O(n)", ["O(n log n)", "O(log n)", "O(n^2)"],
            "Phân tích tổng chiều cao các nút theo phương pháp bottom-up cho thấy phần lớn nút ở gần lá có chiều cao nhỏ, nên tổng chi phí build-heap là O(n).",
        ),
        (
            ("bst", "binary search tree", "nhị phân tìm kiếm"),
            "bst_search", "avg_time",
            re.compile(r"\b(?:bst|binary search tree|nhị phân tìm kiếm)\b", re.I),
            re.compile(r"O\s*\(\s*log\s*n\s*\)|cân bằng|balanced|chiều cao|height", re.I),
            "Khi một cây nhị phân tìm kiếm (BST) gồm n nút có chiều cao cân bằng h = O(log n), độ phức tạp thời gian tìm kiếm một khóa là bao nhiêu?",
            "O(log n)", ["O(1)", "O(n^2)", "O(n log n)"],
            "Mỗi bước tìm kiếm trong BST đi xuống một mức của cây theo phép so sánh với khóa nút hiện tại, nên khi chiều cao h = O(log n) chi phí là O(log n).",
        ),
    ]
    for triggers, alg_key, facet, alg_re, val_re, stem, corr, dists, expl in complexity_templates:
        if len(results) >= max_count:
            break
        if alg_key == "binary_search":
            matched_topic = bool(_binary_search_only_re.search(topic_and_concepts))
        else:
            matched_topic = any(t in topic_and_concepts for t in triggers)
        if matched_topic:
            hit = _find_evidence_for_template(evidence, [alg_re, val_re])
            if hit:
                lbl, quote = hit
                _try_emit(
                    spec={"solver_kind": "complexity_fact", "algorithm": alg_key, "facet": facet},
                    question=stem,
                    correct_opt=corr,
                    distractors=dists,
                    explanation=expl,
                    source_label=lbl,
                    quote=quote,
                )

    # Phase A1: Additional evidence-grounded algorithmic trace templates (AVL, Dijkstra, BFS dist, Merge, Heap extract, Hash alpha)
    if len(results) < max_count and "avl" in topic_and_concepts:
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\bavl\b", re.I), re.compile(r"xoay|rotat|cân bằng|balance|height|chiều cao", re.I)],
        )
        if hit:
            lbl, quote = hit
            ans_rot = solve_avl_rotation(3, 1, 1, 2)
            _try_emit(
                spec={"solver_kind": "avl_rotation", "left_height": 3, "right_height": 1, "child_left_height": 1, "child_right_height": 2},
                question=(
                    "Xét một nút gốc X trong cây AVL có chiều cao cây con trái bằng 3, cây con phải bằng 1 (lệch trái). "
                    "Con trái của X có chiều cao nhánh trái bằng 1 và nhánh phải bằng 2. Phép xoay nào cần thực hiện để tái cân bằng nút X?"
                ),
                correct_opt="Xoay kép Trái-Phải (LR)",
                distractors=["Xoay đơn Phải (LL)", "Xoay đơn Trái (RR)", "Xoay kép Phải-Trái (RL)"],
                explanation=(
                    f"Hệ số cân bằng tại X là 3 - 1 = +2 (lệch trái), còn tại con trái là 1 - 2 = -1 (lệch phải), "
                    f"thuộc trường hợp {ans_rot} nên cần xoay kép Trái-Phải (Left-Right)."
                ),
                source_label=lbl,
                quote=quote,
            )

    if len(results) < max_count and "dijkstra" in topic_and_concepts:
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\bdijkstra\b", re.I), re.compile(r"ngắn nhất|shortest|trọng số|weight|relax", re.I)],
        )
        if hit:
            lbl, quote = hit
            edges = [("A", "B", 2), ("A", "C", 5), ("B", "C", 1), ("B", "D", 4), ("C", "D", 1)]
            dist = solve_dijkstra_distances(edges, "A")
            _try_emit(
                spec={"solver_kind": "dijkstra_distances", "edges": edges, "start": "A", "target": "D"},
                question=(
                    "Cho đồ thị có hướng trọng số không âm gồm các cạnh (u -> v, w): "
                    "(A->B, 2), (A->C, 5), (B->C, 1), (B->D, 4), (C->D, 1). "
                    "Chạy thuật toán Dijkstra từ đỉnh nguồn A, khoảng cách ngắn nhất tới đỉnh D là bao nhiêu?"
                ),
                correct_opt=str(dist["D"]),
                distractors=["6", "5", "7"],
                explanation=(
                    f"Từ A: d(B)=2, d(C)=min(5, 2+1)=3 qua B, rồi d(D)=min(2+4, 3+1)={dist['D']} theo đường A -> B -> C -> D."
                ),
                source_label=lbl,
                quote=quote,
            )

    if len(results) < max_count and any(k in topic_and_concepts for k in ("bfs", "breadth", "chiều rộng")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:bfs|breadth[- ]?first|chiều rộng)\b", re.I), re.compile(r"ngắn nhất|shortest|unweighted|không trọng số", re.I)],
        )
        if hit:
            lbl, quote = hit
            adj = {"S": ["A", "B"], "A": ["C"], "B": ["C", "D"], "C": ["E"], "D": ["E"], "E": []}
            d_bfs = solve_bfs_distances(adj, "S")
            _try_emit(
                spec={"solver_kind": "bfs_distances", "adj": adj, "start": "S", "target": "E"},
                question=(
                    "Cho đồ thị có hướng không trọng số với danh sách kề: S:[A,B], A:[C], B:[C,D], C:[E], D:[E], E:[]. "
                    "Dùng thuật toán BFS xuất phát từ S, số cạnh ít nhất (khoảng cách ngắn nhất) từ S đến E là bao nhiêu?"
                ),
                correct_opt=str(d_bfs["E"]),
                distractors=["2", "4", "5"],
                explanation=(
                    f"BFS duyệt theo từng lớp: lớp 0={{S}}, lớp 1={{A,B}}, lớp 2={{C,D}}, lớp 3={{E}}, nên khoảng cách ngắn nhất từ S đến E là {d_bfs['E']} cạnh."
                ),
                source_label=lbl,
                quote=quote,
            )

    if len(results) < max_count and any(k in topic_and_concepts for k in ("merge sort", "mergesort", "sắp xếp trộn")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\bmerge\s*sort\b|sắp xếp trộn", re.I), re.compile(r"trộn|merge|chia|divide", re.I)],
        )
        if hit:
            lbl, quote = hit
            merged = solve_merge_step([2, 7, 11], [3, 5, 9])
            _try_emit(
                spec={"solver_kind": "merge_step", "left": [2, 7, 11], "right": [3, 5, 9]},
                question=(
                    "Trong bước trộn (Merge) của thuật toán Merge Sort, khi hợp nhất hai mảng con đã sắp xếp tăng dần "
                    "L = [2, 7, 11] và R = [3, 5, 9], mảng kết quả tăng dần thu được là gì?"
                ),
                correct_opt=_format_list(merged),
                distractors=[
                    _format_list([2, 3, 7, 5, 9, 11]),
                    _format_list([2, 3, 5, 9, 7, 11]),
                    _format_list([2, 7, 11, 3, 5, 9]),
                ],
                explanation=f"So sánh lần lượt phần tử đầu của hai mảng con tăng dần và chọn giá trị nhỏ hơn thu được {_format_list(merged)}.",
                source_label=lbl,
                quote=quote,
            )

    if len(results) < max_count and any(k in topic_and_concepts for k in ("heap", "đống", "priority queue", "hàng đợi ưu tiên")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:heap|đống|priority queue)\b", re.I), re.compile(r"extract|delete|xóa|min|heapify|sift", re.I)],
        )
        if hit:
            lbl, quote = hit
            after_ext = solve_min_heap_extract([10, 15, 30, 25, 20])
            _try_emit(
                spec={"solver_kind": "min_heap_extract", "heap": [10, 15, 30, 25, 20]},
                question=(
                    "Cho một Binary Min-Heap biểu diễn bằng mảng 0-based [10, 15, 30, 25, 20]. "
                    "Sau khi thực hiện một thao tác rút phần tử nhỏ nhất (extract-min: đưa phần tử cuối lên gốc rồi sift-down), "
                    "mảng 0-based của Min-Heap trở thành gì?"
                ),
                correct_opt=_format_list(after_ext),
                distractors=[
                    _format_list([15, 25, 30, 20]),
                    _format_list([20, 15, 30, 25]),
                    _format_list([15, 30, 25, 20]),
                ],
                explanation=f"Đưa 20 lên gốc thay 10 thành [20, 15, 30, 25], sau đó hoán đổi 20 với con nhỏ hơn là 15 thu được {_format_list(after_ext)}.",
                source_label=lbl,
                quote=quote,
            )

    if len(results) < max_count and any(k in topic_and_concepts for k in ("hash", "băm")):
        hit = _find_evidence_for_template(
            evidence,
            [re.compile(r"\b(?:hash|bảng băm)\b", re.I), re.compile(r"load factor|hệ số tải|alpha|kích thước|bucket|slot", re.I)],
        )
        if hit:
            lbl, quote = hit
            alpha = solve_load_factor(15, 20)
            _try_emit(
                spec={"solver_kind": "load_factor", "num_keys": 15, "table_size": 20},
                question=(
                    "Một bảng băm (Hash Table) có kích thước m = 20 ô đang lưu trữ n = 15 khóa. "
                    "Hệ số tải (load factor α = n / m) của bảng băm này bằng bao nhiêu?"
                ),
                correct_opt=alpha,
                distractors=["1.33", "0.50", "0.25"],
                explanation=f"Hệ số tải được tính bằng α = n / m = 15 / 20 = {alpha}.",
                source_label=lbl,
                quote=quote,
            )

    return results
