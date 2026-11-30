"""Explicit State 2 commit manifest and credential-safe preflight; never stages."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings

HANDOVER = ROOT / "state2-handover"
OUT = HANDOVER / "evidence/review"
USER_FILES = {".vscode/settings.json", "apply_mvp_v2_p0_fixes.py", "docs/plans/STATE_2_BACKEND_FIXING.md"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def main():
    assert git("branch", "--show-current") == "fix/state-2-backend", "Wrong branch"
    snapshot = json.loads((HANDOVER / "evidence/post_fix/source_snapshot.json").read_text(encoding="utf-8"))
    source = sorted(snapshot["files"])
    assert not USER_FILES.intersection(source)
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == snapshot["files"][name] for name in source), "Source changed since validation"
    old_user = json.loads((HANDOVER / "evidence/followup/user_files_before.json").read_text(encoding="utf-8-sig"))
    for row in old_user:
        assert hashlib.sha256(Path(row["Path"]).read_bytes()).hexdigest().upper() == row["Hash"], "User file changed"
    OUT.mkdir(parents=True, exist_ok=True)
    # Normalize only generated evidence logs. Never touch protected originals.
    prior_receipt = OUT / "commit_preflight.json"
    normalized = set(json.loads(prior_receipt.read_text(encoding="utf-8")).get("normalized_evidence_logs", [])) if prior_receipt.is_file() else set()
    for path in HANDOVER.rglob("*.txt"):
        raw = path.read_bytes()
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = raw.decode(encoding)
        lines = [line.rstrip() for line in text.splitlines()]
        while lines and not lines[-1]:
            lines.pop()
        clean = "\n".join(lines) + ("\n" if lines else "")
        if raw != clean.encode("utf-8"):
            path.write_bytes(clean.encode("utf-8"))
            normalized.add(path.relative_to(ROOT).as_posix())
    manifest = OUT / "commit_paths.txt"
    receipt = OUT / "commit_preflight.json"
    extras = {manifest.relative_to(ROOT).as_posix(), receipt.relative_to(ROOT).as_posix()}
    handover = {path.relative_to(ROOT).as_posix() for path in HANDOVER.rglob("*") if path.is_file()}
    paths = sorted(set(source) | handover | extras)
    assert not USER_FILES.intersection(paths)
    blocked = [path for path in paths if not path.startswith(("backend/", "frontend/", "tests/", "docs/data_contracts.md", "state2-handover/"))
               or Path(path).name == ".env" or (Path(path).name.startswith(".env.") and Path(path).name != ".env.example")
               or Path(path).suffix in {".sqlite", ".sqlite3", ".db", ".pyc", ".tmp"}]
    assert not blocked, f"Forbidden candidates: {blocked}"
    manifest.write_text("\n".join(paths) + "\n", encoding="utf-8")
    key = settings.GROQ_API_KEY.get_secret_value() if settings.GROQ_API_KEY else ""
    secret_patterns = [re.compile(pattern) for pattern in (
        r"gsk_[A-Za-z0-9]{20,}", r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}",
        r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{30,}",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", r"https?://[^\s/@:]+:[^\s/@]+@",
    )]
    secret_hits = []
    for name in paths:
        if name == receipt.relative_to(ROOT).as_posix():
            continue
        raw = (ROOT / name).read_bytes()
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = raw.decode(encoding)
        if (key and key in text) or any(pattern.search(text) for pattern in secret_patterns):
            secret_hits.append(name)
    result = {"branch": git("branch", "--show-current"), "baseline_head": git("rev-parse", "HEAD"),
              "source_files": len(source), "total_files": len(paths), "user_files_preserved": True,
              "excluded_user_files": sorted(USER_FILES), "secret_hits": secret_hits,
              "normalized_evidence_logs": sorted(normalized), "qa_signoff": "NOT_ASSIGNED"}
    receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("branch", "source_files", "total_files", "user_files_preserved", "secret_hits")}))
    return int(bool(secret_hits))


if __name__ == "__main__":
    raise SystemExit(main())
