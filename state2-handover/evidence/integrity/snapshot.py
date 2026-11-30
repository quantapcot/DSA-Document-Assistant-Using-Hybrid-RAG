"""Read-only hashes; never open a Qdrant client or mutate runtime files."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[3]
paths = subprocess.check_output(["git", "ls-files", "-z", "evaluation", "data/corpus", "configs", "backend/app/retrieval", "backend/app/document_processing"], cwd=root).decode().split("\0")
rows, errors = {}, []
for relative in paths:
    if relative:
        path = root / relative
        rows[relative] = hashlib.file_digest(path.open("rb"), "sha256").hexdigest() if path.is_file() else "MISSING"
runtime = root / "data/runtime"
# Only index stores, not test temp folders or session registries.
for folder in ("qdrant_eval", "qdrant_local", "ac04_eval_runtime/qdrant_eval_copy"):
    directory = runtime / folder
    if not directory.exists():
        errors.append(f"Unavailable: data/runtime/{folder}")
        continue
    try:
        for path in directory.rglob("*"):
            if path.is_file():
                with path.open("rb") as stream:
                    rows[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as error:
        errors.append(f"Unreadable index: {folder}: {type(error).__name__}")
Path(sys.argv[1]).write_text(json.dumps({"hashes": rows, "limitations": errors}, indent=2), encoding="utf-8")
