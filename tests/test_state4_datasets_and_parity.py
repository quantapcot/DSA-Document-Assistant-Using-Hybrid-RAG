"""Offline validation tests for State 4 versioned datasets and paraphrase collision fix (Task 2)."""
from __future__ import annotations

import json
from pathlib import Path

from evaluation.state4.run_manifest import compute_file_sha256

REPO = Path(__file__).resolve().parents[1]
DS_DIR = REPO / "evaluation" / "state4" / "datasets"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_benchmark_40_v2_integrity_and_source_error_flag():
    rows = _load_jsonl(DS_DIR / "benchmark_40_v2.jsonl")
    assert len(rows) == 40
    assert len({r["query_id"] for r in rows}) == 40
    by_id = {r["query_id"]: r for r in rows}
    assert by_id["Q029"]["source_document_error_flag"] is True
    assert "cận trên" in by_id["Q029"]["reference_answer_v2"]
    assert all(r["human_validation_status"] == "PENDING_HUMAN_VALIDATION" for r in rows)


def test_heldout_20_v1_independent_grounded_and_unvalidated():
    ho20 = _load_jsonl(DS_DIR / "heldout_20_v1.jsonl")
    q40 = _load_jsonl(DS_DIR / "benchmark_40_v2.jsonl")
    chunks = _load_jsonl(CHUNKS_PATH)
    chunk_ids = {c["chunk_id"] for c in chunks}

    assert len(ho20) == 20
    assert len({r["query_id"] for r in ho20}) == 20
    q40_texts = {r["query"].strip().lower() for r in q40}
    assert all(r["query"].strip().lower() not in q40_texts for r in ho20)
    assert any(r["language"] == "vi" for r in ho20) and any(r["language"] == "en" for r in ho20)
    assert any(r["evidence_requirement"] == "single" for r in ho20) and any(r["evidence_requirement"] == "multi" for r in ho20)
    for r in ho20:
        assert r["derived_from_candidate_output"] is False
        assert r["human_validation_status"] == "PENDING_HUMAN_VALIDATION"
        assert len(r["supporting_chunk_ids"]) >= 1
        for cid in r["supporting_chunk_ids"]:
            assert cid in chunk_ids


def test_robustness_v2_fixes_paraphrase_case_id_collision():
    rob = _load_jsonl(DS_DIR / "robustness_v2.jsonl")
    ids = [r["case_id"] for r in rob]
    assert len(ids) == len(set(ids)), "Duplicate case_id found in robustness_v2.jsonl"
    by_id = {r["case_id"]: r for r in rob}
    # Canonical State 2 English paraphrases preserved
    assert by_id["ROB_PARA_01"]["linked_query_id"] == "Q005"
    assert by_id["ROB_PARA_02"]["linked_query_id"] == "Q016"
    assert by_id["ROB_PARA_03"]["linked_query_id"] == "Q028"
    # Distinct State 3 Vietnamese paraphrases separated without collision
    assert by_id["S3_PARA_01"]["linked_query_id"] == "Q016"
    assert by_id["S3_PARA_02"]["linked_query_id"] == "Q026"
    assert by_id["S3_PARA_03"]["linked_query_id"] == "Q019"
    assert "MT-HO06" in by_id and "MT-HO07" in by_id and "MT-SWITCH" in by_id


def test_dataset_manifest_sha256_matches_files():
    manifest = json.loads((DS_DIR / "dataset_manifest_v4.json").read_text(encoding="utf-8"))
    assert manifest["human_validated"] is False
    assert manifest["frozen_for_live_eval"] is False
    for fname, meta in manifest["files"].items():
        actual = compute_file_sha256(DS_DIR / fname)
        assert actual == meta["sha256"]
