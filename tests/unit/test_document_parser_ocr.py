"""State 8.1 unit & integration tests for OCR engine, document parser, upload API, and citations.

Kế thừa và mở rộng bộ kiểm thử OCR từ PR #14 (DanhHocCode).
"""

from __future__ import annotations

import builtins
import io
from pathlib import Path
from unittest.mock import patch

import pymupdf
from docx import Document
from docx.shared import Inches
from PIL import Image, ImageDraw, ImageFont
import pytest

from app.document_processing import document_parser, ocr_engine
from app.document_processing.document_parser import parse_document, parse_document_with_stats
from app.document_processing.ocr_engine import OCRResult


def _make_text_image_bytes(
    text: str,
    size: tuple[int, int] = (700, 180),
    fmt: str = "PNG",
) -> bytes:
    """Tạo ảnh PNG/JPEG chứa văn bản rõ nét để test OCR mock hoặc thật."""
    img = Image.new("RGB", size, color="white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    draw.text((24, 60), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_blank_image_bytes(size: tuple[int, int] = (400, 200), fmt: str = "PNG") -> bytes:
    img = Image.new("RGB", size, color="white")
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_scanned_pdf(path: Path, texts: list[str] | str) -> Path:
    """Tạo PDF scan (chỉ gồm ảnh bitmap, không có text layer)."""
    page_texts = [texts] if isinstance(texts, str) else texts
    with pymupdf.open() as doc:
        for txt in page_texts:
            img_bytes = _make_text_image_bytes(txt, size=(800, 220))
            page = doc.new_page(width=600, height=250)
            page.insert_image(pymupdf.Rect(20, 20, 580, 220), stream=img_bytes)
        doc.save(str(path))
    return path


def _make_hybrid_pdf(path: Path, selectable_text: str, image_text: str) -> Path:
    """Tạo PDF vừa có text chọn được vừa có ảnh nhúng chứa text."""
    img_bytes = _make_text_image_bytes(image_text, size=(600, 180))
    with pymupdf.open() as doc:
        page = doc.new_page(width=600, height=500)
        page.insert_textbox(pymupdf.Rect(30, 30, 560, 150), selectable_text)
        page.insert_image(pymupdf.Rect(30, 180, 560, 380), stream=img_bytes)
        doc.save(str(path))
    return path


# ---------------------------------------------------------------------------
# 1. OCR Engine unit tests
# ---------------------------------------------------------------------------

def test_sort_and_join_boxes_preserves_reading_order_and_confidence():
    detections = [
        ([[120, 50], [220, 50], [220, 80], [120, 80]], "world", 0.90),
        ([[10, 52], [100, 52], [100, 82], [10, 82]], "Hello", 0.96),
        ([[10, 10], [200, 10], [200, 35], [10, 35]], "Title Line", 0.92),
        ([[10, 100], [100, 100], [100, 120], [10, 120]], "noise", 0.10),
    ]
    text, avg_conf, kept, dropped = ocr_engine._sort_and_join_boxes_with_stats(
        detections, min_confidence=0.25
    )
    assert text == "Title Line\nHello world"
    assert kept == 3
    assert dropped == 1
    assert avg_conf == pytest.approx((0.90 + 0.96 + 0.92) / 3, abs=1e-4)
    assert ocr_engine._sort_and_join_boxes(detections, min_confidence=0.25) == "Title Line\nHello world"


def test_ocr_disabled_returns_disabled_status_without_loading_reader(monkeypatch):
    monkeypatch.setattr(ocr_engine.settings, "OCR_ENABLED", False)
    with patch.object(ocr_engine, "_ocr_with_easyocr") as mocked:
        res = ocr_engine.extract_image_ocr(_make_text_image_bytes("test"))
        assert res.status == "disabled"
        assert res.text == ""
        mocked.assert_not_called()


def test_ocr_corrupt_image_and_pixel_bomb_rejected(monkeypatch):
    res_corrupt = ocr_engine.extract_image_ocr(b"not-a-valid-image-stream")
    assert res_corrupt.status == "invalid_image"
    assert res_corrupt.text == ""

    monkeypatch.setattr(ocr_engine.settings, "OCR_MAX_IMAGE_PIXELS", 10_000)
    big_bytes = _make_blank_image_bytes(size=(200, 200))  # 40,000 pixels > 10,000
    res_bomb = ocr_engine.extract_image_ocr(big_bytes)
    assert res_bomb.status == "invalid_image"


def test_ocr_unavailable_reported_explicitly(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name in {"easyocr", "pytesseract"}:
            raise ImportError(f"Simulated missing {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    res = ocr_engine.extract_image_ocr(_make_text_image_bytes("AVL Tree"))
    assert res.status == "unavailable"
    assert res.text == ""


def test_ocr_easyocr_low_confidence_flag_and_gpu_fallback(monkeypatch):
    class FakeReader:
        def __init__(self, fail_once=False):
            self.fail_once = fail_once

        def readtext(self, arr, detail=1, paragraph=False):
            if self.fail_once:
                raise RuntimeError("CUDA out of memory")
            return [([[0, 0], [100, 0], [100, 30], [0, 30]], "Blurred text", 0.35)]

    monkeypatch.setattr(ocr_engine, "_resolve_model_storage", lambda: (None, False))
    monkeypatch.setattr(ocr_engine, "_detect_gpu", lambda _dev=None: True)
    monkeypatch.setattr(
        ocr_engine,
        "_get_easyocr_reader",
        lambda langs, gpu, model_dir, dl: FakeReader(fail_once=gpu),
    )
    monkeypatch.setattr(ocr_engine.settings, "OCR_LOW_CONFIDENCE_THRESHOLD", 0.50)

    res = ocr_engine.extract_image_ocr(_make_text_image_bytes("Blurred text"))
    assert res.status == "ok"
    assert res.device == "cpu"
    assert res.backend == "easyocr"
    assert res.low_confidence is True
    assert res.avg_confidence == pytest.approx(0.35, abs=1e-4)


# ---------------------------------------------------------------------------
# 2. Document Parser tests (PDF, DOCX, Images, Filters, Limits)
# ---------------------------------------------------------------------------

def test_normal_native_pdf_does_not_trigger_ocr(tmp_path, monkeypatch):
    pdf_path = tmp_path / "native_only.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(30, 30, 560, 200),
            "Binary Search Tree supports search, insertion, and deletion in O(log n) average time.",
        )
        doc.save(str(pdf_path))

    called = False

    def fail_if_called(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("OCR should not run on native text PDF without embedded images")

    monkeypatch.setattr(ocr_engine, "extract_image_ocr", fail_if_called)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True)
    assert len(pages) == 1
    assert pages[0].extraction_source == "native"
    assert pages[0].ocr_used is False
    assert stats.ocr_used is False
    assert called is False


def test_parse_scanned_pdf_triggers_ocr_with_provenance(tmp_path, monkeypatch):
    pdf_path = _make_scanned_pdf(tmp_path / "scan_vi.pdf", "Cay nhi phan tim kiem BST")
    calls = []

    def fake_ocr(_bytes: bytes, **kwargs) -> OCRResult:
        calls.append(len(_bytes))
        return OCRResult(
            text="Cây nhị phân tìm kiếm (BST) có độ phức tạp tìm kiếm trung bình O(log n).",
            status="ok",
            avg_confidence=0.88,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=2,
        )

    monkeypatch.setattr(ocr_engine, "extract_image_ocr", fake_ocr)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True)
    assert len(pages) == 1
    assert pages[0].page == 1
    assert pages[0].file_type == "pdf"
    assert pages[0].extraction_source == "ocr"
    assert pages[0].ocr_used is True
    assert pages[0].ocr_avg_confidence == pytest.approx(0.88)
    assert stats.ocr_pages_processed == 1
    assert len(calls) == 1

    # Khi tắt OCR thì trang scan không có text
    assert parse_document(pdf_path, use_ocr=False) == []


def test_parse_hybrid_pdf_extracts_both_native_and_embedded_image(tmp_path, monkeypatch):
    pdf_path = _make_hybrid_pdf(
        tmp_path / "hybrid.pdf",
        "Merge Sort divides the array into two halves and sorts each half recursively.",
        "Time Complexity O(n log n)",
    )
    monkeypatch.setattr(
        document_parser,
        "extract_text_from_image",
        lambda _bytes, **kwargs: "Time Complexity O(n log n) auxiliary space O(n)",
    )

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, extract_embedded_images=True)
    assert len(pages) == 1
    assert pages[0].extraction_source == "hybrid_ocr"
    assert pages[0].ocr_used is True
    assert "Merge Sort divides the array" in pages[0].raw_text
    assert "[OCR Image]" in pages[0].raw_text
    assert "Time Complexity O(n log n)" in pages[0].raw_text
    assert stats.ocr_images_processed == 1

    pages_no_img = parse_document(pdf_path, use_ocr=True, extract_embedded_images=False)
    assert len(pages_no_img) == 1
    assert pages_no_img[0].extraction_source == "native"
    assert "[OCR Image]" not in pages_no_img[0].raw_text


