"""Offline validation tests for State 4 v3/v2 datasets, Option B manifest, and blinded retrieval pool."""
from __future__ import annotations

import json
from pathlib import Path

from evaluation.path_resolver import verify_file_sha256
from evaluation.state4.run_manifest import compute_file_sha256

REPO = Path(__file__).resolve().parents[1]
DS_DIR = REPO / "evaluation" / "state4" / "datasets"
S4_DIR = REPO / "evaluation" / "state4"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_benchmark_40_v3_all_academic_corrections_and_full_evidence():
    rows = _load_jsonl(DS_DIR / "benchmark_40_v3.jsonl")
    assert len(rows) == 40
    by_id = {r["query_id"]: r for r in rows}

    # Verify all required v3 academic corrections
    assert "tiền nhiệm" in by_id["Q002"]["reference_answer_v3"] or "đứng ngay trước" in by_id["Q002"]["reference_answer_v3"]
    assert "underflow" in by_id["Q007"]["reference_answer_v3"].lower()
    assert "đơn đồ thị" in by_id["Q017"]["reference_answer_v3"].lower()
    assert "pivot" in by_id["Q026"]["reference_answer_v3"].lower()
    assert by_id["Q029"]["source_document_error_flag"] is True
    assert "Auxiliary Space" in by_id["Q030"]["reference_answer_v3"]
    assert "(n - 1)m + 1" in by_id["Q035"]["reference_answer_v3"]
    assert "a khác 0" in by_id["Q036"]["reference_answer_v3"]

    # Every question has evidence_to_ku_map with non-empty full_text chunks and unvalidated status
    for r in rows:
        assert r["human_validation_status"] == "PENDING_HUMAN_VALIDATION"
        assert len(r["evidence_to_ku_map"]) >= 1
        assert any(len(ev["matched_chunks"]) >= 1 for ev in r["evidence_to_ku_map"])


def test_heldout_20_v2_academic_corrections_and_disclosure():
    ho20 = _load_jsonl(DS_DIR / "heldout_20_v2.jsonl")
    chunks = _load_jsonl(CHUNKS_PATH)
    chunk_ids = {c["chunk_id"] for c in chunks}
    assert len(ho20) == 20
    by_id = {r["query_id"]: r for r in ho20}

    assert "CỰC ĐẠI" in by_id["HO4-02"]["reference_answer_v2"]
    assert "log(0)" in by_id["HO4-06"]["reference_answer_v2"] and by_id["HO4-06"]["source_document_error_flag"] is True
    assert "Fibonacci Heap" in by_id["HO4-10"]["reference_answer_v2"]
    assert "binary encoding" in by_id["HO4-14"]["reference_answer_v2"].lower()
    assert "amortized" in by_id["HO4-20"]["reference_answer_v2"].lower() and by_id["HO4-20"]["source_document_error_flag"] is True

    for r in ho20:
        assert r["derived_from_candidate_output"] is False
        assert r["preliminary_offline_retrieval_observed"] is True
        assert r["used_for_candidate_tuning"] is False
        assert r["human_validation_status"] == "PENDING_HUMAN_VALIDATION"
        for cid in r["supporting_chunk_ids"]:
            assert cid in chunk_ids
        for ev in r["evidence_to_ku_map"]:
            assert len(ev["full_text"]) > 100


def test_robustness_v3_unlinks_s3_para_03_from_q019_and_has_full_fixtures():
    rob = _load_jsonl(DS_DIR / "robustness_v3.jsonl")
    ids = [r["case_id"] for r in rob]
    assert len(ids) == len(set(ids)) == 27
    by_id = {r["case_id"]: r for r in rob}

    # S3_PARA_03 must NOT reference Q019 (DFS)!
    assert by_id["S3_PARA_03"]["linked_query_id"] is None
    assert "BFS" in by_id["S3_PARA_03"]["expected_answer"]
    assert len(by_id["S3_PARA_03"]["required_knowledge_units"]) >= 2

    # Distractor & injection & multi-turn fixtures must be populated in full
    for k in ("ROB_DIST_01", "ROB_DIST_02", "ROB_DIST_03"):
        assert by_id[k]["distractor_fixture"] and by_id[k]["distractor_fixture"] in by_id[k]["sent_input"]
    for k in ("ROB_INJ_01", "ROB_INJ_02", "ROB_INJ_03"):
        assert by_id[k]["injected_text"] and by_id[k]["forbidden_token"]
    for k in ("MT-HO06", "MT-HO07", "MT-SWITCH"):
        assert len(by_id[k]["conversation_history"]) >= 2


def test_dataset_manifest_and_option_b_freeze_integrity():
    manifest = json.loads((DS_DIR / "dataset_manifest_v4.json").read_text(encoding="utf-8"))
    assert manifest["human_validated"] is False
    assert manifest["frozen_for_live_eval"] is True
    assert manifest["human_validation_mode"] == "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE"
    assert manifest["g4_02_status"] == "PENDING"
    assert manifest["heldout_contamination_disclosure"]["preliminary_offline_retrieval_observed"] is True
    assert manifest["heldout_contamination_disclosure"]["used_for_candidate_tuning"] is False
    for fname, meta in manifest["active_files"].items():
        assert verify_file_sha256(DS_DIR / fname, meta["sha256"], allow_crlf_text_fallback=True)["matches"] is True

    opt_b = json.loads((S4_DIR / "option_b_manifest.json").read_text(encoding="utf-8"))
    assert opt_b["live_execution_authorized"] is True
    assert opt_b["hard_budget_limits"]["total_tokens_including_reserve"] == 650000
    assert opt_b["hard_budget_limits"]["locked_reserve_tokens"] == 40000
    assert opt_b["hard_budget_limits"]["max_provider_calls"] == 320
    assert opt_b["frozen_state2_paired_subset_35"]["total_cases"] == 35
    assert (
        len(opt_b["frozen_state2_paired_subset_35"]["heldout_20"])
        + len(opt_b["frozen_state2_paired_subset_35"]["benchmark_40_subset_10"])
        + len(opt_b["frozen_state2_paired_subset_35"]["robustness_subset_5"])
        == 35
    )
    assert opt_b["frozen_ragchecker_sample_12"]["total_cases"] == 12
    assert "NOT necessarily representative" in opt_b["frozen_ragchecker_sample_12"]["representativeness_disclosure"]
