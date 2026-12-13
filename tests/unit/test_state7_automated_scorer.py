"""Unit tests for reproducible State 7 machine-verifiable scoring & metric alignment (Phase 4.2)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "score_state7_automated.py"
_SPEC = importlib.util.spec_from_file_location("score_state7_automated", _SCRIPT)
assert _SPEC and _SPEC.loader
scorer = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(scorer)


def test_wave1_scorer_catches_dangling_citation_empty_inline_and_missing_duplicates():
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
        {
            "item_id": "HO4-03",
            "raw_output": {
                "generation_mode": "llm",
                "answer": "Câu trả lời hoàn toàn không có nhãn trích dẫn inline nào.",
                "citations": [{"label": 1, "filename": "a.pdf", "snippet": "valid snippet"}],
            },
        },
        {
            "item_id": "HO4-03",  # duplicate ID
            "raw_output": {
                "generation_mode": "llm",
                "answer": "Bản trùng lặp [1].",
                "citations": [{"label": 1, "filename": "a.pdf", "snippet": "valid snippet"}],
            },
        },
    ]
    res = scorer.score_wave1_chat(items, check_expected_ids=True)
    comp = res["machine_verifiable"]["scenario_completeness"]
    assert comp["status"] == "FAIL"
    assert "HO4-03" in comp["duplicate_ids"]
    assert "HO4-04" in comp["missing_ids"]
    mv = res["machine_verifiable"]["citation_referential_and_presence_check"]
    assert mv["status"] == "FAIL"
    assert "HO4-02" in mv["failed_ids"]
    assert "HO4-03" in mv["empty_inline_citation_ids"]
    assert res["subjective_human_required"]["G4-07_chat_correctness"]["status"] == "HUMAN_ADJUDICATION_PENDING"
    assert res["subjective_human_required"]["G4-07_chat_correctness"]["abstained_items_in_denominator"] == ["HO4-01"]


def test_wave2_scorer_enforces_state4_g4_12_complete_sets_and_g4_13_semantic_separation():
    """G4-12 MUST measure complete 5/5 sets (>=6/8); G4-13 MUST NOT treat structural validity as semantic PASS."""
    # Even if 8 core sets have 40/40 structurally valid questions (complete 5/5 sets = 8/8 -> G4-12 PASS),
    # G4-13 MUST remain HUMAN_ADJUDICATION_PENDING (never auto-PASS from structural validity!).
    q_template = {
        "question": "Câu hỏi hợp lệ về BST?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 0,
        "explanation": "Giải thích hợp lệ.",
        "sources": [1],
        "evidence": [{"label": 1}],
    }
    full_core = [
        {"item_id": f"QZ_0{i}", "raw_output": {"requested_count": 5, "questions": [dict(q_template) for _ in range(5)]}}
        for i in range(1, 9)
    ]
    res_full = scorer.score_wave2_quiz(full_core)
    assert res_full["machine_verifiable"]["G4-12_complete_5_of_5_sets"]["complete_sets"] == 8
    assert res_full["machine_verifiable"]["G4-12_complete_5_of_5_sets"]["status"] == "PASS"
    assert res_full["machine_verifiable"]["structural_validity_not_semantic_pass"]["valid"] == 40
    # G4-13 MUST NOT auto-PASS without human semantic verification!
    assert res_full["machine_verifiable"]["G4-13_joint_semantic_pass_slots"]["status"] == "HUMAN_ADJUDICATION_PENDING"

    # Partial yield (e.g. 20/40, 0/8 complete) guarantees BOTH G4-12 and G4-13 STRUCTURAL_FAIL
    partial_core = [
        {"item_id": f"QZ_0{i}", "raw_output": {"requested_count": 5, "questions": [dict(q_template), dict(q_template)]}}
        for i in range(1, 9)
    ]
    res_part = scorer.score_wave2_quiz(partial_core)
    assert res_part["machine_verifiable"]["G4-12_complete_5_of_5_sets"]["complete_sets"] == 0
    assert res_part["machine_verifiable"]["G4-12_complete_5_of_5_sets"]["historical_verdict"] == "STRUCTURAL_FAIL"
    assert res_part["machine_verifiable"]["G4-13_joint_semantic_pass_slots"]["core_generated_ceiling"] == 16
    assert res_part["machine_verifiable"]["G4-13_joint_semantic_pass_slots"]["historical_verdict"] == "STRUCTURAL_FAIL"


def test_empty_records_fail_closed_and_missing_review_dir_is_portable():
    assert scorer.score_wave1_chat([])["machine_verifiable"]["citation_referential_and_presence_check"]["status"] == "FAIL"
    assert scorer.score_wave2_quiz([])["machine_verifiable"]["G4-12_complete_5_of_5_sets"]["status"] == "FAIL"
    assert scorer.score_wave3_roadmap([])["machine_verifiable"]["dag_acyclicity"]["status"] == "FAIL"
    assert scorer.score_wave4_tutor_non_judge([])["machine_verifiable"]["schema_and_completion"]["status"] == "FAIL"
    assert scorer.verify_preserved_zips(None)["overall_status"] == "NOT_RUN"


def test_wave3_dag_checker_and_wave4_provenance_and_neutral_adjudication_package():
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

    pkg = scorer.build_human_adjudication_package(
        [{"item_id": "HO4-02", "query": "Q", "raw_output": {"generation_mode": "llm", "answer": "A", "citations": []}}],
        [],
        [],
        [],
    )
    assert pkg["human_adjudication_fabricated"] is False
    assert pkg["active_review_unit_count"] == 1
    assert pkg["review_units"][0]["human_verdict"] is None
    assert pkg["review_units"][0]["reviewer"] is None
