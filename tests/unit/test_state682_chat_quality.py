"""State 6.8.2: Deterministic Unit Tests for Chat Evidence Packing (P0-02),
Abstention/Partial-Coverage (P0-01), and Citation Label Validity (P0-03).

Strictly 0 live LLM calls. Note: structural citation label validity (100% on fixtures)
is distinct from live semantic faithfulness (which remains NOT VERIFIED until live eval).
"""
from __future__ import annotations

import pytest

from app.generation import rag_engine
from app.generation.citations import cited_labels, has_invalid_citations
from app.generation.prompts.dsa_prompts import NO_EVIDENCE_MESSAGE
from app.orchestration.chat_retrieval import ChatEvidence, _near_duplicate, _pack


def _chunk(cid: str, text: str, *, filename: str = "dsa.pdf", page: int = 1, score: float = 0.8) -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc1",
        "filename": filename,
        "page": page,
        "section": f"Sec {cid}",
        "text": text,
        "score": score,
        "retrieval_method": "hybrid_rerank",
    }


def test_p0_02_symmetric_jaccard_dedup_preserves_complementary_longer_chunk():
    # A shorter chunk (8 words) and a longer complementary chunk (16 words) that shares all 8 words:
    # containment was 8/8 = 1.0 (falsely dropped!), whereas symmetric Jaccard is 8/16 = 0.50 < 0.80 (kept!).
    short = "cay avl la cay nhi phan tim kiem can bang"
    longer = "cay avl la cay nhi phan tim kiem can bang voi he so can bang thuoc tap am mot khong duong mot"
    assert not _near_duplicate(longer, [set(short.split())])

    # A near-identical mirrored chunk (unique words overlap >= 0.80) MUST still be deduplicated
    mirrored = "cay avl la cay nhi phan tim kiem can bang voi he so thuoc tap am mot khong duong"
    assert _near_duplicate(mirrored, [set(longer.split())])


def test_p0_02_budget_aware_pack_enforces_2560_token_cap_and_packs_multi_subject():
    vocab = [
        "rotation", "balance", "height", "subtree", "inorder", "preorder", "postorder",
        "ancestor", "leaf", "pointer", "recursion", "stack", "queue", "traversal",
    ]
    groups = {
        "AVL": [
            _chunk(
                f"a{i}",
                f"Cây AVL phép xoay {vocab[i]} " + " ".join(f"{vocab[i]}n{chr(97 + j)}" for j in range(20)),
                page=i,
            )
            for i in range(1, 8)
        ],
        "BST": [
            _chunk(
                f"b{i}",
                f"Cây tìm kiếm nhị phân BST {vocab[i]} " + " ".join(f"{vocab[i]}t{chr(97 + j)}" for j in range(20)),
                page=10 + i,
            )
            for i in range(1, 8)
        ],
    }
    packed = _pack(groups, max_context_tokens=2560, max_passages=15)
    assert 6 <= len(packed) <= 15
    ids = [c["chunk_id"] for c in packed]
    # Interleaved diversity: both AVL and BST chunks are packed
    assert any(cid.startswith("a") for cid in ids)
    assert any(cid.startswith("b") for cid in ids)


def test_p0_03_chat_passes_over_5_packed_chunks_and_maps_all_cited_labels_1_to_1(monkeypatch):
    evidences = [
        _chunk(f"c{i}", f"Bằng chứng thuật toán số {i} về BFS và Dijkstra trên đồ thị.", page=i)
        for i in range(1, 9)
    ]
    coverage = ChatEvidence(
        passages=evidences,
        covered={"BFS": (1, 2, 3, 4), "Dijkstra": (5, 6, 7, 8)},
        missing=(),
        unsearched=(),
        reason=None,
        calls=2,
    )
    captured_user_prompt: list[str] = []

    def fake_generate(instructions, user_prompt, **kwargs):
        captured_user_prompt.append(user_prompt)
        # Cite [7] and [8] (previously truncated by MAX_EVIDENCES=5!), plus array notation arr[0]
        return (
            "BFS duyệt theo tầng dùng hàng đợi `queue[0]` [2]. "
            "Dijkstra yêu cầu trọng số không âm `dist[0]` [7][8]."
        )

    monkeypatch.setattr(rag_engine, "generate_answer", fake_generate)

    resp = rag_engine.build_chat_response("So sánh BFS và Dijkstra", evidences, "comparison", coverage=coverage)
    assert resp.generation_mode == "llm"
    assert "[7]" in captured_user_prompt[0] and "[8]" in captured_user_prompt[0]
    assert [c.label for c in resp.citations] == [2, 7, 8]
    assert [c.page for c in resp.citations] == [2, 7, 8]
    assert not has_invalid_citations(resp.answer, len(evidences))


def test_p0_03_out_of_range_citation_triggers_controlled_extractive_fallback(monkeypatch):
    evidences = [_chunk("c1", "Dijkstra dùng min-heap O((V+E) log V).", page=12)]
    coverage = ChatEvidence(
        passages=evidences,
        covered={"Dijkstra": (1,)},
        missing=(),
        unsearched=(),
        reason=None,
        calls=1,
    )
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: "Dijkstra có độ phức tạp O((V+E) log V) [9].")

    resp = rag_engine.build_chat_response("Dijkstra?", evidences, "explanation", coverage=coverage)
    assert resp.generation_mode == "extractive"
    assert resp.generation_error == "invalid_output"
    assert [c.label for c in resp.citations] == [1]


