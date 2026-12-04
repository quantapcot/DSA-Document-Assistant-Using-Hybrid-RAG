"""Unit tests for State 3 S3.1 Core RAG token-aware chunking and noise-aware prompting."""
from __future__ import annotations

from app.document_processing.chunker import chunk_text_token_aware
from app.generation import rag_engine
from app.generation.provider_budget import _count_text_tokens


def test_s31_token_aware_chunker_bounds_tokens_and_preserves_headings() -> None:
    text = (
        "## 4.2 Cây AVL\n"
        + ("Cây AVL là cây nhị phân tìm kiếm tự cân bằng với hệ số cân bằng thuộc {-1, 0, 1}. " * 20)
        + "\n\n## 4.3 Thao tác xoay\n"
        + ("Phép xoay đơn trái phải và xoay kép giúp duy trì chiều cao O(log n) sau khi chèn hoặc xóa. " * 20)
    )
    chunks = chunk_text_token_aware(text, max_tokens=112, overlap_tokens=16)
    assert len(chunks) >= 4
    for ch in chunks:
        assert _count_text_tokens(ch["text"]) <= 112
    assert any(ch["section"] == "4.2 Cây AVL" for ch in chunks)
    assert any(ch["section"] == "4.3 Thao tác xoay" for ch in chunks)


def test_s31_noise_aware_grounding_instruction_included_in_chat_prompt(monkeypatch) -> None:
    captured = {}

    def fake_gen(system_prompt, user_prompt, **kwargs):
        captured["system"] = system_prompt
        return "Cây AVL tự cân bằng [1]."

    monkeypatch.setattr(rag_engine, "generate_answer", fake_gen)
    evidences = [{"filename": "01.pdf", "page": 1, "section": "AVL", "text": "AVL tree balances height.", "score": 0.9}]
    resp = rag_engine.build_chat_response("Cây AVL là gì?", evidences, intent="explanation")
    assert resp.generation_mode == "llm"
    assert "phản biện" in captured["system"]
    assert "nhiễu" in captured["system"]