def test_parse_pdf_skips_tiny_and_repeated_logo_images(tmp_path, monkeypatch):
    logo_bytes = _make_text_image_bytes("UNI LOGO", size=(200, 100))
    tiny_bytes = _make_text_image_bytes("x", size=(40, 30))

    pdf_path = tmp_path / "repeated_logo.pdf"
    with pymupdf.open() as doc:
        for i in range(6):
            page = doc.new_page(width=600, height=500)
            page.insert_textbox(
                pymupdf.Rect(30, 30, 560, 150),
                f"Page {i + 1}: Breadth First Search explores neighbors level by level using a queue.",
            )
            page.insert_image(pymupdf.Rect(30, 200, 230, 300), stream=logo_bytes)
            page.insert_image(pymupdf.Rect(30, 320, 70, 350), stream=tiny_bytes)
        doc.save(str(pdf_path))

    ocr_calls = 0

    def counting_ocr(_bytes: bytes, **kwargs) -> str:
        nonlocal ocr_calls
        ocr_calls += 1
        return "SHOULD NOT BE CALLED"

    monkeypatch.setattr(document_parser, "extract_text_from_image", counting_ocr)
    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, extract_embedded_images=True)
    assert len(pages) == 6
    assert ocr_calls == 0
    assert stats.ocr_images_skipped_filter >= 12


