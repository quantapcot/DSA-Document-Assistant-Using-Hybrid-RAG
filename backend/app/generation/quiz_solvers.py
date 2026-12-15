"""Safe, pure-Python deterministic DSA solvers for quiz verification.

Explicitly supported problem formats only; NEVER executes arbitrary generated code.
"""
from __future__ import annotations

from collections import deque
from difflib import SequenceMatcher
import heapq
import random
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


def solve_quicksort_partition(arr: Sequence[int]) -> tuple[list[int], int]:
    """Perform Lomuto partition using the last element as pivot and return (partitioned_arr, pivot_index)."""
    nums = list(_require_int_seq(arr, "arr"))
    if not nums:
        raise ValueError("Quick Sort partition requires a non-empty array")
    pivot = nums[-1]
    i = -1
    for j in range(len(nums) - 1):
        if nums[j] <= pivot:
            i += 1
            nums[i], nums[j] = nums[j], nums[i]
    pivot_idx = i + 1
    nums[pivot_idx], nums[-1] = nums[-1], nums[pivot_idx]
    return nums, pivot_idx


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
    "quicksort_partition",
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
            tbl = solve_linear_probing(spec["keys"], _require_int(spec["table_size"], "table_size"))
            if spec.get("query_key") is not None:
                ans = tbl.index(_require_int(spec["query_key"], "query_key"))
            else:
                ans = tbl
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
        elif kind == "quicksort_partition":
            ans, _ = solve_quicksort_partition(spec["arr"])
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
    seed: int | None = None,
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
    rng = random.Random(seed) if seed is not None else random.Random()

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
        clean_correct = correct_opt.strip()
        options = [clean_correct, *unique_distractors]
        rng.shuffle(options)
        correct_index = options.index(clean_correct)
        results.append({
            "slot": slot,
            "question": question,
            "options": options,
            "correct_index": correct_index,
            "explanation": explanation,
            "sources": [source_label],
            "quote": quote,
            "solver_kind": spec["solver_kind"],
            "problem_spec": spec,
            "question_source": "solver_verified",
            "question_type": "complexity" if spec["solver_kind"] == "complexity_fact" else "trace",
            "cognitive_level": "understand" if spec["solver_kind"] == "complexity_fact" else "apply",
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


# ==============================================================================
# STATE 8.4 PHASE 3 — PARAMETERIZED SEEDED DETERMINISTIC SOLVERS (AIG)
# Safe pure-Python generators: varied valid inputs, common-mistake distractors,
# shuffled option positions, strict verification via `verify_deterministic_problem`.
# NEVER uses eval/exec. NEVER fabricates citations.
# ==============================================================================

def _norm_stem(text: str) -> str:
    return " ".join((text or "").casefold().split())


def _is_stem_avoided(stem: str, avoid_norms: Sequence[str]) -> bool:
    ns = _norm_stem(stem)
    return any(SequenceMatcher(None, ns, prior).ratio() >= 0.84 for prior in avoid_norms)


def _gen_bst_traversal(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(12):
        keys = rng.sample(range(12, 96), 6)
        # Ensure root has both left and right children so preorder/inorder/postorder are all distinct
        root = keys[0]
        if not (any(k < root for k in keys[1:]) and any(k > root for k in keys[1:])):
            continue
        pre = solve_bst_traversal(keys, "preorder")
        ino = solve_bst_traversal(keys, "inorder")
        post = solve_bst_traversal(keys, "postorder")
        if len({_format_list(pre), _format_list(ino), _format_list(post)}) < 3:
            continue
        order = rng.choice(["preorder", "inorder", "postorder"])
        ans_map = {"preorder": pre, "inorder": ino, "postorder": post}
        label_map = {
            "preorder": "Preorder (Nút - Trái - Phải)",
            "inorder": "Inorder (Trái - Nút - Phải)",
            "postorder": "Postorder (Trái - Phải - Nút)",
        }
        correct = ans_map[order]
        # Distractors: the other two standard traversals + insertion order or reversed
        other_traversals = [_format_list(v) for k, v in ans_map.items() if k != order]
        extra = [_format_list(keys), _format_list(list(reversed(correct)))]
        return {
            "spec": {"solver_kind": "bst_traversal", "keys": keys, "order": order},
            "question": (
                f"Chèn lần lượt các khóa {_format_list(keys)} vào một cây nhị phân tìm kiếm (BST) ban đầu rỗng. "
                f"Kết quả duyệt cây theo thứ tự {label_map[order]} là dãy nào?"
            ),
            "correct_opt": _format_list(correct),
            "distractors": [*other_traversals, *extra],
            "explanation": (
                f"Với gốc {keys[0]}, sau khi chèn tuần tự {_format_list(keys)} theo bất biến BST "
                f"(nhánh trái < nút < nhánh phải), phép duyệt {label_map[order]} thu được {_format_list(correct)}."
            ),
        }
    return None


def _gen_linear_probing(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(16):
        size = rng.choice([7, 11])
        base = rng.randrange(0, size)
        # Guarantee at least 2 keys collide at `base`
        k1 = base + size * rng.randint(1, 3)
        k2 = base + size * rng.randint(4, 6)
        k3 = (base + 1) % size + size * rng.randint(1, 5)
        k4 = (base + rng.randint(2, size - 2)) % size + size * rng.randint(1, 5)
        keys = [k1, k2, k3, k4]
        if len(set(keys)) != 4:
            continue
        table = solve_linear_probing(keys, size)
        target_key = k3
        target_idx = table.index(target_key)
        raw_idx = target_key % size
        if target_idx == raw_idx:
            continue
        # Common mistakes: ignoring collision (raw_idx), off-by-one, or quadratic step
        d_cands = [
            f"Chỉ số {raw_idx}",
            f"Chỉ số {(target_idx + 1) % size}",
            f"Chỉ số {(raw_idx + 2) % size}",
            f"Chỉ số {(target_idx - 1) % size}",
        ]
        return {
            "spec": {"solver_kind": "linear_probing", "keys": keys, "table_size": size, "query_key": target_key},
            "question": (
                f"Xét bảng băm (Hash Table) kích thước M = {size} (chỉ số 0..{size - 1}) dùng hàm băm h(k) = k mod {size} "
                f"và xử lý đụng độ bằng dò tuyến tính (Linear Probing). Chèn lần lượt các khóa {_format_list(keys)} vào bảng rỗng. "
                f"Khóa {target_key} sẽ được lưu ở chỉ số nào?"
            ),
            "correct_opt": f"Chỉ số {target_idx}",
            "distractors": d_cands,
            "explanation": (
                f"Chèn {k1} vào ô {k1 % size}, {k2} đụng độ tại {k2 % size} nên dời sang ô {(k2 % size + 1) % size}; "
                f"khi chèn {target_key}, ô ban đầu h({target_key}) = {raw_idx} đã bị chiếm nên dò tuyến tính đặt {target_key} tại chỉ số {target_idx}."
            ),
        }
    return None


def _gen_load_factor(rng: random.Random) -> dict[str, Any]:
    size = rng.choice([8, 10, 16, 20, 25, 40])
    num_keys = rng.randint(max(3, size // 4), size - 2)
    alpha = solve_load_factor(num_keys, size)
    d1 = f"{size / num_keys:.2f}"
    d2 = f"{max(0.05, (num_keys / size) / 2):.2f}"
    d3 = f"{min(0.99, (num_keys + 2) / size):.2f}"
    d4 = f"{max(0.05, (num_keys - 2) / size):.2f}"
    return {
        "spec": {"solver_kind": "load_factor", "num_keys": num_keys, "table_size": size},
        "question": (
            f"Một bảng băm (Hash Table) có kích thước m = {size} ô đang lưu trữ n = {num_keys} khóa. "
            "Hệ số tải (load factor α = n / m, làm tròn 2 chữ số thập phân) bằng bao nhiêu?"
        ),
        "correct_opt": alpha,
        "distractors": [d1, d2, d3, d4],
        "explanation": f"Hệ số tải của bảng băm được tính theo công thức α = n / m = {num_keys} / {size} = {alpha}.",
    }


def _gen_min_heap_insert(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(12):
        keys = rng.sample(range(5, 60), 5)
        heap = solve_min_heap_insert(keys)
        sorted_k = sorted(keys)
        if heap == keys or heap == sorted_k:
            continue
        return {
            "spec": {"solver_kind": "min_heap_insert", "keys": keys},
            "question": (
                f"Chèn lần lượt các khóa {_format_list(keys)} vào một Binary Min-Heap ban đầu rỗng (mảng 0-based). "
                "Mảng biểu diễn Min-Heap sau khi hoàn tất tất cả phép chèn là gì?"
            ),
            "correct_opt": _format_list(heap),
            "distractors": [
                _format_list(sorted_k),
                _format_list(keys),
                _format_list([heap[0], *reversed(heap[1:])]),
                _format_list(list(reversed(sorted_k))),
            ],
            "explanation": (
                f"Mỗi lần chèn phần tử mới vào cuối mảng và đẩy lên (sift-up) khi nhỏ hơn nút cha tại (i - 1) // 2, "
                f"mảng 0-based của Min-Heap sau 5 phép chèn là {_format_list(heap)}."
            ),
        }
    return None


def _gen_min_heap_extract(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(12):
        raw = rng.sample(range(6, 65), 5)
        heap = solve_min_heap_insert(raw)
        after = solve_min_heap_extract(heap)
        no_sift = [heap[-1], *heap[1:-1]]
        shifted = heap[1:]
        if after == no_sift or after == shifted:
            continue
        return {
            "spec": {"solver_kind": "min_heap_extract", "heap": heap},
            "question": (
                f"Cho một Binary Min-Heap biểu diễn bằng mảng 0-based {_format_list(heap)}. "
                "Sau khi thực hiện một thao tác rút phần tử nhỏ nhất (extract-min: đưa phần tử cuối lên gốc rồi sift-down), "
                "mảng 0-based của Min-Heap trở thành gì?"
            ),
            "correct_opt": _format_list(after),
            "distractors": [
                _format_list(no_sift),
                _format_list(shifted),
                _format_list(sorted(after)),
                _format_list([after[0], *reversed(after[1:])]),
            ],
            "explanation": (
                f"Thay gốc {heap[0]} bằng phần tử cuối {heap[-1]} tạo mảng tạm {_format_list(no_sift)}, "
                f"sau đó sift-down xuống con nhỏ hơn thu được {_format_list(after)}."
            ),
        }
    return None


def _gen_stack_sequence(rng: random.Random) -> dict[str, Any]:
    vals = rng.sample(range(10, 90), 4)
    a, b, c, d = vals
    ops = [["push", a], ["push", b], ["pop"], ["push", c], ["push", d], ["pop"]]
    final_stack = solve_stack_ops(ops)
    ops_desc = ", ".join(f"{op[0]}({op[1]})" if len(op) > 1 else f"{op[0]}()" for op in ops)
    return {
        "spec": {"solver_kind": "stack_ops", "ops": ops},
        "question": (
            f"Cho một ngăn xếp (Stack - LIFO) ban đầu rỗng, thực hiện lần lượt các thao tác: {ops_desc}. "
            "Trạng thái ngăn xếp (từ đáy lên đỉnh) sau khi kết thúc là gì?"
        ),
        "correct_opt": _format_list(final_stack),
        "distractors": [
            _format_list([c, d]),
            _format_list([c, a]),
            _format_list([a, b]),
            _format_list([a, d]),
        ],
        "explanation": (
            f"Theo nguyên tắc LIFO: push({a}), push({b}) → [{a}, {b}]; pop() lấy {b} → [{a}]; "
            f"push({c}), push({d}) → [{a}, {c}, {d}]; pop() lấy {d} → còn lại {_format_list(final_stack)}."
        ),
    }


def _gen_queue_sequence(rng: random.Random) -> dict[str, Any]:
    vals = rng.sample(range(10, 90), 4)
    a, b, c, d = vals
    ops = [["enqueue", a], ["enqueue", b], ["dequeue"], ["enqueue", c], ["enqueue", d], ["dequeue"]]
    final_q = solve_queue_ops(ops)
    ops_desc = ", ".join(f"{op[0]}({op[1]})" if len(op) > 1 else f"{op[0]}()" for op in ops)
    return {
        "spec": {"solver_kind": "queue_ops", "ops": ops},
        "question": (
            f"Cho một hàng đợi (Queue - FIFO) ban đầu rỗng, thực hiện lần lượt các thao tác: {ops_desc}. "
            "Trạng thái hàng đợi (từ đầu đến cuối) sau khi kết thúc là gì?"
        ),
        "correct_opt": _format_list(final_q),
        "distractors": [
            _format_list([a, c]),
            _format_list([d, c]),
            _format_list([b, c]),
            _format_list([b, d]),
        ],
        "explanation": (
            f"Theo nguyên tắc FIFO: enqueue({a}), enqueue({b}) → [{a}, {b}]; dequeue() lấy {a} → [{b}]; "
            f"enqueue({c}), enqueue({d}) → [{b}, {c}, {d}]; dequeue() lấy {b} → còn lại {_format_list(final_q)}."
        ),
    }


def _answer_matches_option(expected: Any, option: str) -> bool:
    opt_norm = option.strip().casefold()
    if isinstance(expected, list):
        fmt = _format_list(expected).strip().casefold()
        if fmt in opt_norm:
            return True
    exp_str = str(expected).strip().casefold()
    return bool(exp_str) and exp_str in opt_norm


def _gen_bfs_order(rng: random.Random) -> dict[str, Any] | None:
    label_sets = [
        ("A", "B", "C", "D", "E", "F"),
        ("S", "T", "U", "V", "W", "X"),
        ("M", "N", "P", "Q", "R", "T"),
    ]
    v0, v1, v2, v3, v4, v5 = rng.choice(label_sets)
    templates = [
        {v0: [v1, v2], v1: [v3, v4], v2: [v5], v3: [], v4: [], v5: []},
        {v0: [v1, v3], v1: [v2, v4], v2: [], v3: [v5], v4: [], v5: []},
        {v0: [v2, v3], v1: [], v2: [v1, v4], v3: [v5], v4: [], v5: []},
        {v0: [v1, v2], v1: [v3], v2: [v4, v5], v3: [v5], v4: [], v5: []},
    ]
    adj = rng.choice(templates)
    bfs = solve_bfs_order(adj, v0)
    dfs = solve_dfs_order(adj, v0)
    if bfs == dfs:
        return None
    adj_desc = ", ".join(f"{u}:[{','.join(vs)}]" for u, vs in adj.items())
    return {
        "spec": {"solver_kind": "bfs_order", "adj": adj, "start": v0},
        "question": (
            f"Cho đồ thị có hướng với danh sách kề (duyệt đỉnh kề theo thứ tự bảng chữ cái): {adj_desc}. "
            f"Thứ tự thăm đỉnh của thuật toán BFS xuất phát từ đỉnh {v0} là dãy nào?"
        ),
        "correct_opt": _format_list(bfs),
        "distractors": [
            _format_list(dfs),
            _format_list([v0, *reversed(bfs[1:])]),
            _format_list([bfs[0], bfs[2], bfs[1], *bfs[3:]]),
            _format_list([bfs[0], bfs[1], bfs[3], bfs[2], *bfs[4:]]),
        ],
        "explanation": (
            f"BFS dùng hàng đợi FIFO duyệt theo từng lớp khoảng cách từ {v0} (ưu tiên đỉnh kề nhỏ hơn theo bảng chữ cái), "
            f"nên thứ tự thăm là {_format_list(bfs)} (khác với DFS là {_format_list(dfs)})."
        ),
    }


def _gen_dfs_order(rng: random.Random) -> dict[str, Any] | None:
    label_sets = [
        ("A", "B", "C", "D", "E", "F"),
        ("S", "T", "U", "V", "W", "X"),
        ("M", "N", "P", "Q", "R", "T"),
    ]
    v0, v1, v2, v3, v4, v5 = rng.choice(label_sets)
    templates = [
        {v0: [v1, v2], v1: [v3, v4], v2: [v5], v3: [], v4: [], v5: []},
        {v0: [v1, v3], v1: [v2, v4], v2: [], v3: [v5], v4: [], v5: []},
        {v0: [v1, v2], v1: [v4], v2: [v3, v5], v3: [], v4: [v5], v5: []},
    ]
    adj = rng.choice(templates)
    dfs = solve_dfs_order(adj, v0)
    bfs = solve_bfs_order(adj, v0)
    if dfs == bfs:
        return None
    adj_desc = ", ".join(f"{u}:[{','.join(vs)}]" for u, vs in adj.items())
    return {
        "spec": {"solver_kind": "dfs_order", "adj": adj, "start": v0},
        "question": (
            f"Cho đồ thị có hướng với danh sách kề (duyệt đỉnh kề theo thứ tự bảng chữ cái): {adj_desc}. "
            f"Thứ tự thăm đỉnh của thuật toán DFS đệ quy xuất phát từ đỉnh {v0} là dãy nào?"
        ),
        "correct_opt": _format_list(dfs),
        "distractors": [
            _format_list(bfs),
            _format_list([v0, *reversed(dfs[1:])]),
            _format_list([dfs[0], dfs[2], dfs[1], *dfs[3:]]),
            _format_list([dfs[0], dfs[1], dfs[3], dfs[2], *dfs[4:]]),
        ],
        "explanation": (
            f"DFS đệ quy đi sâu hết nhánh của đỉnh kề đầu tiên trước khi quay lui sang nhánh kế tiếp, "
            f"thu được thứ tự {_format_list(dfs)} (khác với BFS là {_format_list(bfs)})."
        ),
    }


def _gen_dijkstra(rng: random.Random) -> dict[str, Any]:
    w_ab = rng.randint(1, 4)
    w_bc = rng.randint(1, 3)
    w_cd = rng.randint(1, 3)
    detour = w_ab + w_bc + w_cd
    w_ac = w_ab + w_bc + rng.randint(2, 5)
    w_bd = w_bc + w_cd + rng.randint(2, 5)
    edges = [("A", "B", w_ab), ("A", "C", w_ac), ("B", "C", w_bc), ("B", "D", w_bd), ("C", "D", w_cd)]
    dist = solve_dijkstra_distances(edges, "A")
    ans = dist["D"]
    edges_str = ", ".join(f"({u}->{v}, {w})" for u, v, w in edges)
    return {
        "spec": {"solver_kind": "dijkstra_distances", "edges": edges, "start": "A", "target": "D"},
        "question": (
            f"Cho đồ thị có hướng trọng số không âm gồm các cạnh (u -> v, w): {edges_str}. "
            "Chạy thuật toán Dijkstra từ đỉnh nguồn A, khoảng cách ngắn nhất từ A tới D là bao nhiêu?"
        ),
        "correct_opt": str(ans),
        "distractors": [
            str(w_ab + w_bd),  # direct from B without relaxing through C
            str(w_ac + w_cd),  # direct from A->C->D
            str(ans + 1),
            str(max(1, ans - 1)),
        ],
        "explanation": (
            f"Từ A: d(B) = {w_ab}, cập nhật d(C) = min({w_ac}, {w_ab} + {w_bc}) = {dist['C']} qua B, "
            f"sau đó d(D) = min({w_ab} + {w_bd}, {dist['C']} + {w_cd}) = {ans} theo đường đi A -> B -> C -> D."
        ),
    }


def _gen_avl_rotation(rng: random.Random) -> dict[str, Any]:
    cases = [
        ("LL", (3, 1, 2, 1), "Xoay đơn Phải (LL)", "lệch trái tại gốc (+2) và con trái lệch trái (+1)"),
        ("LR", (3, 1, 1, 2), "Xoay kép Trái-Phải (LR)", "lệch trái tại gốc (+2) và con trái lệch phải (-1)"),
        ("RR", (1, 3, 1, 2), "Xoay đơn Trái (RR)", "lệch phải tại gốc (-2) và con phải lệch phải (-1)"),
        ("RL", (1, 3, 2, 1), "Xoay kép Phải-Trái (RL)", "lệch phải tại gốc (-2) và con phải lệch trái (+1)"),
    ]
    code, (lh, rh, clh, crh), label, reason_vi = rng.choice(cases)
    ans = solve_avl_rotation(lh, rh, clh, crh)
    side_vi = "con trái" if lh > rh else "con phải"
    all_labels = [c[2] for c in cases]
    distractors = [lbl for lbl in all_labels if lbl != label]
    return {
        "spec": {
            "solver_kind": "avl_rotation",
            "left_height": lh,
            "right_height": rh,
            "child_left_height": clh,
            "child_right_height": crh,
        },
        "question": (
            f"Xét nút X trong cây AVL có chiều cao cây con trái bằng {lh}, chiều cao cây con phải bằng {rh}. "
            f"Nút {side_vi} của X có chiều cao nhánh trái bằng {clh} và nhánh phải bằng {crh}. "
            "Phép xoay nào cần thực hiện để tái cân bằng tại X?"
        ),
        "correct_opt": label,
        "distractors": distractors,
        "explanation": (
            f"Hệ số cân bằng tại X là {lh} - {rh} = {lh - rh:+d}, tại {side_vi} là {clh} - {crh} = {clh - crh:+d} "
            f"({reason_vi}), thuộc trường hợp {ans} nên cần {label}."
        ),
    }


def _gen_merge_step(rng: random.Random) -> dict[str, Any]:
    pool = rng.sample(range(1, 40), 6)
    left = sorted(pool[:3])
    right = sorted(pool[3:])
    merged = solve_merge_step(left, right)
    return {
        "spec": {"solver_kind": "merge_step", "left": left, "right": right},
        "question": (
            f"Trong bước trộn (Merge) của thuật toán Merge Sort, khi hợp nhất hai mảng con đã sắp xếp tăng dần "
            f"L = {_format_list(left)} và R = {_format_list(right)}, mảng kết quả tăng dần thu được là gì?"
        ),
        "correct_opt": _format_list(merged),
        "distractors": [
            _format_list(left + right),
            _format_list(right + left),
            _format_list([merged[0], merged[2], merged[1], *merged[3:]]),
            _format_list(list(reversed(merged))),
        ],
        "explanation": (
            f"So sánh lần lượt phần tử đầu chưa xét của L = {_format_list(left)} và R = {_format_list(right)} "
            f"và đưa giá trị nhỏ hơn vào kết quả thu được {_format_list(merged)}."
        ),
    }


def _gen_quicksort_partition(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(12):
        arr = rng.sample(range(5, 50), 5)
        part, p_idx = solve_quicksort_partition(arr)
        if p_idx in (0, len(arr) - 1) or part == arr:
            continue
        pivot = arr[-1]
        return {
            "spec": {"solver_kind": "quicksort_partition", "arr": arr},
            "question": (
                f"Áp dụng phân hoạch Lomuto (chọn phần tử cuối làm pivot = {pivot}) cho mảng 0-based "
                f"{_format_list(arr)} trong thuật toán Quick Sort. Sau lần phân hoạch đầu tiên, mảng trở thành gì?"
            ),
            "correct_opt": _format_list(part),
            "distractors": [
                _format_list(sorted(arr)),
                _format_list([pivot, *[x for x in arr[:-1]]]),
                _format_list([x for x in arr[:-1] if x > pivot] + [pivot] + [x for x in arr[:-1] if x <= pivot]),
                _format_list(arr),
            ],
            "explanation": (
                f"Phân hoạch Lomuto với pivot = {pivot} đưa các phần tử <= {pivot} về bên trái theo thứ tự duyệt "
                f"và đặt pivot tại chỉ số {p_idx}, thu được {_format_list(part)}."
            ),
        }
    return None


def _gen_binary_search_probes(rng: random.Random) -> dict[str, Any] | None:
    for _ in range(12):
        arr = sorted(rng.sample(range(4, 80), 7))
        idx = rng.choice([0, 1, 2, 4, 5, 6])
        target = arr[idx]
        mids = solve_binary_search_trace(arr, target)
        if len(mids) < 2:
            continue
        return {
            "spec": {"solver_kind": "binary_search_trace", "arr": arr, "target": target},
            "question": (
                f"Thực hiện tìm kiếm nhị phân (Binary Search, 0-based, mid = left + (right - left) // 2) để tìm "
                f"target = {target} trong mảng đã sắp xếp {_format_list(arr)}. "
                "Dãy các chỉ số mid được kiểm tra lần lượt là gì?"
            ),
            "correct_opt": _format_list(mids),
            "distractors": [
                _format_list([3, idx]) if mids != [3, idx] else _format_list([3, 4, idx]),
                _format_list(list(range(len(mids)))),
                _format_list(list(reversed(mids))),
                _format_list([*mids[:-1], (idx + 1) % len(arr)]),
            ],
            "explanation": (
                f"Khởi tạo left = 0, right = {len(arr) - 1}, tính mid = left + (right - left) // 2 ở mỗi bước "
                f"và thu hẹp nửa mảng chứa {target}, thu được dãy chỉ số mid là {_format_list(mids)}."
            ),
        }
    return None


_TOPIC_SOLVER_REGISTRY: tuple[tuple[tuple[str, ...], Any], ...] = (
    (("bst", "binary search tree", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân"), _gen_bst_traversal),
    (("linear probing", "hash", "bảng băm", "băm", "open addressing"), _gen_linear_probing),
    (("hash", "bảng băm", "băm", "load factor"), _gen_load_factor),
    (("heap", "đống", "priority queue", "hàng đợi ưu tiên"), _gen_min_heap_insert),
    (("heap", "đống", "priority queue", "hàng đợi ưu tiên"), _gen_min_heap_extract),
    (("stack", "ngăn xếp", "lifo"), _gen_stack_sequence),
    (("queue", "hàng đợi", "fifo"), _gen_queue_sequence),
    (("bfs", "breadth", "chiều rộng"), _gen_bfs_order),
    (("dfs", "depth", "chiều sâu"), _gen_dfs_order),
    (("dijkstra",), _gen_dijkstra),
    (("avl",), _gen_avl_rotation),
    (("merge sort", "mergesort", "sắp xếp trộn"), _gen_merge_step),
    (("quick sort", "quicksort", "sắp xếp nhanh"), _gen_quicksort_partition),
    (("binary search", "tìm kiếm nhị phân"), _gen_binary_search_probes),
)


# ==============================================================================
# STATE 8.4 P0 — VERIFIED PARAMETERIZED BUG DETECTION PATTERNS (STATIC, NO EVAL)
# Each snippet is a textbook-verified Python implementation with ONE genuine,
# unmistakable logic/boundary bug and concrete counterexample — eliminating
# LLM hallucinations that claim a bug on correct code.
# ==============================================================================

def _bug_bst_delete_no_reattach(rng: random.Random) -> dict[str, Any]:
    root_k = rng.choice([15, 20, 30, 50])
    left_k = root_k - rng.choice([5, 8, 10])
    right_k = root_k + rng.choice([10, 12, 15])
    succ_k = root_k + rng.choice([3, 4, 5])
    return {
        "bug_kind": "bst_delete_duplicate_successor",
        "question": (
            f"Đoạn mã Python sau cài đặt hàm xóa nút trong Binary Search Tree (BST), nhưng chứa đúng một lỗi logic. "
            f"Khi cây có các khóa [{root_k}, {left_k}, {right_k}, {succ_k}] và gọi `delete(root, {root_k})`, lỗi nào xảy ra?\n"
            "```python\n"
            "def delete(root, key):\n"
            "    if not root:\n"
            "        return None\n"
            "    if key < root.key:\n"
            "        root.left = delete(root.left, key)\n"
            "    elif key > root.key:\n"
            "        root.right = delete(root.right, key)\n"
            "    else:\n"
            "        if not root.left:\n"
            "            return root.right\n"
            "        if not root.right:\n"
            "            return root.left\n"
            "        succ = root.right\n"
            "        while succ.left:\n"
            "            succ = succ.left\n"
            "        root.key = succ.key\n"
            "    return root\n"
            "```"
        ),
        "correct_opt": (
            f"Sau khi gán `root.key = succ.key`, hàm quên xóa nút kế tiếp `{succ_k}` ở cây con phải "
            "(`root.right = delete(root.right, succ.key)`), khiến khóa bị trùng lặp trong BST."
        ),
        "distractors": [
            "Hàm trả về `None` ngay cả khi khóa cần xóa tồn tại ở cây con trái.",
            "Vòng lặp `while succ.left:` luôn chạy vô hạn vì BST có chu trình.",
            "Hàm không xử lý trường hợp nút bị xóa là nút lá (không có con nào).",
        ],
        "explanation": (
            f"Khi xóa nút có đủ 2 con ({root_k}), hàm chép khóa của inorder successor ({succ_k}) lên gốc "
            f"nhưng thiếu dòng `root.right = delete(root.right, succ.key)` nên khóa {succ_k} xuất hiện hai lần và vi phạm bất biến BST."
        ),
    }


def _bug_avl_missing_right_heavy(rng: random.Random) -> dict[str, Any]:
    k1 = rng.choice([10, 15, 20])
    k2, k3 = k1 + 10, k1 + 20
    return {
        "bug_kind": "avl_missing_rr_rebalance",
        "question": (
            f"Đoạn mã Python sau cài đặt chèn nút vào cây AVL (quy ước `bf = height(left) - height(right)`). "
            f"Khi chèn tuần tự `[{k1}, {k2}, {k3}]`, cây thu được bị mất cân bằng. Nguyên nhân chính xác là gì?\n"
            "```python\n"
            "def insert_avl(node, key):\n"
            "    if not node:\n"
            "        return Node(key)\n"
            "    if key < node.key:\n"
            "        node.left = insert_avl(node.left, key)\n"
            "    else:\n"
            "        node.right = insert_avl(node.right, key)\n"
            "    node.height = max(height(node.left), height(node.right)) + 1\n"
            "    bf = height(node.left) - height(node.right)\n"
            "    if bf > 1 and key < node.left.key:\n"
            "        return rotate_right(node)\n"
            "    return node\n"
            "```"
        ),
        "correct_opt": (
            "Hàm chỉ xử lý nhánh lệch trái (`bf > 1`), bỏ sót hoàn toàn nhánh lệch phải (`bf < -1`, "
            "cụ thể là trường hợp RR cần `rotate_left(node)`)."
        ),
        "distractors": [
            "Công thức `bf = height(node.left) - height(node.right)` sai dấu nên không thể nhận diện cây lệch.",
            "Đoạn mã cập nhật `node.height` trước khi gọi đệ quy chèn vào cây con.",
            "Hàm dùng `key < node.key` thay vì `key <= node.key` nên không chèn được các khóa tăng dần.",
        ],
        "explanation": (
            f"Chèn tăng dần [{k1}, {k2}, {k3}] tạo nhánh lệch phải tại gốc {k1} với bf = -2 (trường hợp RR). "
            "Hàm chỉ kiểm tra `bf > 1` và thiếu `if bf < -1 and key > node.right.key: return rotate_left(node)`."
        ),
    }


def _bug_merge_sort_missing_tail(rng: random.Random) -> dict[str, Any]:
    l_vals = sorted(rng.sample(range(2, 30), 3))
    r_vals = sorted(rng.sample(range(31, 60), 3))
    return {
        "bug_kind": "merge_sort_missing_remaining_elements",
        "question": (
            f"Đoạn mã hàm `merge(L, R)` của Merge Sort dưới đây chứa đúng một lỗi logic. "
            f"Với `L = {_format_list(l_vals)}` và `R = {_format_list(r_vals)}`, hàm trả về kết quả sai vì lý do nào?\n"
            "```python\n"
            "def merge(L, R):\n"
            "    res = []\n"
            "    i = j = 0\n"
            "    while i < len(L) and j < len(R):\n"
            "        if L[i] <= R[j]:\n"
            "            res.append(L[i])\n"
            "            i += 1\n"
            "        else:\n"
            "            res.append(R[j])\n"
            "            j += 1\n"
            "    return res\n"
            "```"
        ),
        "correct_opt": (
            "Sau vòng lặp `while`, hàm quên nối các phần tử còn dư ở `L[i:]` và `R[j:]` vào `res`, "
            f"nên toàn bộ phần tử còn lại của `R` ({_format_list(r_vals)}) bị mất."
        ),
        "distractors": [
            "Điều kiện `L[i] <= R[j]` làm mất tính ổn định (stability) của Merge Sort.",
            "Vòng lặp `while` bị lỗi `IndexError` ngay ở bước lặp đầu tiên khi `i = 0, j = 0`.",
            "Hàm cần sắp xếp lại `res` bằng `res.sort()` trước khi trả về.",
        ],
        "explanation": (
            f"Vì mọi phần tử của L đều nhỏ hơn R, vòng lặp dừng khi `i == len(L)` và `j == 0`; "
            "thiếu `res.extend(L[i:]); res.extend(R[j:])` làm mất sạch các phần tử còn lại của R."
        ),
    }


def _bug_binary_search_infinite_loop(rng: random.Random) -> dict[str, Any]:
    arr = sorted(rng.sample(range(5, 50), 5))
    target = arr[-1]
    return {
        "bug_kind": "binary_search_no_mid_plus_one",
        "question": (
            f"Đoạn mã Binary Search dưới đây tìm `target = {target}` trong mảng đã sắp xếp `arr = {_format_list(arr)}`. "
            "Lỗi logic nào khiến hàm rơi vào vòng lặp vô hạn?\n"
            "```python\n"
            "def binary_search(arr, target):\n"
            "    left, right = 0, len(arr) - 1\n"
            "    while left <= right:\n"
            "        mid = (left + right) // 2\n"
            "        if arr[mid] == target:\n"
            "            return mid\n"
            "        if arr[mid] < target:\n"
            "            left = mid\n"
            "        else:\n"
            "            right = mid - 1\n"
            "    return -1\n"
            "```"
        ),
        "correct_opt": (
            "Khi `arr[mid] < target`, hàm gán `left = mid` thay vì `left = mid + 1`; khi còn 2 phần tử "
            "(`left = 3, right = 4`), `mid = 3` không đổi dẫn tới vòng lặp vô hạn."
        ),
        "distractors": [
            "Biểu thức `mid = (left + right) // 2` luôn làm tròn lên nên bỏ qua phần tử đầu mảng.",
            "Điều kiện vòng lặp `while left <= right:` phải sửa thành `while left < right:` mới tìm được phần tử cuối.",
            "Hàm trả về `mid` thay vì `arr[mid]` nên kết quả bị sai.",
        ],
        "explanation": (
            f"Với mảng 5 phần tử và target = {target} (ở chỉ số 4), khi left = 3, right = 4 thì mid = (3+4)//2 = 3; "
            "vì arr[3] < target và `left = mid` giữ nguyên left = 3 nên vòng lặp chạy vô hạn. Cần sửa thành `left = mid + 1`."
        ),
    }


def _bug_bfs_uses_pop_instead_of_popleft(rng: random.Random) -> dict[str, Any]:
    start = rng.choice(["A", "S"])
    return {
        "bug_kind": "bfs_stack_pop_mistake",
        "question": (
            f"Đoạn mã Python sau nhằm cài đặt duyệt theo chiều rộng (BFS) từ đỉnh `'{start}'` bằng `collections.deque`, "
            "nhưng lại không duyệt theo từng lớp khoảng cách. Lỗi nằm ở đâu?\n"
            "```python\n"
            "from collections import deque\n"
            "def bfs(adj, start):\n"
            "    visited = {start}\n"
            "    q = deque([start])\n"
            "    order = []\n"
            "    while q:\n"
            "        u = q.pop()\n"
            "        order.append(u)\n"
            "        for v in adj[u]:\n"
            "            if v not in visited:\n"
            "                visited.add(v)\n"
            "                q.append(v)\n"
            "    return order\n"
            "```"
        ),
        "correct_opt": (
            "Hàm gọi `q.pop()` (lấy phần tử ở cuối theo LIFO như Stack) thay vì `q.popleft()` (lấy phần tử ở đầu theo FIFO của Queue)."
        ),
        "distractors": [
            "Đánh dấu `visited.add(v)` ngay khi đưa vào hàng đợi làm bỏ sót đỉnh kề.",
            "Không thể khởi tạo `deque([start])` với một phần tử ban đầu.",
            "Thứ tự `order.append(u)` trước vòng `for` làm đảo ngược toàn bộ kết quả BFS.",
        ],
        "explanation": (
            "BFS bắt buộc dùng hàng đợi FIFO (`q.popleft()`). Dùng `q.pop()` biến `deque` thành ngăn xếp LIFO "
            "nên thuật toán đi sâu từng nhánh thay vì duyệt theo từng lớp khoảng cách."
        ),
    }


def _bug_dijkstra_wrong_relax_sign(rng: random.Random) -> dict[str, Any]:
    start = rng.choice(["A", "S"])
    return {
        "bug_kind": "dijkstra_wrong_relax_comparison",
        "question": (
            f"Đoạn mã Python cài đặt vòng lặp giãn cạnh (relax) trong thuật toán Dijkstra từ đỉnh `'{start}'` "
            "(đồ thị trọng số không âm) chứa một lỗi logic nghiêm trọng. Lỗi đó là gì?\n"
            "```python\n"
            "import heapq\n"
            "def dijkstra(adj, start):\n"
            "    dist = {start: 0}\n"
            "    pq = [(0, start)]\n"
            "    while pq:\n"
            "        d, u = heapq.heappop(pq)\n"
            "        if d > dist.get(u, float('inf')):\n"
            "            continue\n"
            "        for v, w in adj[u]:\n"
            "            if d + w > dist.get(v, float('inf')):\n"
            "                dist[v] = d + w\n"
            "                heapq.heappush(pq, (d + w, v))\n"
            "    return dist\n"
            "```"
        ),
        "correct_opt": (
            "Điều kiện giãn cạnh viết sai dấu `d + w > dist.get(v, float('inf'))` thay vì `<`, "
            "khiến mọi đỉnh chưa thăm (đang là `+inf`) không bao giờ được cập nhật."
        ),
        "distractors": [
            "Câu lệnh `if d > dist.get(u, float('inf')): continue` loại bỏ nhầm đỉnh có đường đi ngắn nhất.",
            "`heapq.heappop(pq)` lấy phần tử lớn nhất thay vì nhỏ nhất nên không dùng được cho Dijkstra.",
            "Không được khởi tạo `dist = {start: 0}` mà phải khởi tạo bằng `1`.",
        ],
        "explanation": (
            "Vì khoảng cách ban đầu của các đỉnh khác là `float('inf')`, điều kiện `d + w > inf` luôn sai, "
            "nên không có cạnh nào được giãn. Cần sửa thành `if d + w < dist.get(v, float('inf')):`."
        ),
    }


def _bug_hash_tombstone_stop(rng: random.Random) -> dict[str, Any]:
    size = rng.choice([7, 11])
    return {
        "bug_kind": "hash_linear_probing_tombstone_stop",
        "question": (
            f"Đoạn mã tìm kiếm khóa trên bảng băm kích thước `M = {size}` dùng Linear Probing "
            "(ô trống là `None`, ô đã xóa được đánh dấu là `'DELETED'`) có lỗi logic nào?\n"
            "```python\n"
            "def search(table, key):\n"
            "    m = len(table)\n"
            "    idx = key % m\n"
            "    for _ in range(m):\n"
            "        if table[idx] is None or table[idx] == 'DELETED':\n"
            "            return -1\n"
            "        if table[idx] == key:\n"
            "            return idx\n"
            "        idx = (idx + 1) % m\n"
            "    return -1\n"
            "```"
        ),
        "correct_opt": (
            "Hàm dừng tìm kiếm ngay khi gặp `'DELETED'` (tombstone), làm đứt chuỗi dò và trả về `-1` "
            "dù khóa cần tìm vẫn nằm ở các ô phía sau trong chuỗi Linear Probing."
        ),
        "distractors": [
            "Công thức `(idx + 1) % m` không quay vòng về chỉ số `0` khi chạm cuối bảng.",
            "Hàm phải dừng khi gặp `table[idx] != key` ngay ở bước đầu tiên.",
            "Vòng lặp `for _ in range(m)` luôn chạy vô hạn nếu bảng đầy.",
        ],
        "explanation": (
            "Trong Open Addressing / Linear Probing, chỉ dừng khi gặp ô thật sự trống (`None`). "
            "Khi gặp `'DELETED'`, hàm phải tiếp tục bước dò sang `(idx + 1) % m`."
        ),
    }


def _bug_stack_missing_empty_check(rng: random.Random) -> dict[str, Any]:
    sample = rng.choice(["(()", "((()", "()("])
    return {
        "bug_kind": "stack_parentheses_missing_final_empty_check",
        "question": (
            f"Đoạn mã kiểm tra chuỗi ngoặc tròn hợp lệ bằng Stack dưới đây trả về `True` sai cho chuỗi `'{sample}'`. "
            "Lỗi logic nằm ở đâu?\n"
            "```python\n"
            "def is_valid(s):\n"
            "    st = []\n"
            "    for ch in s:\n"
            "        if ch == '(':\n"
            "            st.append(ch)\n"
            "        elif ch == ')':\n"
            "            if not st:\n"
            "                return False\n"
            "            st.pop()\n"
            "    return True\n"
            "```"
        ),
        "correct_opt": (
            "Cuối hàm trả về `True` cố định thay vì `return len(st) == 0`, nên bỏ sót các ngoặc mở `'('` còn dư chưa được đóng trong ngăn xếp."
        ),
        "distractors": [
            "Khi gặp `')'` mà `not st`, hàm phải gọi `st.pop()` trước khi trả về `False`.",
            "Ngăn xếp phải dùng `st.pop(0)` thay vì `st.pop()` để đúng nguyên tắc LIFO.",
            "Vòng lặp `for ch in s` không duyệt ký tự cuối cùng của chuỗi.",
        ],
        "explanation": (
            f"Với chuỗi '{sample}', sau khi duyệt hết vẫn còn ký tự '(' trong `st`, nhưng hàm vẫn trả `True`. "
            "Cần sửa dòng cuối thành `return len(st) == 0`."
        ),
    }


def _bug_heap_sift_down_wrong_child(rng: random.Random) -> dict[str, Any]:
    return {
        "bug_kind": "min_heap_sift_down_picks_larger_child",
        "question": (
            "Đoạn mã `sift_down` cho Binary Min-Heap (0-based) dưới đây bị vi phạm tính chất Min-Heap sau khi gọi. "
            "Lỗi logic nằm ở dòng nào?\n"
            "```python\n"
            "def sift_down(h, i):\n"
            "    n = len(h)\n"
            "    while 2 * i + 1 < n:\n"
            "        left, right = 2 * i + 1, 2 * i + 2\n"
            "        pick = left\n"
            "        if right < n and h[right] > h[left]:\n"
            "            pick = right\n"
            "        if h[i] <= h[pick]:\n"
            "            break\n"
            "        h[i], h[pick] = h[pick], h[i]\n"
            "        i = pick\n"
            "```"
        ),
        "correct_opt": (
            "Điều kiện `h[right] > h[left]` chọn con **lớn hơn** thay vì con **nhỏ hơn** (`h[right] < h[left]`), "
            "khiến phần tử lớn hơn bị đẩy lên làm cha trong Min-Heap."
        ),
        "distractors": [
            "Chỉ số con trái/phải của mảng 0-based phải là `2 * i` và `2 * i + 1`.",
            "Điều kiện vòng lặp `while 2 * i + 1 < n:` bỏ qua trường hợp nút có cả hai con.",
            "Điều kiện `if h[i] <= h[pick]: break` phải đổi thành `>=` mới đúng Min-Heap.",
        ],
        "explanation": (
            "Trong Min-Heap, khi đẩy nút xuống phải so sánh với con nhỏ hơn để bảo đảm nút cha mới nhỏ hơn hoặc bằng cả hai con; "
            "do đó cần sửa `h[right] > h[left]` thành `h[right] < h[left]`."
        ),
    }


def _bug_quicksort_missing_base_case(rng: random.Random) -> dict[str, Any]:
    return {
        "bug_kind": "quicksort_missing_base_case",
        "question": (
            "Đoạn mã cài đặt Quick Sort đệ quy dưới đây bị lỗi `RecursionError` (tràn ngăn xếp đệ quy) với mọi mảng đầu vào. "
            "Nguyên nhân chính xác là gì?\n"
            "```python\n"
            "def quicksort(arr):\n"
            "    pivot = arr[0]\n"
            "    less = [x for x in arr[1:] if x <= pivot]\n"
            "    greater = [x for x in arr[1:] if x > pivot]\n"
            "    return quicksort(less) + [pivot] + quicksort(greater)\n"
            "```"
        ),
        "correct_opt": (
            "Hàm thiếu điều kiện dừng cơ sở (`if len(arr) <= 1: return arr`), nên tiếp tục gọi đệ quy trên mảng rỗng và gây `IndexError`/`RecursionError`."
        ),
        "distractors": [
            "Chọn `pivot = arr[0]` không bao giờ chia được mảng có phần tử trùng nhau.",
            "Phép nối danh sách `+` không bảo toàn thứ tự giữa `less`, `[pivot]` và `greater`.",
            "Điều kiện `x <= pivot` phải sửa thành `x < pivot` mới tránh đệ quy vô hạn.",
        ],
        "explanation": (
            "Không có điều kiện cơ sở `if len(arr) <= 1: return arr`, lời gọi đệ quy sẽ truyền danh sách rỗng `[]` "
            "và truy cập `arr[0]` gây lỗi hoặc không dừng được."
        ),
    }


_VERIFIED_BUG_REGISTRY: tuple[tuple[tuple[str, ...], Any], ...] = (
    (("bst", "binary search tree", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân"), _bug_bst_delete_no_reattach),
    (("avl",), _bug_avl_missing_right_heavy),
    (("merge sort", "mergesort", "sắp xếp trộn"), _bug_merge_sort_missing_tail),
    (("binary search", "tìm kiếm nhị phân"), _bug_binary_search_infinite_loop),
    (("bfs", "breadth", "chiều rộng"), _bug_bfs_uses_pop_instead_of_popleft),
    (("dijkstra",), _bug_dijkstra_wrong_relax_sign),
    (("hash", "bảng băm", "băm", "linear probing", "open addressing"), _bug_hash_tombstone_stop),
    (("stack", "ngăn xếp", "lifo"), _bug_stack_missing_empty_check),
    (("heap", "đống", "priority queue", "hàng đợi ưu tiên"), _bug_heap_sift_down_wrong_child),
    (("quick sort", "quicksort", "sắp xếp nhanh"), _bug_quicksort_missing_base_case),
)


def build_verified_bug_questions(
    topic: str,
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
    max_count: int = 1,
    seed: int | None = None,
    avoid_stems: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Emit verified static-template bug_detection questions (0 LLM calls, zero eval/exec)."""
    cap = min(max(0, int(max_count)), 1, len(pending_slots))
    if cap <= 0:
        return []

    norm_topic = f" {' '.join([topic, *(concept_names or ())]).casefold()} "
    is_bst_only = (
        any(k in norm_topic for k in ("bst", "binary search tree", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân"))
        and "binary search " not in norm_topic.replace("binary search tree", "")
    )

    matching_gens = []
    for keywords, gen_fn in _VERIFIED_BUG_REGISTRY:
        if gen_fn is _bug_binary_search_infinite_loop and is_bst_only:
            continue
        if any(kw in norm_topic for kw in keywords):
            matching_gens.append(gen_fn)
    if not matching_gens:
        return []

    rng = random.Random(seed) if seed is not None else random.Random()
    rng.shuffle(matching_gens)
    avoid_norms = [_norm_stem(s) for s in (avoid_stems or ()) if s]
    results: list[dict[str, Any]] = []
    slot_iter = iter(pending_slots)

    for gen_fn in matching_gens:
        if len(results) >= cap:
            break
        raw = gen_fn(rng)
        if not raw or _is_stem_avoided(raw["question"], avoid_norms):
            continue
        correct_opt = str(raw["correct_opt"]).strip()
        distractors = [str(d).strip() for d in raw["distractors"] if str(d).strip() and str(d).strip().casefold() != correct_opt.casefold()]
        if len(distractors) != 3:
            continue
        try:
            slot = next(slot_iter)
        except StopIteration:
            break
        options = [correct_opt, *distractors]
        rng.shuffle(options)
        correct_index = options.index(correct_opt)
        avoid_norms.append(_norm_stem(raw["question"]))
        results.append(
            {
                "slot": slot,
                "question": raw["question"],
                "options": options,
                "correct_index": correct_index,
                "explanation": raw["explanation"],
                "sources": [],
                "solver_kind": f"verified_bug:{raw['bug_kind']}",
                "problem_spec": {"bug_kind": raw["bug_kind"]},
                "question_source": "solver_verified",
                "question_type": "bug_detection",
                "cognitive_level": "analyze",
            }
        )
    return results


def build_topic_solver_questions(
    topic: str,
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
    max_count: int = 2,
    seed: int | None = None,
    avoid_stems: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Generate parameterized, seeded, Python-verified DSA trace questions for Topic-based Quiz.

    - Produces fresh valid inputs on every call (or reproducible outputs when `seed` is provided).
    - Never uses eval/exec; every item is double-checked via `verify_deterministic_problem`.
    - Shuffles all 4 options cleanly (no positional bias).
    - Keeps solver share bounded (`max_count <= 2`) so quizzes stay diverse and non-mechanical.
    - Emits empty `sources=[]` (never fabricates citations).
    """
    cap = min(max(0, int(max_count)), 2, len(pending_slots))
    if cap <= 0:
        return []

    norm_topic = f" {' '.join([topic, *(concept_names or ())]).casefold()} "
    is_bst_only = (
        any(k in norm_topic for k in ("bst", "binary search tree", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân"))
        and "binary search " not in norm_topic.replace("binary search tree", "")
    )

    matching_gens = []
    for keywords, gen_fn in _TOPIC_SOLVER_REGISTRY:
        if gen_fn is _gen_binary_search_probes and is_bst_only:
            continue
        if any(kw in norm_topic for kw in keywords):
            matching_gens.append(gen_fn)
    if not matching_gens:
        return []

    rng = random.Random(seed) if seed is not None else random.Random()
    rng.shuffle(matching_gens)
    avoid_norms = [_norm_stem(s) for s in (avoid_stems or ()) if s]
    results: list[dict[str, Any]] = []
    slot_iter = iter(pending_slots)

    for gen_fn in matching_gens:
        if len(results) >= cap:
            break
        emitted = False
        for _ in range(6):
            raw = gen_fn(rng)
            if not raw:
                continue
            spec = raw["spec"]
            check = verify_deterministic_problem(spec)
            if not check.get("supported"):
                continue
            correct_opt = str(raw["correct_opt"]).strip()
            if not _answer_matches_option(check["answer"], correct_opt):
                continue
            if _is_stem_avoided(raw["question"], avoid_norms):
                continue

            unique_distractors: list[str] = []
            seen = {correct_opt.casefold()}
            for d in raw["distractors"]:
                d_clean = str(d).strip()
                dk = d_clean.casefold()
                if dk and dk not in seen and not _answer_matches_option(check["answer"], d_clean):
                    seen.add(dk)
                    unique_distractors.append(d_clean)
                if len(unique_distractors) == 3:
                    break
            if len(unique_distractors) != 3:
                continue

            try:
                slot = next(slot_iter)
            except StopIteration:
                break

            options = [correct_opt, *unique_distractors]
            rng.shuffle(options)
            correct_index = options.index(correct_opt)
            avoid_norms.append(_norm_stem(raw["question"]))
            results.append(
                {
                    "slot": slot,
                    "question": raw["question"],
                    "options": options,
                    "correct_index": correct_index,
                    "explanation": raw["explanation"],
                    "sources": [],
                    "solver_kind": spec["solver_kind"],
                    "problem_spec": spec,
                    "question_source": "solver_verified",
                    "question_type": "trace",
                    "cognitive_level": "apply",
                }
            )
            emitted = True
            break
        if not emitted:
            continue

    return results
