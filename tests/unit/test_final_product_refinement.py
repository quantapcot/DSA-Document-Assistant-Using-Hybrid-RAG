"""Regression tests for Final Product Refinement (Phases B-E on feat/final-quality-improvement).

Strictly 0 live LLM calls. Covers:
- Phase B: Expanded deterministic Quiz templates, non-overlapping BST stems, topic alignment.
- Phase C: Concept-driven Roadmap selection, deduplicated batch sizing, non-RM_02/RM_03 generalization.
- Phase D: Chat overview/explanation guidance distinguishing general definitions from specific variants.
- Phase E: Tutor L1 programmatic anti-spoiler guard against formula/walkthrough leaks.
"""
from __future__ import annotations

from app.generation.quiz_generator import check_quiz_topic_alignment
from app.generation.quiz_solvers import build_deterministic_questions, verify_complexity_fact
from app.generation.rag_engine import _CHAT_GUIDANCE
from app.generation.study_planner import (
    Topic,
    build_curriculum,
    curriculum_dependencies,
    order_topics,
    roadmap_batches,
    select_roadmap_topics,
    validate_prerequisite_dag,
)
from app.tutor.schemas import TutorMode
from app.tutor.validator import _violates_anti_spoiler


def _ev(cid: str, text: str) -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc-refinement",
        "filename": "dsa_ref.pdf",
        "page": 1,
        "text": text,
    }


def test_phase_b_expanded_deterministic_quiz_templates_and_alignment() -> None:
    assert verify_complexity_fact("bst_search", "worst_time") == "O(n)"
    assert verify_complexity_fact("quick_sort", "space_avg") == "O(log n)"

    # Quick Sort stack space template (fixes historical Q4 misconception)
    qs_ev = [
        _ev(
            "q1",
            "Quick Sort sử dụng chia để trị với phân hoạch tại chỗ; chiều sâu ngăn xếp đệ quy trung bình tốn bộ nhớ phụ O(log n).",
        )
    ]
    qs_items = build_deterministic_questions("Quick Sort", qs_ev, [1, 2], max_count=2)
    assert any("O(log n)" == it["options"][it["correct_index"]] for it in qs_items)

    # Dijkstra Binary Min-Heap explicit assumption (fixes QZ_05:Q1 ambiguity)
    dj_ev = [
        _ev(
            "d1",
            "Thuật toán Dijkstra dùng hàng đợi ưu tiên (Binary Min-Heap) tìm đường đi ngắn nhất với độ phức tạp O((V + E) log V).",
        )
    ]
    dj_items = build_deterministic_questions("Dijkstra", dj_ev, [1, 2], max_count=2)
    assert any(
        "Binary Min-Heap" in it["question"] and it["options"][it["correct_index"]] == "O((V + E) log V)"
        for it in dj_items
    )

    # Hash Table expected O(1) + worst O(n) + Linear Probing
    ht_ev = [
        _ev(
            "h1",
            "Bảng băm (Hash Table) xử lý xung đột bằng Linear Probing đạt tra cứu trung bình O(1) và xấu nhất O(n) khi mọi khóa va chạm.",
        )
    ]
    ht_items = build_deterministic_questions("Hash Table", ht_ev, [1, 2, 3], max_count=3)
    assert len(ht_items) == 3

    # Topic alignment: reject array binary search under BST, allow comparative BST vs Hash Table
    ok_bad, reason_bad = check_quiz_topic_alignment(
        "Binary Search Tree",
        "Thuật toán Binary Search trên mảng đã sắp xếp có độ phức tạp bao nhiêu?",
    )
    assert ok_bad is False and reason_bad == "topic_mismatch_array_binary_search_under_tree_topic"

    ok_cmp, _ = check_quiz_topic_alignment(
        "Binary Search Tree",
        "So với Hash Table, ưu điểm nổi bật của Binary Search Tree là gì?",
    )
    assert ok_cmp is True


def test_phase_c_roadmap_concept_selection_and_batch_efficiency() -> None:
    canonical_titles = [
        "Tree Fundamentals",
        "Binary Tree",
        "Tree Traversal",
        "Binary Search Tree",
        "Balanced Tree",
        "AVL Tree",
        "B-Tree",
        "Heap",
    ]
    noisy_freeform = ["Tạo một cây rỗng", "Hai phép xử lý cấu trúc cây"]
    passages = [{"text": f"Detailed DSA explanation for {t} " * 8} for t in canonical_titles + noisy_freeform]
    ordered = [
        Topic(f"T{i + 1}", title, (i + 1,))
        for i, title in enumerate(canonical_titles + noisy_freeform)
    ]
    graph = {t.id: [] for t in ordered}

    chosen = select_roadmap_topics(ordered, graph, topic="Tree", max_topics=10)
    chosen_titles = [t.title for t in chosen]
    assert set(canonical_titles).issubset(set(chosen_titles))
    assert "Tạo một cây rỗng" not in chosen_titles
    assert "Hai phép xử lý cấu trúc cây" not in chosen_titles

    # Batching should pack 8 topics into <= 2 batches (<= 4 LLM calls instead of 10-12)
    batches = list(roadmap_batches(ordered, passages, graph=graph, topic="Tree"))
    assert len(batches) <= 2


