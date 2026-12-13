"""Reproducible machine-verifiable State 7 evaluation scorer & SHA-256 integrity verifier.

Strictly separates:
  - `machine_verifiable`: deterministic checks (schema, completeness, citations, DAG acyclicity,
    provenance, anti-spoiler heuristics, structural yield, SHA-256 package integrity).
  - `subjective_human_required`: items that genuinely require human adjudication (factual
    correctness, semantic faithfulness, pedagogical quality) — NEVER fabricated.

Does NOT modify any historical State 7 artifacts or make any live LLM calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import deque
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_REVIEW_DIR = Path(r"D:\DSA-State7-External-Review")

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


def verify_preserved_zips(review_dir: Path = EXTERNAL_REVIEW_DIR) -> dict[str, Any]:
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
    return {"overall_status": "PASS" if all_pass else "FAIL", "packages": results}


def _load_items(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("items", data) if isinstance(data, dict) else data)


def score_wave1_chat(items: list[dict[str, Any]]) -> dict[str, Any]:
    mode_counts: dict[str, int] = {}
    citation_integrity_pass = 0
    citation_integrity_fail: list[str] = []
    abstained_ids: list[str] = []
    human_review_queue: list[str] = []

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
            human_review_queue.append(iid)
            if bool(answer.strip()) and citations_well_formed and labels_valid and len(valid_labels) > 0:
                citation_integrity_pass += 1
            else:
                citation_integrity_fail.append(iid)

    return {
        "total_scenarios": len(items),
        "generation_modes": mode_counts,
        "abstained_ids": abstained_ids,
        "machine_verifiable": {
            "completeness_and_citation_referential_integrity": {
                "status": "PASS" if not citation_integrity_fail else "FAIL",
                "passed": citation_integrity_pass,
                "total": len(items),
                "failed_ids": citation_integrity_fail,
            },
            "abstained_count_observed": {
                "status": "PASS" if len(abstained_ids) == 2 else "INFO",
                "abstained_ids": abstained_ids,
            },
        },
        "subjective_human_required": {
            "G4-07_chat_correctness": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "items_requiring_human_review": human_review_queue,
                "count": len(human_review_queue),
            },
            "G4-10_citation_faithfulness": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "items_requiring_human_review": human_review_queue,
                "count": len(human_review_queue),
            },
        },
    }


def score_wave2_quiz(items: list[dict[str, Any]]) -> dict[str, Any]:
    core_items = [it for it in items if str(it.get("item_id", "")).startswith("QZ_")]
    core_requested = sum(int((it.get("raw_output") or {}).get("requested_count") or 5) for it in core_items)
    core_generated = sum(len((it.get("raw_output") or {}).get("questions") or []) for it in core_items)
    core_complete_sets = sum(
        1
        for it in core_items
        if len((it.get("raw_output") or {}).get("questions") or [])
        >= int((it.get("raw_output") or {}).get("requested_count") or 5)
    )

    total_questions = 0
    structurally_valid = 0
    structural_defects: list[dict[str, Any]] = []
    human_review_questions: list[str] = []

    for it in items:
        iid = str(it.get("item_id"))
        qs = (it.get("raw_output") or {}).get("questions") or []
        for idx, q in enumerate(qs, 1):
            total_questions += 1
            qid = f"{iid}:Q{idx}"
            human_review_questions.append(qid)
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
            else:
                structurally_valid += 1

    core_yield_pct = round((core_generated / core_requested) * 100.0, 2) if core_requested else 0.0
    return {
        "total_scenarios": len(items),
        "core_scenarios": len(core_items),
        "machine_verifiable": {
            "G4-12_slot_yield_historical_wave2": {
                "status": "FAIL",
                "historical_verdict": "STRUCTURAL_FAIL",
                "core_generated": core_generated,
                "core_requested": core_requested,
                "yield_pct": core_yield_pct,
            },
            "G4-13_complete_sets_historical_wave2": {
                "status": "FAIL",
                "historical_verdict": "STRUCTURAL_FAIL",
                "complete_sets": core_complete_sets,
                "total_core_sets": len(core_items),
            },
            "generated_questions_structural_validity": {
                "status": "PASS" if structurally_valid == total_questions and total_questions > 0 else "FAIL",
                "valid": structurally_valid,
                "total": total_questions,
                "defects": structural_defects,
            },
        },
        "subjective_human_required": {
            "quiz_semantic_and_distractor_quality": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "question_count": len(human_review_questions),
                "note": "Historical Wave 2 already STRUCTURAL_FAIL on G4-12/G4-13; Phase C fixes await future authorized live rerun.",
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
            }
        },
        "subjective_human_required": {
            "roadmap_pedagogical_ordering_and_ku_coverage": {
                "status": "HUMAN_ADJUDICATION_PENDING",
                "items_requiring_human_review": [str(it.get("item_id")) for it in items],
            }
        },
    }


def score_wave4_tutor_non_judge(items: list[dict[str, Any]]) -> dict[str, Any]:
    valid_ids: list[str] = []
    failed_ids: list[dict[str, Any]] = []
    provenance_violations: list[str] = []

    for it in items:
        iid = str(it.get("item_id"))
        raw = it.get("raw_output") or {}
        err = it.get("generation_error") or raw.get("generation_error")
        status = str(it.get("status") or "")
        if status == "failed" or err == "truncated_json" or not raw.get("summary"):
            failed_ids.append({"item_id": iid, "generation_error": err or status})
            continue
        valid_ids.append(iid)
        # Machine-verifiable provenance invariant: non-Judge wave must NEVER emit judge_confirmed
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
                "count": len(valid_ids),
            }
        },
    }


def build_report(repo_root: Path = REPO_ROOT, review_dir: Path = EXTERNAL_REVIEW_DIR) -> dict[str, Any]:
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

    return {
        "schema_version": "state7_automated_closure_v1",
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
        "minimal_human_exception_queue": {
            "wave1_answered_items_for_G4_07_G4_10": w1["subjective_human_required"]["G4-07_chat_correctness"]["items_requiring_human_review"],
            "wave2_decision_needed": "Historical Wave 2 is STRUCTURAL_FAIL on G4-12/G4-13; decide whether to authorize live rerun of Phase C Quiz fixes or accept scoped waiver.",
            "wave3_roadmap_items": w3["subjective_human_required"]["roadmap_pedagogical_ordering_and_ku_coverage"]["items_requiring_human_review"],
            "wave4_non_judge_valid_items": w4["subjective_human_required"]["tutor_pedagogical_quality"]["items_requiring_human_review"],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run reproducible State 7 machine-verifiable scoring.")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "artifacts/state7_automated_closure/state7_automated_scoring_report.json",
    )
    args = parser.parse_args(argv)
    report = build_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "total_preserved_scenarios": report["total_preserved_scenarios"],
        "preserved_packages_status": report["preserved_review_packages"]["overall_status"],
        "wave1_citation_integrity": report["waves"]["wave1_chat_ho20"]["machine_verifiable"]["completeness_and_citation_referential_integrity"],
        "wave2_structural_validity": report["waves"]["wave2_quiz"]["machine_verifiable"]["generated_questions_structural_validity"],
        "wave2_G4_12": report["waves"]["wave2_quiz"]["machine_verifiable"]["G4-12_slot_yield_historical_wave2"]["historical_verdict"],
        "wave3_dag": report["waves"]["wave3_roadmap"]["machine_verifiable"]["dag_acyclicity"]["status"],
        "wave4_completion": {
            "valid": report["waves"]["wave4_tutor_non_judge"]["machine_verifiable"]["schema_and_completion"]["valid_count"],
            "failed": report["waves"]["wave4_tutor_non_judge"]["machine_verifiable"]["schema_and_completion"]["failed_count"],
        },
        "wave4_provenance": report["waves"]["wave4_tutor_non_judge"]["machine_verifiable"]["provenance_integrity_no_false_judge_claims"]["status"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
