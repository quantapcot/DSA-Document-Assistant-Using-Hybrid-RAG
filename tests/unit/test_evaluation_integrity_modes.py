"""Negative tamper tests and two-mode validation regression tests for B-03 Evaluation Integrity."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from evaluation.path_resolver import (
    DOWNSTREAM_UNAVAILABLE_HISTORICAL_ARTIFACTS,
    sha256_file,
    verify_file_sha256,
    verify_relocation_manifest,
)
from evaluation.stage05.data_loader import EXPECTED_FROZEN_SHA256, verify_inputs_and_integrity

ROOT = Path(__file__).resolve().parents[2]


def test_downstream_validator_detects_single_byte_content_tamper_in_jsonl(tmp_path: Path) -> None:
    """CRLF->LF fallback must NEVER mask a 1-byte content modification in JSONL."""
    src = ROOT / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
    expected = EXPECTED_FROZEN_SHA256["evaluation/artifacts/recursive_512_100/chunks.jsonl"]
    assert expected is not None

    clean_copy = tmp_path / "chunks.jsonl"
    shutil.copy2(src, clean_copy)
    ok_res = verify_file_sha256(clean_copy, expected, allow_crlf_text_fallback=True)
    assert ok_res["matches"] is True

    # Mutate 1 byte of content
    raw = bytearray(clean_copy.read_bytes())
    raw[-2] = ord("X") if raw[-2] != ord("X") else ord("Y")
    clean_copy.write_bytes(bytes(raw))
    tampered_res = verify_file_sha256(clean_copy, expected, allow_crlf_text_fallback=True)
    assert tampered_res["matches"] is False


def test_downstream_validator_detects_binary_png_tamper(tmp_path: Path) -> None:
    """Binary PNGs MUST fail on any 1-byte tamper and never apply CRLF normalization."""
    src_png = ROOT / "evaluation" / "figures" / "original" / "png" / "fig01_chunk_count_and_storage.png"
    expected = sha256_file(src_png)

    copy_png = tmp_path / "fig01.png"
    shutil.copy2(src_png, copy_png)
    assert verify_file_sha256(copy_png, expected, allow_crlf_text_fallback=True)["matches"] is True

    # Flip 1 byte in binary file
    raw = bytearray(copy_png.read_bytes())
    raw[-1] ^= 0x01
    copy_png.write_bytes(bytes(raw))
    assert verify_file_sha256(copy_png, expected, allow_crlf_text_fallback=True)["matches"] is False


def test_downstream_validator_detects_missing_tracked_artifact(tmp_path: Path) -> None:
    """Deleting any tracked file in relocation_manifest MUST fail downstream_checkout."""
    manifest_dir = tmp_path / "evaluation" / "manifests"
    manifest_dir.mkdir(parents=True)
    tracked_rel = "evaluation/tables/table_01_chunking.csv"
    fake_file = tmp_path / tracked_rel
    fake_file.parent.mkdir(parents=True, exist_ok=True)
    fake_file.write_text("col\n1\n", encoding="utf-8")
    expected_sha = sha256_file(fake_file)

    (manifest_dir / "relocation_manifest.json").write_text(
        json.dumps({"relocated_files": [{"old_path": tracked_rel, "new_path": tracked_rel, "sha256": expected_sha}]}),
        encoding="utf-8",
    )
    assert verify_relocation_manifest(tmp_path, mode="downstream_checkout")["ok"] is True

    # Delete tracked file -> MUST fail!
    fake_file.unlink()
    res = verify_relocation_manifest(tmp_path, mode="downstream_checkout")
    assert res["ok"] is False
    assert tracked_rel in res["missing"]


def test_downstream_validator_rejects_unapproved_missing_file(tmp_path: Path) -> None:
    """Only the 7 explicitly approved unavailable files are exempted; any other missing file fails."""
    manifest_dir = tmp_path / "evaluation" / "manifests"
    manifest_dir.mkdir(parents=True)
    unapproved_rel = "evaluation/results/chunking/unapproved_missing.csv"
    assert unapproved_rel not in DOWNSTREAM_UNAVAILABLE_HISTORICAL_ARTIFACTS

    (manifest_dir / "relocation_manifest.json").write_text(
        json.dumps({"relocated_files": [{"old_path": unapproved_rel, "new_path": unapproved_rel, "sha256": "0" * 64}]}),
        encoding="utf-8",
    )
    res = verify_relocation_manifest(tmp_path, mode="downstream_checkout")
    assert res["ok"] is False
    assert unapproved_rel in res["missing"]


def test_historical_snapshot_mode_preserved_strictly() -> None:
    """Explicit historical_snapshot mode remains strictly unchanged (no silent waiver)."""
    reloc_hist = verify_relocation_manifest(ROOT, mode="historical_snapshot")
    assert reloc_hist["validation_mode"] == "historical_snapshot"
    # On downstream checkout without the 7 untracked files, strict historical_snapshot MUST report ok=False
    assert reloc_hist["ok"] is False
    assert len(reloc_hist["missing"]) == 7

    integ_hist = verify_inputs_and_integrity(ROOT, mode="historical_snapshot")
    assert integ_hist["validation_mode"] == "historical_snapshot"
    assert integ_hist["all_verified"] is False