def test_parse_pdf_respects_max_ocr_pages_and_timeout(tmp_path, monkeypatch):
    pdf_path = _make_scanned_pdf(
        tmp_path / "five_scans.pdf",
        ["Page one BST", "Page two AVL", "Page three Heap", "Page four Graph", "Page five DP"],
    )
    monkeypatch.setattr(
        document_parser,
        "extract_text_from_image",
        lambda _bytes, **kwargs: "Scanned slide content with enough tokens for validation.",
    )
    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, max_ocr_pages=2)
    assert len(pages) == 2
    assert stats.ocr_pages_processed == 2
    assert stats.ocr_pages_skipped_limit == 3
    assert stats.ocr_partial is True
    assert any("giới hạn tối đa 2 trang" in w for w in stats.warnings)


def test_parse_pdf_checks_pixel_limit_before_get_pixmap(tmp_path, monkeypatch):
    """Đảm bảo kiểm tra kích thước render dự kiến TRƯỚC khi gọi page.get_pixmap()."""
    pdf_path = _make_scanned_pdf(tmp_path / "oversize_scan.pdf", "Oversize page scan")
    # Page size is 600x250 pt; at 150 DPI zoom=2.083 -> ~1250x521 = 651,250 px
    monkeypatch.setattr(document_parser.settings, "OCR_MAX_IMAGE_PIXELS", 100_000)

    get_pixmap_called = False

    def fail_if_pixmap_allocated(self, *args, **kwargs):
        nonlocal get_pixmap_called
        get_pixmap_called = True
        raise AssertionError("page.get_pixmap() must not be called when projected pixels exceed limit")

    monkeypatch.setattr(pymupdf.Page, "get_pixmap", fail_if_pixmap_allocated)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, ocr_dpi=150)
    assert get_pixmap_called is False
    assert pages == []
    assert stats.ocr_pages_processed == 0
    assert stats.ocr_pages_skipped_oversize == 1
    assert stats.ocr_partial is True
    assert any("pixel" in w.lower() for w in stats.warnings)


def test_parse_pdf_soft_deadline_stops_subsequent_pages(tmp_path, monkeypatch):
    """OCR_TIMEOUT_SECONDS hoạt động như soft deadline dừng các trang tiếp theo."""
    pdf_path = _make_scanned_pdf(
        tmp_path / "three_scans_timeout.pdf",
        ["Page 1 AVL", "Page 2 Heap", "Page 3 Graph"],
    )
    clock = [100.0]

    def fake_monotonic() -> float:
        return clock[0]

    def slow_ocr(_bytes: bytes, **kwargs) -> OCRResult:
        # Trang 1 chạy xong thì vượt soft deadline
        clock[0] += 10.0
        return OCRResult(
            text="Trang 1 về cây AVL và hệ số cân bằng có đủ từ hợp lệ.",
            status="ok",
            avg_confidence=0.90,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=2,
        )

    monkeypatch.setattr(document_parser.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(ocr_engine, "extract_image_ocr", slow_ocr)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, ocr_timeout_seconds=5.0)
    assert len(pages) == 1
    assert stats.ocr_pages_processed == 1
    assert stats.ocr_timed_out is True
    assert stats.ocr_partial is True
    assert any("giới hạn thời gian" in w for w in stats.warnings)


