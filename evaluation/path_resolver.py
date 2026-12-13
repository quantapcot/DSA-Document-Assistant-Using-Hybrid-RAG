"""Backward-compatible path resolver for consolidated Evaluation deliverables.

Resolves canonical post-consolidation paths under:
- evaluation/results/
- evaluation/figures/{consolidated,original}/
- evaluation/tables/
- evaluation/manifests/
- evaluation/reports/

while preserving full backward compatibility with legacy evaluation/artifacts/
and root-level STAGE_04/05_*.md paths without mutating historical checksums.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Literal

ValidationMode = Literal["historical_snapshot", "downstream_checkout"]

# Supported text extensions eligible for in-memory CRLF -> LF hash normalization
# in downstream_checkout mode (Windows Git autocrlf). Binary files NEVER use this.
CRLF_NORMALIZABLE_TEXT_SUFFIXES: frozenset[str] = frozenset({".jsonl", ".json", ".csv", ".md", ".svg", ".txt"})

# Versioned, explicitly approved downstream exceptions (B-03, approved by Evaluation Owner & QA Lead
# on 2026-12-03T03:36:45+00:00). These 7 large Stage 04 artifacts were never committed to Git history.
DOWNSTREAM_UNAVAILABLE_HISTORICAL_ARTIFACTS: dict[str, dict[str, str]] = {
    "evaluation/results/generation/controlled_agent/generated_answers.jsonl": {
        "stage04_rel": "generation/generated_answers.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/generation/controlled_agent/packed_contexts_budget.jsonl": {
        "stage04_rel": "generation/packed_contexts_budget.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/generation/controlled_agent/packed_contexts_main.jsonl": {
        "stage04_rel": "generation/packed_contexts_main.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/performance/latency_raw.jsonl": {
        "stage04_rel": "performance/latency_raw.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/retrieval/retrieval_rankings.jsonl": {
        "stage04_rel": "retrieval/retrieval_rankings.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/robustness/controlled/robustness_prepared.jsonl": {
        "stage04_rel": "robustness/robustness_prepared.jsonl",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
    "evaluation/results/study_features/controlled/study_prepared.json": {
        "stage04_rel": "study_features/study_prepared.json",
        "status": "not_tracked_in_git",
        "approval_ref": "B-03 (Evaluation Owner & QA Lead, 2026-12-03T03:36:45+00:00)",
    },
}

# Explicit deterministic mapping of legacy artifact paths -> canonical consolidated paths.
LEGACY_TO_CANONICAL_PREFIXES: tuple[tuple[str, str], ...] = (
    # Stage 04 protocol-separated results
    ("evaluation/artifacts/stage04/generation/", "evaluation/results/generation/controlled_agent/"),
    ("evaluation/artifacts/stage04/robustness/", "evaluation/results/robustness/controlled/"),
    ("evaluation/artifacts/stage04/study_features/", "evaluation/results/study_features/controlled/"),
    ("evaluation/artifacts/stage04/chunking/", "evaluation/results/chunking/"),
    ("evaluation/artifacts/stage04/retrieval/", "evaluation/results/retrieval/"),
    ("evaluation/artifacts/stage04/evidence/", "evaluation/results/evidence/"),
    ("evaluation/artifacts/stage04/performance/", "evaluation/results/performance/"),
    ("evaluation/artifacts/stage04/ablation/", "evaluation/results/ablation/"),
    ("evaluation/artifacts/stage04/sensitivity/", "evaluation/results/sensitivity/"),
    ("evaluation/artifacts/stage04/statistics/", "evaluation/results/statistics/"),
    ("evaluation/artifacts/stage04/error_analysis/", "evaluation/results/error_analysis/"),
    ("evaluation/artifacts/stage04/tradeoff/", "evaluation/results/tradeoff/"),
    # Stage 05 figures & tables
    ("evaluation/artifacts/stage05/figures/png/", "evaluation/figures/original/png/"),
    ("evaluation/artifacts/stage05/figures/svg/", "evaluation/figures/original/svg/"),
    ("evaluation/artifacts/stage05/tables/", "evaluation/tables/"),
    # Supplementary AC-04 figures
    ("evaluation/artifacts/ac04_completion/figures/png/", "evaluation/figures/original/png/"),
    ("evaluation/artifacts/ac04_completion/figures/svg/", "evaluation/figures/original/svg/"),
)

LEGACY_TO_CANONICAL_FILES: dict[str, str] = {
    # Historical manifests (relocated intact without editing historical SHA-256 hashes)
    "evaluation/artifacts/stage04/manifest.json": "evaluation/manifests/stage04_manifest.json",
    "evaluation/artifacts/stage05/manifest.json": "evaluation/manifests/stage05_manifest.json",
    "evaluation/artifacts/stage05/figure_manifest.json": "evaluation/manifests/stage05_figure_manifest.json",
    "evaluation/artifacts/stage05/chart_validation.json": "evaluation/manifests/stage05_chart_validation.json",
    "evaluation/artifacts/stage05/configuration_recommendations.json": "evaluation/manifests/stage05_configuration_recommendations.json",
    "evaluation/artifacts/ac04_completion/manifest.json": "evaluation/manifests/ac04_manifest.json",
    "evaluation/artifacts/ac04_completion/figure_manifest.json": "evaluation/manifests/ac04_figure_manifest.json",
    "evaluation/artifacts/ac04_completion/ac04_gates_assessment.json": "evaluation/manifests/ac04_gates_assessment.json",
    "evaluation/artifacts/ac04_completion/smoke_test_report.json": "evaluation/manifests/ac04_smoke_test_report.json",
    # Supplementary AC-04 live Groq generation artifacts
    "evaluation/artifacts/ac04_completion/answer_judgments_live.jsonl": "evaluation/results/generation/live_groq/answer_judgments_live.jsonl",
    "evaluation/artifacts/ac04_completion/answer_metrics_per_query_live.csv": "evaluation/results/generation/live_groq/answer_metrics_per_query_live.csv",
    "evaluation/artifacts/ac04_completion/answer_quality_audit_live.json": "evaluation/results/generation/live_groq/answer_quality_audit_live.json",
    "evaluation/artifacts/ac04_completion/answer_quality_summary.csv": "evaluation/results/generation/live_groq/answer_quality_summary.csv",
    "evaluation/artifacts/ac04_completion/judge_inputs_chat.jsonl": "evaluation/results/generation/live_groq/judge_inputs_chat.jsonl",
    "evaluation/artifacts/ac04_completion/live_groq_no_rag.jsonl": "evaluation/results/generation/live_groq/live_groq_no_rag.jsonl",
    "evaluation/artifacts/ac04_completion/secondary_audit_live.jsonl": "evaluation/results/generation/live_groq/secondary_audit_live.jsonl",
    # Supplementary AC-04 HTTP E2E artifacts
    "evaluation/artifacts/ac04_completion/edge_cases_summary.csv": "evaluation/results/http_e2e/edge_cases_summary.csv",
    "evaluation/artifacts/ac04_completion/http_chat_config_a.jsonl": "evaluation/results/http_e2e/http_chat_config_a.jsonl",
    "evaluation/artifacts/ac04_completion/http_chat_config_b.jsonl": "evaluation/results/http_e2e/http_chat_config_b.jsonl",
    "evaluation/artifacts/ac04_completion/http_edge_cases.jsonl": "evaluation/results/http_e2e/http_edge_cases.jsonl",
    "evaluation/artifacts/ac04_completion/http_latency_summary.csv": "evaluation/results/http_e2e/http_latency_summary.csv",
    "evaluation/artifacts/ac04_completion/http_smoke_3q.jsonl": "evaluation/results/http_e2e/http_smoke_3q.jsonl",
    "evaluation/artifacts/ac04_completion/token_usage_summary.csv": "evaluation/results/http_e2e/token_usage_summary.csv",
    # Supplementary AC-04 live HTTP robustness artifacts
    "evaluation/artifacts/ac04_completion/http_robustness.jsonl": "evaluation/results/robustness/live_http/http_robustness.jsonl",
    "evaluation/artifacts/ac04_completion/judge_inputs_robustness.jsonl": "evaluation/results/robustness/live_http/judge_inputs_robustness.jsonl",
    "evaluation/artifacts/ac04_completion/robustness_judgments_live.jsonl": "evaluation/results/robustness/live_http/robustness_judgments_live.jsonl",
    "evaluation/artifacts/ac04_completion/robustness_summary_live.csv": "evaluation/results/robustness/live_http/robustness_summary_live.csv",
    # Supplementary AC-04 live HTTP study features artifacts
    "evaluation/artifacts/ac04_completion/http_quiz.jsonl": "evaluation/results/study_features/live_http/http_quiz.jsonl",
    "evaluation/artifacts/ac04_completion/http_roadmap.jsonl": "evaluation/results/study_features/live_http/http_roadmap.jsonl",
    "evaluation/artifacts/ac04_completion/judge_inputs_study.jsonl": "evaluation/results/study_features/live_http/judge_inputs_study.jsonl",
    "evaluation/artifacts/ac04_completion/study_features_summary_live.csv": "evaluation/results/study_features/live_http/study_features_summary_live.csv",
    "evaluation/artifacts/ac04_completion/study_judgments_live.jsonl": "evaluation/results/study_features/live_http/study_judgments_live.jsonl",
    # Official reports
    "STAGE_02_DUAL_CHUNKING_INDEXING_REPORT.md": "evaluation/reports/02_chunking_indexing.md",
    "STAGE_03_GROUND_TRUTH_REPORT.md": "evaluation/reports/03_dataset_ground_truth.md",
    "STAGE_04_COMPREHENSIVE_EVALUATION_REPORT.md": "evaluation/reports/04_system_evaluation.md",
    "STAGE_04_AC04_COMPLETION_REPORT.md": "evaluation/reports/04_system_evaluation.md",
    "STAGE_05_FINAL_EVALUATION_REPORT.md": "evaluation/reports/05_final_evaluation.md",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file_sha256(
    path: Path,
    expected_sha256: str,
    *,
    allow_crlf_text_fallback: bool = False,
) -> dict[str, Any]:
    """Verify SHA-256 with optional in-memory CRLF->LF normalization for supported text files only."""
    raw_sha = sha256_file(path)
    if raw_sha == expected_sha256:
        return {"matches": True, "actual_sha256": raw_sha, "eol_normalized": False}
    if allow_crlf_text_fallback and path.suffix.lower() in CRLF_NORMALIZABLE_TEXT_SUFFIXES:
        raw_bytes = path.read_bytes()
        if b"\r\n" in raw_bytes:
            lf_sha = hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest()
            if lf_sha == expected_sha256:
                return {"matches": True, "actual_sha256": lf_sha, "raw_sha256": raw_sha, "eol_normalized": True}
        elif b"\n" in raw_bytes:
            crlf_sha = hashlib.sha256(raw_bytes.replace(b"\n", b"\r\n")).hexdigest()
            if crlf_sha == expected_sha256:
                return {"matches": True, "actual_sha256": crlf_sha, "raw_sha256": raw_sha, "eol_normalized": True}
    return {"matches": False, "actual_sha256": raw_sha, "eol_normalized": False}


def resolve_validation_mode(root: Path, mode: ValidationMode | None = None) -> ValidationMode:
    """Select explicit validation mode, env override, or auto-detect historical vs downstream checkout."""
    if mode is not None:
        if mode not in ("historical_snapshot", "downstream_checkout"):
            raise ValueError(f"Unsupported validation mode: {mode}")
        return mode
    env_mode = os.environ.get("EVAL_VALIDATION_MODE", "").strip().lower()
    if env_mode in ("historical_snapshot", "downstream_checkout"):
        return env_mode  # type: ignore[return-value]
    backup_manifest = root / "data" / "runtime" / "eval_stage04_backups" / "backup_checksums.json"
    return "historical_snapshot" if backup_manifest.is_file() else "downstream_checkout"


def canonical_relpath(rel_path: str) -> str:
    """Map a legacy relative path to its canonical post-consolidation relative path."""
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm in LEGACY_TO_CANONICAL_FILES:
        return LEGACY_TO_CANONICAL_FILES[norm]
    for old_prefix, new_prefix in LEGACY_TO_CANONICAL_PREFIXES:
        if norm.startswith(old_prefix):
            return new_prefix + norm[len(old_prefix):]
    return norm


def resolve_path(root: Path, rel_path: str) -> Path:
    """Resolve canonical consolidated path first, falling back to legacy path if present."""
    canon = root / canonical_relpath(rel_path)
    if canon.exists():
        return canon
    legacy = root / rel_path.replace("\\", "/")
    if legacy.exists():
        return legacy
    return canon


def resolve_stage04_file(root: Path, sub_rel: str) -> Path:
    """Resolve a Stage 04 file relative to the Stage 04 root (e.g. 'retrieval/retrieval_metrics_summary.csv')."""
    return resolve_path(root, f"evaluation/artifacts/stage04/{sub_rel.replace(chr(92), '/')}")


def resolve_stage05_file(root: Path, sub_rel: str) -> Path:
    """Resolve a Stage 05 file relative to the Stage 05 root (e.g. 'figures/png/fig01_...png')."""
    return resolve_path(root, f"evaluation/artifacts/stage05/{sub_rel.replace(chr(92), '/')}")


def resolve_ac04_file(root: Path, sub_rel: str) -> Path:
    """Resolve a supplementary AC-04 file relative to the AC-04 root."""
    return resolve_path(root, f"evaluation/artifacts/ac04_completion/{sub_rel.replace(chr(92), '/')}")


def verify_relocation_manifest(
    root: Path,
    *,
    mode: ValidationMode | None = None,
) -> dict[str, Any]:
    """Read-only verification of relocated files against pre-move SHA-256 hashes.

    - historical_snapshot: strict raw SHA-256 for all 168 files, zero missing files.
    - downstream_checkout: strict raw SHA-256 for binary files, in-memory CRLF->LF
      verification for supported text files, 161/161 tracked files required, and
      explicit documentation of the 7 versioned unavailable historical artifacts.
    """
    active_mode = resolve_validation_mode(root, mode)
    manifest_path = root / "evaluation" / "manifests" / "relocation_manifest.json"
    if not manifest_path.exists():
        return {"ok": False, "validation_mode": active_mode, "error": "Missing evaluation/manifests/relocation_manifest.json"}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    relocated = data.get("relocated_files", [])
    missing: list[str] = []
    unavailable_approved: list[str] = []
    mismatches: list[dict[str, str]] = []
    eol_normalized_files: list[str] = []
    checked = 0
    for entry in relocated:
        rel_new = entry["new_path"]
        new_p = root / rel_new
        if not new_p.exists():
            if active_mode == "downstream_checkout" and rel_new in DOWNSTREAM_UNAVAILABLE_HISTORICAL_ARTIFACTS:
                unavailable_approved.append(rel_new)
            else:
                missing.append(rel_new)
            continue
        res = verify_file_sha256(
            new_p,
            entry["sha256"],
            allow_crlf_text_fallback=(active_mode == "downstream_checkout"),
        )
        checked += 1
        if res["matches"]:
            if res["eol_normalized"]:
                eol_normalized_files.append(rel_new)
        else:
            mismatches.append(
                {
                    "path": rel_new,
                    "expected_sha256": entry["sha256"],
                    "actual_sha256": res["actual_sha256"],
                }
            )
    expected_present = len(relocated) - len(unavailable_approved)
    return {
        "ok": not missing and not mismatches and checked == expected_present,
        "validation_mode": active_mode,
        "total_manifest_entries": len(relocated),
        "checked_count": checked,
        "missing": missing,
        "unavailable_untracked_approved": unavailable_approved,
        "eol_normalized_files": eol_normalized_files,
        "mismatches": mismatches,
    }