def test_p0_01_partial_coverage_avoids_false_abstention_and_empty_abstains(monkeypatch):
    evidences = [_chunk("c1", "BFS tìm đường đi ngắn nhất trên đồ thị không trọng số.", page=5)]
    partial_cov = ChatEvidence(
        passages=evidences,
        covered={"BFS": (1,)},
        missing=("Bellman-Ford",),
        unsearched=(),
        reason=None,
        calls=2,
    )
    # Even if LLM mistakenly emits NO_EVIDENCE_MESSAGE on partial coverage, backend falls back to extractive instead of false abstention
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: NO_EVIDENCE_MESSAGE)
    resp = rag_engine.build_chat_response("So sánh BFS và Bellman-Ford", evidences, "comparison", coverage=partial_cov)
    assert resp.generation_mode == "extractive"
    assert len(resp.citations) == 1

    # Empty coverage abstains cleanly with 0 LLM calls
    empty_cov = ChatEvidence(
        passages=[],
        covered={},
        missing=("Suffix Automaton",),
        unsearched=(),
        reason="no_results",
        calls=1,
    )
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("LLM must not be called")))
    abstained = rag_engine.build_chat_response("Suffix Automaton?", [], "qa", coverage=empty_cov)
    assert abstained.generation_mode == "abstained"
    assert abstained.citations == []


def test_c50_pack_respects_first_item_token_cap_and_caller_max_passages():
    """C50: _pack() must NOT bypass max_context_tokens on the first item and must honor caller max_passages."""
    huge = _chunk("big", " ".join(f"word{i}" for i in range(400)), page=1)
    small = _chunk("ok", "Cây AVL cân bằng chiều cao O(log n) nhờ phép xoay.", page=2)
    # First item exceeds cap of 80 tokens -> skipped, smaller second item is packed instead
    packed_cap = _pack({"AVL": [huge, small]}, max_context_tokens=80, max_passages=5)
    assert [c["chunk_id"] for c in packed_cap] == ["ok"]

    # Caller max_passages=2 is respected even when max_context_tokens=2560 has room
    many = [_chunk(f"m{i}", f"Thuật toán sắp xếp đoạn {i} " + " ".join(f"tok{i}w{j}" for j in range(15)), page=i) for i in range(1, 6)]
    packed_two = _pack({"Sort": many}, max_context_tokens=2560, max_passages=2)
    assert len(packed_two) == 2


def test_c51_sparse_citation_label_identity_and_array_index_exclusion(monkeypatch):
    """C51: Answer citing [3] and [7] returns only 2 Citation objects whose label identities are 3 and 7."""
    from app.generation.citations import validate_sparse_citations

    evidences = [
        _chunk(f"c{i}", f"Đoạn tài liệu {i} về quy hoạch động và cây AVL.", page=i)
        for i in range(1, 9)
    ]
    coverage = ChatEvidence(
        passages=evidences,
        covered={"DP": (1, 2, 3, 4), "AVL": (5, 6, 7, 8)},
        missing=(),
        unsearched=(),
        reason=None,
        calls=2,
    )
    monkeypatch.setattr(
        rag_engine,
        "generate_answer",
        lambda *a, **kw: "Quy hoạch động cập nhật `dp[3][7]` [3]. Cây AVL giữ chiều cao O(log n) [7].",
    )
    resp = rag_engine.build_chat_response("DP và AVL?", evidences, "comparison", coverage=coverage)
    assert resp.generation_mode == "llm"
    assert len(resp.citations) == 2
    assert [c.label for c in resp.citations] == [3, 7]
    assert validate_sparse_citations(resp.answer, len(evidences), resp.citations)

    # Mismatched label identity (e.g. forged label=1 when answer cites [3], [7]) must fail validation
    forged = [c.model_copy(update={"label": idx}) for idx, c in enumerate(resp.citations, 1)]
    assert not validate_sparse_citations(resp.answer, len(evidences), forged)


def test_c55_pack_never_exceeds_exact_formatted_context_token_cap():
    """C55: _pack() measures the full formatted candidate context (labels + separators) and never exceeds max_context_tokens."""
    from app.generation.citations import format_evidence_for_prompt
    from app.generation.provider_budget import _count_text_tokens

    chunks = [
        _chunk(
            f"p{i}",
            f"Đoạn số {i} phân tích thuật toán đồ thị và độ phức tạp "
            + " ".join(f"term{i}_{j}" for j in range(55)),
            page=i,
        )
        for i in range(1, 20)
    ]
    cap = 600
    packed = _pack({"Graph": chunks}, max_context_tokens=cap, max_passages=15)
    assert packed
    fmt = format_evidence_for_prompt(packed, max_chunks=len(packed))
    assert _count_text_tokens(fmt) <= cap
