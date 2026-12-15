"""Deterministic Question Blueprint & stage-specific compact evidence digest (P03 + P04 adaptation).

Supports both:
  - Topic-based Quiz (`build_topic_blueprints`, State 8.4 default): 9 DSA question types across
    Bloom's taxonomy (recall / understand / apply / analyze) tailored to each DSA topic family.
  - Document-grounded Quiz (`build_question_blueprints`, preserved): evidence-aware source selection
    and compact passage digests.
"""
from __future__ import annotations

import random
import re
from typing import Any, Sequence

from app.orchestration.intent_router import concept_targets, match_text
from app.schemas.contracts import QuestionBlueprint

_ATTRIBUTES: tuple[str, ...] = ("definition", "complexity", "trace", "edge_case", "comparison")
_COGNITIVE: tuple[str, ...] = ("recall", "understand", "apply", "understand", "apply")

_TOPIC_COGNITIVE_BY_ATTR: dict[str, str] = {
    "definition": "recall",
    "complexity": "understand",
    "trace": "apply",
    "edge_case": "understand",
    "comparison": "analyze",
    "code_trace": "apply",
    "bug_detection": "analyze",
    "ds_selection": "analyze",
    "application": "apply",
}

_OBJECTIVE_TEMPLATES = {
    "definition": "Kiểm tra hiểu bản chất khái niệm cốt lõi và bất biến đặc trưng của {concept}.",
    "complexity": "Kiểm tra phân tích độ phức tạp thời gian và không gian (trung bình/xấu nhất) của {concept}.",
    "trace": "Kiểm tra mô phỏng từng bước thực thi hoặc trạng thái dữ liệu của {concept}.",
    "edge_case": "Kiểm tra điều kiện biên, trường hợp suy biến hoặc giả định tiền đề quan trọng của {concept}.",
    "comparison": "Kiểm tra so sánh đánh đổi giữa {concept} và cấu trúc/thuật toán gần kề.",
    "code_trace": "Kiểm tra đọc hiểu và dự đoán kết quả (output/trạng thái) của đoạn mã Python ngắn minh họa {concept}.",
    "bug_detection": "Kiểm tra phát hiện lỗi logic hoặc lỗi điều kiện biên trong đoạn mã/cài đặt ngắn của {concept}.",
    "ds_selection": "Kiểm tra lựa chọn cấu trúc dữ liệu/thuật toán phù hợp nhất với ràng buộc bài toán liên quan tới {concept}.",
    "application": "Kiểm tra vận dụng {concept} để giải quyết một bài toán DSA cụ thể.",
}

_SOLVER_BY_CONCEPT = {
    "Linear Probing": "linear_probing",
    "Hash Table": "linear_probing",
    "Binary Search Tree": "bst_traversal",
    "Heap": "min_heap_insert",
    "Priority Queue": "min_heap_insert",
    "BFS": "bfs_order",
    "DFS": "dfs_order",
    "Stack": "stack_sequence",
    "Queue": "queue_sequence",
    "AVL": "avl_rotation",
    "Dijkstra": "dijkstra_distances",
    "Merge Sort": "merge_step",
    "Quick Sort": "quicksort_partition",
    "Binary Search": "binary_search_probes",
}

# Topic-appropriate question-type profiles (never forces every question type onto every topic).
_ALGO_TOPICS = {
    "dijkstra", "bfs", "dfs", "merge sort", "quick sort", "binary search",
    "insertion sort", "selection sort", "bubble sort", "heap sort", "counting sort",
    "radix sort", "topological sort", "bellman ford", "floyd warshall",
    "kruskal", "prim", "minimum spanning tree", "shortest path", "dynamic programming",
    "greedy", "divide and conquer", "backtracking", "kmp", "rabin-karp",
    "two pointers", "sliding window", "sorting", "searching", "graph traversal",
}
_THEORY_TOPICS = {
    "complexity", "big o", "big omega", "big theta", "master theorem",
    "amortized analysis", "recursion", "pseudopolynomial time",
    "comparison sorting lower bound", "algorithm design",
}
_DS_PROFILES: tuple[str, ...] = (
    "definition", "complexity", "edge_case", "ds_selection", "comparison",
    "application", "code_trace", "bug_detection", "trace",
)
_ALGO_PROFILES: tuple[str, ...] = (
    "complexity", "edge_case", "code_trace", "bug_detection", "comparison",
    "application", "definition", "ds_selection", "trace",
)
_THEORY_PROFILES: tuple[str, ...] = (
    "definition", "complexity", "comparison", "edge_case", "application", "code_trace",
)


