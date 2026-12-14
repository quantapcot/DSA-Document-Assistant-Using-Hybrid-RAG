"""Automated consistency checker for Final Reports & State 7 Autonomous Closure artifacts (Phase H2).

Detects:
- Gate name mismatches vs authoritative State 4 acceptance matrix
- Deprecated/non-existent evidence paths (e.g. artifacts/state7_final_closure)
- Wrong denominators or R4-01 misreported as PASS
- Duplicate item IDs in verdict JSONL files
- AI judgments mislabeled as human_verified=True
- Unsupported release GO classification while mandatory gates are FAIL/BLOCKED
- Stale PR #30 / #32 close instructions
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

AUTHORITATIVE_GATE_KEYWORDS: dict[str, str] = {
    "G4-01": "evidence persistence",
    "G4-02": "ground truth",
    "G4-03": "truncation",
    "G4-04": "ndcg@5",
    "G4-05": "evidence recall@15",
    "G4-06": "packed",
    "G4-07": "correctness",
    "G4-08": "false abstention",
    "G4-09": "citation-label",
    "G4-10": "faithfulness",
    "G4-11": "negative controls",
    "G4-12": "clean complete quiz",
    "G4-13": "joint semantic pass",
    "G4-14": "study topics precision",
    "G4-15": "study topics recall",
    "G4-16": "http edge cases",
    "R4-01": "token reduction",
}


def check_final_docs_consistency(repo_root: Path) -> dict[str, Any]:
    """Check tracked docs/final/FINAL_*.md (fallback docs/FINAL_*.md) for gate, path, PR, and release consistency."""
    errors: list[str] = []
    docs_dir = repo_root / "docs" / "final"
    if not (docs_dir / "FINAL_EVALUATION_CLOSURE_REPORT.md").is_file():
        docs_dir = repo_root / "docs"
    eval_doc = (docs_dir / "FINAL_EVALUATION_CLOSURE_REPORT.md").read_text(encoding="utf-8")
    checklist_doc = (docs_dir / "FINAL_RELEASE_READINESS_CHECKLIST.md").read_text(encoding="utf-8")

    # 1. Authoritative State 4 gate names present in FINAL_EVALUATION_CLOSURE_REPORT.md
    for gate, kw in AUTHORITATIVE_GATE_KEYWORDS.items():
        m = re.search(rf"\|\s*\*\*{re.escape(gate)}\*\*\s*\|\s*([^|]+)\|", eval_doc)
        if not m:
            errors.append(f"missing_gate_row:{gate}")
        elif kw not in m.group(1).lower():
            errors.append(f"gate_definition_mismatch:{gate}:expected_kw={kw}:got={m.group(1).strip()}")

    # 2. R4-01 must NOT be marked PASS
    r4_line = next((ln for ln in eval_doc.splitlines() if "**R4-01**" in ln), "")
    if "NOT MET" not in r4_line or "**`PASS`**" in r4_line:
        errors.append("r4_01_must_remain_NOT_MET")

    # 3. Deprecated non-existent path alias must not appear in docs/FINAL_*.md
    for md in sorted(docs_dir.glob("FINAL_*.md")):
        txt = md.read_text(encoding="utf-8")
        if "artifacts/state7_final_closure" in txt:
            errors.append(f"deprecated_path_alias:{md.name}:artifacts/state7_final_closure")

    # 4. Stale PR #30/#32 close instructions must not appear in checklist
    if "Close redundant open PRs `#30` and `#32`" in checklist_doc or "PO close redundant PR `#30`" in checklist_doc:
        errors.append("stale_pr_30_32_close_instruction_in_checklist")

    # 5. Release decision must not claim GO while RG-12 is BLOCKED or RG-18 is FAIL
    rg12_blocked = bool(re.search(r"\|\s*\*\*RG-12\*\*.*`BLOCKED`", checklist_doc))
    rg18_fail = bool(re.search(r"\|\s*\*\*RG-18\*\*.*`FAIL`", checklist_doc))
    if (rg12_blocked or rg18_fail) and "**`NO-GO" not in checklist_doc:
        errors.append("unsupported_go_release_classification_with_open_blockers")

    return {"ok": len(errors) == 0, "errors": errors}


def check_autonomous_closure_artifacts(run_dir: Path) -> dict[str, Any]:
    """Validate machine-readable verdicts & metrics in an autonomous closure run directory."""
    errors: list[str] = []
    required_files = [
        "run_manifest.json",
        "evidence_integrity_report.json",
        "evaluation_protocol.json",
        "chat_semantic_verdicts.jsonl",
        "quiz_semantic_verdicts.jsonl",
        "roadmap_semantic_verdicts.jsonl",
        "tutor_semantic_verdicts.jsonl",
        "evaluator_calibration_report.json",
        "cross_check_report.json",
        "evaluation_metrics.json",
        "provider_budget_ledger.json",
        "regression_manifest.json",
        "release_gate_results.json",
    ]
    for fn in required_files:
        if not (run_dir / fn).is_file():
            errors.append(f"missing_artifact:{fn}")
    if errors:
        return {"ok": False, "errors": errors}

    # Check all JSONL verdicts: no duplicates, human_verified MUST be False
    for jname, expected_cnt in [
        ("chat_semantic_verdicts.jsonl", 20),
        ("quiz_semantic_verdicts.jsonl", 28),
        ("roadmap_semantic_verdicts.jsonl", 2),
        ("tutor_semantic_verdicts.jsonl", 12),
    ]:
        rows = [json.loads(ln) for ln in (run_dir / jname).read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(rows) != expected_cnt:
            errors.append(f"unexpected_count:{jname}:{len(rows)}!={expected_cnt}")
        ids = [r.get("item_id") for r in rows]
        if len(set(ids)) != len(ids):
            errors.append(f"duplicate_item_ids:{jname}")
        for r in rows:
            if r.get("human_verified") is not False:
                errors.append(f"fabricated_human_verified:{jname}:{r.get('item_id')}")
            if r.get("evaluation_method") == "HUMAN_VERIFIED":
                errors.append(f"ai_mislabeled_as_human:{jname}:{r.get('item_id')}")

    metrics = json.loads((run_dir / "evaluation_metrics.json").read_text(encoding="utf-8"))
    if metrics["chat_ho20"]["denominator_total"] != 20:
        errors.append("wrong_chat_denominator")
    if metrics["quiz_wave2_historical"]["g4_13_denominator"] != 40:
        errors.append("wrong_quiz_denominator")
    if metrics["authoritative_state4_gates_g4_01_to_g4_16_and_r4_01"]["R4-01"]["status"] != "NOT MET":
        errors.append("r4_01_not_met_violated_in_metrics")

    return {"ok": len(errors) == 0, "errors": errors}


def check_strict_evidence_inventory(repo_root: Path) -> dict[str, Any]:
    """Fail-closed check for mandatory tracked GT/KB manifests and local v5-v8.2 evidence artifacts."""
    required_paths = [
        "evaluation/state7/ground_truth/ground_truth_manifest.json",
        "data/corpus/system_dsa_v1/manifest.json",
        "artifacts/state7_autonomous_closure/20261214_state7_autonomous_v1/run_manifest.json",
        "artifacts/state7_live_eval_v5/wave1_chat/checkpoint_live.json",
        "artifacts/state7_live_eval_v6/wave3_roadmap/checkpoint_live.json",
        "artifacts/state7_live_eval_v7/wave2_quiz_core8_v7/checkpoint_live.json",
        "artifacts/state7_live_eval_v8/wave2_quiz_core8_v8/checkpoint_live.json",
        "artifacts/state7_live_eval_v8_2/batch1_roadmap/checkpoint_live.json",
    ]
    missing = [rel for rel in required_paths if not (repo_root / rel).is_file()]
    return {"ok": len(missing) == 0, "checked_count": len(required_paths), "missing": missing}


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Verify Final Reports & State 7 Evidence Consistency.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail closed if local untracked evaluation artifacts (autonomous closure, v5-v8.2) are missing.",
    )
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    doc_res = check_final_docs_consistency(root)
    run_dir = root / "artifacts" / "state7_autonomous_closure" / "20261214_state7_autonomous_v1"
    if run_dir.is_dir():
        art_res = check_autonomous_closure_artifacts(run_dir)
    elif args.strict:
        art_res = {"ok": False, "errors": ["missing_mandatory_autonomous_closure_dir"]}
    else:
        art_res = {"ok": True, "skipped": "untracked_artifacts_absent"}
    out: dict[str, Any] = {
        "mode": "strict" if args.strict else "ci_compatible",
        "docs_consistency": doc_res,
        "artifacts_consistency": art_res,
    }
    overall_ok = doc_res["ok"] and art_res["ok"]
    if args.strict:
        inv_res = check_strict_evidence_inventory(root)
        out["strict_evidence_inventory"] = inv_res
        overall_ok = overall_ok and inv_res["ok"]
    out["overall_ok"] = overall_ok
    print(json.dumps(out, indent=2))
    return 0 if out["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
