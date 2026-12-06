"""Step 1: Import confirmed Human Validation judgments, verify all mappings & hashes,
preserve original AI proposals separately, and freeze dataset_manifest_v4.json
under explicit PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE (never falsely declaring 100% Human Validation).
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"
MANIFEST_PATH = DATASETS_DIR / "dataset_manifest_v4.json"
OPTION_B_PATH = REPO / "evaluation" / "state4" / "option_b_manifest.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Load source datasets & verify hashes against dataset_manifest_v4.json
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    q40 = _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")
    ho20 = _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")
    rob27 = _load_jsonl(DATASETS_DIR / "robustness_v3.jsonl")

    for fname in ("benchmark_40_v3.jsonl", "heldout_20_v2.jsonl", "robustness_v3.jsonl"):
        actual_sha = _sha256(DATASETS_DIR / fname)
        expected_sha = manifest["active_files"][fname]["sha256"]
        assert actual_sha == expected_sha, f"Hash mismatch for {fname}: {actual_sha} != {expected_sha}"

    expected_gt_ids = (
        [r["query_id"] for r in q40]
        + [r["query_id"] for r in ho20]
        + [r["case_id"] for r in rob27]
    )
    assert len(expected_gt_ids) == 87

    # 2. Import Ground Truth CSV (87 cases)
    gt_csv = S4_LOCAL / "STATE4_GROUND_TRUTH_AI_REVIEW.csv"
    gt_rows = list(csv.DictReader(gt_csv.open(encoding="utf-8-sig")))
    assert len(gt_rows) == 87, f"Expected 87 GT rows, got {len(gt_rows)}"
    assert [r["case_id"] for r in gt_rows] == expected_gt_ids, "GT case_id sequence mismatch"

    gt_counts = Counter(r["human_verdict"].strip() for r in gt_rows)
    assert dict(gt_counts) == {"PASS": 76, "PASS_WITH_CAVEAT": 6, "PENDING": 5}, f"Unexpected GT counts: {dict(gt_counts)}"

    gt_records = []
    eligible_gt_ids: list[str] = []
    caveat_gt_ids: list[str] = []
    pending_gt_ids: list[str] = []
    for r in gt_rows:
        hv = r["human_verdict"].strip()
        cid = r["case_id"].strip()
        if hv in {"PASS", "PASS_WITH_CAVEAT"}:
            eligible_gt_ids.append(cid)
        if hv == "PASS_WITH_CAVEAT":
            caveat_gt_ids.append(cid)
        if hv == "PENDING":
            pending_gt_ids.append(cid)
        gt_records.append({
            "case_id": cid,
            "split": r["split"],
            "ai_proposal": {
                "ai_proposed_verdict": r["ai_proposed_verdict"].strip(),
                "ai_review_notes": r["ai_review_notes"].strip(),
            },
            "human_confirmed": {
                "human_verdict": hv,
                "human_notes": r["human_notes"].strip(),
                "eligible_for_accepted_eval": hv in {"PASS", "PASS_WITH_CAVEAT"},
            },
        })

    # 3. Import Concept Inventory CSV (102 concepts)
    ci_csv = S4_LOCAL / "STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv"
    ci_rows = list(csv.DictReader(ci_csv.open(encoding="utf-8-sig")))
    assert len(ci_rows) == 102, f"Expected 102 concept rows, got {len(ci_rows)}"
    inv_json = json.loads((S4_LOCAL / "task6_independent_concept_inventory.json").read_text(encoding="utf-8"))
    expected_ci_ids = [c["inventory_id"] for c in inv_json["inventory"]]
    assert [r["inventory_id"] for r in ci_rows] == expected_ci_ids, "Concept inventory_id sequence mismatch"

    ci_counts = Counter(r["human_ground_truth_label"].strip() for r in ci_rows)
    assert dict(ci_counts) == {"supported": 80, "mentioned_only": 6, "PENDING": 16}, f"Unexpected CI counts: {dict(ci_counts)}"

    ci_records = []
    pending_ci_ids = []
    for r in ci_rows:
        hl = r["human_ground_truth_label"].strip()
        if hl == "PENDING":
            pending_ci_ids.append(r["inventory_id"].strip())
        ci_records.append({
            "inventory_id": r["inventory_id"].strip(),
            "concept_name": r["concept_name"],
            "origin": r["origin"],
            "parent_concept": r["parent_concept"],
            "system_classification": r["system_classification"],
            "exact_chunk_hits": int(r["exact_chunk_hits"]),
            "exact_doc_hits": int(r["exact_doc_hits"]),
            "ai_proposal": {
                "ai_proposed_label": r["ai_proposed_label"].strip(),
                "ai_review_notes": r["ai_review_notes"].strip(),
            },
            "human_confirmed": {
                "human_ground_truth_label": hl,
                "human_notes": r["human_notes"].strip(),
            },
        })

    # 4. Import Retrieval Judgments CSV (2,219 query-chunk pairs)
    ret_csv = S4_LOCAL / "STATE4_RETRIEVAL_AI_REVIEW.csv"
    ret_rows = list(csv.DictReader(ret_csv.open(encoding="utf-8-sig")))
    assert len(ret_rows) == 2219, f"Expected 2219 retrieval rows, got {len(ret_rows)}"

    unblind_rows = _load_jsonl(S4_LOCAL / "retrieval_pool_unblinding_key.jsonl")
    assert len(unblind_rows) == 2219
    unblind_keys = {(u["query_id"], int(u["blind_order"]), u["chunk_id"]) for u in unblind_rows}

    ret_counts = Counter(r["human_grade_0_1_2_3_or_PENDING"].strip() for r in ret_rows)
    assert dict(ret_counts) == {"0": 1552, "1": 395, "2": 221, "3": 47, "PENDING": 4}, f"Unexpected retrieval counts: {dict(ret_counts)}"

    ret_records = []
    pending_ret_rows = []
    for r in ret_rows:
        k = (r["query_id"].strip(), int(r["blind_order"]), r["chunk_id"].strip())
        assert k in unblind_keys, f"Retrieval key not in unblinding key: {k}"
        hg = r["human_grade_0_1_2_3_or_PENDING"].strip()
        if hg == "PENDING":
            pending_ret_rows.append({"query_id": k[0], "blind_order": k[1], "chunk_id": k[2]})
        ret_records.append({
            "query_id": k[0],
            "split": r["split"],
            "blind_order": k[1],
            "chunk_id": k[2],
            "filename": r["filename"],
            "page": int(r["page"]),
            "ai_proposal": {
                "ai_proposed_grade": r["ai_proposed_grade"].strip(),
                "ai_review_notes": r["ai_review_notes"].strip(),
                "ai_review_status": r["ai_review_status"].strip(),
            },
            "human_confirmed": {
                "human_grade": hg,
                "human_notes": r["human_notes"].strip(),
            },
        })

    # 5. Save immutable confirmed local snapshots (preserving AI proposals separately)
    (S4_LOCAL / "confirmed_ground_truth_judgments.json").write_text(
        json.dumps({
            "imported_utc": now_iso,
            "source_csv_sha256": _sha256(gt_csv),
            "total": len(gt_records),
            "counts": dict(gt_counts),
            "eligible_case_ids": eligible_gt_ids,
            "caveat_case_ids": caveat_gt_ids,
            "pending_case_ids": pending_gt_ids,
            "records": gt_records,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (S4_LOCAL / "confirmed_concept_inventory_judgments.json").write_text(
        json.dumps({
            "imported_utc": now_iso,
            "source_csv_sha256": _sha256(ci_csv),
            "total": len(ci_records),
            "counts": dict(ci_counts),
            "pending_ref_ids": pending_ci_ids,
            "records": ci_records,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with (S4_LOCAL / "confirmed_retrieval_judgments.jsonl").open("w", encoding="utf-8") as f:
        for rec in ret_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 6. Update dataset_manifest_v4.json (explicitly NOT declaring 100% Human Validation!)
    manifest["human_validated"] = False  # G4-02 NOT 100% satisfied due to 5 GT + 16 Concept + 4 Retrieval PENDING
    manifest["human_validation_mode"] = "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE"
    manifest["human_approval_status"] = "CONFIRMED_WITH_UNRESOLVED_PENDING_CASES"
    manifest["frozen_for_live_eval"] = True
    manifest["frozen_utc"] = now_iso
    manifest["g4_02_status"] = "PENDING"
    manifest["g4_02_reason"] = (
        "Confirmed human judgments imported for 82/87 GT cases (76 PASS, 6 PASS_WITH_CAVEAT), "
        "86/102 concepts (80 supported, 6 mentioned_only), and 2,215/2,219 retrieval pairs. "
        "Unresolved PENDING items remain (5 GT negative controls, 16 concepts, 4 retrieval pairs), "
        "so 100% Human Validation is NOT claimed and G4-02 remains PENDING."
    )
    manifest["confirmed_validation_summary"] = {
        "ground_truth_87": {
            "PASS": 76,
            "PASS_WITH_CAVEAT": 6,
            "PENDING": 5,
            "eligible_count": len(eligible_gt_ids),
            "caveat_case_ids": caveat_gt_ids,
            "unresolved_pending_case_ids": pending_gt_ids,
            "eligible_case_ids": eligible_gt_ids,
        },
        "concept_inventory_102": {
            "supported": 80,
            "mentioned_only": 6,
            "PENDING": 16,
            "unresolved_pending_ref_ids": pending_ci_ids,
        },
        "retrieval_judgments_2219": {
            "grade_0": 1552,
            "grade_1": 395,
            "grade_2": 221,
            "grade_3": 47,
            "PENDING": 4,
            "unresolved_pending_rows": pending_ret_rows,
        },
        "source_csv_sha256": {
            "STATE4_GROUND_TRUTH_AI_REVIEW.csv": _sha256(gt_csv),
            "STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv": _sha256(ci_csv),
            "STATE4_RETRIEVAL_AI_REVIEW.csv": _sha256(ret_csv),
        },
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # 7. Update option_b_manifest.json authorization metadata (keeping ALL budget caps identical!)
    opt_b = json.loads(OPTION_B_PATH.read_text(encoding="utf-8"))
    opt_b["approved_by"] = "Project Owner (Bounded live execution authorized on confirmed eligible cases under Option B; NOT a waiver of acceptance gates)"
    opt_b["live_execution_authorized"] = True
    opt_b["live_execution_authorized_utc"] = now_iso
    opt_b["eligibility_policy"] = {
        "confirmed_eligible_gt_cases": 82,
        "excluded_pending_gt_cases": pending_gt_ids,
        "caveat_gt_cases_preserved": caveat_gt_ids,
        "note": "Unresolved PENDING cases are NOT counted as accepted results or confirmed unanswerable negative controls.",
    }
    OPTION_B_PATH.write_text(json.dumps(opt_b, ensure_ascii=False, indent=2), encoding="utf-8")

    print("STEP 1 COMPLETE: Imported confirmed judgments & froze manifest with PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE.")
    print(f"  GT 87      : {dict(gt_counts)} | eligible={len(eligible_gt_ids)} | pending={pending_gt_ids}")
    print(f"  Concepts102: {dict(ci_counts)} | pending={len(pending_ci_ids)}")
    print(f"  Retr 2219  : {dict(ret_counts)} | pending={pending_ret_rows}")
    print(f"  Manifest   : human_validated={manifest['human_validated']} | frozen_for_live_eval={manifest['frozen_for_live_eval']} | g4_02={manifest['g4_02_status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