def test_parse_docx_preserves_table_and_image_order(tmp_path, monkeypatch):
    docx_path = tmp_path / "ordered_dsa.docx"
    img_path = tmp_path / "quicksort_diagram.png"
    img_path.write_bytes(_make_text_image_bytes("QuickSort Pivot Partition", size=(420, 140)))
    tiny_icon = tmp_path / "tiny.png"
    tiny_icon.write_bytes(_make_text_image_bytes("i", size=(30, 30)))

    doc = Document()
    doc.add_heading("Chương 1: Sắp xếp", level=1)
    doc.add_paragraph("Đoạn mở đầu về QuickSort và phân hoạch mảng.")
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Algorithm"
    table.rows[0].cells[1].text = "Average Complexity"
    table.rows[1].cells[0].text = "QuickSort"
    table.rows[1].cells[1].text = "O(n log n)"
    doc.add_paragraph("Đoạn kết luận sau bảng so sánh độ phức tạp.")
    p_img = doc.add_paragraph()
    p_img.add_run().add_picture(str(img_path), width=Inches(3.0))
    p_tiny = doc.add_paragraph()
    p_tiny.add_run().add_picture(str(tiny_icon), width=Inches(0.3))
    doc.save(str(docx_path))

    ocr_calls = 0

    def fake_ocr(_bytes: bytes, **kwargs) -> str:
        nonlocal ocr_calls
        ocr_calls += 1
        return "QuickSort Pivot Partition O(n log n) in-place"

    monkeypatch.setattr(document_parser, "extract_text_from_image", fake_ocr)

    pages, stats = parse_document_with_stats(docx_path, use_ocr=True, extract_embedded_images=True)
    assert len(pages) == 1
    raw = pages[0].raw_text
    assert pages[0].extraction_source == "hybrid_ocr"
    assert pages[0].ocr_used is True
    assert ocr_calls == 1  # tiny 30x30 icon skipped
    assert stats.ocr_images_skipped_filter >= 1
    # Verify TRUE document order: intro -> table -> conclusion -> embedded image
    idx_intro = raw.index("Đoạn mở đầu về QuickSort")
    idx_table = raw.index("Algorithm | Average Complexity")
    idx_after = raw.index("Đoạn kết luận sau bảng")
    idx_img = raw.index("[OCR Image]")
    assert idx_intro < idx_table < idx_after < idx_img


def test_parse_standalone_png_and_jpeg_and_reject_corrupt(tmp_path, monkeypatch):
    png_path = tmp_path / "slide.png"
    png_path.write_bytes(_make_text_image_bytes("Dijkstra Shortest Path", fmt="PNG"))
    jpg_path = tmp_path / "slide.jpg"
    jpg_path.write_bytes(_make_text_image_bytes("Bellman Ford Negative Edges", fmt="JPEG"))
    corrupt_path = tmp_path / "broken.png"
    corrupt_path.write_bytes(b"\x89PNG\r\n\x1a\ncorrupt-payload")

    monkeypatch.setattr(
        document_parser,
        "extract_text_from_image",
        lambda _bytes, **kwargs: "Dijkstra Shortest Path uses a priority queue for non-negative edge weights.",
    )

    png_pages = parse_document(png_path, use_ocr=True)
    assert len(png_pages) == 1
    assert png_pages[0].file_type == "image"
    assert png_pages[0].extraction_source == "ocr"
    assert png_pages[0].ocr_used is True

    jpg_pages = parse_document(jpg_path, use_ocr=True)
    assert len(jpg_pages) == 1
    assert jpg_pages[0].file_type == "image"

    with pytest.raises(ValueError):
        parse_document(corrupt_path, use_ocr=True)


# ---------------------------------------------------------------------------
# 3. Upload API, Workspace Isolation, Error Handling & Chat Citation tests
# ---------------------------------------------------------------------------

