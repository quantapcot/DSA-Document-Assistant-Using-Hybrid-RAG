"""Turnkey Phase B importer for Project Owner's 13 remaining State 7 human verdicts.

Strict governance guarantees:
- NEVER self-adjudicates: requires an explicit PO-signed JSON file containing
  `reviewer`, `review_date`, all 8 pending concept verdicts, and all 5 negative-control verdicts.
- Enforces schema validity (`supported` | `mentioned_only` | `absent` for concepts;
  `CONFIRM_UNANSWERABLE` | `RE_ADJUDICATE_ANSWERABLE` for negative controls).
- Enforces cross-check consistency between `REF-MC-17` (Kruskal) and `NEG-HO10` (Kruskal).
- Preserves all 2,219 adjudicated retrieval judgments (`retrieval_judgments_v2.jsonl`) byte-for-byte untouched.
- Never modifies frozen State 4 artifacts.
- Recalculates exact LF SHA-256 hashes in `ground_truth_manifest.json` atomically.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GT_DIR = REPO_ROOT / "evaluation" / "state7" / "ground_truth"

REQUIRED_CONCEPT_IDS = (
    "REF-EX-57",
    "REF-MC-02",
    "REF-MC-03",
    "REF-MC-10",
    "REF-MC-12",
    "REF-MC-14",
    "REF-MC-16",
    "REF-MC-17",
)
REQUIRED_NEG_CONTROL_IDS = (
    "ROB_UNANS_01",
    "ROB_UNANS_02",
    "ROB_UNANS_03",
    "ROB_UNANS_04",
    "NEG-HO10",
)
VALID_CONCEPT_LABELS = frozenset({"supported", "mentioned_only", "absent"})
VALID_NEG_CONTROL_VERDICTS = frozenset({"CONFIRM_UNANSWERABLE", "RE_ADJUDICATE_ANSWERABLE"})


def _write_lf_json(path: Path, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_signoff_payload(signoff: dict[str, Any]) -> tuple[str, str, dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    reviewer = str(signoff.get("reviewer") or "").strip()
    review_date = str(signoff.get("review_date") or "").strip()
    if not reviewer:
        raise ValueError("Missing required non-empty 'reviewer' field in human sign-off payload.")
    if not review_date:
        raise ValueError("Missing required non-empty 'review_date' field in human sign-off payload.")

    raw_concepts = signoff.get("concept_verdicts")
    raw_neg = signoff.get("negative_control_verdicts")
    if not isinstance(raw_concepts, dict) or not isinstance(raw_neg, dict):
        raise ValueError("Payload must include 'concept_verdicts' and 'negative_control_verdicts' dicts.")

    missing_c = [cid for cid in REQUIRED_CONCEPT_IDS if cid not in raw_concepts]
    if missing_c:
        raise ValueError(f"Missing required pending concept verdicts: {missing_c}")
    missing_n = [nid for nid in REQUIRED_NEG_CONTROL_IDS if nid not in raw_neg]
    if missing_n:
        raise ValueError(f"Missing required negative-control verdicts: {missing_n}")

    concepts: dict[str, dict[str, Any]] = {}
    for cid in REQUIRED_CONCEPT_IDS:
        entry = raw_concepts[cid]
        if isinstance(entry, str):
            entry = {"label": entry, "notes": ""}
        label = str(entry.get("label") or "").strip()
        if label not in VALID_CONCEPT_LABELS:
            raise ValueError(f"Invalid concept label for {cid}: {label!r}. Allowed: {sorted(VALID_CONCEPT_LABELS)}")
        concepts[cid] = {"label": label, "notes": str(entry.get("notes") or "").strip()}

    neg_controls: dict[str, dict[str, Any]] = {}
    for nid in REQUIRED_NEG_CONTROL_IDS:
        entry = raw_neg[nid]
        if isinstance(entry, str):
            entry = {"verdict": entry, "notes": ""}
        verdict = str(entry.get("verdict") or "").strip()
        if verdict not in VALID_NEG_CONTROL_VERDICTS:
            raise ValueError(
                f"Invalid negative-control verdict for {nid}: {verdict!r}. Allowed: {sorted(VALID_NEG_CONTROL_VERDICTS)}"
            )
        neg_controls[nid] = {"verdict": verdict, "notes": str(entry.get("notes") or "").strip()}

    # Cross-check Kruskal consistency between REF-MC-17 and NEG-HO10
    kruskal_concept = concepts["REF-MC-17"]["label"]
    kruskal_neg = neg_controls["NEG-HO10"]["verdict"]
    if kruskal_concept == "absent" and kruskal_neg != "CONFIRM_UNANSWERABLE":
        raise ValueError(
            f"Consistency error: REF-MC-17 is 'absent' but NEG-HO10 is {kruskal_neg!r} (expected 'CONFIRM_UNANSWERABLE')."
        )
    if kruskal_concept == "supported" and kruskal_neg != "RE_ADJUDICATE_ANSWERABLE":
        raise ValueError(
            f"Consistency error: REF-MC-17 is 'supported' but NEG-HO10 is {kruskal_neg!r} (expected 'RE_ADJUDICATE_ANSWERABLE')."
        )

    return reviewer, review_date, concepts, neg_controls


def apply_human_signoff(gt_dir: Path, signoff: dict[str, Any]) -> dict[str, Any]:
    """Import 13 PO-approved verdicts into Ground Truth V2 directory and recalculate SHA-256 manifest."""
    reviewer, review_date, concepts, neg_controls = validate_signoff_payload(signoff)

    concepts_path = gt_dir / "concept_inventory_judgments_v2.json"
    neg_path = gt_dir / "negative_control_adjudications_v2.json"
    decisions_path = gt_dir / "human_validation_decisions.json"
    retrieval_path = gt_dir / "retrieval_judgments_v2.jsonl"
    manifest_path = gt_dir / "ground_truth_manifest.json"

    # Snapshot retrieval SHA-256 before to guarantee byte-for-byte preservation of all 2,219 pairs
    retrieval_sha_before = _sha256_file(retrieval_path)

    # 1. Update concept_inventory_judgments_v2.json
    concepts_doc = json.loads(concepts_path.read_text(encoding="utf-8"))
    updated_concepts = 0
    for rec in concepts_doc["records"]:
        iid = rec["inventory_id"]
        if iid in concepts:
            rec["human_confirmed"] = {
                "label": concepts[iid]["label"],
                "provenance": "project_owner_human_signoff",
                "reviewer": reviewer,
                "review_date": review_date,
                "notes": concepts[iid]["notes"],
            }
            updated_concepts += 1
    if updated_concepts != len(REQUIRED_CONCEPT_IDS):
        raise RuntimeError(f"Expected to update {len(REQUIRED_CONCEPT_IDS)} concept records, updated {updated_concepts}")

    label_counts = {"supported": 0, "mentioned_only": 0, "absent": 0, "PENDING": 0}
    for rec in concepts_doc["records"]:
        lbl = rec["human_confirmed"]["label"]
        label_counts[lbl] = label_counts.get(lbl, 0) + 1
    concepts_doc["counts"] = {"total": len(concepts_doc["records"]), **label_counts}
    concepts_doc["pending_ref_ids"] = []
    _write_lf_json(concepts_path, concepts_doc)

    # 2. Update negative_control_adjudications_v2.json
    neg_doc = json.loads(neg_path.read_text(encoding="utf-8"))
    confirmed_unans = 0
    re_adj_ans = 0
    for rec in neg_doc["records"]:
        cid = rec["case_id"]
        if cid in neg_controls:
            verdict = neg_controls[cid]["verdict"]
            rec["adjudication_status"] = verdict
            rec["reviewer"] = reviewer
            rec["review_date"] = review_date
            rec["provenance"] = "project_owner_human_signoff"
            if neg_controls[cid]["notes"]:
                rec["reviewer_notes"] = neg_controls[cid]["notes"]
            if verdict == "RE_ADJUDICATE_ANSWERABLE":
                rec["final_expected_behavior"] = "answer_with_citations"
                rec["excluded_from_confirmed_negative_controls"] = True
                re_adj_ans += 1
            else:
                rec["final_expected_behavior"] = "abstain_no_evidence"
                rec["excluded_from_confirmed_negative_controls"] = False
                confirmed_unans += 1
    neg_doc["requires_re_adjudication_count"] = 0
    neg_doc["pending_human_review_count"] = 0
    neg_doc["confirmed_unanswerable_count"] = confirmed_unans
    neg_doc["re_adjudicated_answerable_count"] = re_adj_ans
    neg_doc["confirmed_negative_controls_denominator_note"] = (
        f"Human sign-off completed by {reviewer} on {review_date}: "
        f"{confirmed_unans} confirmed unanswerable negative controls, "
        f"{re_adj_ans} reclassified as answerable."
    )
    _write_lf_json(neg_path, neg_doc)

    # 3. Record audit trail in human_validation_decisions.json
    decisions_doc = json.loads(decisions_path.read_text(encoding="utf-8"))
    decisions_doc["final_human_signoff"] = {
        "reviewer": reviewer,
        "review_date": review_date,
        "provenance": "project_owner_human_signoff",
        "concept_verdicts": concepts,
        "negative_control_verdicts": neg_controls,
    }
    _write_lf_json(decisions_path, decisions_doc)

    # 4. Verify 2,219 retrieval judgments untouched & recalculate SHA-256 manifest
    retrieval_sha_after = _sha256_file(retrieval_path)
    if retrieval_sha_before != retrieval_sha_after:
        raise RuntimeError("Integrity violation: retrieval_judgments_v2.jsonl hash changed!")

    manifest_doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_doc["review_status"] = "FROZEN_HUMAN_SIGNED_OFF"
    manifest_doc["final_signoff"] = {
        "reviewer": reviewer,
        "review_date": review_date,
        "provenance": "project_owner_human_signoff",
    }
    manifest_doc["counts_after_signoff"] = {
        "concepts": concepts_doc["counts"],
        "retrieval_total": 2219,
        "retrieval_pending": 0,
        "negative_controls_confirmed_unanswerable": confirmed_unans,
        "negative_controls_re_adjudicated_answerable": re_adj_ans,
    }
    for fname in list(manifest_doc["output_hashes_sha256"].keys()):
        manifest_doc["output_hashes_sha256"][fname] = _sha256_file(gt_dir / fname)
    _write_lf_json(manifest_path, manifest_doc)

    return {
        "review_status": manifest_doc["review_status"],
        "reviewer": reviewer,
        "review_date": review_date,
        "concept_counts": concepts_doc["counts"],
        "confirmed_unanswerable_count": confirmed_unans,
        "re_adjudicated_answerable_count": re_adj_ans,
        "retrieval_sha256_preserved": retrieval_sha_after,
        "manifest_sha256": _sha256_file(manifest_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import PO-signed State 7 human verdicts into Ground Truth V2.")
    parser.add_argument("--decisions-file", required=True, help="Path to PO-signed JSON decisions file.")
    parser.add_argument("--gt-dir", default=str(DEFAULT_GT_DIR), help="Target Ground Truth V2 directory.")
    args = parser.parse_args(argv)

    signoff = json.loads(Path(args.decisions_file).read_text(encoding="utf-8"))
    result = apply_human_signoff(Path(args.gt_dir), signoff)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