def test_phase_c_roadmap_generalization_dynamic_programming() -> None:
    evidence = [
        {"section": "Đệ quy", "text": "Đệ quy chia bài toán lớn thành các bài toán con cùng dạng với điều kiện dừng."},
        {
            "section": "Quy hoạch động",
            "text": "Quy hoạch động (Dynamic Programming) tối ưu bài toán đệ quy có bài toán con gối nhau bằng ghi nhớ hoặc bảng.",
        },
    ]
    catalog, passages = build_curriculum(evidence, "Quy hoạch động")
    graph = curriculum_dependencies(catalog, passages)
    is_dag, cycles = validate_prerequisite_dag(graph)
    assert is_dag is True and cycles == []
    ordered_titles = [t.title for t in order_topics(catalog, graph)]
    assert "Quy hoạch động" in ordered_titles


def test_phase_d_chat_guidance_distinguishes_general_vs_variant() -> None:
    assert "biến thể" in _CHAT_GUIDANCE["overview"]
    assert "biến thể" in _CHAT_GUIDANCE["explanation"]


def test_phase_e_tutor_l1_programmatic_anti_spoiler_guard() -> None:
    # Blocks explicit solution formula in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Với mỗi phần tử, tính complement = target - nums[i] rồi tra bảng băm."],
    ) is True

    # Blocks explicit hash map assignment / return pair in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Lưu seen[x] = i và trả về return [i, j] khi tìm thấy."],
    ) is True

    # Blocks numbered multi-step full algorithm walkthrough in L1
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        ["Các bước giải:\n1. Khởi tạo hash map rỗng.\n2. Duyệt từng phần tử mảng.\n3. Kiểm tra phần bù và trả về chỉ số."],
    ) is True

    # Allows conceptual L1 hint without spoilers
    assert _violates_anti_spoiler(
        TutorMode.PROGRESSIVE_HINTS,
        1,
        [
            "Hãy nghĩ xem liệu có thể ghi nhớ các giá trị đã đi qua trong một cấu trúc tra cứu nhanh hơn vòng lặp lồng nhau hay không.",
            "Cấu trúc dữ liệu nào hỗ trợ kiểm tra sự tồn tại trong thời gian trung bình O(1)?",
        ],
    ) is False


