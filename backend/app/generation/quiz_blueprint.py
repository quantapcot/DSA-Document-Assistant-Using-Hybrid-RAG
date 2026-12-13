"""Deterministic Question Blueprint & stage-specific compact evidence digest (P03 + P04 adaptation)."""
from __future__ import annotations

import re
from typing import Any, Sequence

from app.orchestration.intent_router import concept_targets, match_text
from app.schemas.contracts import QuestionBlueprint

_ATTRIBUTES: tuple[str, ...] = ("definition", "complexity", "trace", "edge_case", "comparison")
_COGNITIVE: tuple[str, ...] = ("recall", "understand", "apply", "understand", "apply")
_OBJECTIVE_TEMPLATES = {
    "definition": "Kiểm tra khái niệm cốt lõi và tính chất đặc trưng của {concept}.",
    "complexity": "Kiểm tra phân tích độ phức tạp thời gian/không gian của {concept}.",
    "trace": "Kiểm tra vận dụng hoặc mô phỏng bước thực thi của {concept}.",
    "edge_case": "Kiểm tra điều kiện biên, ngoại lệ hoặc giả định quan trọng của {concept}.",
    "comparison": "Kiểm tra phân biệt hoặc đánh đổi khi chọn {concept} trong bài toán thực tế.",
}
_SOLVER_BY_CONCEPT = {
    "Linear Probing": "linear_probing",
    "Hash Table": "linear_probing",
    "Binary Search Tree": "bst_traversal",
    "Heap": "min_heap_insert",
    "BFS": "bfs_order",
    "DFS": "dfs_order",
}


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
        # Mild diversity penalty so slots spread across supporting passages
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
    # Default slot-based rotation shifted by attempt so refills explore new angles.
    start_idx = (slot - 1 + attempt) % len(_ATTRIBUTES)
    ordered = [
        _ATTRIBUTES[(start_idx + offset) % len(_ATTRIBUTES)]
        for offset in range(len(_ATTRIBUTES))
    ]
    candidates = [a for a in ordered if a not in excluded] or ordered

    # On refill (or when default is trace), prefer attributes with actual cue support in evidence.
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
        # On refill, include additional top passages so the drafter is not trapped in the same 1-2 snippets.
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
