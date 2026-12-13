"""Deterministic regression tests for Phase C Quiz G4-12/G4-13 structural yield fixes."""
from __future__ import annotations

import json
from unittest.mock import patch

from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import quiz_generator
from app.generation.quiz_blueprint import build_compact_evidence_digest, build_question_blueprints
from app.generation.quiz_solvers import build_deterministic_questions


def _sample_evidence() -> list[dict]:
    return [
        {
            "chunk_id": "c1",
            "source_file": "bst.pdf",
            "page_number": 1,
            "text": (
                "Binary Search Tree (BST) is a rooted binary tree where every node in the left subtree "
                "has a smaller key and every node in the right subtree has a larger key. "
                "Inorder traversal of a BST visits all keys in sorted ascending order. "
                "Unlike array binary search which always takes O(log n), an unbalanced BST degrades to O(n) worst case."
            ),
        },
        {
            "chunk_id": "c2",
            "source_file": "bst.pdf",
            "page_number": 2,
            "text": (
                "Search, insertion, and deletion on a Binary Search Tree take O(h) time where h is the tree height. "
                "When keys are inserted in sorted order, the BST becomes a skewed chain with worst-case height O(n)."
            ),
        },
        {
            "chunk_id": "c3",
            "source_file": "bst.pdf",
            "page_number": 3,
            "text": (
                "Deleting a node with two children in a BST replaces it with its inorder successor "
                "(smallest node in the right subtree) or inorder predecessor (largest node in the left subtree)."
            ),
        },
        {
            "chunk_id": "c4",
            "source_file": "bst.pdf",
            "page_number": 4,
            "text": (
                "Compared to a Hash Table, a Binary Search Tree supports ordered traversal and range queries "
                "efficiently, whereas a Hash Table offers O(1) expected point lookup without ordering."
            ),
        },
    ]


def test_bst_topic_never_triggers_binary_search_template_collision():
    """QZ_01 regression: 'Binary Search Tree' must not trigger Binary Search array templates."""
    evidence = _sample_evidence()
    items = build_deterministic_questions(
        "Binary Search Tree",
        evidence,
        [1, 2, 3, 4, 5],
        concept_names=["Binary Search Tree"],
        max_count=2,
    )
    solver_kinds = [it.get("solver_kind") for it in items]
    questions_text = " ".join(it.get("question", "") for it in items).lower()
    assert "binary_search_trace" not in solver_kinds
    assert "tìm kiếm nhị phân (binary search)" not in questions_text
    assert any(sk == "bst_traversal" for sk in solver_kinds)


def test_blueprint_rotates_away_from_failed_attribute_and_widens_evidence_on_refill():
    """QZ_02/QZ_07/QZ_08 regression: refill rotates away from stuck attributes and widens digest."""
    evidence = [
        {"chunk_id": f"c{i}", "source_file": "hash.pdf", "page_number": i, "text": (
            f"Passage {i}: Hash Table maps keys to buckets using a hash function. "
            f"Average lookup complexity is O(1) under uniform hashing. " + ("detail " * 140)
        )}
        for i in range(1, 7)
    ]
    bp_pass1 = build_question_blueprints("Hash Table", evidence, [3], attempt=0)
    assert len(bp_pass1) == 1
    first_attr = bp_pass1[0].dsa_attribute
    digest_pass1 = build_compact_evidence_digest(evidence, bp_pass1, attempt=0)

    bp_pass2 = build_question_blueprints(
        "Hash Table",
        evidence,
        [3],
        attempt=1,
        failed_attributes={3: {first_attr}},
    )
    assert bp_pass2[0].dsa_attribute != first_attr
    digest_pass2 = build_compact_evidence_digest(evidence, bp_pass2, attempt=1)
    assert len(digest_pass2) >= len(digest_pass1)
    assert any(len(v["text"]) > 680 for v in digest_pass2.values())


