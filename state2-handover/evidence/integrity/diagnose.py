"""Explain existing Evaluation verification failures without rewriting artifacts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
from evaluation.path_resolver import verify_relocation_manifest
from evaluation.stage05.data_loader import verify_inputs_and_integrity

relocation = verify_relocation_manifest(root)
for row in relocation["mismatches"]:
    raw = subprocess.check_output(["git", "show", f"HEAD:{row['path']}"], cwd=root)
    row["head_blob_sha256"] = hashlib.sha256(raw).hexdigest()
    row["head_blob_matches_manifest"] = row["head_blob_sha256"] == row["expected_sha256"]
integrity = verify_inputs_and_integrity(root)
result = {"relocation": relocation, "stage05": integrity}
Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
