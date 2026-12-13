"""Unit tests for Phase B human-signoff importer (runs strictly on tmp_path copies; never mutates real GT)."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_GT_DIR = REPO_ROOT / "evaluation" / "state7" / "ground_truth"
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import import_state7_human_signoff as importer  # noqa: E402


def _sample_valid_signoff() -> dict:
    return {
        "reviewer": "Project Owner (Test Fixture)",
        "review_date": "2026-12-13",
        "concept_verdicts": {
            "REF-EX-57": {"label": "absent", "notes": "Checked backtracking chapters."},
            "REF-MC-02": {"label": "absent", "notes": "Checked sorting chapters."},
            "REF-MC-03": {"label": "absent", "notes": "Checked linear-time sorting."},
            "REF-MC-10": {"label": "absent", "notes": "Checked greedy chapters."},
            "REF-MC-12": {"label": "absent", "notes": "Checked 014_train_file_Vie.pdf."},
            "REF-MC-14": {"label": "mentioned_only", "notes": "Historical Königsberg mention on p.93."},
            "REF-MC-16": {"label": "absent", "notes": "B-Tree only, no B+ Tree."},
            "REF-MC-17": {"label": "absent", "notes": "Prim only, no Kruskal."},
        },
        "negative_control_verdicts": {
            "ROB_UNANS_01": {"verdict": "RE_ADJUDICATE_ANSWERABLE", "notes": "Verified 004_train_file_Vie.pdf p.116-117."},
            "ROB_UNANS_02": {"verdict": "CONFIRM_UNANSWERABLE", "notes": "No Link-Cut Tree."},
            "ROB_UNANS_03": {"verdict": "CONFIRM_UNANSWERABLE", "notes": "No Bloom Filter."},
            "ROB_UNANS_04": {"verdict": "CONFIRM_UNANSWERABLE", "notes": "No Ukkonen algorithm."},
            "NEG-HO10": {"verdict": "CONFIRM_UNANSWERABLE", "notes": "Consistent with REF-MC-17 absent."},
        },
    }


def test_importer_applies_13_verdicts_preserves_2219_retrieval_and_recalculates_hashes(tmp_path: Path):
    gt_copy = tmp_path / "ground_truth"
    shutil.copytree(REAL_GT_DIR, gt_copy)
    retrieval_before = (gt_copy / "retrieval_judgments_v2.jsonl").read_bytes()

    result = importer.apply_human_signoff(gt_copy, _sample_valid_signoff())
    assert result["review_status"] == "FROZEN_HUMAN_SIGNED_OFF"
    assert result["concept_counts"]["total"] == 107
    assert result["concept_counts"]["PENDING"] == 0
    assert result["concept_counts"]["supported"] == 91
    assert result["concept_counts"]["mentioned_only"] == 9
    assert result["concept_counts"]["absent"] == 7
    assert result["confirmed_unanswerable_count"] == 4
    assert result["re_adjudicated_answerable_count"] == 1
    assert (gt_copy / "retrieval_judgments_v2.jsonl").read_bytes() == retrieval_before

    # Verify all manifest SHA-256 hashes match actual LF bytes on disk
    manifest = json.loads((gt_copy / "ground_truth_manifest.json").read_text(encoding="utf-8"))
    for fname, expected_sha in manifest["output_hashes_sha256"].items():
        assert hashlib.sha256((gt_copy / fname).read_bytes()).hexdigest() == expected_sha


def test_importer_rejects_kruskal_inconsistency_and_missing_reviewer():
    bad_kruskal = _sample_valid_signoff()
    bad_kruskal["negative_control_verdicts"]["NEG-HO10"]["verdict"] = "RE_ADJUDICATE_ANSWERABLE"
    with pytest.raises(ValueError, match="Consistency error"):
        importer.validate_signoff_payload(bad_kruskal)

    no_reviewer = _sample_valid_signoff()
    no_reviewer["reviewer"] = ""
    with pytest.raises(ValueError, match="reviewer"):
        importer.validate_signoff_payload(no_reviewer)
