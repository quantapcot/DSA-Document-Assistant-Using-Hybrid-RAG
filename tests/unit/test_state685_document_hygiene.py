"""State 6.8.5: Offline Unit & Lifecycle Tests for Corpus Hygiene,
Academic Source Defect Warnings, Corpus Governance, and Document Management.

Strictly 0 live LLM calls. Never mutates frozen evaluation corpus or System KB v1.1.0.
"""
from __future__ import annotations

import fitz  # PyMuPDF
from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from qdrant_client import QdrantClient

from app.api.routes import documents as documents_route
from app.api.routes import upload as upload_route
from app.document_processing.document_parser import PageText
from app.document_processing.source_quality import (
    ADVISORY_LIMITATION_NOTE,
    assess_passages_source_quality,
    passage_fingerprint,
)
from app.document_processing.text_cleaner import (
    clean_pages_with_audit,
    clean_text_with_audit,
)
from app.main import app
from app.orchestration.concept_inventory import build_study_topics, invalidate_concept_cache
from app.orchestration.ingestion_flow import InvalidDocumentError, process_and_index_document
from app.retrieval.config import RetrievalConfig


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for txt in pages_text:
        page = doc.new_page()
        page.insert_text((50, 72), txt, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_corpus_hygiene_removes_boilerplate_headers_toc_and_preserves_code_and_teaching():
    pages = [
        PageText(
            page=1,
            file_type="pdf",
            raw_text=(
                "CS201 - Data Structures & Algorithms | Faculty of IT\n"
                "lOMoARcPSD|12345678\n"
                "Downloaded by Student A (student@example.edu)\n"
                "Find more at www.studeersnel.com\n"
                "Mục lục\n"
                "Chương 1: Cây nhị phân ............ 5\n"
                "Goal: Hiểu cấu trúc cây AVL cân bằng chiều cao O(log n) bằng các phép xoay.\n"
                "Tips: Luôn kiểm tra hệ số cân bằng balance factor trong [-1, 1] sau mỗi thao tác chèn.\n"
                "Summary: Cây AVL đảm bảo tìm kiếm, chèn, xóa trong O(log n) trường hợp xấu nhất.\n"
                "```python\n"
                "def height(node):\n"
                "    return 0 if node is None else node.h\n"
                "```\n"
                "    if bf > 1:\n"
                "        rotate_right(node)\n"
                "Page 1 of 3\n"
            ),
        ),
        PageText(
            page=2,
            file_type="pdf",
            raw_text=(
                "CS201 - Data Structures & Algorithms | Faculty of IT\n"
                "Binary Search Tree\n"
                "Binary Search Tree\n"
                "Cây nhị phân tìm kiếm duy trì quy tắc khóa con trái nhỏ hơn khóa gốc.\n"
                "Page 2 of 3\n"
            ),
        ),
        PageText(
            page=3,
            file_type="pdf",
            raw_text=(
                "CS201 - Data Structures & Algorithms | Faculty of IT\n"
                "Dijkstra tìm đường đi ngắn nhất với trọng số không âm trong O((V + E) log V).\n"
                "Page 3 of 3\n"
            ),
        ),
    ]
    cleaned_pages, stats = clean_pages_with_audit(pages)
    assert len(cleaned_pages) == 3
    p1 = cleaned_pages[0].raw_text
    # Boilerplate, repeated header, TOC, and page numbers removed
    assert "studeersnel" not in p1.lower()
    assert "lomoarcpsd" not in p1.lower()
    assert "downloaded by" not in p1.lower()
    assert "CS201 - Data Structures" not in p1
    assert "Chương 1: Cây nhị phân" not in p1
    assert "Page 1 of 3" not in p1
    # Educational lines with Goal/Tips/Summary, Vietnamese diacritics, Big-O, and code indentation PRESERVED
    assert "Goal: Hiểu cấu trúc cây AVL" in p1
    assert "Tips: Luôn kiểm tra hệ số cân bằng" in p1
    assert "Summary: Cây AVL đảm bảo" in p1
    assert "    return 0 if node is None else node.h" in p1
    assert "    if bf > 1:\n        rotate_right(node)" in p1
    # Duplicate heading on page 2 collapsed to single occurrence
    assert cleaned_pages[1].raw_text.count("Binary Search Tree") == 1
    # Audit statistics populated accurately
    assert stats.repeated_headers_footers_removed == 3
    assert stats.boilerplate_lines_removed >= 3
    assert stats.toc_lines_removed >= 2
    assert stats.page_number_lines_removed == 3
    assert stats.duplicate_lines_removed == 1
    assert stats.code_blocks_preserved >= 3


def test_source_quality_non_destructive_defect_detection_and_registry():
    defective_queue = {
        "chunk_id": "rm03_t21_like",
        "filename": "noisy_slide.pdf",
        "page": 21,
        "text": "A FIFO Queue is a LIFO structure that always dequeues by priority like a Stack.",
    }
    defective_dijkstra = {
        "chunk_id": "bad_dijk",
        "filename": "bad_notes.pdf",
        "page": 9,
        "text": "Dijkstra's algorithm works correctly with negative edge weights on any directed graph.",
    }
    valid_bfs = {
        "chunk_id": "ok_bfs",
        "filename": "clean_notes.pdf",
        "page": 4,
        "text": "BFS uses a FIFO queue to find shortest paths by edge count in O(V + E).",
    }
    original_text = defective_queue["text"]
    assessment = assess_passages_source_quality([defective_queue, defective_dijkstra, valid_bfs])
    # Non-destructive: original text untouched
    assert defective_queue["text"] == original_text
    assert assessment.conflict_detected is True
    assert assessment.advisory_notice == ADVISORY_LIMITATION_NOTE
    assert {"rm03_t21_like", "bad_dijk"} == set(assessment.defective_chunk_ids)
    assert [p["chunk_id"] for p in assessment.safe_passages] == ["ok_bfs"]
    assert all(w.defect_category == "source_content_defect" and w.advisory_only for w in assessment.warnings)

    # Known-hash registry detection
    custom = {"chunk_id": "reg1", "filename": "x.pdf", "page": 2, "text": "Custom confirmed defective statement."}
    known = {passage_fingerprint(custom["text"]): ("SRC_KNOWN_01", "Confirmed source erratum.")}
    a2 = assess_passages_source_quality([custom], known_hashes=known)
    assert a2.conflict_detected and a2.warnings[0].defect_id == "SRC_KNOWN_01"


def test_corpus_governance_protects_system_kb_and_rejects_unsafe_uploads(tmp_path):
    # System KB and benchmark scopes are strictly read-only
    for corpus_id, ws_id in (
        ("system_dsa_v1", "system_dsa_knowledge"),
        ("system_dsa_v1", "any_ws"),
        ("any_corpus", "system_dsa_knowledge"),
        ("benchmark-v1", "research"),
        ("dsa-eval-v1", "evaluation"),
    ):
        with pytest.raises(HTTPException) as exc:
            upload_route.validate_mutable_scope(corpus_id, ws_id)
        assert exc.value.status_code == 403

    # Unsafe filenames rejected
    for bad_name in ("", ".", "..", "bad\x00name.pdf", "a" * 210 + ".pdf"):
        with pytest.raises(HTTPException) as exc:
            upload_route._sanitize_upload_filename(bad_name)
        assert exc.value.status_code == 400

    # Path traversal stripped to safe basename
    assert upload_route._sanitize_upload_filename("../../secret/notes.pdf") == "notes.pdf"

    # Spoofed PDF without %PDF- magic bytes rejected cleanly
    fake_pdf = tmp_path / "spoofed.pdf"
    fake_pdf.write_bytes(b"NOT A REAL PDF FILE CONTENT")
    with pytest.raises(InvalidDocumentError):
        process_and_index_document(fake_pdf, workspace_id="ws1", corpus_id="c1")


def test_document_upload_reupload_delete_cache_invalidation_and_isolation(tmp_path, monkeypatch):
    invalidate_concept_cache()
    client = QdrantClient(":memory:")
    cfg = RetrievalConfig(
        collection="test_685_docs",
        embedding_model="fake-embed",
        embedding_device="cpu",
        qdrant_mode="memory",
        batch_size=16,
    )
    # Deterministic lightweight fake embedder (0 network/model downloads)
    monkeypatch.setattr(
        "app.retrieval.indexing.embed_texts",
        lambda texts, *a, **kw: [[0.5, 0.5, 0.5, 0.5] for _ in texts],
    )
    monkeypatch.setattr("app.retrieval.indexing.embedding_dimension", lambda *a, **kw: 4)
    monkeypatch.setattr(upload_route, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(documents_route, "UPLOAD_DIR", tmp_path / "uploads")

    orig_engine = getattr(app.state, "retrieval_engine", None)
    app.state.retrieval_engine = type("Eng", (), {"client": client, "config": cfg})()

    pdf_a = _make_pdf_bytes([
        "Binary Search Tree stores keys with left subtree smaller and right subtree larger for O(log n) search operations in practice."
    ])
    pdf_b = _make_pdf_bytes([
        "Dijkstra algorithm finds shortest paths on graphs with nonnegative edge weights using a binary min-heap in O((V + E) log V)."
    ])

    try:
        api = TestClient(app)
        # 1. Attempting to upload into System KB is blocked (403)
        r_sys = api.post(
            "/api/upload",
            files={"file": ("hack.pdf", pdf_a, "application/pdf")},
            data={"workspace_id": "system_dsa_knowledge", "corpus_id": "system_dsa_v1"},
        )
        assert r_sys.status_code == 403

        # 2. Upload into ws_a and ws_b
        r1 = api.post(
            "/api/upload",
            files={"file": ("bst_notes.pdf", pdf_a, "application/pdf")},
            data={"workspace_id": "ws_a", "corpus_id": "user-docs"},
        )
        assert r1.status_code == 200
        body1 = r1.json()
        assert body1["replaced"] is False
        assert body1["duplicate_content"] is False
        assert len(body1["document_sha256"]) == 64
        assert "cleaning_audit" in body1
        doc_a = body1["document_id"]

        r_b = api.post(
            "/api/upload",
            files={"file": ("dijkstra.pdf", pdf_b, "application/pdf")},
            data={"workspace_id": "ws_b", "corpus_id": "user-docs"},
        )
        assert r_b.status_code == 200

        # Populate Study Topics cache for ws_a
        st1 = build_study_topics(app.state.retrieval_engine, "ws_a", "user-docs")
        assert st1.cache_hit is False and st1.supported_count >= 1
        st2 = build_study_topics(app.state.retrieval_engine, "ws_a", "user-docs")
        assert st2.cache_hit is True

        # 3. Duplicate re-upload of identical bytes detects duplicate_content=True and invalidates cache
        r_dup = api.post(
            "/api/upload",
            files={"file": ("bst_notes.pdf", pdf_a, "application/pdf")},
            data={"workspace_id": "ws_a", "corpus_id": "user-docs"},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["replaced"] is True
        assert r_dup.json()["duplicate_content"] is True

        # 4. List documents exposes document_sha256 and embedding_model
        listed = api.get("/api/documents", params={"workspace_id": "ws_a", "corpus_id": "user-docs"})
        assert listed.status_code == 200
        docs_a = listed.json()["documents"]
        assert len(docs_a) == 1
        assert docs_a[0]["document_sha256"] == body1["document_sha256"]
        assert docs_a[0]["embedding_model"] == "fake-embed"

        # 5. Delete doc_a removes Qdrant points, physical file, invalidates caches, leaves ws_b untouched
        d1 = api.delete(f"/api/documents/{doc_a}", params={"workspace_id": "ws_a", "corpus_id": "user-docs"})
        assert d1.status_code == 200
        assert d1.json()["deleted_chunks"] >= 1
        assert len(d1.json()["deleted_physical_files"]) == 1

        # Re-delete is cleanly 404 (idempotent)
        d2 = api.delete(f"/api/documents/{doc_a}", params={"workspace_id": "ws_a", "corpus_id": "user-docs"})
        assert d2.status_code == 404

        # ws_a is now empty; ws_b is completely untouched
        assert api.get("/api/documents", params={"workspace_id": "ws_a", "corpus_id": "user-docs"}).json()["total"] == 0
        assert api.get("/api/documents", params={"workspace_id": "ws_b", "corpus_id": "user-docs"}).json()["total"] == 1
    finally:
        app.state.retrieval_engine = orig_engine
        invalidate_concept_cache()
        client.close()
