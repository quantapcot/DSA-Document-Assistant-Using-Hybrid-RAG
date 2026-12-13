"""Automated fail-closed ingester & verifier for standardized Judge0 VM qualification packages."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def verify_judge0_qualification_package(pkg_path: Path) -> dict[str, Any]:
    """Validate a Judge0 qualification package; RG-12 passes ONLY with real non-mock VM evidence."""
    if not pkg_path.is_file():
        return {
            "rg12_status": "BLOCKED",
            "valid": False,
            "reasons": [f"package_missing:{pkg_path}"],
        }
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"rg12_status": "BLOCKED", "valid": False, "reasons": [f"invalid_json:{exc}"]}

    reasons: list[str] = []
    if pkg.get("schema_version") != "judge0_qualification_package_v1":
        reasons.append(f"unexpected_schema:{pkg.get('schema_version')}")
    if pkg.get("mock_verdicts_used") is not False:
        reasons.append("mock_verdicts_not_allowed_for_live_qualification")
    preflight = pkg.get("preflight") or {}
    if not preflight.get("preflight_transport_ready"):
        reasons.append("preflight_transport_not_ready")
    if pkg.get("live_pytest_exit") != 0:
        reasons.append(f"live_pytest_failed:{pkg.get('live_pytest_exit')}")
    if pkg.get("e2e_skipped") is True or pkg.get("live_e2e_exit") != 0:
        reasons.append(f"live_e2e_not_passed:skipped={pkg.get('e2e_skipped')},exit={pkg.get('live_e2e_exit')}")
    if pkg.get("status") != "PASS":
        reasons.append(f"package_status_not_pass:{pkg.get('status')}")

    if reasons:
        return {
            "rg12_status": "BLOCKED" if pkg.get("status") == "BLOCKED" else "FAIL",
            "valid": False,
            "git_sha": pkg.get("git_sha"),
            "reasons": reasons,
        }
    return {
        "rg12_status": "PASS",
        "valid": True,
        "git_sha": pkg.get("git_sha"),
        "reasons": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify standardized Judge0 VM qualification package.")
    parser.add_argument("package", type=Path, help="Path to judge0_qualification_package.json")
    args = parser.parse_args()
    res = verify_judge0_qualification_package(args.package)
    print(json.dumps(res, indent=2))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