def test_deterministic_template_committed_before_llm_draft_and_refill_completes_5_of_5():
    """End-to-end deterministic simulation: 1 template + 4 LLM slots with Pass 1 rejection -> Pass 2 repair -> 5/5."""
    evidence = _sample_evidence()
    seen_draft_instructions: list[str] = []
    explanation_slots_seen: list[list[int]] = []
    draft_call_count = 0

    def fake_study_json(query, ev, instructions, *, stage, **kwargs):
        nonlocal draft_call_count
        if stage == "quiz.candidate":
            draft_call_count += 1
            seen_draft_instructions.append(instructions)
            if draft_call_count == 1:
                # Slots 2..5 (slot 1 is already committed by BST deterministic template)
                return {
                    "questions": [
                        {
                            "slot": 2,
                            "question": "Độ phức tạp thời gian các thao tác tìm kiếm, chèn, xóa trên BST theo chiều cao h là gì?",
                            "options": ["O(h)", "O(1)", "O(h^2)", "O(2^h)"],
                            "correct_index": 0,
                            "explanation": "Thời gian phụ thuộc tuyến tính vào chiều cao h của cây BST.",
                            "sources": [2],
                        },
                        {
                            "slot": 3,
                            "question": "Khi xóa một nút có hai con trong BST, ta thay thế nút đó bằng phần tử nào?",
                            "options": [
                                "Inorder successor hoặc inorder predecessor",
                                "Nút gốc của cây",
                                "Lá sâu nhất bên trái",
                                "Nút cha trực tiếp",
                            ],
                            "correct_index": 0,
                            "explanation": "BST thay nút có hai con bằng inorder successor hoặc inorder predecessor.",
                            "sources": [3],
                        },
                        {
                            "slot": 4,
                            "question": "Câu hỏi slot 4 bị thiếu ngữ cảnh sẽ bị checker loại ở lượt 1?",
                            "options": ["Đáp án A", "Đáp án B", "Đáp án C", "Đáp án D"],
                            "correct_index": 0,
                            "explanation": "Giải thích tạm lượt 1.",
                            "sources": [2],
                        },
                        {
                            "slot": 5,
                            "question": "So với Hash Table, ưu điểm nổi bật của Binary Search Tree là gì?",
                            "options": [
                                "Hỗ trợ duyệt có thứ tự và truy vấn đoạn",
                                "Luôn đảm bảo O(1) trong mọi trường hợp",
                                "Không cần con trỏ nút",
                                "Không bao giờ mất cân bằng",
                            ],
                            "correct_index": 0,
                            "explanation": "BST hỗ trợ duyệt có thứ tự và truy vấn đoạn hiệu quả hơn Hash Table.",
                            "sources": [4],
                        },
                    ]
                }
            # Refill pass 2 for slot 4 only — repaired with grounded question!
            return {
                "questions": [
                    {
                        "slot": 4,
                        "question": "Khi chèn các khóa theo thứ tự tăng dần vào BST không cân bằng, chiều cao xấu nhất là bao nhiêu?",
                        "options": ["O(n)", "O(log n)", "O(1)", "O(n log n)"],
                        "correct_index": 0,
                        "explanation": "Chèn khóa tăng dần làm BST suy biến thành chuỗi lệch có chiều cao O(n).",
                        "sources": [2],
                    }
                ]
            }

        if stage == "quiz.checker":
            inputs = json.loads(query)
            checks = []
            quote_map = {
                2: "Search, insertion, and deletion on a Binary Search Tree take O(h) time where h is the tree height.",
                3: "Deleting a node with two children in a BST replaces it with its inorder successor",
                4: "Compared to a Hash Table, a Binary Search Tree supports ordered traversal and range queries",
            }
            for row in inputs:
                slot = row["slot"]
                if slot == 4 and draft_call_count == 1:
                    checks.append({
                        "slot": 4,
                        "correct_index": 0,
                        "unique_answer": True,
                        "on_topic": True,
                        "self_contained": False,  # Force rejection on pass 1
                        "vietnamese": True,
                        "source": 2,
                        "quote": quote_map[2],
                    })
                else:
                    src = row["sources"][0]
                    checks.append({
                        "slot": slot,
                        "correct_index": 0,
                        "unique_answer": True,
                        "on_topic": True,
                        "self_contained": True,
                        "vietnamese": True,
                        "source": src,
                        "quote": quote_map[src],
                    })
            return {"checks": checks}

        if stage == "quiz.explanation":
            payload = json.loads(query)
            explanation_slots_seen.append([q["slot"] for q in payload["questions"]])
            return {
                "checks": [
                    {"slot": q["slot"], "supported": True, "distinct": True}
                    for q in payload["questions"]
                ]
            }
        raise AssertionError(f"Unexpected stage {stage}")

    metrics = StudyMetrics(audit_enabled=True, request_id="test-phase-c")
    token = study_metrics.set(metrics)
    try:
        with patch.object(quiz_generator, "generate_study_json", side_effect=fake_study_json):
            res = quiz_generator.generate_quiz(
                "Binary Search Tree",
                evidence,
                num_questions=5,
                concept_names=["Binary Search Tree"],
            )
    finally:
        study_metrics.reset(token)
    traces = metrics.verification_traces

    assert res.generated_count == 5
    assert res.requested_count == 5
    assert res.generation_error is None
    assert len(res.questions) == 5

    # Slot 1 deterministic template must NOT have been sent to LLM explanation review
    assert all(1 not in batch for batch in explanation_slots_seen)
    # Pass 1 draft instructions must already mention Slot 1's BST question to prevent duplication
    assert "50, 30, 70" in seen_draft_instructions[0]
    # Pass 2 refill instructions must carry the slot 4 rejection reason from Pass 1
    assert len(seen_draft_instructions) == 2
    assert "missing_question_context" in seen_draft_instructions[1]
    # Downstream checker rejection must be captured in verification_traces
    assert any(
        t.get("stage") == "quiz.checker"
        and t.get("slot") == 4
        and t.get("reason") == "missing_question_context"
        for t in traces
    )


def test_quiz_fails_closed_when_all_passes_rejected():
    """Fail-closed guarantee: malformed/unverified candidates never leak into final quiz output."""
    evidence = _sample_evidence()

    def always_bad(query, ev, instructions, *, stage, **kwargs):
        if stage == "quiz.candidate":
            return {
                "questions": [
                    {
                        "slot": 1,
                        "question": "Theo tài liệu ở trên, câu hỏi này vi phạm hidden reference?",
                        "options": ["A", "B", "C", "D"],
                        "correct_index": 0,
                        "explanation": "Vi phạm.",
                        "sources": [1],
                    }
                ]
            }
        return {"checks": []}

    with patch.object(quiz_generator, "generate_study_json", side_effect=always_bad):
        res = quiz_generator.generate_quiz("Unknown Topic Without Templates", evidence, num_questions=5)

    assert res.generated_count == 0
    assert res.questions == []
    assert res.generation_mode == "unavailable"
    assert res.generation_error == "invalid_output"