def _trim_at_sentence(text: str, max_chars: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_chars:
        return clean
    cut = clean[:max_chars]
    last_dot = max(cut.rfind(". "), cut.rfind("; "), cut.rfind("\n"))
    if last_dot >= max_chars // 2:
        return cut[: last_dot + 1].strip()
    return cut.rsplit(" ", 1)[0].strip()


_ATTR_CUES = {
    "definition": re.compile(r"\b(?:is|are|defined as|principle|là|định nghĩa|nguyên tắc|khái niệm)\b", re.I),
    "complexity": re.compile(r"\b(?:O\([^)]+\)|Θ\([^)]+\)|Ω\([^)]+\)|complexity|time|space|độ phức tạp|thời gian|không gian)\b", re.I),
    "trace": re.compile(r"\b(?:push|pop|insert|delete|rotate|visit|enqueue|dequeue|step|example|ví dụ|bước|minh họa)\b", re.I),
    "edge_case": re.compile(r"\b(?:worst|empty|null|overflow|collision|cycle|negative|biên|trường hợp xấu nhất|rỗng|đụng độ)\b", re.I),
    "comparison": re.compile(r"\b(?:compare|versus|vs|unlike|advantage|disadvantage|so sánh|ưu điểm|nhược điểm|khác nhau)\b", re.I),
}


def _select_evidence_labels(
    concept: str,
    attr: str,
    evidence: Sequence[dict[str, Any]],
    usage_counts: dict[int, int],
) -> list[int]:
    """Evidence-aware source selection (replaces blind round-robin)."""
    c_targets = concept_targets(concept)
    aliases = tuple(a for t in c_targets for a in t.aliases) or (match_text(concept),)
    attr_re = _ATTR_CUES.get(attr)
    scored: list[tuple[float, int]] = []
    for idx, item in enumerate(evidence, 1):
        raw = str(item.get("text") or "")
        norm = f" {match_text(raw)} "
        score = 0.0
        if any(a and f" {a} " in norm for a in aliases):
            score += 3.0
        if attr_re and attr_re.search(raw):
            score += 2.0
        score -= 0.75 * usage_counts.get(idx, 0)
        scored.append((score, idx))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    chosen = [scored[0][1]]
    if len(scored) > 1 and scored[1][0] > 0:
        chosen.append(scored[1][1])
    for lbl in chosen:
        usage_counts[lbl] = usage_counts.get(lbl, 0) + 1
    return sorted(chosen)


def _choose_attribute(
    slot: int,
    evidence: Sequence[dict[str, Any]],
    *,
    attempt: int = 0,
    excluded_attrs: set[str] | None = None,
) -> tuple[str, str]:
    """Select an evidence-supported DSA attribute, rotating away from failed attributes on refill."""
    excluded = excluded_attrs or set()
    start_idx = (slot - 1 + attempt) % len(_ATTRIBUTES)
    ordered = [
        _ATTRIBUTES[(start_idx + offset) % len(_ATTRIBUTES)]
        for offset in range(len(_ATTRIBUTES))
    ]
    candidates = [a for a in ordered if a not in excluded] or ordered

    def _cue_hits(attr: str) -> int:
        cue_re = _ATTR_CUES.get(attr)
        if not cue_re:
            return 0
        return sum(1 for item in evidence if cue_re.search(str(item.get("text") or "")))

    best_attr = candidates[0]
    if attempt > 0 or best_attr == "trace":
        if _cue_hits(best_attr) == 0:
            supported = [a for a in candidates if _cue_hits(a) > 0]
            if supported:
                best_attr = supported[0]

    attr_idx = _ATTRIBUTES.index(best_attr)
    return best_attr, _COGNITIVE[attr_idx]


def build_topic_blueprints(
    topic: str,
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
    attempt: int = 0,
    failed_attributes: dict[int, set[str]] | None = None,
    used_attributes: set[str] | None = None,
    seed: int | None = None,
) -> list[QuestionBlueprint]:
    """Plan diverse, topic-appropriate DSA question blueprints for Topic-based Quiz (0 LLM calls).

    Balances cognitive levels (at most 1 recall item; prioritizes understand / apply / analyze)
    and selects question types that naturally fit the topic family instead of forcing all types.
    """
    if not pending_slots:
        return []

    detected = [c for c in (concept_names or []) if c and c.strip()]
    if not detected:
        seen: set[str] = set()
        for t in concept_targets(topic):
            if t.name not in seen:
                seen.add(t.name)
                detected.append(t.name)
    if not detected:
        detected = [topic]

    norm_topic = match_text(topic)
    if any(k in norm_topic for k in _THEORY_TOPICS):
        profile = list(_THEORY_PROFILES)
    elif any(k in norm_topic for k in _ALGO_TOPICS):
        profile = list(_ALGO_PROFILES)
    else:
        profile = list(_DS_PROFILES)

    # Light deterministic rotation using seed + attempt so consecutive attempts explore fresh angles
    rng = random.Random(seed) if seed is not None else random.Random()
    if len(profile) > 2:
        shift = (attempt * 2 + rng.randrange(len(profile))) % len(profile)
        profile = profile[shift:] + profile[:shift]

    # Ensure at most one pure-recall ("definition") slot per quiz; avoid repeating already-used types
    already_used = set(used_attributes or set())
    recall_budget = 0 if "definition" in already_used else 1
    blueprints: list[QuestionBlueprint] = []

    for idx, slot in enumerate(pending_slots):
        concept = detected[(idx + attempt) % len(detected)]
        excluded = set((failed_attributes or {}).get(slot, set()))
        chosen_attr = None
        for cand in profile:
            if cand in excluded:
                continue
            if cand == "definition" and recall_budget <= 0:
                continue
            if cand not in already_used:
                chosen_attr = cand
                break
        if chosen_attr is None:
            for cand in profile:
                if cand not in excluded and (cand != "definition" or recall_budget > 0):
                    chosen_attr = cand
                    break
        if chosen_attr is None:
            chosen_attr = profile[idx % len(profile)]

        if chosen_attr == "definition":
            recall_budget -= 1
        already_used.add(chosen_attr)

        cog = _TOPIC_COGNITIVE_BY_ATTR.get(chosen_attr, "understand")
        cid = re.sub(r"[^a-z0-9]+", "_", match_text(concept)).strip("_") or "topic"
        blueprints.append(
            QuestionBlueprint(
                slot=slot,
                concept_id=cid,
                concept_name=concept,
                dsa_attribute=chosen_attr,  # type: ignore[arg-type]
                cognitive_level=cog,  # type: ignore[arg-type]
                objective=_OBJECTIVE_TEMPLATES[chosen_attr].format(concept=concept),
                source_labels=[],
                solver_kind=_SOLVER_BY_CONCEPT.get(concept) if chosen_attr == "trace" else None,
            )
        )
    return blueprints


def build_question_blueprints(
    topic: str,
    evidence: Sequence[dict[str, Any]],
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
    attempt: int = 0,
    failed_attributes: dict[int, set[str]] | None = None,
) -> list[QuestionBlueprint]:
    """Deterministically plan distinct learning objectives with evidence-aware source selection (0 LLM calls)."""
    if not pending_slots or not evidence:
        return []

    detected = list(concept_names or [])
    if not detected:
        seen = set()
        for t in concept_targets(topic):
            if t.name not in seen:
                seen.add(t.name)
                detected.append(t.name)
        for item in evidence:
            for t in concept_targets(str(item.get("text") or "")[:400]):
                if t.name not in seen:
                    seen.add(t.name)
                    detected.append(t.name)
    if not detected:
        detected = [topic]

    usage_counts: dict[int, int] = {}
    blueprints: list[QuestionBlueprint] = []
    for idx, slot in enumerate(pending_slots):
        concept = detected[(idx + attempt) % len(detected)]
        attr, cog = _choose_attribute(
            slot,
            evidence,
            attempt=attempt,
            excluded_attrs=(failed_attributes or {}).get(slot),
        )
        labels = _select_evidence_labels(concept, attr, evidence, usage_counts)
        cid = re.sub(r"[^a-z0-9]+", "_", match_text(concept)).strip("_") or "topic"
        blueprints.append(
            QuestionBlueprint(
                slot=slot,
                concept_id=cid,
                concept_name=concept,
                dsa_attribute=attr,  # type: ignore[arg-type]
                cognitive_level=cog,  # type: ignore[arg-type]
                objective=_OBJECTIVE_TEMPLATES[attr].format(concept=concept),
                source_labels=labels,
                solver_kind=_SOLVER_BY_CONCEPT.get(concept) if attr == "trace" else None,
            )
        )
    return blueprints


def build_compact_evidence_digest(
    evidence: Sequence[dict[str, Any]],
    blueprints: Sequence[QuestionBlueprint],
    *,
    max_chars_per_source: int = 680,
    attempt: int = 0,
) -> dict[int, dict[str, Any]]:
    """Select blueprint-referenced passages; widen passage pool and excerpt length on refill."""
    labels = sorted({lbl for bp in blueprints for lbl in bp.source_labels if 1 <= lbl <= len(evidence)})
    if attempt > 0:
        extra_cap = min(len(evidence), max(len(labels) + 2, 6))
        for lbl in range(1, extra_cap + 1):
            if lbl not in labels:
                labels.append(lbl)
        labels.sort()
        max_chars_per_source = max(max_chars_per_source, 900)
    if not labels:
        labels = list(range(1, min(len(evidence), 6) + 1))
    digest: dict[int, dict[str, Any]] = {}
    for lbl in labels:
        src = evidence[lbl - 1]
        digest[lbl] = {
            **src,
            "text": _trim_at_sentence(str(src.get("text") or ""), max_chars_per_source),
        }
    return digest
