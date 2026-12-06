"""Run manifest persistence, SHA-256 artifact integrity, and index/model compatibility guard."""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class IndexCompatibilityError(ValueError):
    """Raised when an experiment attempts to mix incompatible embedding models, dimensions, or chunking scopes."""


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_config_hash(config: dict[str, Any]) -> str:
    canonical = json.dumps(config, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def validate_index_compatibility(
    *,
    requested_embedding_model: str,
    requested_embedding_dim: int,
    requested_chunking_scope: str,
    index_metadata: dict[str, Any],
) -> None:
    """Block incompatible index/model usage (e.g. querying MiniLM vectors with E5 embeddings or mixing chunking scopes)."""
    idx_model = str(index_metadata.get("embedding_model") or "").strip()
    idx_dim = index_metadata.get("embedding_dim")
    idx_scopes = index_metadata.get("chunking_scopes") or []
    idx_prefixes = index_metadata.get("requires_e5_prefix", False)

    if idx_model != requested_embedding_model:
        raise IndexCompatibilityError(
            f"Embedding model mismatch: requested '{requested_embedding_model}' vs index '{idx_model}'."
        )
    if idx_dim != requested_embedding_dim:
        raise IndexCompatibilityError(
            f"Embedding dimension mismatch: requested {requested_embedding_dim} vs index {idx_dim}."
        )
    if requested_chunking_scope not in idx_scopes:
        raise IndexCompatibilityError(
            f"Chunking scope '{requested_chunking_scope}' not present in index scopes {idx_scopes}."
        )
    if "e5" in requested_embedding_model.lower() and not idx_prefixes:
        raise IndexCompatibilityError(
            "E5 model requires verified query:/passage: prefixes in index metadata."
        )


@dataclass
class RunManifest:
    run_id: str
    task_name: str
    system_arm: str
    executable_code_sha: str
    doc_commit_sha: str | None
    config_hash: str
    retrieval_config: dict[str, Any]
    status: str = "in_progress"
    created_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    artifact_hashes: dict[str, str] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def register_artifact(self, label: str, path: Path) -> str:
        digest = compute_file_sha256(path)
        self.artifact_hashes[label] = digest
        self.updated_utc = datetime.now(timezone.utc).isoformat()
        return digest

    def save(self, path: Path) -> None:
        self.updated_utc = datetime.now(timezone.utc).isoformat()
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)

    @classmethod
    def load(cls, path: Path) -> "RunManifest":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def verify_artifacts(self, label_to_path: dict[str, Path]) -> list[str]:
        mismatches: list[str] = []
        for label, expected_sha in self.artifact_hashes.items():
            p = label_to_path.get(label)
            if p is None or not p.exists():
                mismatches.append(f"{label}:missing")
                continue
            actual = compute_file_sha256(p)
            if actual != expected_sha:
                mismatches.append(f"{label}:sha_mismatch({actual[:12]}!={expected_sha[:12]})")
        return mismatches
