"""Phase 8 verification tests for State 7 Ground Truth V2 artifacts (0 live LLM calls)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evaluation.state7.build_ground_truth_v2 import (
    DEFAULT_OUT_DIR,
    DEFAULT_SOURCE_DIR,
    REMAINING_PENDING_CONCEPT_IDS,
    build_state7_ground_truth_v2,
)


def test_state7_v2_manifest_hashes_and_provenance():
    manifest = json.loads((DEFAULT_OUT_DIR / "ground_truth_manifest.json").read_text(encoding="utf-8"))
    assert manifest["ground_truth_version"] == "state7_v2"
    assert manifest["approval_provenance"] == "project_owner_approved_ai_assisted_review"
    assert manifest["independent_human_expert_annotation"] is False
    assert manifest["restricted_raw_text_included"] is False
    assert manifest["source_state4_closure"]["tag"] == "state-4-evaluation-closed-v1"
    assert manifest["source_state4_closure"]["commit"] == "b37e13c59c69d6f42ff48d34e6b389fdbde4060e"

    for fname, expected_sha in manifest["output_hashes_sha256"].items():
        fpath = DEFAULT_OUT_DIR / fname
        assert fpath.exists(), f"Missing derived artifact: {fname}"
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == expected_sha, f"SHA-256 drift in {fname}"


def test_state7_v2_concept_inventory_denominator_and_decomposition_integrity():
    ci = json.loads((DEFAULT_OUT_DIR / "concept_inventory_judgments_v2.json").read_text(encoding="utf-8"))
    decomp = json.loads((DEFAULT_OUT_DIR / "concept_decomposition_mapping.json").read_text(encoding="utf-8"))

    assert ci["counts"] == {"total": 107, "supported": 91, "mentioned_only": 9, "absent": 7, "PENDING": 0}
    assert ci["pending_ref_ids"] == []

    records = ci["records"]
    ids = [r["inventory_id"] for r in records]
    assert len(ids) == len(set(ids)) == 107

    # Grouped originals MUST NOT appear in active V2 denominator (zero double-counting!)
    grouped_originals = {m["original_inventory_id"] for m in decomp["mappings"]}
    assert grouped_originals == {"REF-IND-03", "REF-IND-05", "REF-IND-09"}
    assert grouped_originals.isdisjoint(set(ids))

    # All 8 atomic children carry valid derived_from and evidence anchors
    atomic = [r for r in records if r.get("derived_from") in grouped_originals]
    assert len(atomic) == 8
    assert all(r["human_confirmed"]["label"] == "supported" for r in atomic)
    assert all(len(r["human_confirmed"]["evidence_anchors"]) >= 1 for r in atomic)

    # Verify the 5 single approved concepts + 8 PO-signed final concepts
    by_id = {r["inventory_id"]: r for r in records}
    assert by_id["REF-EX-54"]["human_confirmed"]["label"] == "mentioned_only"
    assert by_id["REF-EX-56"]["human_confirmed"]["label"] == "supported"
    assert by_id["REF-EX-61"]["human_confirmed"]["label"] == "supported"
    assert by_id["REF-MC-04"]["human_confirmed"]["label"] == "supported"
    assert by_id["REF-MC-15"]["human_confirmed"]["label"] == "mentioned_only"
    assert by_id["REF-MC-14"]["human_confirmed"]["label"] == "mentioned_only"
    for absent_id in ("REF-EX-57", "REF-MC-02", "REF-MC-03", "REF-MC-10", "REF-MC-12", "REF-MC-16", "REF-MC-17"):
        assert by_id[absent_id]["human_confirmed"]["label"] == "absent"
        assert by_id[absent_id]["human_confirmed"]["provenance"] == "project_owner_human_signoff"


def test_state7_v2_retrieval_uniqueness_and_negative_controls():
    ret_rows = [
        json.loads(l)
        for l in (DEFAULT_OUT_DIR / "retrieval_judgments_v2.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    assert len(ret_rows) == 2219
    pairs = [(r["query_id"], r["chunk_id"]) for r in ret_rows]
    assert len(pairs) == len(set(pairs)) == 2219

    by_pair = {(r["query_id"], r["chunk_id"]): r for r in ret_rows}
    assert by_pair[("Q025", "679d4d02142940e8837fa2ea")]["human_confirmed"]["human_grade"] == "0"
    assert by_pair[("Q025", "2a8155060c06b18c2efdee22")]["human_confirmed"]["human_grade"] == "0"
    assert by_pair[("Q037", "80345eeb4b208cf558f0ddd5")]["human_confirmed"]["human_grade"] == "1"
    assert by_pair[("Q037", "a20e7801240ea34bbaa04d61")]["human_confirmed"]["human_grade"] == "1"

    pending_ret = [
        r for r in ret_rows
        if str((r.get("human_confirmed") or {}).get("human_grade", "")).strip().upper() in {"", "PENDING", "NONE"}
    ]
    assert len(pending_ret) == 0

    neg = json.loads((DEFAULT_OUT_DIR / "negative_control_adjudications_v2.json").read_text(encoding="utf-8"))
    assert neg["total_unanswerable_cases"] == 5
    assert neg["requires_re_adjudication_count"] == 0
    assert neg["pending_human_review_count"] == 0
    assert neg["confirmed_unanswerable_count"] == 4
    assert neg["re_adjudicated_answerable_count"] == 1
    by_case = {r["case_id"]: r for r in neg["records"]}
    assert by_case["ROB_UNANS_01"]["adjudication_status"] == "RE_ADJUDICATE_ANSWERABLE"
    assert by_case["ROB_UNANS_01"]["excluded_from_confirmed_negative_controls"] is True
    assert by_case["ROB_UNANS_01"]["final_expected_behavior"] == "answer_with_citations"
    for cid in ("ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"):
        assert by_case[cid]["adjudication_status"] == "CONFIRM_UNANSWERABLE"
        assert by_case[cid]["final_expected_behavior"] == "abstain_no_evidence"
        assert by_case[cid]["excluded_from_confirmed_negative_controls"] is False


def test_state7_v2_builder_is_deterministic_and_idempotent(tmp_path: Path):
    if not (DEFAULT_SOURCE_DIR / "chunks.jsonl").exists():
        return  # Local human-validation source archive is machine-local
    import sys

    scripts_dir = str(Path(__file__).resolve().parents[2] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import import_state7_human_signoff as imp

    build_state7_ground_truth_v2(source_dir=DEFAULT_SOURCE_DIR, out_dir=tmp_path)
    decisions = json.loads((DEFAULT_OUT_DIR / "human_validation_decisions.json").read_text(encoding="utf-8"))
    imp.apply_human_signoff(tmp_path, decisions["final_human_signoff"])

    rebuilt = json.loads((tmp_path / "ground_truth_manifest.json").read_text(encoding="utf-8"))
    committed = json.loads((DEFAULT_OUT_DIR / "ground_truth_manifest.json").read_text(encoding="utf-8"))
    assert rebuilt["output_hashes_sha256"] == committed["output_hashes_sha256"]
