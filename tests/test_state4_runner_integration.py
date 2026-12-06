"""End-to-end mocked integration tests for State4EvaluationRunner (Requirement 5).

Demonstrates full end-to-end evidence persistence, citation mapping validation, budget cap
enforcement, mid-run interruption handling, resume safety, and the hard Human-Validation freeze gate
inside the actual evaluation runner — with 0 Groq tokens consumed.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from evaluation.state4.budget_ledger import State4BudgetLedger
from evaluation.state4.live_eval_runner import HumanValidationGateError, State4EvaluationRunner

REPO = Path(__file__).resolve().parents[1]
DATASET_MANIFEST = REPO / "evaluation" / "state4" / "datasets" / "dataset_manifest_v4.json"


def test_live_runner_blocks_unvalidated_ground_truth_by_default(tmp_path: Path):
    ledger = State4BudgetLedger(tmp_path / "ledger.json")
    with pytest.raises(HumanValidationGateError, match="human_validated=true"):
        State4EvaluationRunner(
            run_id="s4_blocked",
            system_arm="state3_e5_frozen",
            executable_code_sha="58ee069e3538",
            doc_commit_sha="2f32ff8bdf2d",
            retrieval_config={"model": "e5"},
            output_dir=tmp_path / "out",
            ledger=ledger,
            dataset_manifest_path=DATASET_MANIFEST,
            allow_mock_unvalidated=False,
        )


def test_e2e_chat_citation_mapping_interruption_and_resume_safety(tmp_path: Path):
    ledger_path = tmp_path / "ledger.json"
    out_dir = tmp_path / "out"
    day1 = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    ledger = State4BudgetLedger(ledger_path, daily_utc_token_cap=80_000)

    runner = State4EvaluationRunner(
        run_id="s4_chat_e2e",
        system_arm="state3_e5_frozen",
        executable_code_sha="58ee069e3538",
        doc_commit_sha="2f32ff8bdf2d",
        retrieval_config={"embedding": "e5-small", "pool": 20},
        output_dir=out_dir,
        ledger=ledger,
        dataset_manifest_path=DATASET_MANIFEST,
        allow_mock_unvalidated=True,
    )

    cases = [
        {"case_id": "Q001", "query": "Dynamic Array?", "expected_answer": "Contiguous memory + amortized O(1)."},
        {"case_id": "Q002", "query": "Array vs Linked List?", "expected_answer": "O(1) access vs O(1) insert."},
        {"case_id": "NEG-01", "query": "How to cook Pho?", "expected_answer": None},
    ]

    calls_seen: list[str] = []

    def mock_chat_with_crash_on_second(case: dict) -> dict:
        calls_seen.append(case["case_id"])
        if case["case_id"] == "Q002":
            raise ConnectionError("Simulated mid-run TCP interruption")
        return {
            "http_status": 200,
            "generation_mode": "llm",
            "full_response": "Mảng lưu liền kề [2] và mở rộng amortized O(1) [5]. Secret leak gsk_1234567890abcdefghij",
            "citations": [
                {"label": 2, "filename": "001.pdf", "page": 3, "snippet": "Contiguous.", "chunk_id": "chk_2"},
                {"label": 5, "filename": "002.pdf", "page": 4, "snippet": "Amortized O(1).", "chunk_id": "chk_5"},
            ],
            "packed_passage_ids": ["chk_1", "chk_2", "chk_3", "chk_4", "chk_5"],
            "citation_to_passage_map": {2: "chk_2", 5: "chk_5"},
            "retrieved_chunks": [
                {"chunk_id": "chk_2", "rank": 1, "retrieval_score": 0.91, "reranker_score": 0.95, "filename": "001.pdf", "page": 3, "packed": True, "excerpt": "Contiguous."}
            ],
            "evidence_excerpts": [{"label": 2, "excerpt": "Contiguous."}],
            "packed_token_count": 420,
            "provider_token_usage": {"prompt_tokens": 900, "completion_tokens": 300, "total_tokens": 1200},
        }

    # Pass 1: Q001 completes, Q002 crashes mid-run (conservative fallback charged)
    res1 = runner.run_chat_cases(cases, invoke_chat=mock_chat_with_crash_on_second, estimated_tokens_per_case=2500, now_utc=day1)
    assert res1["completed"] == 1
    assert res1["halted"] is True
    assert "Simulated mid-run TCP interruption" in res1["halt_reason"]
    snap1 = ledger.snapshot(now_utc=day1)
    assert snap1["committed_calls"] == 2  # Q001 actual + Q002 conservative fallback
    assert snap1["committed_tokens"] == 1200 + 2500

    # Pass 2: Reload ledger & runner (resume safety!), Q001 MUST be skipped (zero double-counting!)
    reloaded_ledger = State4BudgetLedger(ledger_path, daily_utc_token_cap=80_000)
    resumed_runner = State4EvaluationRunner(
        run_id="s4_chat_e2e",
        system_arm="state3_e5_frozen",
        executable_code_sha="58ee069e3538",
        doc_commit_sha="2f32ff8bdf2d",
        retrieval_config={"embedding": "e5-small", "pool": 20},
        output_dir=out_dir,
        ledger=reloaded_ledger,
        dataset_manifest_path=DATASET_MANIFEST,
        allow_mock_unvalidated=True,
    )

    def mock_chat_clean(case: dict) -> dict:
        calls_seen.append(f"resume:{case['case_id']}")
        if case["case_id"] == "NEG-01":
            return {
                "http_status": 200,
                "generation_mode": "abstained",
                "full_response": "Không tìm thấy thông tin trong tài liệu.",
                "citations": [],
                "packed_passage_ids": [],
                "citation_to_passage_map": {},
                "provider_token_usage": {"total_tokens": 0},
            }
        return {
            "http_status": 200,
            "generation_mode": "llm",
            "full_response": "Mảng truy cập O(1) [1].",
            "citations": [{"label": 1, "filename": "001.pdf", "page": 2, "snippet": "O(1).", "chunk_id": "chk_1"}],
            "packed_passage_ids": ["chk_1"],
            "citation_to_passage_map": {1: "chk_1"},
            "provider_token_usage": {"total_tokens": 1100},
        }

    res2 = resumed_runner.run_chat_cases(cases, invoke_chat=mock_chat_clean, estimated_tokens_per_case=2500, now_utc=day1)
    assert res2["skipped"] == 1  # Q001 skipped!
    assert res2["completed"] == 2  # Q002 & NEG-01 completed!
    assert "resume:Q001" not in calls_seen

    # Verify full evidence persisted, non-contiguous citations [2],[5] validated, secrets scrubbed!
    lines = [json.loads(l) for l in Path(res2["output_path"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    q001 = next(r for r in lines if r["case_id"] == "Q001" and r["status"] == "completed")
    assert q001["citation_validation"]["status"] == "valid"
    assert q001["citation_validation"]["cited_labels"] == [2, 5]
    assert "gsk_" not in q001["full_response"]
    neg = next(r for r in lines if r["case_id"] == "NEG-01")
    assert neg["citation_validation"]["status"] == "not_applicable_abstention"
    assert neg["citation_validation"]["overall_grounded_valid"] is False


def test_e2e_quiz_ragchecker_roadmap_and_daily_cap_halt(tmp_path: Path):
    ledger = State4BudgetLedger(tmp_path / "ledger.json", daily_utc_token_cap=20_000)
    day1 = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    day2 = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
    runner = State4EvaluationRunner(
        run_id="s4_full_e2e",
        system_arm="state3_e5_frozen",
        executable_code_sha="58ee069e3538",
        doc_commit_sha="2f32ff8bdf2d",
        retrieval_config={"embedding": "e5-small"},
        output_dir=tmp_path / "out",
        ledger=ledger,
        dataset_manifest_path=DATASET_MANIFEST,
        allow_mock_unvalidated=True,
    )

    quiz_cases = [
        {"case_id": "QZ-BST", "topic": "Binary Search Tree", "num_questions": 5},
        {"case_id": "QZ-AVL", "topic": "AVL Tree", "num_questions": 5},
    ]

    def mock_quiz(case: dict) -> dict:
        return {
            "http_status": 200,
            "provider_calls": 4,
            "refill_attempts": 1,
            "rejected_questions": [{"slot": 3, "reason": "unsupported_excerpt"}],
            "provider_token_usage": {"total_tokens": 11000},
            "questions": [
                {
                    "question_index": 1,
                    "question": "Inorder of BST [50, 30, 70]?",
                    "options": ["30, 50, 70", "50, 30, 70", "70, 50, 30", "30, 70, 50"],
                    "correct_index": 0,
                    "explanation": "LNR traversal.",
                    "supporting_evidence": [{"chunk_id": "chk_bst", "snippet": "Inorder LNR"}],
                    "generation_origin": "deterministic",
                    "deterministic_problem_spec": {"keys": [50, 30, 70]},
                    "deterministic_solver_type": "bst_traversal",
                    "deterministic_live_verified": True,
                }
            ],
        }

    # Daily cap = 20,000 -> QZ-BST runs (11,000 actual), QZ-AVL (15,000 est) hits daily_utc_cap cleanly!
    qres1 = runner.run_quiz_cases(quiz_cases, invoke_quiz=mock_quiz, estimated_tokens_per_case=15_000, now_utc=day1)
    assert qres1["completed"] == 1
    assert qres1["halted"] is True
    assert "daily_utc_cap" in qres1["halt_reason"]

    # On Day 2 UTC, resume finishes QZ-AVL without repeating QZ-BST!
    qres2 = runner.run_quiz_cases(quiz_cases, invoke_quiz=mock_quiz, estimated_tokens_per_case=15_000, now_utc=day2)
    assert qres2["skipped"] == 1
    assert qres2["completed"] == 1
    assert qres2["halted"] is False

    # RAGChecker claim-level & Roadmap persistence
    rc_res = runner.run_ragchecker_cases(
        [{"case_id": "Q001"}],
        invoke_judge=lambda c: {
            "judge_model": "openai/gpt-oss-120b",
            "faithfulness_score": 1.0,
            "ground_truth_recall_score": 1.0,
            "provider_token_usage": {"total_tokens": 2500},
            "claims": [{"claim_id": "C1", "claim_text": "Contiguous memory.", "relevant_context_chunk_ids": ["chk_2"], "entailment_verdict": "entailed", "ground_truth_covered": True}],
        },
        now_utc=day2,
    )
    assert rc_res["completed"] == 1

    rm_res = runner.run_roadmap_cases(
        [{"scenario_id": "RM_02", "goal": "Tree, BST, AVL, Heap"}],
        invoke_roadmap=lambda c: {
            "http_status": 200,
            "generation_mode": "llm",
            "items": [{"id": "T1", "title": "BST", "sources": [1]}],
            "citations": [{"label": 1, "filename": "001.pdf", "page": 3, "snippet": "BST"}],
            "provider_token_usage": {"total_tokens": 15000},
        },
        estimated_tokens_per_case=18000,
        now_utc=datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc),
    )
    assert rm_res["completed"] == 1


def test_partial_confirmed_eligibility_skips_pending_without_provider_calls(tmp_path: Path):
    ledger = State4BudgetLedger(tmp_path / "ledger.json")
    day1 = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    runner = State4EvaluationRunner(
        run_id="s4_partial_elig",
        system_arm="state3_e5_frozen",
        executable_code_sha="58ee069e3538",
        doc_commit_sha="2f32ff8bdf2d",
        retrieval_config={"embedding": "e5-small"},
        output_dir=tmp_path / "out",
        ledger=ledger,
        dataset_manifest_path=DATASET_MANIFEST,
        allow_mock_unvalidated=False,
        allow_partial_confirmed_eligibility=True,
    )
    assert runner.eligible_gt_case_ids is not None
    assert "Q001" in runner.eligible_gt_case_ids
    assert "ROB_UNANS_01" not in runner.eligible_gt_case_ids

    called: list[str] = []

    def mock_chat(case: dict) -> dict:
        called.append(case["case_id"])
        return {
            "http_status": 200,
            "generation_mode": "llm",
            "full_response": "Mảng động [1].",
            "citations": [{"label": 1, "filename": "001.pdf", "page": 1, "snippet": "Array.", "chunk_id": "c1"}],
            "packed_passage_ids": ["c1"],
            "citation_to_passage_map": {1: "c1"},
            "provider_token_usage": {"total_tokens": 500},
        }

    res = runner.run_chat_cases(
        [
            {"case_id": "Q001", "query": "Dynamic array?"},
            {"case_id": "ROB_UNANS_01", "query": "Unresolved negative control?"},
        ],
        invoke_chat=mock_chat,
        now_utc=day1,
    )
    assert called == ["Q001"]
    assert res["completed"] == 1 and res["skipped"] == 1
    rows = [json.loads(l) for l in Path(res["output_path"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    pend = next(r for r in rows if r["case_id"] == "ROB_UNANS_01")
    assert pend["status"] == "pending"
    assert pend["error"] == "excluded_unresolved_human_validation_pending"
