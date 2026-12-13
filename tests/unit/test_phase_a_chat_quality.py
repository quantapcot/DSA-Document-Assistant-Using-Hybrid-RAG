"""Phase A regression tests: Markdown-aware citation validation and structured extractive fallback."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from app.generation.citations import cited_labels, has_invalid_citations, strip_markdown_code_for_citation_check
from app.generation.rag_engine import (
    ABSTENTION_RESPONSE,
    _build_structured_extractive_fallback,
    _clean_extractive_passage,
    build_chat_response,
)


def test_markdown_aware_citation_validator_all_9_cases() -> None:
    # 1. Valid citation [1]
    assert has_invalid_citations("Counting Sort chạy trong O(n + u) [1].", 2) is False
    assert cited_labels("Counting Sort chạy trong O(n + u) [1].", 2) == [1]

    # 2. Dangling citation [5] > evidence_count
    assert has_invalid_citations("Claims something [5].", 2) is True

    # 3. Invalid citation [0]
    assert has_invalid_citations("Zero label [0].", 2) is True

    # 4. Invalid citation syntax in prose ([], [1, 2], [-1])
    assert has_invalid_citations("Broken prose bracket [].", 2) is True
    assert has_invalid_citations("Comma bracket [1, 2].", 2) is True
    assert has_invalid_citations("Negative bracket [-1].", 2) is True

    # 5 & 6. Python empty list & nested lists inside inline code (HO4-07 failure class)
    ans_py = "Khởi tạo mảng `D = [[] for i in range(u)]` và danh sách `res = []` rồi nối phần tử [1]."
    assert has_invalid_citations(ans_py, 2) is False
    assert cited_labels(ans_py, 2) == [1]

    # 7. Array indexing in prose
    assert has_invalid_citations("Phần tử a[0] và dp[i][j] được cập nhật [1].", 2) is False

    # 8. Fenced code block containing [], [0], [1, 2]
    fenced = "Xem đoạn mã:\n```python\nadj = [[] for _ in range(n)]\nvals = [0, 1, 2]\n```\nTheo tài liệu [2]."
    assert has_invalid_citations(fenced, 2) is False
    assert cited_labels(fenced, 2) == [2]

    # 9. Escaped brackets & citation right next to inline code
    adjacent = r"Biểu thức \[a, b\] dùng `x = []`[1] để lưu trữ."
    assert has_invalid_citations(adjacent, 2) is False
    assert cited_labels(adjacent, 2) == [1]
    assert "[]" not in strip_markdown_code_for_citation_check(adjacent)


def test_extractive_fallback_cleans_boilerplate_truncation_and_garbled_math() -> None:
    noisy_chunk = (
        "omplete binary tree fragment\n"
        "lOMoARcPSD|62814109\n"
        "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN - ĐHQG-HCM\n"
        "BAN HỌC TẬP CÔNG NGHỆ PHẦN MỀM\n"
        "n−1\n"
        "X\n"
        "⇥(1)\n"
        "Top down: record subproblem solutions in a memo and re-use (recursion + memoization).\n"
        "Bottom up: solve subproblems in topological sort order via loops.\n"
        "def fib(n):\n"
    )
    cleaned = _clean_extractive_passage(noisy_chunk, "Compare Top-Down and Bottom-Up Dynamic Programming")
    assert "lOMoARcPSD" not in cleaned
    assert "TRƯỜNG ĐẠI HỌC" not in cleaned
    assert "omplete binary tree" not in cleaned
    assert "def fib(n):" not in cleaned
    assert "Top down" in cleaned
    assert "Bottom up" in cleaned


def test_extractive_fallback_abstains_when_all_passages_unusable() -> None:
    garbage = [{"text": "lOMoARcPSD|62814109\nX\nn-1\n", "filename": "a.pdf", "page": 1, "score": 0.9}]
    ans, used = _build_structured_extractive_fallback("What is Dijkstra?", garbage, [1])
    assert ans == ""
    assert used == []

    with patch("app.generation.rag_engine.generate_answer", return_value=""):
        resp = build_chat_response("What is Dijkstra?", garbage)
    assert resp.generation_mode == "abstained"
    assert resp.answer == ABSTENTION_RESPONSE


def test_spurious_coverage_footer_suppressed_when_answered() -> None:
    ev = [{"text": "Fenwick Tree (BIT) lưu tổng tiền tố trên đoạn [idx - 2^r + 1, idx].", "filename": "bit.pdf", "page": 1, "score": 0.95}]
    cov = SimpleNamespace(
        evidences=ev,
        covered={"BIT": [1]},
        missing=["Fenwick Tree"],
        unsearched=[],
        reason="ok",
        calls=1,
        workspace_empty=False,
        missing_facets=[],
    )
    with patch("app.generation.rag_engine.generate_answer", return_value="Fenwick Tree lưu tổng tiền tố của đoạn [idx-2^r+1, idx] [1]."):
        resp = build_chat_response("Fenwick Tree dùng làm gì?", ev, coverage=cov)
    assert resp.generation_mode == "llm"
    assert "Chưa tìm được đủ bằng chứng" not in resp.answer
