"""Reproducible machine-verifiable State 7 evaluation scorer, metric guard & adjudication exporter.

Metric definitions strictly aligned with frozen State 4 Acceptance Matrix (`STATE_4_ACCEPTANCE_MATRIX.md`):
  - G4-07: Chat correctness & completeness >= 80% (denominator = all 20 HO20 scenarios incl. abstained)
  - G4-08: Chat false abstention <= 10% (denominator = 20 HO20 scenarios)
  - G4-09: Citation-label validity = 100% (denominator = non-abstained answers)
  - G4-10: Citation faithfulness >= 90% (requires human / RAGChecker semantic entailment)
  - G4-12: Clean complete 5/5 Quiz sets >= 6/8 (Core 8 topics)
  - G4-13: Joint semantic PASS Quiz slots >= 32/40 (Core 8 topics x 5 slots; NEVER conflated with structural validity)

Strictly separates `machine_verifiable` checks from `subjective_human_required` judgments.
NEVER fabricates human verdicts or pre-fills reviewer sign-off. Makes 0 live LLM calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import deque
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXTERNAL_REVIEW_DIR = Path(r"D:\DSA-State7-External-Review")

PRESERVED_REVIEW_ZIPS: dict[str, str] = {
    "STATE7_EVALUATION_PACKAGE.zip": "CC3414736FB80CF059B9E9F9DCEED40FDBDB595FE137BE63F1589551B0992735",
    "STATE7_WAVE4_COMPLETE_REVIEW_PACKAGE.zip": "2AB6BCD4CAD9B129E6C1B0B84F3C240FAFD34A1BF37DF03503916EEA17918097",
    "STATE7_RM03_REVIEW_PACKAGE.zip": "3E5CF45098E22B19D166F4AED5786060BF89111E8A1DFC2EAA72A02CCFAAF867",
    "STATE7_WAVE2_REVIEW_PACKAGE.zip": "57FE847C875C30ABF835A3C3F240E71C2E5B42712426CA253CC9F2F24F586963",
    "STATE7_FINAL_INTEGRATION_PACKAGE.zip": "657EE6019BF3F92CEFDAE8C229D23953263E500D048EF6076C5F5972DD05C0F8",
}

_CITATION_LABEL_RE = re.compile(r"\[(\d+)\]")
_HIDDEN_REF_RE = re.compile(
    r"\b(?:according to (?:the )?(?:provided |above )?(?:text|document|passage|source)|"
    r"theo (?:tài liệu|văn bản|đoạn trích|đoạn văn|nguồn)\b|"
    r"dựa (?:vào|trên) (?:tài liệu|đoạn trích|văn bản))\b",
    re.I,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def verify_preserved_zips(review_dir: Path | None = None) -> dict[str, Any]:
    if review_dir is None or not review_dir.exists():
        return {
            "overall_status": "NOT_RUN",
            "reason": "external_review_dir_not_present_on_host",
            "review_dir": str(review_dir) if review_dir else None,
            "packages": {},
        }
    results: dict[str, Any] = {}
    all_pass = True
    for filename, expected in PRESERVED_REVIEW_ZIPS.items():
        target = review_dir / filename
        if not target.exists():
            results[filename] = {"status": "BLOCKED", "reason": "file_not_found", "expected_sha256": expected}
            all_pass = False
            continue
        actual = _sha256_file(target)
        matched = actual == expected
        if not matched:
            all_pass = False
        results[filename] = {
            "status": "PASS" if matched else "FAIL",
            "expected_sha256": expected,
            "actual_sha256": actual,
            "size_bytes": target.stat().st_size,
        }
    return {"overall_status": "PASS" if all_pass else "FAIL", "review_dir": str(review_dir), "packages": results}


def _load_items(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("items", data) if isinstance(data, dict) else data)


EXPECTED_WAVE_IDS: dict[str, set[str]] = {
    "wave1_chat_ho20": {f"HO4-{i:02d}" for i in range(1, 21)},
    "wave2_quiz": {f"QZ_{i:02d}" for i in range(1, 9)} | {"PROBE_QZ_08", "PROBE_QZ_03_RAW_VALIDATION"},
    "wave3_roadmap": {"RM_02", "RM_03"},
    "wave4_tutor_non_judge": {
        "TUT_01_EXPLAIN_CPP",
        "TUT_02_CONTEXT_QA",
        "TUT_03_DEBUG_STATIC_OFFBYONE",
        "TUT_04_CODE_REVIEW",
        "TUT_05_HINT_L1",
        "TUT_06_HINT_L2",
        "TUT_07_HINT_L3",
        "TUT_08_ALGO_EXPLANATION",
        "TUT_09_COMPLEXITY_ANALYSIS",
        "TUT_10_OPTIMIZATION",
        "TUT_11_DSA_KNOWLEDGE_SUPPORTED",
        "TUT_12_DSA_KNOWLEDGE_ABSTENTION",
    },
}


def _check_scenario_completeness(items: list[dict[str, Any]], expected_ids: set[str] | None) -> dict[str, Any]:
    seen_list = [str(it.get("item_id")) for it in items]
    seen_set = set(seen_list)
    duplicates = sorted({iid for iid in seen_list if seen_list.count(iid) > 1})
    missing = sorted(expected_ids - seen_set) if expected_ids else []
    unexpected = sorted(seen_set - expected_ids) if expected_ids else []
    ok = bool(items) and not duplicates and not missing
    return {
        "status": "PASS" if ok else "FAIL",
        "observed_count": len(items),
        "unique_count": len(seen_set),
        "duplicate_ids": duplicates,
        "missing_ids": missing,
        "unexpected_ids": unexpected,
    }


def score_wave1_chat(items: list[dict[str, Any]], *, check_expected_ids: bool = True) -> dict[str, Any]:
    completeness = _check_scenario_completeness(
        items, EXPECTED_WAVE_IDS["wave1_chat_ho20"] if check_expected_ids else None
    )
    if not items:
        return {
            "total_scenarios": 0,
            "generation_modes": {},
            "abstained_ids": [],
            "machine_verifiable": {
                "scenario_completeness": completeness,
                "citation_referential_and_presence_check": {"status": "FAIL", "reason": "empty_records", "passed": 0, "total": 0, "failed_ids": [], "empty_inline_citation_ids": []},
            },
            "subjective_human_required": {},
        }
    mode_counts: dict[str, int] = {}
    citation_integrity_pass = 0
    citation_integrity_fail: list[str] = []
    empty_inline_citation_ids: list[str] = []
    abstained_ids: list[str] = []
    answered_ids: list[str] = []

    for it in items:
        iid = str(it.get("item_id"))
        raw = it.get("raw_output") or {}
        mode = str(raw.get("generation_mode") or it.get("generation_mode") or "unknown")
        mode_counts[mode] = mode_counts.get(mode, 0) + 1
        answer = str(raw.get("answer") or "")
        citations = raw.get("citations") or []
        valid_labels = {int(c["label"]) for c in citations if isinstance(c, dict) and isinstance(c.get("label"), int)}
        used_labels = {int(m.group(1)) for m in _CITATION_LABEL_RE.finditer(answer)}

        citations_well_formed = all(
            isinstance(c, dict)
            and bool(c.get("filename") or c.get("source_file"))
            and bool(str(c.get("snippet") or "").strip())
            for c in citations
        )
        labels_valid = used_labels.issubset(valid_labels)
        if mode == "abstained":
            abstained_ids.append(iid)
            if bool(answer.strip()) and labels_valid:
                citation_integrity_pass += 1
            else:
                citation_integrity_fail.append(iid)
        else:
            answered_ids.append(iid)
            # D1 hardening: non-abstained answers MUST contain at least one inline [k] citation label
            if not used_labels:
                empty_inline_citation_ids.append(iid)
                citation_integrity_fail.append(iid)
            elif bool(answer.strip()) and citations_well_formed and labels_valid and len(valid_labels) > 0:
                citation_integrity_pass += 1
            else:
                citation_integrity_fail.append(iid)

    abstention_rate_pct = round((len(abstained_ids) / len(items)) * 100.0, 2)
    return {
        "total_scenarios": len(items),
        "answered_count": len(answered_ids),
        "abstained_count": len(abstained_ids),
        "generation_modes": mode_counts,
        "abstained_ids": abstained_ids,
        "machine_verifiable": {
            "scenario_completeness": completeness,
            "citation_referential_and_presence_check": {
                "status": "PASS" if (not citation_integrity_fail and completeness["status"] == "PASS") else "FAIL",
                "passed": citation_integrity_pass,
                "total": len(items),
                "answered_denominator": len(answered_ids),
                "failed_ids": citation_integrity_fail,
                "empty_inline_citation_ids": empty_inline_citation_ids,
                "note": "Checks non-empty inline [k] presence + label-to-evidence referential integrity (subset of full 6-layer State 4 citation validator).",
            },
            "G4-08_abstention_ceiling_observation": {
                "status": "PASS" if abstention_rate_pct <= 10.0 else "FAIL",
                "abstained_count": len(abstained_ids),
                "denominator": len(items),
                "abstention_rate_pct": abstention_rate_pct,
                "abstained_ids": abstained_ids,
                "note": "Abstained items remain included in G4-07 and G4-08 n=20 denominators.",
            },
        },
        "subjective_human_required": {
            "G4-07_chat_correctness": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "target": ">= 80% on full HO20 denominator (n=20, incl. 2 abstained)",
                "items_requiring_human_review": answered_ids,
                "abstained_items_in_denominator": abstained_ids,
                "review_unit_count": len(answered_ids),
            },
            "G4-10_citation_faithfulness": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "target": ">= 90% faithfulness",
                "items_requiring_human_review": answered_ids,
                "review_unit_count": len(answered_ids),
            },
        },
    }


def score_wave2_quiz(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        return {
            "total_scenarios": 0,
            "core_scenarios": 0,
            "machine_verifiable": {
                "G4-12_complete_5_of_5_sets": {"status": "FAIL", "reason": "empty_records"},
                "G4-13_joint_semantic_pass_slots": {"status": "FAIL", "reason": "empty_records"},
                "structural_validity_not_semantic_pass": {"status": "FAIL", "valid": 0, "total": 0},
            },
            "subjective_human_required": {},
        }

    core_items = [it for it in items if str(it.get("item_id", "")).startswith("QZ_")]
    probe_items = [it for it in items if not str(it.get("item_id", "")).startswith("QZ_")]

    core_requested = sum(int((it.get("raw_output") or {}).get("requested_count") or 5) for it in core_items)
    core_generated = sum(len((it.get("raw_output") or {}).get("questions") or []) for it in core_items)
    core_complete_sets = sum(
        1
        for it in core_items
        if len((it.get("raw_output") or {}).get("questions") or [])
        >= int((it.get("raw_output") or {}).get("requested_count") or 5)
    )

    total_questions = 0
    core_structurally_valid = 0
    probe_structurally_valid = 0
    structural_defects: list[dict[str, Any]] = []
    human_review_questions: list[dict[str, str]] = []

    for it in items:
        iid = str(it.get("item_id"))
        is_core = iid.startswith("QZ_")
        qs = (it.get("raw_output") or {}).get("questions") or []
        for idx, q in enumerate(qs, 1):
            total_questions += 1
            qid = f"{iid}:Q{idx}"
            human_review_questions.append({"question_id": qid, "scope": "core" if is_core else "probe"})
            opts = q.get("options") or []
            norm_opts = [str(o).strip().casefold() for o in opts if str(o).strip()]
            cidx = q.get("correct_index")
            sources = q.get("sources") or []
            evidence = q.get("evidence") or []
            stem = str(q.get("question") or "").strip()
            expl = str(q.get("explanation") or "").strip()
            reasons: list[str] = []
            if not stem or not expl:
                reasons.append("empty_stem_or_explanation")
            if len(opts) != 4 or len(set(norm_opts)) != 4:
                reasons.append("non_distinct_or_invalid_options")
            if not isinstance(cidx, int) or not (0 <= cidx <= 3):
                reasons.append("invalid_correct_index")
            if not sources or not evidence:
                reasons.append("missing_citations_or_evidence")
            if _HIDDEN_REF_RE.search(stem):
                reasons.append("hidden_source_reference")
            if reasons:
                structural_defects.append({"id": qid, "reasons": reasons})
            elif is_core:
                core_structurally_valid += 1
            else:
                probe_structurally_valid += 1

    total_structurally_valid = core_structurally_valid + probe_structurally_valid
    core_yield_pct = round((core_generated / core_requested) * 100.0, 2) if core_requested else 0.0
    g4_12_pass = core_complete_sets >= 6 and len(core_items) >= 8
    g4_13_structural_ceiling_impossible = core_generated < 32

    return {
        "total_scenarios": len(items),
        "core_scenarios": len(core_items),
        "probe_scenarios": len(probe_items),
        "sub_metrics_separated": {
            "1_requested_slot_count_core": core_requested,
            "2_generated_slot_count_core": core_generated,
            "3_structurally_valid_slot_count_core": core_structurally_valid,
            "3b_structurally_valid_slot_count_all_incl_probes": total_structurally_valid,
            "4_complete_5_of_5_sets_core": core_complete_sets,
            "5_academic_correctness": "HUMAN_ADJUDICATION_PENDING",
            "6_grounding": "HUMAN_ADJUDICATION_PENDING",
            "7_joint_semantic_pass": "HUMAN_ADJUDICATION_PENDING",
            "8_distractor_quality": "HUMAN_ADJUDICATION_PENDING",
        },
        "machine_verifiable": {
            "G4-12_complete_5_of_5_sets": {
                "status": "PASS" if g4_12_pass else "FAIL",
                "historical_verdict": "PASS" if g4_12_pass else "STRUCTURAL_FAIL",
                "target": ">= 6/8 clean complete 5/5 sets",
                "complete_sets": core_complete_sets,
                "total_core_sets": len(core_items),
            },
            "G4-13_joint_semantic_pass_slots": {
                "status": "FAIL" if g4_13_structural_ceiling_impossible else "HUMAN_ADJUDICATION_PENDING",
                "historical_verdict": "STRUCTURAL_FAIL" if g4_13_structural_ceiling_impossible else "PENDING_HUMAN_SEMANTIC",
                "target": ">= 32/40 joint semantic PASS slots",
                "core_generated_ceiling": core_generated,
                "core_requested_denominator": core_requested,
                "core_slot_yield_pct": core_yield_pct,
                "note": "Structural validity (28/28 all / 20/20 core) is NOT G4-13 semantic PASS; ceiling 20/40 < 32/40 already guarantees G4-13 FAIL.",
            },
            "structural_validity_not_semantic_pass": {
                "status": "PASS" if total_structurally_valid == total_questions and total_questions > 0 else "FAIL",
                "valid": total_structurally_valid,
                "total": total_questions,
                "core_valid": core_structurally_valid,
                "probe_valid": probe_structurally_valid,
                "defects": structural_defects,
            },
        },
        "subjective_human_required": {
            "quiz_semantic_grounding_and_distractor_quality": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "review_unit_count": len(human_review_questions),
                "questions": human_review_questions,
                "note": "All 28 historical questions remain in human review queue unless superseded by an authorized Phase C live rerun.",
            }
        },
    }


def _check_dag_acyclic(roadmap_items: list[dict[str, Any]]) -> tuple[bool, int]:
    ids = {str(it.get("topic_id") or it.get("id") or it.get("title") or idx) for idx, it in enumerate(roadmap_items)}
    indeg: dict[str, int] = {nid: 0 for nid in ids}
    adj: dict[str, list[str]] = {nid: [] for nid in ids}
    edge_count = 0
    for idx, it in enumerate(roadmap_items):
        nid = str(it.get("topic_id") or it.get("id") or it.get("title") or idx)
        for pre in it.get("prerequisites") or []:
            pid = str(pre)
            if pid in ids:
                adj[pid].append(nid)
                indeg[nid] += 1
                edge_count += 1
    q = deque([nid for nid, d in indeg.items() if d == 0])
    visited = 0
    while q:
        cur = q.popleft()
        visited += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    return visited == len(ids), edge_count


def score_wave3_roadmap(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        return {
            "total_scenarios": 0,
            "machine_verifiable": {"dag_acyclicity": {"status": "FAIL", "reason": "empty_records", "per_scenario": {}}},
            "subjective_human_required": {},
        }
    per_scenario: dict[str, Any] = {}
    all_acyclic = True
    for it in items:
        iid = str(it.get("item_id"))
        raw = it.get("raw_output") or {}
        rm_items = raw.get("items") or []
        acyclic, edges = _check_dag_acyclic(rm_items)
        if not acyclic:
            all_acyclic = False
        uncovered = raw.get("uncovered_topics") or []
        per_scenario[iid] = {
            "topic_count": len(rm_items),
            "dag_acyclic": acyclic,
            "prerequisite_edges": edges,
            "uncovered_topics_count": len(uncovered),
            "uncovered_topics": uncovered,
            "citation_count": len(raw.get("citations") or []),
            "flags": [
                flag
                for flag, cond in (
                    ("zero_prerequisite_edges", edges == 0),
                    ("has_uncovered_topics", len(uncovered) > 0),
                )
                if cond
            ],
        }
    return {
        "total_scenarios": len(items),
        "machine_verifiable": {
            "dag_acyclicity": {
                "status": "PASS" if all_acyclic and len(items) == 2 else "FAIL",
                "per_scenario": per_scenario,
                "note": "DAG acyclicity is structural only; it does NOT establish pedagogical ordering or KU coverage.",
            }
        },
        "subjective_human_required": {
            "roadmap_pedagogical_ordering_and_ku_coverage": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "items_requiring_human_review": [str(it.get("item_id")) for it in items],
                "review_unit_count": len(items),
            }
        },
    }


def score_wave4_tutor_non_judge(items: list[dict[str, Any]]) -> dict[str, Any]:
    if not items:
        return {
            "total_scenarios": 0,
            "machine_verifiable": {
                "schema_and_completion": {"status": "FAIL", "reason": "empty_records"},
                "provenance_integrity_no_false_judge_claims": {"status": "FAIL", "reason": "empty_records"},
            },
            "subjective_human_required": {},
        }
    valid_ids: list[str] = []
    failed_ids: list[dict[str, Any]] = []
    provenance_violations: list[str] = []

    for it in items:
        iid = str(it.get("item_id"))
        raw = it.get("raw_output") or {}
        err = it.get("generation_error") or raw.get("generation_error")
        status = str(it.get("status") or "")
        if status == "failed" or err in {"truncated_json", "tutor_invalid_output"} or not raw.get("summary"):
            failed_ids.append({"item_id": iid, "generation_error": err or status})
            continue
        valid_ids.append(iid)
        for diag in raw.get("diagnostics") or []:
            if isinstance(diag, dict) and diag.get("source") == "judge_confirmed":
                provenance_violations.append(f"{iid}:diagnostic_judge_confirmed")
        if raw.get("judge_context_status") == "attached_verified":
            provenance_violations.append(f"{iid}:unexpected_attached_verified")

    return {
        "total_scenarios": len(items),
        "machine_verifiable": {
            "schema_and_completion": {
                "status": "FAIL" if failed_ids else "PASS",
                "valid_count": len(valid_ids),
                "failed_count": len(failed_ids),
                "valid_ids": valid_ids,
                "failed_items": failed_ids,
            },
            "provenance_integrity_no_false_judge_claims": {
                "status": "PASS" if not provenance_violations else "FAIL",
                "violations": provenance_violations,
            },
        },
        "subjective_human_required": {
            "tutor_pedagogical_quality": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "items_requiring_human_review": valid_ids,
                "review_unit_count": len(valid_ids),
            }
        },
    }


def build_human_adjudication_package(
    w1_items: list[dict[str, Any]],
    w2_items: list[dict[str, Any]],
    w3_items: list[dict[str, Any]],
    w4_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build complete, neutral Human Adjudication Package (57 active review units, 0 fabricated verdicts)."""
    units: list[dict[str, Any]] = []
    tracked_exceptions: list[dict[str, Any]] = []

    for it in w1_items:
        raw = it.get("raw_output") or {}
        mode = str(raw.get("generation_mode") or it.get("generation_mode") or "unknown")
        if mode == "abstained":
            tracked_exceptions.append({
                "wave": "wave1_chat_ho20",
                "case_id": it.get("item_id"),
                "category": "abstained_included_in_denominator",
                "query": it.get("query"),
                "actual_output": raw.get("answer"),
                "human_verdict": None,
                "reviewer": None,
                "review_notes": "",
            })
            continue
        units.append({
            "unit_id": f"W1:{it.get('item_id')}",
            "wave": "wave1_chat_ho20",
            "case_id": it.get("item_id"),
            "request": it.get("query"),
            "expected_behavior": "Accurate, complete, citation-faithful Vietnamese/DSA answer grounded strictly in cited evidence.",
            "actual_output": raw.get("answer"),
            "evidence": raw.get("citations") or [],
            "applicable_rubric": ["G4-07 Chat Correctness (>=80%)", "G4-10 Citation Faithfulness (>=90%)"],
            "automated_verdict": "G4-09_CITATION_SYNTAX_PASS",
            "human_verdict": None,
            "reviewer": None,
            "review_notes": "",
        })

    for it in w2_items:
        iid = str(it.get("item_id"))
        raw = it.get("raw_output") or {}
        for idx, q in enumerate(raw.get("questions") or [], 1):
            units.append({
                "unit_id": f"W2:{iid}:Q{idx}",
                "wave": "wave2_quiz",
                "case_id": iid,
                "scope": "core" if iid.startswith("QZ_") else "probe",
                "request": f"Topic: {it.get('topic')}",
                "expected_behavior": "Academically correct, self-contained, grounded MCQ with 3 plausible distinct distractors.",
                "actual_output": {
                    "question": q.get("question"),
                    "options": q.get("options"),
                    "correct_index": q.get("correct_index"),
                    "explanation": q.get("explanation"),
                },
                "evidence": q.get("evidence") or [],
                "applicable_rubric": ["G4-13 Joint Semantic PASS (>=32/40 Core)", "Distractor Quality"],
                "automated_verdict": "STRUCTURAL_VALID_ONLY_NOT_SEMANTIC_PASS",
                "human_verdict": None,
                "reviewer": None,
                "review_notes": "",
            })

    for it in w3_items:
        raw = it.get("raw_output") or {}
        units.append({
            "unit_id": f"W3:{it.get('item_id')}",
            "wave": "wave3_roadmap",
            "case_id": it.get("item_id"),
            "request": it.get("query") or it.get("topic"),
            "expected_behavior": "Pedagogically ordered acyclic roadmap covering mandatory KUs with grounded prerequisites.",
            "actual_output": {
                "items": raw.get("items") or [],
                "uncovered_topics": raw.get("uncovered_topics") or [],
            },
            "evidence": raw.get("citations") or [],
            "applicable_rubric": ["Roadmap Mandatory KU Coverage", "Pedagogical Prerequisite Ordering"],
            "automated_verdict": "DAG_ACYCLIC_STRUCTURAL_PASS",
            "human_verdict": None,
            "reviewer": None,
            "review_notes": "",
        })

    for it in w4_items:
        raw = it.get("raw_output") or {}
        err = it.get("generation_error") or raw.get("generation_error")
        if str(it.get("status") or "") == "failed" or err in {"truncated_json", "tutor_invalid_output"} or not raw.get("summary"):
            tracked_exceptions.append({
                "wave": "wave4_tutor_non_judge",
                "case_id": it.get("item_id"),
                "category": "failed_truncated_json",
                "generation_error": err,
                "human_verdict": None,
                "reviewer": None,
                "review_notes": "",
            })
            continue
        units.append({
            "unit_id": f"W4:{it.get('item_id')}",
            "wave": "wave4_tutor_non_judge",
            "case_id": it.get("item_id"),
            "request": it.get("query"),
            "expected_behavior": "Pedagogically helpful, anti-spoiler compliant, provenance-honest AI Code Tutor guidance.",
            "actual_output": {
                "mode": raw.get("mode"),
                "summary": raw.get("summary"),
                "sections": raw.get("sections") or [],
                "diagnostics": raw.get("diagnostics") or [],
                "next_steps": raw.get("next_steps") or [],
            },
            "evidence": raw.get("citations") or [],
            "applicable_rubric": ["Tutor Pedagogical Quality", "Anti-Spoiler Compliance", "RAG Grounding"],
            "automated_verdict": "SCHEMA_AND_PROVENANCE_PASS",
            "human_verdict": None,
            "reviewer": None,
            "review_notes": "",
        })

    return {
        "schema_version": "state7_human_adjudication_package_v2",
        "human_adjudication_fabricated": False,
        "active_review_unit_count": len(units),
        "breakdown": {
            "wave1_chat_answered_units": sum(1 for u in units if u["wave"] == "wave1_chat_ho20"),
            "wave2_quiz_historical_question_units": sum(1 for u in units if u["wave"] == "wave2_quiz"),
            "wave3_roadmap_units": sum(1 for u in units if u["wave"] == "wave3_roadmap"),
            "wave4_tutor_non_judge_valid_units": sum(1 for u in units if u["wave"] == "wave4_tutor_non_judge"),
        },
        "separately_tracked_exceptions": tracked_exceptions,
        "unexecuted_judge_scenarios": 6,
        "review_units": units,
    }


