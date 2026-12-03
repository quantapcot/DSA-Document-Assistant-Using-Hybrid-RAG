"""Read-only validator summaries on original worktree and a clean HEAD worktree."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.path_resolver import verify_relocation_manifest
from evaluation.stage05.data_loader import verify_inputs_and_integrity
from evaluation.stage05.validator import run_stage05_validation
from evaluation.ac04_completion.visualizations import validate_ac04_completion
from evaluation.consolidation.inventory_and_parity import validate_consolidated_deliverables


def inspect(root):
    integrity = verify_inputs_and_integrity(root)
    return {"head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip(),
            "tracked_diff": subprocess.check_output(["git", "diff", "--name-only"], cwd=root).decode().splitlines(),
            "relocation": verify_relocation_manifest(root),
            "input_integrity": {name: integrity[name] for name in
                ("all_verified", "git", "stage04_file_count", "missing_required_stage04_files", "frozen_checksums", "local_backups")},
            "stage05": run_stage05_validation(root, require_report=True, write_outputs=False)["summary"],
            "ac04": validate_ac04_completion(root, write_manifest=False)["summary"],
            "consolidation": validate_consolidated_deliverables(root, write_report_json=False)["summary"]}


result = {"baseline_clean": inspect(ROOT / ".venv/state2-baseline-clean"), "post_fix": inspect(ROOT)}
output = ROOT / "state2-handover/evidence/followup/evaluation_diagnostics.json"
output.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps({key: {"missing": len(value["relocation"]["missing"]),
                      "checksum_mismatches": len(value["relocation"]["mismatches"]),
                      "git_baseline_matches": value["input_integrity"]["git"]["matches_baseline"]}
                  for key, value in result.items()}))
