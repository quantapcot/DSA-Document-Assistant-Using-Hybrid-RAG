"""Automated fail-closed ingester & verifier for standardized Judge0 VM qualification packages (F20 Remediated).

Rejects:
- Wrong or missing tested Git SHA (when expected_git_sha provided)
- Missing any of the 6 expected `test_live_*` test IDs
- ANY skipped, failed, or errored required live test (exit code 0 with skipped tests is REJECTED)
- Missing or failed Playwright E2E JSON results
- Mock execution (`mock_verdicts_used != False`)
- Missing referenced artifact files or invalid SHA-256 checksums
"""
from __future__ import annotations

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

REQUIRED_LIVE_TEST_IDS: tuple[str, ...] = (
    "test_live_execution_http",
    "test_live_worker_python_cpp",
    "test_live_worker_reconciles_a_late_real_token",
    "test_live_worker_resumes_real_token",
    "test_live_judging_engine",
    "test_live_judging_recovers_multiple_cases",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def _parse_junit_results(junit_path: Path) -> dict[str, str]:
    """Return mapping of testcase name -> 'passed' | 'skipped' | 'failed' | 'error'."""
    tree = ET.parse(junit_path)
    root = tree.getroot()
    results: dict[str, str] = {}
    for tc in root.iter("testcase"):
        name = str(tc.attrib.get("name") or "")
        if tc.find("skipped") is not None:
            results[name] = "skipped"
        elif tc.find("failure") is not None:
            results[name] = "failed"
        elif tc.find("error") is not None:
            results[name] = "error"
        else:
            results[name] = "passed"
    return results


def _verify_playwright_json(e2e_path: Path) -> tuple[bool, list[str]]:
    data = json.loads(e2e_path.read_text(encoding="utf-8-sig"))
    stats = data.get("stats") or {}
    expected = int(stats.get("expected") or 0)
    unexpected = int(stats.get("unexpected") or 0)
    skipped = int(stats.get("skipped") or 0)
    errs: list[str] = []
    if expected < 1:
        errs.append("e2e_zero_passed_tests")
    if unexpected > 0:
        errs.append(f"e2e_failed_tests:{unexpected}")
    if skipped > 0:
        errs.append(f"e2e_skipped_tests:{skipped}")
    return len(errs) == 0, errs


def verify_judge0_qualification_package(
    pkg_path: Path,
    *,
    expected_git_sha: str | None = None,
) -> dict[str, Any]:
    """Validate a Judge0 qualification package fail-closed."""
    if not pkg_path.is_file():
        return {"rg12_status": "BLOCKED", "valid": False, "reasons": [f"package_missing:{pkg_path}"]}
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return {"rg12_status": "BLOCKED", "valid": False, "reasons": [f"invalid_json:{exc}"]}

    base_dir = pkg_path.parent
    reasons: list[str] = []

    if pkg.get("schema_version") != "judge0_qualification_package_v2":
        reasons.append(f"unexpected_schema:{pkg.get('schema_version')}")
    git_sha = str(pkg.get("git_sha") or "").strip()
    if not git_sha or len(git_sha) < 7:
        reasons.append("missing_git_sha")
    elif expected_git_sha and not git_sha.startswith(expected_git_sha) and not expected_git_sha.startswith(git_sha):
        reasons.append(f"git_sha_mismatch:{git_sha}!={expected_git_sha}")

    if pkg.get("mock_verdicts_used") is not False:
        reasons.append("mock_verdicts_not_allowed_for_live_qualification")
    preflight = pkg.get("preflight") or {}
    if not preflight.get("preflight_transport_ready"):
        reasons.append("preflight_transport_not_ready")

    # Verify checksums of all declared artifacts
    checksums = pkg.get("artifact_sha256") or {}
    if not isinstance(checksums, dict) or not checksums:
        reasons.append("missing_artifact_checksums")
    else:
        for rel_name, expected_h in checksums.items():
            fpath = base_dir / rel_name
            if not expected_h or not fpath.is_file():
                reasons.append(f"missing_artifact_file:{rel_name}")
            elif _sha256(fpath) != str(expected_h).lower():
                reasons.append(f"artifact_checksum_mismatch:{rel_name}")

    # Verify JUnit XML contains all 6 required live tests and ALL passed (0 skipped/failed)
    junit_rel = pkg.get("junit_xml")
    if not junit_rel or not (base_dir / junit_rel).is_file():
        reasons.append("missing_junit_xml")
    else:
        try:
            jres = _parse_junit_results(base_dir / junit_rel)
            for tid in REQUIRED_LIVE_TEST_IDS:
                st = jres.get(tid)
                if st is None:
                    reasons.append(f"missing_required_live_test:{tid}")
                elif st != "passed":
                    reasons.append(f"required_live_test_not_passed:{tid}:{st}")
        except Exception as exc:
            reasons.append(f"junit_parse_error:{exc}")

    # Verify Playwright E2E JSON report
    e2e_rel = pkg.get("e2e_report_json")
    if pkg.get("e2e_skipped") is True or not e2e_rel or not (base_dir / e2e_rel).is_file():
        reasons.append("missing_or_skipped_live_e2e_report")
    else:
        try:
            e2e_ok, e2e_errs = _verify_playwright_json(base_dir / e2e_rel)
            if not e2e_ok:
                reasons.extend(e2e_errs)
        except Exception as exc:
            reasons.append(f"e2e_report_parse_error:{exc}")

    if pkg.get("status") != "PASS":
        reasons.append(f"package_status_not_pass:{pkg.get('status')}")

    if reasons:
        return {
            "rg12_status": "BLOCKED" if pkg.get("status") == "BLOCKED" else "FAIL",
            "valid": False,
            "git_sha": git_sha,
            "reasons": reasons,
        }
    return {
        "rg12_status": "PASS",
        "valid": True,
        "git_sha": git_sha,
        "verified_live_tests": list(REQUIRED_LIVE_TEST_IDS),
        "reasons": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify standardized Judge0 VM qualification package (v2).")
    parser.add_argument("package", type=Path, help="Path to judge0_qualification_package.json")
    parser.add_argument("--expected-sha", default=None, help="Expected Git SHA prefix")
    args = parser.parse_args()
    res = verify_judge0_qualification_package(args.package, expected_git_sha=args.expected_sha)
    print(json.dumps(res, indent=2))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
