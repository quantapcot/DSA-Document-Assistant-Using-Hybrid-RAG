"""Read-only diagnosis of working-tree byte hashes vs frozen manifests."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "state2-handover/evidence/followup"
diagnostics = json.loads((OUT / "evaluation_diagnostics.json").read_text())
after = diagnostics["post_fix"]
expected = {row["path"]: row["expected_sha256"] for row in after["relocation"]["mismatches"]}
expected.update({path: row["expected_sha256"] for path, row in after["input_integrity"]["frozen_checksums"].items()
                 if row.get("expected_sha256") and not row["matches"]})
rows = []
for path, checksum in expected.items():
    raw = (ROOT / path).read_bytes()
    blob = subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT)
    rows.append({"path": path, "crlf_count": raw.count(b"\r\n"),
                 "working_sha256": hashlib.sha256(raw).hexdigest(), "expected_sha256": checksum,
                 "normalized_lf_matches_manifest": hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == checksum,
                 "head_blob_matches_manifest": hashlib.sha256(blob).hexdigest() == checksum})
missing = []
for path in after["relocation"]["missing"]:
    present = subprocess.run(["git", "cat-file", "-e", f"HEAD:{path}"], cwd=ROOT, capture_output=True).returncode == 0
    missing.append({"path": path, "present_in_HEAD": present})
result = {"mismatches": rows, "missing": missing,
          "same_relocation_results_as_clean_baseline": after["relocation"] == diagnostics["baseline_clean"]["relocation"]}
(OUT / "checksum_eol_analysis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps({"mismatches": len(rows), "all_explained_by_crlf": all(row["normalized_lf_matches_manifest"] for row in rows),
                  "missing_not_tracked_in_HEAD": sum(not row["present_in_HEAD"] for row in missing),
                  "same_relocation_results_as_clean_baseline": result["same_relocation_results_as_clean_baseline"]}))
