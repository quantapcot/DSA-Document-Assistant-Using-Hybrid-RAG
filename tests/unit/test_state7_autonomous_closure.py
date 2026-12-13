"""Unit tests for State 7 Autonomous Semantic Evaluation Framework, Evidence Verifier, Consistency Checker & Judge0 Ingester."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from evaluation.state7_semantic.evidence_verifier import verify_hash_strict
from evaluation.state7_semantic.schema import SemanticVerdict, compute_input_sha256
from scripts.ingest_judge0_qualification import verify_judge0_qualification_package
from scripts.verify_final_reports_consistency import (
    check_autonomous_closure_artifacts,
    check_final_docs_consistency,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_final_docs_consistency_checker_passes() -> None:
    res = check_final_docs_consistency(REPO_ROOT)
    assert res["ok"] is True, f"Doc consistency errors: {res['errors']}"


def test_autonomous_closure_artifacts_when_present() -> None:
    run_dir = REPO_ROOT / "artifacts" / "state7_autonomous_closure" / "20261214_state7_autonomous_v1"
    if not run_dir.is_dir():
        pytest.skip("Untracked local artifacts directory not present in clean CI checkout")
    res = check_autonomous_closure_artifacts(run_dir)
    assert res["ok"] is True, f"Artifact consistency errors: {res['errors']}"


def test_semantic_verdict_blocks_fabricated_human_verified() -> None:
    v = SemanticVerdict(
        item_id="W1:HO4-02",
        run_id="test_run",
        input_sha256=compute_input_sha256({"x": 1}),
        rubric_version="v1",
        evaluation_method="AI_JUDGED",
        evaluator_model_or_agent="test_agent",
        criterion_scores={"correctness_ok": True},
        overall_verdict="PASS",
        evidence_references=[],
        unsupported_claims=[],
        contradictions=[],
        missing_required_concepts=[],
        reasoning_summary="ok",
        confidence=0.9,
        cross_check_verdict="AGREE_PASS",
        human_verified=True,
    )
    with pytest.raises(ValueError, match="human_verified=True"):
        v.validate()


def test_verify_hash_strict_never_normalizes_binary_or_zip(tmp_path: Path) -> None:
    zpath = tmp_path / "pkg.zip"
    zpath.write_bytes(b"PK\x03\x04line1\r\nline2\r\n")
    lf_hash = __import__("hashlib").sha256(b"PK\x03\x04line1\nline2\n").hexdigest()
    res = verify_hash_strict(zpath, lf_hash)
    assert res["status"] == "HASH_MISMATCH"

    # Text file distinguishes NORMALIZED_TEXT_EQUIVALENT from EXACT_HASH_MATCH
    tpath = tmp_path / "notes.md"
    tpath.write_bytes(b"line1\r\nline2\r\n")
    t_lf_hash = __import__("hashlib").sha256(b"line1\nline2\n").hexdigest()
    res_txt = verify_hash_strict(tpath, t_lf_hash)
    assert res_txt["status"] == "NORMALIZED_TEXT_EQUIVALENT"


def test_judge0_qualification_ingester_fail_closed(tmp_path: Path) -> None:
    # Missing file -> BLOCKED
    assert verify_judge0_qualification_package(tmp_path / "missing.json")["rg12_status"] == "BLOCKED"

    # Mock verdicts -> rejected
    mock_pkg = tmp_path / "mock.json"
    mock_pkg.write_text(json.dumps({
        "schema_version": "judge0_qualification_package_v1",
        "status": "PASS",
        "mock_verdicts_used": True,
        "preflight": {"preflight_transport_ready": True},
        "live_pytest_exit": 0,
        "live_e2e_exit": 0,
        "e2e_skipped": False,
    }), encoding="utf-8")
    res_mock = verify_judge0_qualification_package(mock_pkg)
    assert res_mock["valid"] is False
    assert "mock_verdicts_not_allowed_for_live_qualification" in res_mock["reasons"]

    # Valid non-mock package -> PASS
    good_pkg = tmp_path / "good.json"
    good_pkg.write_text(json.dumps({
        "schema_version": "judge0_qualification_package_v1",
        "status": "PASS",
        "git_sha": "abc1234",
        "mock_verdicts_used": False,
        "preflight": {"preflight_transport_ready": True},
        "live_pytest_exit": 0,
        "live_e2e_exit": 0,
        "e2e_skipped": False,
    }), encoding="utf-8")
    res_good = verify_judge0_qualification_package(good_pkg)
    assert res_good["valid"] is True
    assert res_good["rg12_status"] == "PASS"
