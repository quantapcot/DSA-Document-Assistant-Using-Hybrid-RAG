"""Phase C regression tests: Quiz failure-class guards and Tutor TUT_09 / TUT_12 verification."""
from __future__ import annotations

from types import SimpleNamespace

from app.generation.quiz_generator import check_quiz_topic_alignment
from app.generation.quiz_solvers import build_deterministic_questions
from app.tutor.context_builder import TutorPublicContext
from app.tutor.prompt_builder import _MODE_INSTRUCTIONS
from app.tutor.rag_adapter import TutorQueryBuilder
from app.tutor.schemas import SupportedLanguage, TutorMode


def _make_problem(title: str, slug: str, label: str):
    return SimpleNamespace(
        title=title,
        topics=[SimpleNamespace(slug=slug, label=label)],
    )


def test_quiz_topic_alignment_rejects_array_binary_search_under_bst() -> None:
    ok, reason = check_quiz_topic_alignment(
        "Binary Search Tree",
        "Độ phức tạp thời gian trường hợp xấu nhất của thuật toán tìm kiếm nhị phân (Binary Search) trên mảng đã sắp xếp gồm n phần tử là bao nhiêu?",
    )
    assert ok is False
    assert reason == "topic_mismatch_array_binary_search_under_tree_topic"

    # Genuine BST question passes
    ok_bst, _ = check_quiz_topic_alignment(
        "Binary Search Tree",
        "Chèn các khóa vào cây nhị phân tìm kiếm (BST) rỗng, kết quả duyệt Inorder là gì?",
    )
    assert ok_bst is True


def test_deterministic_quiz_solvers_produce_unique_verified_options() -> None:
    ev = [{"text": "Binary Search Tree (BST) inorder traversal visits left, root, right.", "filename": "bst.pdf", "page": 1}]
    qs = build_deterministic_questions("Binary Search Tree", ev, [1, 2], max_count=2)
    for q in qs:
        assert len(q["options"]) == 4
        assert len(set(q["options"])) == 4
        assert 0 <= q["correct_index"] < 4


def test_tutor_complexity_prompt_requires_conditional_library_guarantees() -> None:
    instr = _MODE_INSTRUCTIONS[TutorMode.COMPLEXITY_ANALYSIS]
    assert "std::inplace_merge" in instr
    assert "implementation" in instr.lower()
    assert "KHÔNG khẳng định đồng thời O(n) time và O(log n) space" in instr


def test_tutor_query_builder_tut12_edge_cases() -> None:
    prob = _make_problem("Two Sum", "hash-table", "Hash Table")
    builder = TutorQueryBuilder()

    # 1. Unrelated unsupported DSA topic -> no ambient problem leakage
    q1 = builder.build(TutorPublicContext(
        problem=prob, language=SupportedLanguage.CPP17, source_code="", source_line_count=0,
        user_question="Phân tích chi tiết thuật toán Link-Cut Tree trong tài liệu hệ thống.",
        mode=TutorMode.DSA_KNOWLEDGE, hint_level=None,
    ))
    assert "Link-Cut Tree" in q1
    assert "Two Sum" not in q1 and "Hash Table" not in q1

    # 2. Unrelated supported DSA topic (Master Theorem & AVL) -> no Two Sum leakage
    q2 = builder.build(TutorPublicContext(
        problem=prob, language=SupportedLanguage.CPP17, source_code="", source_line_count=0,
        user_question="Trình bày điều kiện áp dụng Master Theorem và độ phức tạp cây AVL.",
        mode=TutorMode.DSA_KNOWLEDGE, hint_level=None,
    ))
    assert "Master Theorem" in q2
    assert "Two Sum" not in q2

    # 3. Related question referencing Hash Table -> preserves problem metadata
    q3 = builder.build(TutorPublicContext(
        problem=prob, language=SupportedLanguage.CPP17, source_code="", source_line_count=0,
        user_question="Hash Table xử lý collision như thế nào?",
        mode=TutorMode.DSA_KNOWLEDGE, hint_level=None,
    ))
    assert "Two Sum" in q3 and "Hash Table" in q3

    # 4. Non-DSA_KNOWLEDGE mode (e.g. ALGORITHM_EXPLANATION) always preserves problem context
    q4 = builder.build(TutorPublicContext(
        problem=prob, language=SupportedLanguage.CPP17, source_code="", source_line_count=0,
        user_question="Giải thích ý tưởng tối ưu.",
        mode=TutorMode.ALGORITHM_EXPLANATION, hint_level=None,
    ))
    assert "Two Sum" in q4


