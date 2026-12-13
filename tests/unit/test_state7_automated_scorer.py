"""Unit tests for reproducible State 7 machine-verifiable scoring (Phase E)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "score_state7_automated.py"
_SPEC = importlib.util.spec_from_file_location("score_state7_automated", _SCRIPT)
assert _SPEC and _SPEC.loader
scorer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(scorer)


def test_wave1_scorer_catches_dangling_citation_and_preserves_human_pending():
    items = [
        {
            "item_id": "HO4-01",
            "raw_output": {"generation_mode": "abstained", "answer": "Không có thông tin.", "citations": []},
        },
        {
            "item_id": "HO4-02",
            "raw_output": {
                "generation_mode": "llm",
                "answer": "Giải thích đúng [1] nhưng trích dẫn ma [9].",
                "citations": [{"label": 1, "filename": "a.pdf", "snippet": "valid snippet"}],
            },
        },
    ]
    res = scorer.score_wave1_chat(items)
    mv = res["machine_verifiable"]["completeness_and_citation_referential_integrity"]
    assert mv["status"] == "FAIL"
    assert mv["failed_ids"] == ["HO4-02"]
    assert res["subjective_human_required"]["G4-07_chat_correctness"]["status"] == "HUMAN_ADJUDICATION_PENDING"
    assert res["subjective_human_required"]["G4-07_chat_correctness"]["items_requiring_human_review"] == ["HO4-02"]


def test_wave2_scorer_flags_structural_fail_and_validates_questions():
    items = [
        {
            "item_id": "QZ_01",
            "raw_output": {
                "requested_count": 5,
                "questions": [
                    {
                        "question": "Câu hỏi hợp lệ về BST?",
                        "options": ["A", "B", "C", "D"],
                        "correct_index": 0,
                        "explanation": "Giải thích hợp lệ.",
                        "sources": [1],
                        "evidence": [{"label": 1}],
                    }
                ],
            },
        }
    ]
    res = scorer.score_wave2_quiz(items)
    assert res["machine_verifiable"]["G4-12_slot_yield_historical_wave2"]["historical_verdict"] == "STRUCTURAL_FAIL"
    assert res["machine_verifiable"]["G4-13_complete_sets_historical_wave2"]["historical_verdict"] == "STRUCTURAL_FAIL"
    assert res["machine_verifiable"]["generated_questions_structural_validity"]["status"] == "PASS"


def test_wave3_dag_checker_detects_cycle_and_wave4_catches_false_judge_provenance():
    cyclic = [
        {"topic_id": "A", "prerequisites": ["B"]},
        {"topic_id": "B", "prerequisites": ["A"]},
    ]
    acyclic, edges = scorer._check_dag_acyclic(cyclic)
    assert acyclic is False
    assert edges == 2

    w4 = scorer.score_wave4_tutor_non_judge([
        {
            "item_id": "TUT_01",
            "status": "completed",
            "raw_output": {
                "summary": "Ok",
                "judge_context_status": "not_attached",
                "diagnostics": [{"source": "judge_confirmed"}],
            },
        },
        {
            "item_id": "TUT_05",
            "status": "failed",
            "generation_error": "truncated_json",
            "raw_output": {},
        },
    ])
    assert w4["machine_verifiable"]["provenance_integrity_no_false_judge_claims"]["status"] == "FAIL"
    assert w4["machine_verifiable"]["schema_and_completion"]["failed_count"] == 1
    assert w4["subjective_human_required"]["tutor_pedagogical_quality"]["status"] == "HUMAN_ADJUDICATION_PENDING"
