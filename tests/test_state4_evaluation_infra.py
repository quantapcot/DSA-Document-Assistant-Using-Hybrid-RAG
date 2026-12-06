"""Offline regression tests for State 4 Evaluation Infrastructure (Task 1.2 & Task 1.6)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from evaluation.state4 import (
    BudgetCapError,
    ChatEvaluationRecord,
    IndexCompatibilityError,
    QuizEvaluationRecord,
    QuizQuestionRecord,
    RAGCheckerEvaluationRecord,
    RecordStatus,
    RunManifest,
    State4BudgetLedger,
    compute_config_hash,
    sanitize_secrets,
    validate_citations,
    validate_index_compatibility,
)
from evaluation.state4.evidence_schema import RAGCheckerClaimRecord


# ---------------------------------------------------------------------------
# 1. Citation Validation Regression Tests (All 8 Required Edge Cases)
# ---------------------------------------------------------------------------


def test_citation_non_contiguous_labels_valid():
    cits = [
        {"label": 2, "filename": "001_train.pdf", "page": 3, "snippet": "Quick Sort average O(n log n).", "chunk_id": "chk_2"},
        {"label": 5, "filename": "003_train.pdf", "page": 7, "snippet": "Worst case is O(n^2).", "chunk_id": "chk_5"},
    ]
    rep = validate_citations(
        answer="Quick Sort trung bình O(n log n) [2] và xấu nhất O(n^2) [5].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1", "chk_2", "chk_3", "chk_4", "chk_5"],
        citation_to_passage_map={2: "chk_2", 5: "chk_5"},
        relevance_judgments={2: True, 5: True},
        claim_entailment_results=[{"claim": "avg", "verdict": "supported"}],
    )
    assert rep.status == "valid"
    assert rep.label_existence_valid is True
    assert rep.passage_mapping_valid is True
    assert rep.overall_label_valid is True
    assert rep.overall_grounded_valid is True
    assert rep.cited_labels == [2, 5]


def test_citation_missing_label_rejected_no_fallback_10():
    cits = [
        {"label": 1, "filename": "001_train.pdf", "page": 2, "snippet": "BFS uses FIFO queue.", "chunk_id": "chk_1"},
    ]
    # [4] <= 10 would have falsely passed State 3's fallback=10, MUST fail here!
    rep = validate_citations(
        answer="BFS dùng hàng đợi [1] và có độ phức tạp O(V+E) [4].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1"],
        citation_to_passage_map={1: "chk_1"},
    )
    assert rep.status == "invalid"
    assert rep.label_existence_valid is False
    assert rep.missing_labels == [4]
    assert rep.overall_label_valid is False


def test_citation_duplicate_labels_rejected():
    cits = [
        {"label": 1, "filename": "a.pdf", "page": 1, "snippet": "Def A.", "chunk_id": "chk_1"},
        {"label": 1, "filename": "b.pdf", "page": 2, "snippet": "Def B.", "chunk_id": "chk_2"},
    ]
    rep = validate_citations(
        answer="Định nghĩa A [1].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1", "chk_2"],
        citation_to_passage_map={1: "chk_1"},
    )
    assert rep.status == "invalid"
    assert rep.duplicate_citation_labels == [1]
    assert rep.label_existence_valid is False


def test_citation_out_of_range_and_malformed_rejected():
    cits = [
        {"label": 1, "filename": "a.pdf", "page": 1, "snippet": "Heap property.", "chunk_id": "chk_1"},
    ]
    rep = validate_citations(
        answer="Heap [0] và [99] và [].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1"],
        citation_to_passage_map={1: "chk_1"},
    )
    assert rep.status == "invalid"
    assert rep.syntax_valid is False
    assert 99 in rep.missing_labels


def test_citation_incorrect_passage_mapping_rejected():
    cits = [
        {"label": 1, "filename": "a.pdf", "page": 1, "snippet": "Dijkstra.", "chunk_id": "chk_unpacked"},
    ]
    rep = validate_citations(
        answer="Dijkstra tìm đường đi ngắn nhất [1].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1", "chk_2"],
        citation_to_passage_map={1: "chk_unpacked"},
    )
    assert rep.status == "invalid"
    assert rep.passage_mapping_valid is False
    assert rep.unmapped_labels == [1]


def test_citation_missing_in_non_abstained_answer_rejected():
    rep = validate_citations(
        answer="Binary Search chạy trong O(log n) nhưng không ghi nguồn.",
        generation_mode="llm",
        citations=[],
    )
    assert rep.status == "missing_citations"
    assert rep.overall_label_valid is False
    assert rep.overall_grounded_valid is False


def test_citation_correct_abstention_with_no_citations():
    rep = validate_citations(
        answer="Không tìm thấy thông tin phù hợp trong tài liệu.",
        generation_mode="abstained",
        citations=[],
    )
    assert rep.status == "not_applicable_abstention"
    assert rep.overall_label_valid is True
    assert rep.overall_grounded_valid is False  # Abstention must NOT count as grounded answer


def test_citation_existing_evidence_not_supporting_claim_rejected():
    cits = [
        {"label": 1, "filename": "001_train.pdf", "page": 3, "snippet": "Stack is LIFO.", "chunk_id": "chk_1"},
    ]
    rep = validate_citations(
        answer="Stack có độ phức tạp tìm kiếm O(1) [1].",
        generation_mode="llm",
        citations=cits,
        packed_passage_ids=["chk_1"],
        citation_to_passage_map={1: "chk_1"},
        relevance_judgments={1: True},
        claim_entailment_results=[{"claim": "Stack search O(1)", "verdict": "unsupported"}],
    )
    assert rep.overall_label_valid is True
    assert rep.entailment_status == "unsupported"
    assert rep.overall_grounded_valid is False
    assert rep.status == "invalid"


# ---------------------------------------------------------------------------
# 2. Full Evidence Persistence & Secret Sanitization Tests
# ---------------------------------------------------------------------------


def test_chat_record_requires_full_evidence_on_completed():
    with pytest.raises(ValueError, match="full_response"):
        ChatEvaluationRecord(
            run_id="r1",
            case_id="Q001",
            status=RecordStatus.COMPLETED,
            system_arm="state3_e5_frozen",
            code_sha="2f32ff8bdf",
            config_hash="abcd1234",
            original_query="Dynamic array?",
            retrieval_config={"model": "e5"},
        )


def test_quiz_record_forbids_summary_only_and_zero_cost_when_empty():
    with pytest.raises(ValueError, match="final_accepted_count"):
        QuizEvaluationRecord(
            run_id="r1",
            case_id="QZ-01",
            status=RecordStatus.COMPLETED,
            system_arm="state3_e5_frozen",
            code_sha="2f32ff8bdf",
            config_hash="abcd1234",
            requested_topic="BST",
            requested_question_count=5,
            questions=[],
            final_accepted_count=2,
            provider_token_usage={"total_tokens": 5000},
        )

    with pytest.raises(ValueError, match="undefined"):
        QuizEvaluationRecord(
            run_id="r1",
            case_id="QZ-02",
            status=RecordStatus.FAILED,
            system_arm="state3_e5_frozen",
            code_sha="2f32ff8bdf",
            config_hash="abcd1234",
            requested_topic="BST",
            requested_question_count=5,
            questions=[],
            final_accepted_count=0,
            tokens_per_verified_question=0.0,
        )

    # Valid deterministic quiz question must include solver metadata
    q = QuizQuestionRecord(
        question_index=1,
        question="Inorder of BST [50, 30, 70]?",
        options=["30, 50, 70", "50, 30, 70", "70, 50, 30", "30, 70, 50"],
        correct_index=0,
        explanation="Inorder visits LNR.",
        supporting_evidence=[{"chunk_id": "chk_1", "snippet": "Inorder LNR"}],
        generation_origin="deterministic",
        deterministic_problem_spec={"keys": [50, 30, 70]},
        deterministic_solver_type="bst_traversal",
        deterministic_live_verified=True,
    )
    assert q.deterministic_live_verified is True


def test_ragchecker_forbids_score_only_completed():
    with pytest.raises(ValueError, match="individual claims"):
        RAGCheckerEvaluationRecord(
            run_id="r1",
            case_id="RC-01",
            status=RecordStatus.COMPLETED,
            system_arm="state3_e5_frozen",
            judge_model="openai/gpt-oss-120b",
            judge_config={"temperature": 0.0},
            entailment_backend="ragchecker_llm_entailment",
            claims=[],
            faithfulness_score=1.0,
        )

    valid_rc = RAGCheckerEvaluationRecord(
        run_id="r1",
        case_id="RC-01",
        status=RecordStatus.COMPLETED,
        system_arm="state3_e5_frozen",
        judge_model="openai/gpt-oss-120b",
        judge_config={"temperature": 0.0},
        entailment_backend="ragchecker_llm_entailment",
        claims=[
            RAGCheckerClaimRecord(
                claim_id="C1",
                claim_text="Merge Sort uses O(n) auxiliary space.",
                relevant_context_chunk_ids=["chk_9"],
                entailment_verdict="entailed",
                ground_truth_covered=True,
            )
        ],
        faithfulness_score=1.0,
        ground_truth_recall_score=1.0,
    )
    assert len(valid_rc.claims) == 1


def test_secret_sanitization():
    dirty = {"key": "gsk_1234567890abcdefghij", "auth": "Bearer abcdefghijklmnopqrstuvwxyz1234", "ok": "DSA"}
    clean = sanitize_secrets(dirty)
    assert "gsk_" not in clean["key"]
    assert "abcdefghijklmnopqrstuvwxyz" not in clean["auth"]
    assert clean["ok"] == "DSA"


# ---------------------------------------------------------------------------
# 3. State 4 Budget Ledger Enforcement & Resume Safety Tests
# ---------------------------------------------------------------------------


def test_budget_ledger_caps_reserve_lock_and_resume_safety(tmp_path: Path):
    lp = tmp_path / "state4_budget_ledger.json"
    day1 = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
    ledger = State4BudgetLedger(lp, provider_daily_token_cap=50_000)  # Stricter than 80k!

    # Task 1-3 MUST allow 0 tokens
    with pytest.raises(BudgetCapError, match="task_cap:task1_3"):
        ledger.reserve(task_bucket="task1_3", stage="core_rag", estimated_tokens=100, now_utc=day1)

    # Reserve locked without explicit Owner approval
    with pytest.raises(BudgetCapError, match="reserve_approval_required"):
        ledger.reserve(task_bucket="reserve", stage="extra", estimated_tokens=1000, now_utc=day1)

    # Single-worker enforcement
    r1 = ledger.reserve(task_bucket="task4", stage="chat", estimated_tokens=30_000, case_id="Q001", now_utc=day1)
    with pytest.raises(BudgetCapError, match="max_concurrent_workers_exceeded"):
        ledger.reserve(task_bucket="task4", stage="chat", estimated_tokens=1_000, case_id="Q002", now_utc=day1)

    # Actual reconciliation
    ev1 = ledger.commit(r1, actual_tokens=20_000)
    assert ev1["charged_tokens"] == 20_000
    ledger.mark_case_done("Q001")

    # Conservative fallback when actual usage unavailable
    r2 = ledger.reserve(task_bucket="task4", stage="chat", estimated_tokens=25_000, case_id="Q002", now_utc=day1)
    ev2 = ledger.commit(r2, actual_tokens=None, http_status=500, error="timeout")
    assert ev2["charged_tokens"] == 25_000
    assert ev2["usage_source"] == "conservative_reserved_fallback"

    # Stricter provider daily cap (50,000) halts before exceeding
    with pytest.raises(BudgetCapError, match="daily_utc_cap:2026-12-07"):
        ledger.reserve(task_bucket="task4", stage="chat", estimated_tokens=6_000, case_id="Q003", now_utc=day1)

    # Resume safety: reload from disk, verify consumed totals preserved & duplicate completed case blocked
    reloaded = State4BudgetLedger(lp)
    snap = reloaded.snapshot(now_utc=day1)
    assert snap["committed_tokens"] == 45_000
    assert snap["committed_calls"] == 2
    assert reloaded.is_case_done("Q001") is True
    day2 = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)
    with pytest.raises(BudgetCapError, match="duplicate_completed_case:Q001"):
        reloaded.reserve(task_bucket="task4", stage="chat", estimated_tokens=1_000, case_id="Q001", now_utc=day2)

    # Reserve unlock works ONLY with documented reason + approver
    reloaded.approve_reserve(reason="Approved extra quiz rerun", approver="Project Owner")
    r3 = reloaded.reserve(task_bucket="reserve", stage="quiz", estimated_tokens=5_000, case_id="QZ-EXTRA", now_utc=day2)
    reloaded.commit(r3, actual_tokens=4_500)
    assert reloaded.snapshot(now_utc=day2)["committed_tokens"] == 49_500


# ---------------------------------------------------------------------------
# 4. Index Isolation & Run Manifest Integrity Tests
# ---------------------------------------------------------------------------


def test_index_compatibility_blocks_minilm_e5_mixing():
    minilm_meta = {
        "embedding_model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "embedding_dim": 384,
        "chunking_scopes": ["eval-recursive-512-v1", "eval-adaptive-v1"],
        "requires_e5_prefix": False,
    }
    e5_meta = {
        "embedding_model": "intfloat/multilingual-e5-small",
        "embedding_dim": 384,
        "chunking_scopes": ["eval-recursive-512-v1"],
        "requires_e5_prefix": True,
    }

    # Valid matches
    validate_index_compatibility(
        requested_embedding_model="intfloat/multilingual-e5-small",
        requested_embedding_dim=384,
        requested_chunking_scope="eval-recursive-512-v1",
        index_metadata=e5_meta,
    )

    # Cross-model MUST fail
    with pytest.raises(IndexCompatibilityError, match="Embedding model mismatch"):
        validate_index_compatibility(
            requested_embedding_model="intfloat/multilingual-e5-small",
            requested_embedding_dim=384,
            requested_chunking_scope="eval-recursive-512-v1",
            index_metadata=minilm_meta,
        )

    # Missing E5 prefix metadata MUST fail
    with pytest.raises(IndexCompatibilityError, match="query:/passage: prefixes"):
        validate_index_compatibility(
            requested_embedding_model="intfloat/multilingual-e5-small",
            requested_embedding_dim=384,
            requested_chunking_scope="eval-recursive-512-v1",
            index_metadata={**e5_meta, "requires_e5_prefix": False},
        )


def test_run_manifest_sha256_integrity_and_tamper_detection(tmp_path: Path):
    art = tmp_path / "results.jsonl"
    art.write_text('{"case_id": "Q001"}\n', encoding="utf-8")
    cfg = {"embedding_model": "intfloat/multilingual-e5-small", "pool": 20}
    manifest = RunManifest(
        run_id="s4_test",
        task_name="task3_core_rag",
        system_arm="state3_e5_frozen",
        executable_code_sha="58ee069e35382efc",
        doc_commit_sha="2f32ff8bdf2d5d51",
        config_hash=compute_config_hash(cfg),
        retrieval_config=cfg,
    )
    manifest.register_artifact("results", art)
    mp = tmp_path / "manifest.json"
    manifest.save(mp)

    loaded = RunManifest.load(mp)
    assert loaded.verify_artifacts({"results": art}) == []

    # Tamper artifact -> detected immediately
    art.write_text('{"case_id": "Q001", "tampered": true}\n', encoding="utf-8")
    mismatches = loaded.verify_artifacts({"results": art})
    assert len(mismatches) == 1 and "sha_mismatch" in mismatches[0]
