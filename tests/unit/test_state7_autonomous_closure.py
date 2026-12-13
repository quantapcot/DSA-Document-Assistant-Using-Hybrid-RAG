"""Unit tests for State 7 Autonomous Semantic Evaluation Framework, F18 Replay Guard, F19 Verifier, F20 Judge0 Ingester & Consistency Checker."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from evaluation.state7_semantic.evidence_verifier import verify_hash_strict
from evaluation.state7_semantic.replay_and_evaluator import evaluate_item_with_replay_guard
from evaluation.state7_semantic.schema import SemanticVerdict, compute_input_sha256
from scripts.ingest_judge0_qualification import REQUIRED_LIVE_TEST_IDS, verify_judge0_qualification_package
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


def test_f18_replay_guard_rejects_stale_outputs_and_never_defaults_pass() -> None:
    orig_payload = {"unit_id": "W2:QZ_01:Q1", "q": "BST inorder?", "key": 1, "expl": "LNR sorted"}
    orig_sha = compute_input_sha256(orig_payload)
    saved = {
        "W2:QZ_01:Q1": {
            "item_id": "W2:QZ_01:Q1",
            "input_sha256": orig_sha,
            "rubric_version": "r1",
            "gt_version": "state7_v2",
            "overall_verdict": "PASS",
            "human_verified": False,
        }
    }

    # 1. Exact historical replay matches
    ok_res = evaluate_item_with_replay_guard(
        item_id="W2:QZ_01:Q1", wave="wave2_quiz", case_id="QZ_01",
        payload=orig_payload, deterministic_checks={"structural_pass": True},
        saved_verdicts_by_id=saved, run_id="run1", gt_version="state7_v2", rubric_version="r1",
    )
    assert ok_res["replay_status"] == "HISTORICAL_REPLAY_HASH_VERIFIED"
    assert ok_res["overall_verdict"] == "PASS"

    # 2. Same ID, changed explanation/citation -> invalidated (STALE_OUTPUT_CHANGED -> INCONCLUSIVE)
    changed_payload = {**orig_payload, "expl": "MODIFIED EXPLANATION"}
    stale_res = evaluate_item_with_replay_guard(
        item_id="W2:QZ_01:Q1", wave="wave2_quiz", case_id="QZ_01",
        payload=changed_payload, deterministic_checks={"structural_pass": True},
        saved_verdicts_by_id=saved, run_id="run2", gt_version="state7_v2", rubric_version="r1",
    )
    assert stale_res["replay_status"] == "STALE_OUTPUT_CHANGED"
    assert stale_res["overall_verdict"] == "INCONCLUSIVE"

    # 3. Missing judgment / unknown case ID -> NEVER defaults to PASS even if structural_pass=True
    missing_res = evaluate_item_with_replay_guard(
        item_id="W2:QZ_99:Q1", wave="wave2_quiz", case_id="QZ_99",
        payload={"q": "new"}, deterministic_checks={"structural_pass": True},
        saved_verdicts_by_id=saved, run_id="run2", gt_version="state7_v2", rubric_version="r1",
    )
    assert missing_res["replay_status"] == "NOT_EVALUATED"
    assert missing_res["overall_verdict"] == "INCONCLUSIVE"

    # 4. Changed rubric/GT version -> PROVENANCE_MISMATCH
    prov_res = evaluate_item_with_replay_guard(
        item_id="W2:QZ_01:Q1", wave="wave2_quiz", case_id="QZ_01",
        payload=orig_payload, deterministic_checks={"structural_pass": True},
        saved_verdicts_by_id=saved, run_id="run2", gt_version="state7_v3", rubric_version="r1",
    )
    assert prov_res["replay_status"] == "PROVENANCE_MISMATCH"
    assert prov_res["overall_verdict"] == "INCONCLUSIVE"


def test_f19_verify_hash_strict_recorded_vs_exact_and_no_binary_normalization(tmp_path: Path) -> None:
    # No independent baseline hash -> HASH_RECORDED (never EXACT_HASH_MATCH)
    f = tmp_path / "sample.json"
    f.write_text('{"a": 1}\n', encoding="utf-8")
    rec = verify_hash_strict(f, expected_sha256=None)
    assert rec["status"] == "HASH_RECORDED"

    # Exact baseline match -> EXACT_HASH_MATCH
    exact = verify_hash_strict(f, expected_sha256=rec["actual_sha256"])
    assert exact["status"] == "EXACT_HASH_MATCH"

    # Binary/ZIP NEVER normalized
    zpath = tmp_path / "pkg.zip"
    zpath.write_bytes(b"PK\x03\x04line1\r\nline2\r\n")
    lf_hash = hashlib.sha256(b"PK\x03\x04line1\nline2\n").hexdigest()
    assert verify_hash_strict(zpath, lf_hash)["status"] == "HASH_MISMATCH"

    # Text file distinguishes NORMALIZED_TEXT_EQUIVALENT from EXACT_HASH_MATCH
    tpath = tmp_path / "notes.md"
    tpath.write_bytes(b"line1\r\nline2\r\n")
    t_lf_hash = hashlib.sha256(b"line1\nline2\n").hexdigest()
    assert verify_hash_strict(tpath, t_lf_hash)["status"] == "NORMALIZED_TEXT_EQUIVALENT"


def _write_valid_judge0_dir(tmp_path: Path, *, skip_one: bool = False, mock: bool = False, corrupt_hash: bool = False) -> Path:
    tcs = []
    for idx, tid in enumerate(REQUIRED_LIVE_TEST_IDS):
        if skip_one and idx == 0:
            tcs.append(f'<testcase classname="live" name="{tid}"><skipped message="no vm"/></testcase>')
        else:
            tcs.append(f'<testcase classname="live" name="{tid}"/>')
    junit_path = tmp_path / "live_pytest_junit.xml"
    junit_path.write_text(f"<testsuite>{''.join(tcs)}</testsuite>", encoding="utf-8")
    e2e_path = tmp_path / "live_e2e_report.json"
    e2e_path.write_text(json.dumps({"stats": {"expected": 1, "unexpected": 0, "skipped": 0}}), encoding="utf-8")
    log_path = tmp_path / "live_pytest.log"
    log_path.write_text("6 passed\n", encoding="utf-8")

    checksums = {
        "live_pytest_junit.xml": "0" * 64 if corrupt_hash else hashlib.sha256(junit_path.read_bytes()).hexdigest(),
        "live_e2e_report.json": hashlib.sha256(e2e_path.read_bytes()).hexdigest(),
        "live_pytest.log": hashlib.sha256(log_path.read_bytes()).hexdigest(),
    }
    pkg_path = tmp_path / "judge0_qualification_package.json"
    pkg_path.write_text(json.dumps({
        "schema_version": "judge0_qualification_package_v2",
        "status": "PASS",
        "git_sha": "67d4ff077d06a5f101e6d9bf7f57d129fe7540fd",
        "mock_verdicts_used": mock,
        "preflight": {"preflight_transport_ready": True},
        "junit_xml": "live_pytest_junit.xml",
        "e2e_report_json": "live_e2e_report.json",
        "e2e_skipped": False,
        "artifact_sha256": checksums,
    }), encoding="utf-8")
    return pkg_path


def test_f20_judge0_ingester_enforces_all_6_tests_no_skips_checksums_and_sha(tmp_path: Path) -> None:
    # 1. Valid complete non-mock package -> PASS
    d_good = tmp_path / "d_good"
    d_good.mkdir()
    good = _write_valid_judge0_dir(d_good)
    res = verify_judge0_qualification_package(good, expected_git_sha="67d4ff0")
    assert res["valid"] is True and res["rg12_status"] == "PASS"

    # 2. Skipped required live test (even with status=PASS) -> REJECTED
    d_skip = tmp_path / "d_skip"; d_skip.mkdir()
    res_skip = verify_judge0_qualification_package(_write_valid_judge0_dir(d_skip, skip_one=True))
    assert res_skip["valid"] is False
    assert any("required_live_test_not_passed" in r for r in res_skip["reasons"])

    # 3. Mock execution -> REJECTED
    d_mock = tmp_path / "d_mock"; d_mock.mkdir()
    res_mock = verify_judge0_qualification_package(_write_valid_judge0_dir(d_mock, mock=True))
    assert res_mock["valid"] is False

    # 4. Checksum mismatch -> REJECTED
    d_badh = tmp_path / "d_badh"; d_badh.mkdir()
    res_badh = verify_judge0_qualification_package(_write_valid_judge0_dir(d_badh, corrupt_hash=True))
    assert res_badh["valid"] is False
    assert any("artifact_checksum_mismatch" in r for r in res_badh["reasons"])

    # 5. Wrong expected SHA -> REJECTED
    res_sha = verify_judge0_qualification_package(good, expected_git_sha="deadbeef")
    assert res_sha["valid"] is False
    assert any("git_sha_mismatch" in r for r in res_sha["reasons"])