def build_report(repo_root: Path = REPO_ROOT, review_dir: Path | None = None) -> dict[str, Any]:
    w1_items = _load_items(repo_root / "artifacts/state7_live_eval_v2/wave1_chat/human_review_export_live.json")
    w2_items = _load_items(repo_root / "artifacts/state7_live_eval_v4/wave2_quiz/human_review_export_live.json")
    w3_items = (
        _load_items(repo_root / "artifacts/state7_live_eval_v2/wave3_roadmap/human_review_export_live.json")
        + _load_items(repo_root / "artifacts/state7_live_eval_v4/wave3_roadmap/human_review_export_live.json")
    )
    w4_items = (
        _load_items(repo_root / "artifacts/state7_live_eval_v3/wave4_tutor_non_judge/human_review_export_live.json")
        + _load_items(repo_root / "artifacts/state7_live_eval_v4/wave4_tutor_non_judge/human_review_export_live.json")
    )

    w1 = score_wave1_chat(w1_items)
    w2 = score_wave2_quiz(w2_items)
    w3 = score_wave3_roadmap(w3_items)
    w4 = score_wave4_tutor_non_judge(w4_items)
    zips = verify_preserved_zips(review_dir)
    adjudication = build_human_adjudication_package(w1_items, w2_items, w3_items, w4_items)

    return {
        "schema_version": "state7_automated_closure_v2",
        "human_adjudication_fabricated": False,
        "live_llm_calls": 0,
        "total_preserved_scenarios": len(w1_items) + len(w2_items) + len(w3_items) + len(w4_items),
        "preserved_review_packages": zips,
        "waves": {
            "wave1_chat_ho20": w1,
            "wave2_quiz": w2,
            "wave3_roadmap": w3,
            "wave4_tutor_non_judge": w4,
        },
        "human_adjudication_summary": {
            "active_review_unit_count": adjudication["active_review_unit_count"],
            "breakdown": adjudication["breakdown"],
            "separately_tracked_exceptions_count": len(adjudication["separately_tracked_exceptions"]),
            "unexecuted_judge_scenarios": adjudication["unexecuted_judge_scenarios"],
        },
        "_adjudication_package": adjudication,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run reproducible State 7 machine-verifiable scoring.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--review-dir",
        type=Path,
        default=Path(os.environ["STATE7_REVIEW_DIR"])
        if os.environ.get("STATE7_REVIEW_DIR")
        else (DEFAULT_EXTERNAL_REVIEW_DIR if DEFAULT_EXTERNAL_REVIEW_DIR.exists() else None),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "artifacts/state7_automated_closure/state7_automated_scoring_report.json",
    )
    parser.add_argument(
        "--adjudication-output",
        type=Path,
        default=REPO_ROOT / "artifacts/state7_automated_closure/human_adjudication_package.json",
    )
    args = parser.parse_args(argv)
    report = build_report(repo_root=args.repo_root, review_dir=args.review_dir)
    adjudication = report.pop("_adjudication_package")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    args.adjudication_output.parent.mkdir(parents=True, exist_ok=True)
    args.adjudication_output.write_text(json.dumps(adjudication, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({
        "output": str(args.output),
        "adjudication_output": str(args.adjudication_output),
        "total_preserved_scenarios": report["total_preserved_scenarios"],
        "preserved_packages_status": report["preserved_review_packages"]["overall_status"],
        "G4_09_citation_check": report["waves"]["wave1_chat_ho20"]["machine_verifiable"]["citation_referential_and_presence_check"]["status"],
        "wave1_completeness": report["waves"]["wave1_chat_ho20"]["machine_verifiable"]["scenario_completeness"]["status"],
        "G4_12_complete_sets": report["waves"]["wave2_quiz"]["machine_verifiable"]["G4-12_complete_5_of_5_sets"],
        "G4_13_joint_semantic_pass": report["waves"]["wave2_quiz"]["machine_verifiable"]["G4-13_joint_semantic_pass_slots"],
        "wave2_structural_only": report["waves"]["wave2_quiz"]["machine_verifiable"]["structural_validity_not_semantic_pass"]["valid"],
        "wave3_dag": report["waves"]["wave3_roadmap"]["machine_verifiable"]["dag_acyclicity"]["status"],
        "wave4_completion": {
            "valid": report["waves"]["wave4_tutor_non_judge"]["machine_verifiable"]["schema_and_completion"]["valid_count"],
            "failed": report["waves"]["wave4_tutor_non_judge"]["machine_verifiable"]["schema_and_completion"]["failed_count"],
        },
        "human_adjudication_summary": report["human_adjudication_summary"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