def test_tutor_prompt_builder_tut05_l1_anti_spoiler_and_tut12_strips_ambient_problem() -> None:
    from app.tutor.prompt_builder import TutorPromptBuilder, _HINT_LEVEL_INSTRUCTIONS

    assert "không liệt kê thuật toán từng bước" in _HINT_LEVEL_INSTRUCTIONS[1]

    prob = SimpleNamespace(
        title="Two Sum",
        difficulty=SimpleNamespace(value="easy"),
        topics=[SimpleNamespace(slug="hash-table", label="Hash Table")],
        cpu_limit_ms=1000,
        memory_limit_kib=262144,
        description_md="Find two indices adding to target.",
        input_md="n target",
        output_md="i j",
        constraints_md="n <= 10^5",
        examples=[],
    )
    built = TutorPromptBuilder().build(
        TutorPublicContext(
            problem=prob,
            language=SupportedLanguage.CPP17,
            source_code="int secret_two_sum() { return 0; }",
            source_line_count=1,
            user_question="Phân tích chi tiết thuật toán Link-Cut Tree trong tài liệu hệ thống.",
            mode=TutorMode.DSA_KNOWLEDGE,
            hint_level=None,
        ),
        evidence_block="[1] sys_dsa_01_algorithm_analysis.md\nMaster Theorem...",
    )
    assert "<problem_statement>" not in built.user_prompt
    assert "Two Sum" not in built.user_prompt
    assert "secret_two_sum" not in built.user_prompt
    assert "Link-Cut Tree" in built.user_prompt


def test_quiz_contrasting_dsa_options_quote_repair_and_single_slot_refill() -> None:
    from app.generation.quiz_generator import (
        Candidate,
        Verification,
        _options_semantically_overlapping,
        _repair_quiz_quote,
    )
    from app.generation.quiz_solvers import build_deterministic_questions
    from app.generation.study_output import supports_quote

    # Contrasting DSA primitives on both sides must NOT be falsely rejected
    assert not _options_semantically_overlapping([
        "Sử dụng hàng đợi (Queue) để duyệt các đỉnh theo từng mức trong đồ thị",
        "Sử dụng ngăn xếp (Stack) để duyệt các đỉnh theo từng mức trong đồ thị",
        "Sử dụng bảng băm (Hash Table) để lưu trữ các cạnh của đồ thị",
        "Sử dụng cây nhị phân tìm kiếm để sắp xếp các đỉnh",
    ])
    # Subset restatement without contrasting term on both sides is still caught
    assert _options_semantically_overlapping([
        "Thuật toán duyệt đồ thị theo chiều rộng dùng hàng đợi",
        "Thuật toán duyệt đồ thị theo chiều rộng dùng hàng đợi FIFO",
        "Ngăn xếp LIFO",
        "Bảng băm",
    ])

    # Deterministic verbatim quote recovery for minor PDF/math layout drift
    passage = (
        "lOMoARcPSD|62814109 TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN\n"
        "Thuật toán Dijkstra sử dụng hàng đợi ưu tiên để tìm đường đi ngắn nhất từ một nguồn với trọng số không âm."
    )
    cand = Candidate(
        slot=1,
        question="Thuật toán Dijkstra yêu cầu điều kiện gì về trọng số cạnh?",
        options=["Trọng số không âm", "Trọng số âm tùy ý", "Chỉ áp dụng cho cây", "Đồ thị đầy đủ"],
        correct_index=0,
        explanation="Dijkstra chỉ đúng khi mọi cạnh có trọng số không âm [1].",
        sources=[1],
    )
    ver = Verification(
        slot=1,
        correct_index=0,
        unique_answer=True,
        on_topic=True,
        self_contained=True,
        vietnamese=True,
        source=1,
        quote="Dijkstra sử dụng hàng đợi ưu tiên tìm đường đi ngắn nhất từ nguồn với trọng số không âm.",
    )
    assert not supports_quote(ver.quote, passage)
    repaired = _repair_quiz_quote(ver, cand, passage)
    assert repaired is not None and supports_quote(repaired, passage)

    # Single-slot deterministic refill works when len(pending_slots) == 1
    ev = [{"text": "Binary Search Tree (BST): mọi nút cây con trái nhỏ hơn gốc, cây con phải lớn hơn gốc; duyệt inorder cho dãy tăng dần."}]
    single = build_deterministic_questions("Binary Search Tree", ev, [5], max_count=1)
    assert len(single) == 1 and single[0]["slot"] == 5


def test_llm_client_classify_error_distinguishes_transient_connection_vs_auth_and_daily_quota() -> None:
    from app.generation.llm_client import classify_error

    class APIConnectionError(Exception):
        pass

    class FakeHTTPError(Exception):
        def __init__(self, status_code: int, body: str = ""):
            super().__init__(body)
            self.status_code = status_code
            self.body = body

    assert classify_error(APIConnectionError("connection reset")) == "provider_unavailable"
    assert classify_error(FakeHTTPError(401, "invalid api key")) == "authentication"
    assert classify_error(FakeHTTPError(400, "json_validate_failed")) == "provider"
    assert classify_error(FakeHTTPError(429, "tokens per day daily_limit reached")) == "quota_exceeded"
    assert classify_error(FakeHTTPError(429, "rate_limit_exceeded tokens per minute")) == "rate_limit"



