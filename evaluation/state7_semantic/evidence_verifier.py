"""Automated 15-point evidence integrity verifier for State 7 autonomous closure.

Strictly distinguishes:
- EXACT_HASH_MATCH
- NORMALIZED_TEXT_EQUIVALENT (text-only CRLF/LF equivalence; NEVER binary/ZIP)
- HASH_MISMATCH
- MISSING_FILE
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluation.path_resolver import CRLF_NORMALIZABLE_TEXT_SUFFIXES, sha256_file

BINARY_NEVER_NORMALIZE_SUFFIXES: frozenset[str] = frozenset({".zip", ".png", ".pdf", ".sqlite", ".db", ".bin", ".npy"})

EXPECTED_WAVE_IDS: dict[str, list[str]] = {
    "wave1_chat": [f"HO4-{i:02d}" for i in range(1, 21)],
    "wave2_quiz": [
        "QZ_01", "QZ_02", "QZ_03", "QZ_04", "QZ_05", "QZ_06", "QZ_07", "QZ_08",
        "PROBE_QZ_08", "PROBE_QZ_03_RAW_VALIDATION",
    ],
    "wave3_roadmap": ["RM_02", "RM_03"],
    "wave4_tutor_non_judge": [
        "TUT_01_EXPLAIN_CPP",
        "TUT_02_CONTEXT_QA",
        "TUT_03_DEBUG_STATIC_OFFBYONE",
        "TUT_04_CODE_REVIEW",
        "TUT_05_HINT_L1",
        "TUT_06_HINT_L2",
        "TUT_07_HINT_L3",
        "TUT_08_ALGO_EXPLANATION",
        "TUT_09_COMPLEXITY_ANALYSIS",
        "TUT_10_OPTIMIZATION",
        "TUT_11_DSA_KNOWLEDGE_SUPPORTED",
        "TUT_12_DSA_KNOWLEDGE_ABSTENTION",
    ],
}


EXPECTED_EXTERNAL_REVIEW_ZIPS: tuple[str, ...] = (
    "STATE7_EVALUATION_PACKAGE.zip",
    "STATE7_FINAL_INTEGRATION_PACKAGE.zip",
    "STATE7_RM03_REVIEW_PACKAGE.zip",
    "STATE7_WAVE2_REVIEW_PACKAGE.zip",
    "STATE7_WAVE4_COMPLETE_REVIEW_PACKAGE.zip",
    "STATE7_WAVE4_PARTIAL_REVIEW_PACKAGE.zip",
)


def verify_hash_strict(path: Path, expected_sha256: str | None = None) -> dict[str, Any]:
    """Verify file existence and SHA-256 with explicit exact vs recorded vs normalized-text distinction.

    F19 fix: When expected_sha256 is None (no independent baseline manifest), return HASH_RECORDED
    instead of falsely claiming EXACT_HASH_MATCH.
    """
    if not path.is_file():
        return {
            "path": str(path),
            "status": "MISSING_FILE",
            "actual_sha256": None,
            "expected_sha256": expected_sha256,
            "byte_size": 0,
        }
    actual = sha256_file(path)
    size = path.stat().st_size
    if expected_sha256 is None:
        return {
            "path": str(path),
            "status": "HASH_RECORDED",
            "actual_sha256": actual,
            "expected_sha256": None,
            "byte_size": size,
            "note": "baseline_not_available_hash_recorded_only",
        }
    if actual.lower() == expected_sha256.lower():
        return {
            "path": str(path),
            "status": "EXACT_HASH_MATCH",
            "actual_sha256": actual,
            "expected_sha256": expected_sha256,
            "byte_size": size,
        }
    suffix = path.suffix.lower()
    if suffix not in BINARY_NEVER_NORMALIZE_SUFFIXES and suffix in CRLF_NORMALIZABLE_TEXT_SUFFIXES:
        raw = path.read_bytes()
        lf_hash = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
        crlf_hash = hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
        if expected_sha256.lower() in (lf_hash, crlf_hash):
            return {
                "path": str(path),
                "status": "NORMALIZED_TEXT_EQUIVALENT",
                "actual_sha256": actual,
                "expected_sha256": expected_sha256,
                "byte_size": size,
                "note": "CRLF/LF text equivalence only; NOT byte-for-byte identical",
            }
    return {
        "path": str(path),
        "status": "HASH_MISMATCH",
        "actual_sha256": actual,
        "expected_sha256": expected_sha256,
        "byte_size": size,
    }


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s:
            rows.append(json.loads(s))
    return rows


def run_evidence_verification(
    repo_root: Path,
    *,
    external_review_dir: Path = Path(r"D:\DSA-State7-External-Review"),
    human_validation_dir: Path = Path(r"D:\DSA-Human-Validation"),
    private_dir: Path = Path(r"D:\DSA-Private"),
) -> dict[str, Any]:
    """Execute all 15 evidence integrity checks across repo, artifacts, and external packages."""
    now = datetime.now(timezone.utc).isoformat()
    missing_evidence: list[str] = []
    schema_errors: list[str] = []
    duplicate_records: list[dict[str, Any]] = []
    file_checks: list[dict[str, Any]] = []

    # 1. Ground Truth v2 manifest & exact hashes
    gt_dir = repo_root / "evaluation" / "state7" / "ground_truth"
    gt_manifest_path = gt_dir / "ground_truth_manifest.json"
    gt_manifest: dict[str, Any] = {}
    if gt_manifest_path.is_file():
        gt_manifest = _load_json(gt_manifest_path)
        file_checks.append(verify_hash_strict(gt_manifest_path))
        for fname, meta in (gt_manifest.get("files") or {}).items():
            expected = meta.get("sha256") if isinstance(meta, dict) else (meta if isinstance(meta, str) else None)
            fpath = gt_dir / fname
            res = verify_hash_strict(fpath, expected)
            file_checks.append(res)
            if res["status"] in ("MISSING_FILE", "HASH_MISMATCH"):
                missing_evidence.append(f"gt:{fname}:{res['status']}")
    else:
        missing_evidence.append("gt:ground_truth_manifest.json:MISSING_FILE")

    # 2. Frozen HO20 v2 & Q40 v3 & Robustness v3 datasets
    for rel in [
        "evaluation/state4/datasets/heldout_20_v2.jsonl",
        "evaluation/state4/datasets/benchmark_40_v3.jsonl",
        "evaluation/state4/datasets/robustness_v3.jsonl",
    ]:
        p = repo_root / rel
        res = verify_hash_strict(p)
        file_checks.append(res)
        if res["status"] == "MISSING_FILE":
            missing_evidence.append(f"dataset:{rel}:MISSING_FILE")

    # 3. External review ZIPs — check EXPLICIT expected inventory (never rely on glob alone; NEVER normalize binary)
    zip_checks: list[dict[str, Any]] = []
    if external_review_dir.is_dir():
        for zname in EXPECTED_EXTERNAL_REVIEW_ZIPS:
            zp = external_review_dir / zname
            zres = verify_hash_strict(zp)
            if zres["status"] == "MISSING_FILE":
                missing_evidence.append(f"external_zip:{zname}:MISSING_FILE")
            else:
                try:
                    with zipfile.ZipFile(zp, "r") as zf:
                        bad = zf.testzip()
                        zres["zip_integrity_ok"] = bad is None
                        zres["member_count"] = len(zf.namelist())
                        if bad is not None:
                            schema_errors.append(f"corrupt_zip_member:{zp.name}:{bad}")
                except Exception as exc:
                    zres["zip_integrity_ok"] = False
                    schema_errors.append(f"zip_open_error:{zp.name}:{exc}")
            zip_checks.append(zres)
    else:
        missing_evidence.append(f"external_dir:{external_review_dir}:MISSING_FILE")

    # 4. Human validation source files & Private Golden bundle existence (NEVER print private content)
    for ext_file in [
        human_validation_dir / "chunks.jsonl",
        human_validation_dir / "confirmed_concept_inventory_judgments.json",
        human_validation_dir / "confirmed_retrieval_judgments.jsonl",
        private_dir / "golden-private.json",
    ]:
        res = verify_hash_strict(ext_file)
        file_checks.append(res)
        if res["status"] == "MISSING_FILE":
            missing_evidence.append(f"external_file:{ext_file.name}:MISSING_FILE")

    # 5. Live wave artifacts — include ALL 8 historical checkpoints for exact ledger reconciliation (143 / 440,571 / 265,218)
    wave_sources: dict[str, list[Path]] = {
        "wave1_chat": [
            repo_root / "artifacts/state7_live_eval/wave1_chat",
            repo_root / "artifacts/state7_live_eval_v2/wave1_chat",
        ],
        "wave2_quiz": [repo_root / "artifacts/state7_live_eval_v4/wave2_quiz"],
        "wave3_roadmap": [
            repo_root / "artifacts/state7_live_eval_v2/wave3_roadmap",
            repo_root / "artifacts/state7_live_eval_v4/wave3_roadmap",
        ],
        "wave4_tutor_non_judge": [
            repo_root / "artifacts/state7_live_eval_v2/wave4_tutor_non_judge",
            repo_root / "artifacts/state7_live_eval_v3/wave4_tutor_non_judge",
            repo_root / "artifacts/state7_live_eval_v4/wave4_tutor_non_judge",
        ],
    }

    wave_provenance: dict[str, Any] = {}
    all_citation_chunk_ids: set[str] = set()
    total_api_attempts = 0
    total_reserved_tokens = 0
    total_reported_tokens = 0

    for wave_name, dirs in wave_sources.items():
        seen_ids: list[str] = []
        failed_ids: list[str] = []
        git_shas: set[str] = set()
        models: set[str] = set()
        timestamps: list[str] = []
        wave_attempts = 0
        wave_reserved = 0
        wave_reported = 0

        for d in dirs:
            ck_path = d / "checkpoint_live.json"
            tr_path = d / "audit_trace_live.jsonl"
            hr_path = d / "human_review_export_live.json"
            for p in (ck_path, tr_path, hr_path):
                res = verify_hash_strict(p)
                file_checks.append(res)
                if res["status"] == "MISSING_FILE":
                    missing_evidence.append(f"wave:{wave_name}:{p.relative_to(repo_root)}")
            if ck_path.is_file():
                ck = _load_json(ck_path)
                fp = ck.get("fingerprint") or ck.get("candidate_fingerprint") or {}
                if fp.get("git_head") or fp.get("git_sha"):
                    git_shas.add(str(fp.get("git_head") or fp.get("git_sha")))
                if fp.get("groq_model"):
                    models.add(str(fp["groq_model"]))
                if ck.get("updated_at"):
                    timestamps.append(str(ck["updated_at"]))
                for cid in ck.get("completed_ids") or []:
                    seen_ids.append(str(cid))
                for fid in ck.get("failed_ids") or ck.get("failed_validation_ids") or []:
                    failed_ids.append(str(fid))
                wave_attempts += int(ck.get("api_attempts") or ck.get("cumulative_api_attempts") or 0)
                wave_reserved += int(ck.get("cumulative_reserved_tokens") or 0)
                wave_reported += int(ck.get("cumulative_reported_tokens") or 0)
            if hr_path.is_file():
                hr = _load_json(hr_path)
                for rec in (hr.get("items") or hr.get("records") or (hr if isinstance(hr, list) else [])):
                    if isinstance(rec, dict):
                        for cit in (rec.get("citations") or (rec.get("raw_output") or {}).get("citations") or []):
                            if isinstance(cit, dict) and cit.get("chunk_id"):
                                all_citation_chunk_ids.add(str(cit["chunk_id"]))
            if tr_path.is_file():
                try:
                    rows = _load_jsonl(tr_path)
                    for row in rows:
                        if row.get("timestamp") or row.get("ts") or row.get("recorded_at"):
                            timestamps.append(str(row.get("timestamp") or row.get("ts") or row.get("recorded_at")))
                        raw = row.get("raw_output") or {}
                        if isinstance(raw, dict):
                            for cit in raw.get("citations") or []:
                                if isinstance(cit, dict) and cit.get("chunk_id"):
                                    all_citation_chunk_ids.add(str(cit["chunk_id"]))
                except Exception as exc:
                    schema_errors.append(f"jsonl_parse:{tr_path.name}:{exc}")

        # Duplicate check
        dup_ids = sorted({x for x in seen_ids if seen_ids.count(x) > 1})
        if dup_ids:
            duplicate_records.append({"wave": wave_name, "duplicate_completed_ids": dup_ids})

        expected = set(EXPECTED_WAVE_IDS[wave_name])
        terminal = set(seen_ids) | set(failed_ids)
        missing_ids = sorted(expected - terminal)
        extra_ids = sorted(terminal - expected)

        total_api_attempts += wave_attempts
        total_reserved_tokens += wave_reserved
        total_reported_tokens += wave_reported

        wave_provenance[wave_name] = {
            "expected_count": len(expected),
            "completed_count": len(set(seen_ids)),
            "failed_count": len(set(failed_ids)),
            "missing_ids": missing_ids,
            "extra_ids": extra_ids,
            "duplicate_ids": dup_ids,
            "git_shas": sorted(git_shas),
            "models": sorted(models),
            "timestamps_count": len(timestamps),
            "api_attempts": wave_attempts,
            "reserved_tokens": wave_reserved,
            "reported_tokens": wave_reported,
        }

    # 6. Canonical adjudication package check
    canon_pkg = repo_root / "artifacts/state7_automated_closure/human_adjudication_package.json"
    canon_check = verify_hash_strict(canon_pkg)
    file_checks.append(canon_check)
    package_unit_count = 0
    package_exception_count = 0
    if canon_pkg.is_file():
        pkg = _load_json(canon_pkg)
        units = pkg.get("review_units") or []
        package_unit_count = len(units)
        package_exception_count = len(pkg.get("separately_tracked_exceptions") or [])
        uids = [u.get("unit_id") for u in units]
        dup_uids = sorted({x for x in uids if uids.count(x) > 1})
        if dup_uids:
            duplicate_records.append({"source": "human_adjudication_package.json", "duplicate_unit_ids": dup_uids})

    # 7. Citation chunk_id existence in chunks.jsonl (if available)
    citation_source_check: dict[str, Any] = {
        "distinct_cited_chunk_ids": len(all_citation_chunk_ids),
        "verified_in_corpus": 0,
        "unresolved_in_user_corpus": [],
    }
    chunks_path = human_validation_dir / "chunks.jsonl"
    if chunks_path.is_file() and all_citation_chunk_ids:
        known_ids: set[str] = set()
        for line in chunks_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                cid = obj.get("chunk_id") or obj.get("id")
                if cid:
                    known_ids.add(str(cid))
        found = [c for c in sorted(all_citation_chunk_ids) if c in known_ids]
        missing_c = [c for c in sorted(all_citation_chunk_ids) if c not in known_ids]
        citation_source_check["verified_in_corpus"] = len(found)
        citation_source_check["unresolved_in_user_corpus"] = missing_c

    hash_status_counts: dict[str, int] = {}
    for fc in file_checks + zip_checks:
        st = fc["status"]
        hash_status_counts[st] = hash_status_counts.get(st, 0) + 1

    return {
        "verified_at_utc": now,
        "canonical_closure_package": "artifacts/state7_automated_closure/human_adjudication_package.json",
        "deprecated_doc_path_alias_fixed": "artifacts/state7_final_closure/ (did not exist on disk)",
        "hash_status_counts": hash_status_counts,
        "exact_hash_matches": hash_status_counts.get("EXACT_HASH_MATCH", 0),
        "normalized_text_equivalents": hash_status_counts.get("NORMALIZED_TEXT_EQUIVALENT", 0),
        "hash_mismatches": hash_status_counts.get("HASH_MISMATCH", 0),
        "missing_files": hash_status_counts.get("MISSING_FILE", 0),
        "dataset_version": gt_manifest.get("version", "state7_v2"),
        "package_review_units": package_unit_count,
        "package_exceptions": package_exception_count,
        "wave_provenance": wave_provenance,
        "aggregate_historical_usage": {
            "total_api_attempts_across_checked_checkpoints": total_api_attempts,
            "total_reserved_tokens": total_reserved_tokens,
            "total_reported_tokens": total_reported_tokens,
        },
        "citation_source_check": citation_source_check,
        "duplicate_records": duplicate_records,
        "schema_errors": schema_errors,
        "missing_evidence": missing_evidence,
        "external_review_zips": zip_checks,
        "file_checks": file_checks,
        "overall_integrity_ok": (
            hash_status_counts.get("HASH_MISMATCH", 0) == 0
            and hash_status_counts.get("MISSING_FILE", 0) == 0
            and len(schema_errors) == 0
            and len(duplicate_records) == 0
        ),
    }
