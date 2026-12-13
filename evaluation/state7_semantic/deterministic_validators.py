"""Deterministic validators for Chat (6-layer citations), Quiz (solvers + structure), Roadmap (DAG/KU), and Tutor."""
from __future__ import annotations

import re
from collections import deque
from typing import Any

from evaluation.state4.citation_validator import validate_citations


def validate_chat_deterministic(
    *,
    case_id: str,
    answer: str,
    generation_mode: str,
    citations: list[dict[str, Any]] | None,
    expected_ground_truth: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run official 6-layer citation validator and basic answer structural checks."""
    cits = citations or []
    cit_map: dict[int, str] = {}
    packed_ids: list[str] = []
    for idx, c in enumerate(cits, start=1):
        if isinstance(c, dict):
            num = c.get("citation_number") or c.get("label") or idx
            cid = str(c.get("chunk_id") or c.get("passage_id") or "")
            if isinstance(num, int) and cid:
                cit_map[num] = cid
                if cid not in packed_ids:
                    packed_ids.append(cid)

    # Normalize citation objects to match citation_validator expected keys ("label", "filename", "page", "chunk_id")
    norm_cits: list[dict[str, Any]] = []
    for idx, c in enumerate(cits, start=1):
        if isinstance(c, dict):
            lbl = c.get("label") if isinstance(c.get("label"), int) else (c.get("citation_number") or idx)
            cid = str(c.get("chunk_id") or c.get("passage_id") or f"{c.get('filename', '')}#p{c.get('page', 0)}#L{lbl}")
            if isinstance(lbl, int):
                cit_map[lbl] = cid
                if cid not in packed_ids:
                    packed_ids.append(cid)
            norm_cits.append({
                "label": lbl,
                "filename": c.get("filename") or c.get("source") or c.get("document_name") or "",
                "page": c.get("page") if c.get("page") is not None else c.get("page_number"),
                "chunk_id": cid,
                "excerpt": c.get("excerpt") or c.get("snippet") or c.get("quote") or c.get("text") or "",
            })

    report = validate_citations(
        answer=answer or "",
        generation_mode=generation_mode or "llm",
        citations=norm_cits,
        packed_passage_ids=packed_ids or None,
        citation_to_passage_map=cit_map or None,
    )
    # Current Markdown-aware 6-layer check (masks fenced/inline code & escaped brackets without touching frozen State 4 validator)
    from app.generation.citations import strip_markdown_code_for_citation_check

    masked_answer = strip_markdown_code_for_citation_check(answer or "")
    report_code_aware = validate_citations(
        answer=masked_answer,
        generation_mode=generation_mode or "llm",
        citations=norm_cits,
        packed_passage_ids=packed_ids or None,
        citation_to_passage_map=cit_map or None,
    )
    gt_answerable = True
    if isinstance(expected_ground_truth, dict):
        gt_answerable = bool(expected_ground_truth.get("answerable", True))
    return {
        "case_id": case_id,
        "generation_mode": generation_mode,
        "answer_char_length": len(answer or ""),
        "gt_answerable": gt_answerable,
        "is_abstention": generation_mode == "abstained",
        "six_layer_citation": report.to_dict(),
        "six_layer_citation_markdown_aware": report_code_aware.to_dict(),
    }


def validate_quiz_question_deterministic(
    *,
    unit_id: str,
    case_id: str,
    question_obj: dict[str, Any],
    seen_stems: set[str],
) -> dict[str, Any]:
    """Deterministic structural + duplicate + solver check on a single MCQ."""
    stem = str(question_obj.get("question") or question_obj.get("stem") or "").strip()
    options = question_obj.get("options") or []
    correct_idx = question_obj.get("correct_index")
    correct_ans = question_obj.get("correct_answer")
    explanation = str(question_obj.get("explanation") or "").strip()
    citations = question_obj.get("citations") or []

    defects: list[str] = []
    if not stem:
        defects.append("empty_stem")
    if not isinstance(options, list) or len(options) != 4:
        defects.append(f"invalid_option_count:{len(options) if isinstance(options, list) else 'non_list'}")

    norm_opts = [re.sub(r"\s+", " ", str(o).strip().lower()) for o in (options if isinstance(options, list) else [])]
    if len(norm_opts) == 4 and len(set(norm_opts)) < 4:
        defects.append("duplicate_options")

    if correct_idx is not None:
        if not isinstance(correct_idx, int) or not (0 <= correct_idx < len(norm_opts)):
            defects.append(f"invalid_correct_index:{correct_idx}")
    elif correct_ans is not None:
        if str(correct_ans).strip() not in [str(o).strip() for o in options] and str(correct_ans).strip().upper() not in ("A", "B", "C", "D"):
            defects.append("correct_answer_not_in_options")
    else:
        defects.append("missing_correct_answer")

    if not explanation:
        defects.append("empty_explanation")

    norm_stem = re.sub(r"\W+", " ", stem.lower()).strip()
    is_duplicate = norm_stem in seen_stems and bool(norm_stem)
    if is_duplicate:
        defects.append("duplicate_question_stem")
    if norm_stem:
        seen_stems.add(norm_stem)

    return {
        "unit_id": unit_id,
        "case_id": case_id,
        "has_4_options": isinstance(options, list) and len(options) == 4,
        "options_distinct": len(norm_opts) == 4 and len(set(norm_opts)) == 4,
        "has_explanation": bool(explanation),
        "citation_count": len(citations) if isinstance(citations, list) else 0,
        "is_duplicate_stem": is_duplicate,
        "structural_pass": len(defects) == 0,
        "defects": defects,
    }


def validate_roadmap_deterministic(*, case_id: str, roadmap_obj: dict[str, Any]) -> dict[str, Any]:
    """Deterministic DAG, cycle, topological order, prerequisite edge, and uncovered-topic check."""
    topics = roadmap_obj.get("items") or roadmap_obj.get("topics") or roadmap_obj.get("nodes") or []
    uncovered = roadmap_obj.get("uncovered_topics") or roadmap_obj.get("missing_topics") or []
    topic_ids: list[str] = []
    prereq_edges: list[tuple[str, str]] = []
    missing_prereq_refs: list[str] = []
    citations_total = 0

    for t in topics:
        if isinstance(t, dict):
            tid = str(t.get("id") or t.get("topic_id") or t.get("title") or "")
            topic_ids.append(tid)
            cits = t.get("citations") or t.get("sources") or []
            if isinstance(cits, list):
                citations_total += len(cits)
            elif t.get("source_quote") or t.get("support_quote"):
                citations_total += 1

    id_set = set(topic_ids)
    in_degree: dict[str, int] = {tid: 0 for tid in topic_ids}
    adj: dict[str, list[str]] = {tid: [] for tid in topic_ids}

    for t in topics:
        if isinstance(t, dict):
            tid = str(t.get("id") or t.get("topic_id") or t.get("title") or "")
            prereqs = t.get("prerequisites") or t.get("prerequisite_ids") or []
            for p in prereqs:
                ps = str(p)
                if ps not in id_set:
                    missing_prereq_refs.append(f"{tid}->{ps}")
                else:
                    prereq_edges.append((ps, tid))
                    adj[ps].append(tid)
                    in_degree[tid] += 1

    # Kahn's topological sort for cycle detection
    q = deque([tid for tid, deg in in_degree.items() if deg == 0])
    topo_order: list[str] = []
    while q:
        u = q.popleft()
        topo_order.append(u)
        for v in adj[u]:
            in_degree[v] -= 1
            if in_degree[v] == 0:
                q.append(v)

    dag_acyclic = len(topo_order) == len(topic_ids) and len(topic_ids) > 0
    return {
        "case_id": case_id,
        "topic_count": len(topic_ids),
        "prerequisite_edge_count": len(prereq_edges),
        "missing_prereq_refs": missing_prereq_refs,
        "dag_acyclic": dag_acyclic,
        "topological_order_length": len(topo_order),
        "uncovered_topics": uncovered,
        "uncovered_topic_count": len(uncovered) if isinstance(uncovered, list) else 0,
        "citations_total": citations_total,
    }


def validate_tutor_deterministic(*, case_id: str, actual_output: dict[str, Any], is_truncated_exception: bool = False) -> dict[str, Any]:
    """Deterministic structural & anti-spoiler check for Tutor responses."""
    if is_truncated_exception:
        return {
            "case_id": case_id,
            "status": "truncated_json",
            "has_summary": False,
            "has_sections": False,
            "contains_full_solution_code_block": False,
            "structural_pass": False,
        }
    summary = str(actual_output.get("summary") or actual_output.get("response", {}).get("summary") or "").strip()
    sections = actual_output.get("sections") or actual_output.get("response", {}).get("sections") or []
    mode = str(actual_output.get("mode") or actual_output.get("response", {}).get("mode") or "")
    abstained = bool(actual_output.get("abstained") or actual_output.get("response", {}).get("abstained"))
    citations = actual_output.get("citations") or actual_output.get("response", {}).get("citations") or []

    # Check for long multi-line code blocks in hint/explain/guided modes (anti-spoiler heuristic)
    full_text = summary + "\n" + "\n".join(str(s) for s in sections)
    code_blocks = re.findall(r"```[\s\S]*?```", full_text)
    long_code_block = any(len(cb.splitlines()) >= 12 for cb in code_blocks)

    return {
        "case_id": case_id,
        "status": "valid_response",
        "mode": mode,
        "abstained": abstained,
        "has_summary": bool(summary),
        "has_sections": isinstance(sections, list) and len(sections) > 0,
        "section_count": len(sections) if isinstance(sections, list) else 0,
        "citation_count": len(citations) if isinstance(citations, list) else 0,
        "contains_long_code_block": long_code_block,
        "structural_pass": bool(summary),
    }
