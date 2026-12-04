"""Unit and API tests for State 3 S3.3 Shared Concept Inventory & Study Topics."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.orchestration.concept_inventory import (
    build_study_topics,
    extract_concepts_from_chunks,
    invalidate_concept_cache,
)


def test_s33_extract_concepts_multi_concept_bilingual_and_toc_protection() -> None:
    chunks = [
        # TOC-only chunk -> MUST NEVER be marked supported!
        {
            "chunk_id": "toc1",
            "document_id": "d1",
            "filename": "021_train_file_Vie.pdf",
            "page": 2,
            "section": "Mục lục",
            "text": "Chương 5. Ngăn xếp (Stack) ............ 41\nChương 6. Sắp xếp trộn (Merge Sort) ............ 55",
        },
        # Substantive multi-concept chunk containing BOTH Binary Tree and Heap (A08 fix)
        {
            "chunk_id": "c1",
            "document_id": "d1",
            "filename": "003_train_file_Vie.docx",
            "page": 5,
            "section": "4. Cây nhị phân & Đống",
            "text": (
                "Cây nhị phân (Binary Tree) là cấu trúc phân cấp gồm nút gốc và tối đa hai nút con trái phải. "
                "Đống (Heap) là một cây nhị phân hoàn chỉnh thỏa mãn tính chất min-heap hoặc max-heap với thao tác chèn O(log n)."
            ),
        },
        # Bilingual BST deduplication + Binary Search separation
        {
            "chunk_id": "c2",
            "document_id": "d2",
            "filename": "005_train_file_Eng.docx",
            "page": 6,
            "section": "Binary Search Tree",
            "text": (
                "Binary Search Tree (BST) stores keys so left subtree keys are smaller and right subtree keys are larger. "
                "Cây nhị phân tìm kiếm hỗ trợ tìm kiếm trung bình O(log n)."
            ),
        },
    ]
    records = extract_concepts_from_chunks(chunks, workspace_id="ws1", corpus_id="cor1")
    by_name = {r.name: r for r in records}

    # Multi-concept extraction: both Binary Tree and Heap supported
    assert by_name["Binary Tree"].evidence_status == "supported"
    assert by_name["Heap"].evidence_status == "supported"

    # Bilingual BST merged into 1 canonical record, and Binary Search NOT falsely extracted from BST!
    assert by_name["Binary Search Tree"].evidence_status == "supported"
    assert "Binary Search" not in by_name

    # TOC-only concepts (Stack, Merge Sort) MUST be mentioned_only, NEVER supported!
    assert by_name["Stack"].evidence_status == "mentioned_only"
    assert by_name["Merge Sort"].evidence_status == "mentioned_only"


def test_s33_study_topics_cache_and_invalidation_with_zero_llm_calls() -> None:
    invalidate_concept_cache()

    class _FakePoint:
        def __init__(self, payload):
            self.payload = payload

    class _FakeClient:
        def __init__(self, payloads):
            self.payloads = payloads

        def collection_exists(self, _name):
            return True

        def scroll(self, _name, **_kwargs):
            return ([_FakePoint(p) for p in self.payloads], None)

    class _FakeEngine:
        def __init__(self, payloads):
            self.client = _FakeClient(payloads)
            self.config = type("Cfg", (), {"collection": "dsa_documents"})()

    payloads = [
        {
            "chunk_id": "p1",
            "document_id": "doc1",
            "filename": "slides.pdf",
            "page": 1,
            "section": "Stack & Queue",
            "text": "Stack hoạt động theo nguyên tắc LIFO với thao tác push và pop trong thời gian O(1).",
            "workspace_id": "ws_test",
            "corpus_id": "cor_test",
        }
    ]
    engine = _FakeEngine(payloads)
    r1 = build_study_topics(engine, "ws_test", "cor_test")
    assert r1.llm_calls == 0
    assert r1.cache_hit is False
    assert r1.supported_count >= 1

    # Second call with same fingerprint hits cache
    r2 = build_study_topics(engine, "ws_test", "cor_test")
    assert r2.cache_hit is True
    assert r2.llm_calls == 0

    # Explicit invalidation clears cache
    cleared = invalidate_concept_cache("ws_test", "cor_test")
    assert cleared == 1
    r3 = build_study_topics(engine, "ws_test", "cor_test")
    assert r3.cache_hit is False

    # API endpoint check (POST /api/study-topics)
    orig = getattr(app.state, "retrieval_engine", None)
    app.state.retrieval_engine = engine
    try:
        client = TestClient(app)
        resp = client.post("/api/study-topics", json={"workspace_id": "ws_test", "corpus_id": "cor_test"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["llm_calls"] == 0
        assert body["supported_count"] >= 1
    finally:
        app.state.retrieval_engine = orig
        invalidate_concept_cache("ws_test", "cor_test")
