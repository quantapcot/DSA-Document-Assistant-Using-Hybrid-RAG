"""Validate handover presence, source snapshot, protected integrity and secrets."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings


def main():
    handover = ROOT / "state2-handover"
    required = ["SUMMARY.md", "BASELINE.md", "FIX_REGISTER.md", "API_CONTRACT_CHANGES.md",
                "ACCEPTANCE_MATRIX.md", "KNOWN_LIMITATIONS.md", "STATE3_HANDOVER.md"]
    missing = [name for name in required if not (handover / name).is_file()]
    changed = subprocess.check_output(["git", "diff", "--name-only", "-z"], cwd=ROOT).decode().split("\0")
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z", "backend", "tests"], cwd=ROOT).decode().split("\0")
    source_paths = sorted(path for path in set(changed + untracked) if path and path.startswith(("backend/", "tests/", "frontend/", "docs/")))
    hashes = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in source_paths}
    snapshot = {"head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip(),
                "files": hashes, "snapshot_sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}
    output = handover / "evidence/post_fix"
    (output / "source_snapshot.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    # Test the actual configured credential without ever printing it.
    key = settings.GROQ_API_KEY.get_secret_value() if settings.GROQ_API_KEY else ""
    secret_hits = []
    scan_paths = [path for path in handover.rglob("*") if path.is_file()] + [ROOT / path for path in source_paths]
    if key:
        for path in scan_paths:
            raw = path.read_bytes()
            if key.encode() in raw or key.encode("utf-16-le") in raw:
                secret_hits.append(path.relative_to(ROOT).as_posix())
    integrity_path = handover / "evidence/followup/integrity_comparison.json"
    if not integrity_path.is_file():
        integrity_path = handover / "evidence/integrity/comparison.json"
    integrity = json.loads(integrity_path.read_text(encoding="utf-8"))
    protected_unchanged = integrity.get("protected_unchanged", integrity.get("unchanged", False))
    result = {"required_files_missing": missing, "source_file_count": len(hashes),
              "source_snapshot_sha256": snapshot["snapshot_sha256"],
              "protected_before_after_unchanged": protected_unchanged,
              "user_files_unchanged": integrity.get("user_files_unchanged"), "secret_hits": secret_hits,
              "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT).decode().strip(),
              "staged_paths": subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=ROOT).decode().splitlines(),
              "qa_signoff": "NOT_ASSIGNED"}
    (output / "handover_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    return int(bool(missing or secret_hits or not protected_unchanged or integrity.get("user_files_unchanged") is False))


if __name__ == "__main__":
    raise SystemExit(main())