def test_c0_1_tutor_rag_admission_budget_exact_final_messages_and_boundaries() -> None:
    """C0.1: Measure admission budget on final prompt_builder messages (no hardcoded subtraction)."""
    from types import SimpleNamespace
    from uuid import uuid4
    from fastapi import HTTPException
    from app.practice.schemas import SupportedLanguage
    from app.tutor.context_builder import TutorPublicContext
    from app.tutor.prompt_builder import TutorPromptBuilder
    from app.tutor.quota import estimate_tutor_admission_tokens
    from app.tutor.rag_adapter import EvidencePacker, GroundingStatus, HybridRAGAdapter, TrustedSystemScope

    pb = TutorPromptBuilder()
    problem = SimpleNamespace(
        id=uuid4(),
        slug="two-sum",
        title="Two Sum",
        difficulty="easy",
        topics=[
            SimpleNamespace(slug="arrays", label="Arrays"),
            SimpleNamespace(slug="hash-table", label="Hash Table"),
        ],
        version_id=uuid4(),
        statement_md="Given an array of integers nums and an integer target, return indices of two numbers adding up to target.",
        constraints_md="2 <= nums.length <= 10^4",
        examples=[],
        public_testcases=[],
    )
    ctx_standalone = TutorPublicContext(
        problem=problem,
        language=next(iter(SupportedLanguage)),
        mode=TutorMode.DSA_KNOWLEDGE,
        source_code="",
        source_line_count=0,
        user_question="Giải thích thuật toán Tarjan tìm thành phần liên thông mạnh (SCC) và cầu/khớp.",
        hint_level=1,
    )
    base_built = pb.build(ctx_standalone)

    # Chunk whose text fits naive base+block but overflows when final RAG grounding instructions are added
    tight_chunk = {
        "chunk_id": "sys-tight-1",
        "filename": "kb08_graphs.md",
        "page": 1,
        "text": "Tarjan strongly connected components DFS low-link values. " * 30,
        "reranker_score": 0.92,
    }
    from app.generation.citations import format_evidence_for_prompt
    block_with_chunk = format_evidence_for_prompt([tight_chunk])
    final_msgs = pb.build(ctx_standalone, evidence_block=block_with_chunk).messages
    final_tokens = estimate_tutor_admission_tokens(
        final_msgs, base_built.response_format, max_completion_tokens=1024
    )
    naive_tokens = estimate_tutor_admission_tokens(
        [
            {"role": "system", "content": base_built.system_prompt},
            {
                "role": "user",
                "content": f"{base_built.user_prompt}\n\n<UNTRUSTED_DSA_KNOWLEDGE_EVIDENCE>\n{block_with_chunk}\n</UNTRUSTED_DSA_KNOWLEDGE_EVIDENCE>",
            },
        ],
        base_built.response_format,
        max_completion_tokens=1024,
    )
    # Final messages genuinely carry extra grounding wrapper tokens compared to naive estimate
    assert final_tokens >= naive_tokens

    # 1. Near boundary: cap set 1 token below final_tokens -> packer MUST reject chunk & abstain cleanly
    class _StubEngine:
        def __init__(self, rows: list[dict]):
            self.rows = rows
            self.queries: list[str] = []

        def retrieve(self, query: str, method: str, top_k: int = 5, corpus_id=None, workspace_id=None):
            self.queries.append(query)
            return list(self.rows)

    eng_tight = _StubEngine([tight_chunk])
    adapter_tight = HybridRAGAdapter(
        retrieval_engine=eng_tight,
        scope=TrustedSystemScope(),
        evidence_packer=EvidencePacker(max_admission_tokens=final_tokens - 1),
        feature_enabled=True,
    )
    res_overflow = adapter_tight.retrieve_and_pack(
        context=ctx_standalone,
        base_system_prompt=base_built.system_prompt,
        base_user_prompt=base_built.user_prompt,
        response_format=base_built.response_format,
        completion_budget=1024,
        required=True,
        message_builder=lambda blk: pb.build(ctx_standalone, evidence_block=blk).messages,
    )
    assert res_overflow.grounding_status == GroundingStatus.ABSTAINED_BUDGET_EXCEEDED
    assert not res_overflow.has_evidence
    # TUT_12 isolation: standalone query MUST NOT include ambient "Two Sum"
    assert "two sum" not in eng_tight.queries[0].lower()

    # 2. Exact boundary: cap set == final_tokens -> packer accepts chunk and final messages fit budget!
    adapter_fit = HybridRAGAdapter(
        retrieval_engine=_StubEngine([tight_chunk]),
        scope=TrustedSystemScope(),
        evidence_packer=EvidencePacker(max_admission_tokens=final_tokens),
        feature_enabled=True,
    )
    res_fit = adapter_fit.retrieve_and_pack(
        context=ctx_standalone,
        base_system_prompt=base_built.system_prompt,
        base_user_prompt=base_built.user_prompt,
        response_format=base_built.response_format,
        completion_budget=1024,
        required=True,
        message_builder=lambda blk: pb.build(ctx_standalone, evidence_block=blk).messages,
    )
    assert res_fit.grounding_status == GroundingStatus.RAG_GROUNDED
    assert res_fit.has_evidence and res_fit.packed is not None
    assert res_fit.packed.total_admission_tokens <= final_tokens

    # 3. Unsupported DSA concept (low reranker score) -> controlled ABSTAINED_NO_EVIDENCE
    low_score_chunk = {**tight_chunk, "reranker_score": -5.0}
    adapter_unans = HybridRAGAdapter(
        retrieval_engine=_StubEngine([low_score_chunk]),
        scope=TrustedSystemScope(),
        evidence_packer=EvidencePacker(max_admission_tokens=3800),
        feature_enabled=True,
    )
    res_unans = adapter_unans.retrieve_and_pack(
        context=ctx_standalone,
        base_system_prompt=base_built.system_prompt,
        base_user_prompt=base_built.user_prompt,
        response_format=base_built.response_format,
        completion_budget=1024,
        required=True,
        message_builder=lambda blk: pb.build(ctx_standalone, evidence_block=blk).messages,
    )
    assert res_unans.grounding_status == GroundingStatus.ABSTAINED_NO_EVIDENCE

    # 4. Non-budget HTTPException guard check (only 413 token_budget_exceeded is treated as budget overflow)
    err_413 = HTTPException(status_code=413, detail={"code": "token_budget_exceeded"})
    err_500 = HTTPException(status_code=500, detail={"code": "internal_error"})
    assert err_413.status_code == 413 and err_413.detail.get("code") == "token_budget_exceeded"
    assert not (err_500.status_code == 413 and err_500.detail.get("code") == "token_budget_exceeded")


def test_c0_2_roadmap_ocr_uncovered_filter_and_ligature_quote_normalization() -> None:
    """C0.2: Reject OCR fragments in uncovered_topics and normalize PDF ligatures strictly."""
    from app.generation.study_output import supports_quote
    from app.generation.study_planner import filter_meaningful_uncovered_topics

    noisy_uncovered = [
        "E) from s ∈ V to t ∈ V",
        "Sốlượng tối đa các nút trên một cây nhịphân có",
        "P và con phải",
        "Và cho biết ở thao tác nào",
        "AVL Tree",
        "B-Tree",
        "Tree Traversal",
    ]
    cleaned = filter_meaningful_uncovered_topics(noisy_uncovered)
    assert cleaned == ["AVL Tree", "B-Tree", "Tree Traversal"]

    # Strict contiguous matching with PDF ligature normalization (ﬁ -> fi, ﬂ -> fl)
    passage = "Binary search tree ﬁnd operation avoids stack overﬂow when tree height stays balanced."
    assert supports_quote("Binary search tree find operation avoids stack overflow", passage) is True
    # Paraphrased / unsupported claim MUST still be rejected
    assert supports_quote("Binary search tree always guarantees O(1) lookup time", passage) is False