def _build_test_app(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from qdrant_client import QdrantClient

    from app.api.routes import chat, documents, upload
    from app.retrieval import indexing
    from app.retrieval.config import RetrievalConfig
    from app.retrieval.hybrid_search import RetrievalEngine

    monkeypatch.setattr(upload, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(indexing, "embedding_dimension", lambda *args, **kwargs: 2)
    monkeypatch.setattr(
        indexing,
        "embed_texts",
        lambda texts, *args, **kwargs: [[1.0, 0.0] for _ in texts],
    )

    client = QdrantClient(":memory:")
    config = RetrievalConfig(qdrant_mode="memory", batch_size=2)
    engine = RetrievalEngine(client=client, config=config, query_embedder=lambda _: [1.0, 0.0])
    app = FastAPI()
    app.state.retrieval_engine = engine
    app.include_router(upload.router)
    app.include_router(documents.router)
    app.include_router(chat.router)
    return app, engine, client


def test_upload_api_ocr_lifecycle_isolation_and_chat_citation(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    app, engine, client = _build_test_app(tmp_path, monkeypatch)
    monkeypatch.setattr(
        ocr_engine,
        "extract_image_ocr",
        lambda _bytes, **kwargs: OCRResult(
            text=(
                "Cây AVL là cây nhị phân tìm kiếm tự cân bằng với hệ số cân bằng "
                "tại mỗi nút nằm trong tập {-1, 0, 1}, đảm bảo tìm kiếm O(log n)."
            ),
            status="ok",
            avg_confidence=0.91,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=3,
        ),
    )

    scanned_pdf_bytes = _make_scanned_pdf(tmp_path / "avl_scan.pdf", "AVL Tree").read_bytes()
    png_bytes = _make_text_image_bytes("AVL Tree", fmt="PNG")
    jpg_bytes = _make_text_image_bytes("AVL Tree", fmt="JPEG")

    try:
        with TestClient(app) as api:
            # Upload scanned PDF, PNG, and JPEG into workspace A
            res_pdf = api.post(
                "/api/upload",
                files={"file": ("avl_scan.pdf", scanned_pdf_bytes)},
                data={"workspace_id": "ocr-ws-a", "corpus_id": "user-uploads"},
            )
            assert res_pdf.status_code == 200, res_pdf.text
            body_pdf = res_pdf.json()
            assert body_pdf["indexed_chunks"] >= 1
            assert body_pdf["ocr_audit"]["ocr_used"] is True

            res_png = api.post(
                "/api/upload",
                files={"file": ("avl_slide.png", png_bytes)},
                data={"workspace_id": "ocr-ws-a", "corpus_id": "user-uploads"},
            )
            assert res_png.status_code == 200, res_png.text
            png_doc_id = res_png.json()["document_id"]

            res_jpg = api.post(
                "/api/upload",
                files={"file": ("avl_photo.jpeg", jpg_bytes)},
                data={"workspace_id": "ocr-ws-a", "corpus_id": "user-uploads"},
            )
            assert res_jpg.status_code == 200, res_jpg.text

            # List documents reflects OCR flags
            listed_a = api.get("/api/documents", params={"workspace_id": "ocr-ws-a", "corpus_id": "user-uploads"})
            assert listed_a.status_code == 200
            by_name = {d["filename"]: d for d in listed_a.json()["documents"]}
            assert set(by_name.keys()) == {"avl_scan.pdf", "avl_slide.png", "avl_photo.jpeg"}
            assert by_name["avl_slide.png"]["ocr_used"] is True
            assert by_name["avl_slide.png"]["extraction_source"] == "ocr"

            # Workspace isolation: workspace B must see zero documents/hits from workspace A
            listed_b = api.get("/api/documents", params={"workspace_id": "ocr-ws-b", "corpus_id": "user-uploads"})
            assert listed_b.status_code == 200
            assert listed_b.json()["total"] == 0

            hits_b = engine.retrieve("AVL", "bm25", top_k=5, workspace_id="ocr-ws-b", corpus_id="user-uploads")
            assert hits_b == []

            # Chat retrieves and cites OCR content in workspace A (offline extractive fallback)
            from app.core.config import settings as core_settings

            monkeypatch.setattr(core_settings, "GROQ_API_KEY", None)
            monkeypatch.setattr(core_settings, "GROQ_API_KEY_CHAT", None)
            chat_res = api.post(
                "/api/chat",
                json={
                    "query": "Cây AVL có hệ số cân bằng như thế nào?",
                    "workspace_id": "ocr-ws-a",
                    "corpus_id": "user-uploads",
                    "method": "bm25",
                },
            )
            assert chat_res.status_code == 200, chat_res.text
            chat_data = chat_res.json()
            assert chat_data["citations"], "Chat must cite OCR evidence"
            assert chat_data["citations"][0]["filename"] in {"avl_scan.pdf", "avl_slide.png", "avl_photo.jpeg"}
            assert chat_data["citations"][0]["page"] == 1

            # Delete PNG document cleans up Qdrant chunks and physical file
            del_res = api.delete(
                f"/api/documents/{png_doc_id}",
                params={"workspace_id": "ocr-ws-a", "corpus_id": "user-uploads"},
            )
            assert del_res.status_code == 200
            assert del_res.json()["deleted_chunks"] >= 1
            assert len(del_res.json()["deleted_physical_files"]) == 1
    finally:
        client.close()


def test_upload_api_fails_honestly_on_corrupt_blank_and_ocr_unavailable(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    app, _, client = _build_test_app(tmp_path, monkeypatch)
    blank_png = _make_blank_image_bytes()
    scanned_pdf = _make_scanned_pdf(tmp_path / "scan_unavail.pdf", "Binary Heap").read_bytes()

    try:
        with TestClient(app) as api:
            # 1. Spoofed / corrupt PNG header -> HTTP 400
            bad_png = api.post(
                "/api/upload",
                files={"file": ("spoof.png", b"not-a-png-file")},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert bad_png.status_code == 400

            # 2. Blank image with zero text -> HTTP 400 (never silent success)
            monkeypatch.setattr(
                ocr_engine,
                "extract_image_ocr",
                lambda _bytes, **kwargs: OCRResult(text="", status="empty", backend="easyocr", device="cpu"),
            )
            empty_res = api.post(
                "/api/upload",
                files={"file": ("blank.png", blank_png)},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert empty_res.status_code == 400

            # 3. OCR backend unavailable -> HTTP 503 on both PNG and scanned PDF
            monkeypatch.setattr(
                ocr_engine,
                "extract_image_ocr",
                lambda _bytes, **kwargs: OCRResult(text="", status="unavailable", backend="none", device="none"),
            )
            unavail_png = api.post(
                "/api/upload",
                files={"file": ("slide.png", _make_text_image_bytes("Graph BFS"))},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert unavail_png.status_code == 503

            unavail_pdf = api.post(
                "/api/upload",
                files={"file": ("scan.pdf", scanned_pdf)},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert unavail_pdf.status_code == 503

            # 4. OCR engine runtime error -> HTTP 500 (distinct from 400 blank & 503 unavailable)
            monkeypatch.setattr(
                ocr_engine,
                "extract_image_ocr",
                lambda _bytes, **kwargs: OCRResult(text="", status="error", backend="easyocr", device="cpu"),
            )
            err_png = api.post(
                "/api/upload",
                files={"file": ("runtime_err.png", _make_text_image_bytes("Graph DFS"))},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert err_png.status_code == 500

            err_pdf = api.post(
                "/api/upload",
                files={"file": ("runtime_err.pdf", scanned_pdf)},
                data={"workspace_id": "ocr-err", "corpus_id": "user-uploads"},
            )
            assert err_pdf.status_code == 500
    finally:
        client.close()


def test_upload_api_persists_partial_ocr_warnings_in_documents_list(tmp_path, monkeypatch):
    """Cảnh báo OCR một phần phải được trả về khi upload và bảo toàn trong GET /api/documents."""
    from fastapi.testclient import TestClient

    app, _, client = _build_test_app(tmp_path, monkeypatch)
    monkeypatch.setattr(document_parser.settings, "OCR_MAX_PAGES", 1)
    monkeypatch.setattr(
        ocr_engine,
        "extract_image_ocr",
        lambda _bytes, **kwargs: OCRResult(
            text=(
                "Nội dung trang 1 về thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn "
                "trên đồ thị có trọng số không âm bằng hàng đợi ưu tiên min-heap với độ phức tạp O((V + E) log V)."
            ),
            status="ok",
            avg_confidence=0.92,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=2,
        ),
    )

    three_page_scan = _make_scanned_pdf(
        tmp_path / "partial_scan.pdf",
        ["Page 1 Dijkstra", "Page 2 Bellman-Ford", "Page 3 Floyd-Warshall"],
    ).read_bytes()

    try:
        with TestClient(app) as api:
            res = api.post(
                "/api/upload",
                files={"file": ("partial_scan.pdf", three_page_scan)},
                data={"workspace_id": "ocr-partial-ws", "corpus_id": "user-uploads"},
            )
            assert res.status_code == 200, res.text
            body = res.json()
            assert body["ocr_audit"]["ocr_used"] is True
            assert body["ocr_audit"]["ocr_partial"] is True
            assert body["ocr_audit"]["ocr_pages_skipped_limit"] == 2
            assert any("bỏ qua OCR cho 2 trang" in w for w in body["ocr_audit"]["warnings"])

            # Tải lại danh sách tài liệu -> trạng thái ocr_partial và ocr_warnings vẫn được bảo toàn
            listed = api.get(
                "/api/documents",
                params={"workspace_id": "ocr-partial-ws", "corpus_id": "user-uploads"},
            )
            assert listed.status_code == 200, listed.text
            docs = listed.json()["documents"]
            assert len(docs) == 1
            doc = docs[0]
            assert doc["filename"] == "partial_scan.pdf"
            assert doc["ocr_used"] is True
            assert doc["ocr_partial"] is True
            assert any("bỏ qua OCR cho 2 trang" in w for w in doc["ocr_warnings"])
    finally:
        client.close()


# ---------------------------------------------------------------------------
# State 9.1 — Two-Pass Priority, Smart Decorative Filter & Partial Replace
# ---------------------------------------------------------------------------

def test_state9_two_pass_prioritizes_scanned_pages_before_embedded_images(tmp_path, monkeypatch):
    """Pass 1 MUST OCR scanned pages across the whole PDF before Pass 2 spends budget on embedded images."""
    pdf_path = tmp_path / "priority_two_pass.pdf"
    diag1 = _make_text_image_bytes("Embedded Diagram One BFS", size=(500, 160))
    diag2 = _make_text_image_bytes("Embedded Diagram Two DFS", size=(500, 160))
    scan3 = _make_text_image_bytes("Scanned Page Three Dijkstra", size=(800, 220))

    with pymupdf.open() as doc:
        p1 = doc.new_page(width=600, height=500)
        p1.insert_textbox(pymupdf.Rect(30, 30, 560, 150), "Page 1 native text about Breadth First Search traversal with queues.")
        p1.insert_image(pymupdf.Rect(30, 180, 530, 340), stream=diag1)

        p2 = doc.new_page(width=600, height=500)
        p2.insert_textbox(pymupdf.Rect(30, 30, 560, 150), "Page 2 native text about Depth First Search recursion and stacks.")
        p2.insert_image(pymupdf.Rect(30, 180, 530, 340), stream=diag2)

        p3 = doc.new_page(width=600, height=250)
        p3.insert_image(pymupdf.Rect(20, 20, 580, 220), stream=scan3)
        doc.save(str(pdf_path))

    clock = [100.0]

    def fake_monotonic() -> float:
        return clock[0]

    def fake_ocr(_bytes: bytes, **kwargs) -> OCRResult:
        # First OCR call consumes entire soft deadline so only 1 OCR call can run
        clock[0] += 10.0
        return OCRResult(
            text="Scanned Page Three Dijkstra shortest path priority queue.",
            status="ok",
            avg_confidence=0.91,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=3,
        )

    monkeypatch.setattr(document_parser.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(ocr_engine, "extract_image_ocr", fake_ocr)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, ocr_timeout_seconds=5.0)
    # Page 3 (scanned) MUST have been OCR'd first!
    assert stats.ocr_pages_processed == 1
    assert stats.ocr_images_processed == 0
    assert stats.ocr_timed_out is True
    by_page = {p.page: p for p in pages}
    assert by_page[1].extraction_source == "native"
    assert by_page[2].extraction_source == "native"
    assert by_page[3].extraction_source == "ocr"
    assert "Dijkstra" in by_page[3].raw_text


def test_state9_filters_flat_blank_and_extreme_banner_images_while_preserving_diagrams(tmp_path, monkeypatch):
    """Flat solid backgrounds and >12:1 decorative strips are skipped while real diagram images are OCR'd."""
    pdf_path = tmp_path / "decorative_vs_diagram.pdf"
    flat_box = _make_blank_image_bytes(size=(400, 200))
    thin_banner = _make_text_image_bytes("Header line", size=(1300, 50))
    real_diagram = _make_text_image_bytes("AVL Left Right Rotation Diagram", size=(500, 160))

    with pymupdf.open() as doc:
        page = doc.new_page(width=600, height=700)
        page.insert_textbox(
            pymupdf.Rect(30, 30, 560, 140),
            "AVL Trees maintain height balance factor in {-1, 0, +1} at every node.",
        )
        page.insert_image(pymupdf.Rect(30, 160, 430, 360), stream=flat_box)
        page.insert_image(pymupdf.Rect(30, 380, 560, 405), stream=thin_banner)
        page.insert_image(pymupdf.Rect(30, 430, 530, 590), stream=real_diagram)
        doc.save(str(pdf_path))

    ocr_calls = 0

    def counting_ocr(_bytes: bytes, **kwargs) -> OCRResult:
        nonlocal ocr_calls
        ocr_calls += 1
        return OCRResult(
            text="AVL Left Right Rotation Diagram balance factor",
            status="ok",
            avg_confidence=0.90,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=3,
        )

    monkeypatch.setattr(ocr_engine, "extract_image_ocr", counting_ocr)

    pages, stats = parse_document_with_stats(pdf_path, use_ocr=True, extract_embedded_images=True)
    assert ocr_calls == 1
    assert stats.ocr_images_processed == 1
    assert stats.ocr_images_skipped_filter == 2
    assert stats.ocr_partial is False
    assert "[OCR Image]" in pages[0].raw_text
    assert "AVL Left Right Rotation Diagram" in pages[0].raw_text


def test_state9_replace_partial_ocr_document_removes_old_chunks_without_duplicates(tmp_path, monkeypatch):
    """Re-uploading a partial-OCR PDF replaces stale chunks cleanly with 0 duplicate chunks and clears ocr_partial."""
    from fastapi.testclient import TestClient

    app, engine, client = _build_test_app(tmp_path, monkeypatch)
    monkeypatch.setattr(document_parser.settings, "OCR_MAX_PAGES", 1)

    page_counter = [0]

    def fake_ocr(_bytes: bytes, **kwargs) -> OCRResult:
        page_counter[0] += 1
        return OCRResult(
            text=(
                f"Trang {page_counter[0]} về thuật toán tìm đường đi ngắn nhất Dijkstra và Bellman-Ford "
                f"trên đồ thị có trọng số với hàng đợi ưu tiên min-heap có độ phức tạp O((V + E) log V)."
            ),
            status="ok",
            avg_confidence=0.92,
            low_confidence=False,
            backend="easyocr",
            device="cpu",
            box_count=2,
        )

    monkeypatch.setattr(ocr_engine, "extract_image_ocr", fake_ocr)

    three_page_scan = _make_scanned_pdf(
        tmp_path / "graph_slides.pdf",
        ["Graph Page 1", "Graph Page 2", "Graph Page 3"],
    ).read_bytes()

    try:
        with TestClient(app) as api:
            # 1. First upload hits OCR_MAX_PAGES=1 -> partial (1 page indexed)
            r1 = api.post(
                "/api/upload",
                files={"file": ("graph_slides.pdf", three_page_scan)},
                data={"workspace_id": "ocr-replace-ws", "corpus_id": "user-uploads"},
            )
            assert r1.status_code == 200, r1.text
            b1 = r1.json()
            assert b1["ocr_audit"]["ocr_partial"] is True
            assert b1["ocr_audit"]["ocr_pages_processed"] == 1
            first_doc_id = b1["document_id"]

            # 2. Re-upload same filename after raising OCR_MAX_PAGES -> full 3 pages, replaced cleanly, 0 duplicate chunks
            monkeypatch.setattr(document_parser.settings, "OCR_MAX_PAGES", 10)
            r2 = api.post(
                "/api/upload",
                files={"file": ("graph_slides.pdf", three_page_scan)},
                data={"workspace_id": "ocr-replace-ws", "corpus_id": "user-uploads"},
            )
            assert r2.status_code == 200, r2.text
            b2 = r2.json()
            assert b2["replaced"] is True
            assert b2["ocr_audit"]["ocr_partial"] is False
            assert b2["ocr_audit"]["ocr_pages_processed"] == 3
            assert b2["document_id"] == first_doc_id

            # Verify /api/documents lists ONLY 1 document with updated non-partial state and no orphan chunks
            listed = api.get(
                "/api/documents",
                params={"workspace_id": "ocr-replace-ws", "corpus_id": "user-uploads"},
            )
            assert listed.status_code == 200, listed.text
            docs = listed.json()["documents"]
            assert len(docs) == 1
            assert docs[0]["document_id"] == b2["document_id"]
            assert docs[0]["page_count"] == 3
            assert docs[0]["ocr_partial"] is False
            assert docs[0]["ocr_warnings"] == []

            # Verify exact point count in Qdrant equals chunk_count (zero orphan chunks from prior partial upload)
            points, _ = client.scroll(collection_name=engine.config.collection, limit=100, with_payload=True)
            assert len(points) == docs[0]["chunk_count"]
            assert len(points) == 3
            assert all(pt.payload.get("document_id") == b2["document_id"] for pt in points)
    finally:
        client.close()
