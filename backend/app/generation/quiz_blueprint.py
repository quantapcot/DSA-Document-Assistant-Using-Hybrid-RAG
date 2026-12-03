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


def build_question_blueprints(
    topic: str,
    evidence: Sequence[dict[str, Any]],
    pending_slots: Sequence[int],
    *,
    concept_names: Sequence[str] | None = None,
) -> list[QuestionBlueprint]:
    """Deterministically plan distinct learning objectives across slots (0 LLM calls)."""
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

    n_ev = len(evidence)
    blueprints: list[QuestionBlueprint] = []
    for idx, slot in enumerate(pending_slots):
        concept = detected[idx % len(detected)]
        attr = _ATTRIBUTES[(slot - 1) % len(_ATTRIBUTES)]
        cog = _COGNITIVE[(slot - 1) % len(_COGNITIVE)]
        # Assign 1-2 distinct source labels per slot, rotating across available evidence
        primary_label = ((slot - 1) % n_ev) + 1
        labels = [primary_label]
        if n_ev > 1:
            second = ((slot) % n_ev) + 1
            if second != primary_label:
                labels.append(second)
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
    max_chars_per_source: int = 520,
) -> dict[int, dict[str, Any]]:
    """Select only blueprint-referenced passages with bounded sentence-clean excerpts (P03 insight)."""
    labels = sorted({lbl for bp in blueprints for lbl in bp.source_labels if 1 <= lbl <= len(evidence)})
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
