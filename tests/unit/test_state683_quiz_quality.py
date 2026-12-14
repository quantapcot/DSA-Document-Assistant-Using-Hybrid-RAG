"""State 6.8.3: Offline Unit & Contract Tests for Quiz Generation Quality,
Deterministic Solvers, Slot-level Repair, and Provider Resilience.

Strictly 0 live LLM calls. Distinguishes offline/mock verification from live
Quiz quality (G4-12/G4-13 remain NOT VERIFIED until live evaluation).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.generation import llm_client, quiz_generator
from app.generation.llm_client import LLMError, _parse_duration_seconds, _retry_after, classify_error
from app.generation.quiz_generator import _candidates, _options_semantically_overlapping, generate_quiz
from app.generation.quiz_solvers import (
    build_deterministic_questions,
    solve_binary_search_trace,
    solve_insertion_sort_pass,
    solve_queue_ops,
    solve_stack_ops,
    verify_deterministic_problem,
)


def _ev(cid: str, text: str, *, page: int = 1) -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc1",
        "filename": "dsa_notes.pdf",
        "page": page,
        "section": "DSA Section",
        "text": text,
        "score": 0.9,
    }


def test_deterministic_solvers_stack_queue_binary_search_insertion_sort_and_complexity():
    # Stack LIFO
    assert solve_stack_ops([["push", 4], ["push", 9], ["pop"], ["push", 7], ["pop"]]) == [4]
    with pytest.raises(ValueError, match="underflow"):
        solve_stack_ops([["pop"]])

    # Queue FIFO
    assert solve_queue_ops([["enqueue", 4], ["enqueue", 9], ["dequeue"], ["enqueue", 7]]) == [9, 7]
    with pytest.raises(ValueError, match="underflow"):
        solve_queue_ops([["dequeue"]])

    # Binary search trace
    assert solve_binary_search_trace([2, 5, 8, 12, 16, 23, 38], 23) == [3, 5]
    with pytest.raises(ValueError, match="sorted"):
        solve_binary_search_trace([5, 2, 8], 2)

    # Insertion sort pass
    assert solve_insertion_sort_pass([9, 5, 1, 4, 3], 2) == [1, 5, 9, 4, 3]

    # Dispatcher verification
    res_dijk = verify_deterministic_problem({"solver_kind": "complexity_fact", "algorithm": "dijkstra", "facet": "time"})
    assert res_dijk == {"supported": True, "solver_kind": "complexity_fact", "answer": "O((V + E) log V)"}
    assert verify_deterministic_problem({"solver_kind": "exec('1')"})["supported"] is False


def test_build_deterministic_questions_covers_stack_binary_search_and_sorting():
    evs = [
        _ev("e1", "Ngăn xếp Stack hoạt động theo nguyên lý LIFO với hai thao tác cơ bản push và pop trong O(1)."),
        _ev("e2", "Tìm kiếm nhị phân Binary Search trên mảng đã sắp xếp kiểm tra phần tử giữa mid và loại nửa khoảng."),
        _ev("e3", "Thuật toán sắp xếp chèn Insertion Sort chèn từng phần tử key vào đoạn đã sắp xếp ở mỗi lượt pass."),
    ]
    qs_stack = build_deterministic_questions("Stack", evs, [1, 2, 3], max_count=2)
    assert len(qs_stack) == 2 and all(q["correct_index"] in range(4) for q in qs_stack)

    qs_bs = build_deterministic_questions("Binary Search", evs, [1, 2], max_count=1)
    assert len(qs_bs) == 1 and "[3, 5]" in qs_bs[0]["options"][qs_bs[0]["correct_index"]]

    qs_ins = build_deterministic_questions("Insertion Sort", evs, [1, 2], max_count=1)
    assert len(qs_ins) == 1 and "[1, 5, 9, 4, 3]" in qs_ins[0]["options"][qs_ins[0]["correct_index"]]


def test_semantic_option_overlap_and_candidate_validation_rejects_bad_rows():
    # High Jaccard overlap without numeric/complexity difference -> rejected
    assert _options_semantically_overlapping([
        "Hàng đợi ưu tiên dùng cấu trúc dữ liệu min heap",
        "Hàng đợi ưu tiên dùng cấu trúc dữ liệu heap min",
        "Ngăn xếp LIFO",
        "Bảng băm",
    ])

    # Distinct Big-O expressions are legitimately contrasting options -> allowed
    assert not _options_semantically_overlapping([
        "Độ phức tạp thời gian là O(log n)",
        "Độ phức tạp thời gian là O(n)",
        "Độ phức tạp thời gian là O(n log n)",
        "Độ phức tạp thời gian là O(1)",
    ])

    payload = {
        "questions": [
            {
                "slot": 1,
                "question": "Câu hỏi có hai đáp án trùng ý?",
                "options": [
                    "Cấu trúc dữ liệu ngăn xếp LIFO",
                    "Ngăn xếp cấu trúc dữ liệu LIFO",
                    "Hàng đợi FIFO",
                    "Cây nhị phân",
                ],
                "correct_index": 0,
                "explanation": "Giải thích.",
                "sources": [1],
            },
            {
                "slot": 2,
                "question": "Câu hỏi trích dẫn vượt nguồn?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                "correct_index": 1,
                "explanation": "Giải thích.",
                "sources": [9],
            },
            {
                "slot": 3,
                "question": "Câu hỏi index sai phạm vi?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                "correct_index": 5,
                "explanation": "Giải thích.",
                "sources": [1],
            },
        ]
    }
    assert _candidates(payload, [1, 2, 3], source_count=1) == []


def test_quiz_bounded_repair_keeps_valid_slots_and_reports_partial_set(monkeypatch):
    evs = [_ev("c1", "Dijkstra tìm đường đi ngắn nhất từ nguồn với điều kiện mọi trọng số cạnh không âm và độ phức tạp O((V+E) log V).")]
    call_log: list[str] = []

    def fake_ask(calls, stage, query, evidence, instructions, **options):
        call_log.append(stage)
        if stage == "quiz.candidate":
            pending = json.loads(instructions.split("Slots: ")[1].split(".")[0])
            if pending == [1, 2]:
                return {
                    "questions": [
                        {
                            "slot": 1,
                            "question": "Với đồ thị có trọng số cạnh không âm, độ phức tạp thời gian của Dijkstra dùng binary min-heap là gì?",
                            "options": ["O((V + E) log V)", "O(V^2 log V)", "O(V + E)", "O(V^3)"],
                            "correct_index": 0,
                            "explanation": "Dùng binary min-heap tốn O((V + E) log V) khi mọi trọng số không âm.",
                            "sources": [1],
                        },
                        {
                            "slot": 2,
                            "question": "Câu hỏi slot 2 bị quote sai?",
                            "options": ["A1", "B2", "C3", "D4"],
                            "correct_index": 0,
                            "explanation": "Giải thích slot 2.",
                            "sources": [1],
                        },
                    ]
                }
            # Pass 2 repair ONLY requests slot [2] (slot 1 was already kept!)
            assert pending == [2]
            return {"questions": []}
        if stage == "quiz.checker":
            return {
                "checks": [
                    {
                        "slot": 1,
                        "correct_index": 0,
                        "unique_answer": True,
                        "on_topic": True,
                        "self_contained": True,
                        "vietnamese": True,
                        "source": 1,
                        "quote": "mọi trọng số cạnh không âm và độ phức tạp O((V+E) log V)",
                    },
                    {
                        "slot": 2,
                        "correct_index": 0,
                        "unique_answer": True,
                        "on_topic": True,
                        "self_contained": True,
                        "vietnamese": True,
                        "source": 1,
                        "quote": "Đoạn trích bịa không có trong tài liệu gốc.",
                    },
                ]
            }
        if stage == "quiz.explanation":
            return {"checks": [{"slot": 1, "supported": True, "distinct": True}]}
        return {}

    monkeypatch.setattr(quiz_generator, "_ask", fake_ask)
    resp = generate_quiz("Dijkstra", evs, num_questions=2)
    assert resp.requested_count == 2
    assert resp.generated_count == 1
    assert resp.generation_mode == "llm"
    assert resp.generation_error == "invalid_output"
    assert len(resp.questions) == 1
    assert resp.questions[0].evidence[0].label == 1


def test_provider_resilience_duration_header_parsing_and_quota_classification():
    assert _parse_duration_seconds("12s") == 12.0
    assert _parse_duration_seconds("1m5s") == 65.0
    assert _parse_duration_seconds("500ms") == 0.5

    err_hdr = SimpleNamespace(response=SimpleNamespace(headers={"x-ratelimit-reset-tokens": "4.5s"}))
    assert _retry_after(err_hdr) == 4.5

    err_quota = SimpleNamespace(status_code=429, body="insufficient_quota: daily limit reached")
    assert classify_error(err_quota) == "quota_exceeded"

    err_rate = SimpleNamespace(status_code=429, body="rate_limit_exceeded: tokens per minute")
    assert classify_error(err_rate) == "rate_limit"

    err_503 = SimpleNamespace(status_code=503)
    assert classify_error(err_503) == "provider_unavailable"


def test_quiz_abstention_timeout_and_hidden_source_rejection(monkeypatch):
    # 1. Empty evidence -> abstained
    abstained = generate_quiz("Dijkstra", [], num_questions=2)
    assert abstained.generation_mode == "abstained"
    assert abstained.generated_count == 0
    assert abstained.generation_error is None

    # 2. Hidden source reference "[1]" in stem is rejected by _candidates
    evs = [_ev("c1", "Dijkstra dùng hàng đợi ưu tiên.")]
    cands = _candidates(
        {
            "questions": [
                {
                    "slot": 1,
                    "question": "Theo tài liệu, Dijkstra hoạt động thế nào?",
                    "options": ["A1", "B2", "C3", "D4"],
                    "correct_index": 0,
                    "explanation": "Giải thích hợp lệ.",
                    "sources": [1],
                }
            ]
        },
        [1],
        source_count=1,
    )
    assert cands == []

    # 3. Timeout from _ask propagates cleanly as generation_mode="failed", generation_error="timeout"
    def timeout_ask(*args, **kwargs):
        raise LLMError("timeout")

    monkeypatch.setattr(quiz_generator, "_ask", timeout_ask)
    failed = generate_quiz("Dijkstra", evs, num_questions=1)
    assert failed.generation_mode == "unavailable"
    assert failed.generation_error == "timeout"
    assert failed.generated_count == 0


def test_c54_solver_rejects_floats_and_bools_and_overlap_threshold_behavior():
    """C54: Solvers never silently truncate floats/bools to ints; lexical Jaccard threshold is 0.85 (not semantic equivalence)."""
    # Floats and booleans must be rejected rather than silently cast via int()
    assert verify_deterministic_problem({"solver_kind": "binary_search_trace", "arr": [1, 2, 3], "target": 2.7})["supported"] is False
    assert verify_deterministic_problem({"solver_kind": "binary_search_trace", "arr": [1.5, 2, 3], "target": 2})["supported"] is False
    assert verify_deterministic_problem({"solver_kind": "insertion_sort_pass", "arr": [3, 1, 2], "passes": 1.9})["supported"] is False
    assert verify_deterministic_problem({"solver_kind": "linear_probing", "keys": [5, 10], "table_size": True})["supported"] is False
    assert verify_deterministic_problem({"solver_kind": "bst_traversal", "keys": [5, True], "order": "inorder"})["supported"] is False

    # Lexical Jaccard >= 0.85 catches high-overlap restatements, while low-word-overlap paraphrases require LLM checker
    assert _options_semantically_overlapping([
        "Thuật toán duyệt đồ thị theo chiều rộng dùng hàng đợi",
        "Thuật toán duyệt đồ thị theo chiều rộng dùng hàng đợi FIFO",  # Jaccard = 10/11 = 0.91 >= 0.85
        "Ngăn xếp LIFO",
        "Bảng băm",
    ])
    # Legitimately different Big-O options remain allowed even when surrounding words overlap
    assert not _options_semantically_overlapping([
        "Độ phức tạp thời gian trường hợp xấu nhất là O(n log n)",
        "Độ phức tạp thời gian trường hợp xấu nhất là O(n^2)",
        "Độ phức tạp thời gian trường hợp xấu nhất là O(log n)",
        "Độ phức tạp thời gian trường hợp xấu nhất là O(n)",
    ])
