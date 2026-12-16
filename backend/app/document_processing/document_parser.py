"""B1 / State 8.1: document_parser — PDF/DOCX/PNG/JPG → list[PageText] với OCR có kiểm soát.

Kế thừa nền tảng OCR từ PR #14 (DanhHocCode) và hoàn thiện:
- Native-first extraction bằng PyMuPDF và python-docx; chỉ gọi OCR khi thực sự cần.
- Giữ nguyên thứ tự tài liệu cho bảng biểu và ảnh nhúng trong DOCX (duyệt XML body).
- Lọc icon nhỏ, logo/watermark lặp lại và ảnh trùng lặp cho cả PDF lẫn DOCX.
- Áp dụng ngân sách tài nguyên: OCR_MAX_PAGES, OCR_MAX_IMAGES, OCR_TIMEOUT_SECONDS.
- Bảo toàn provenance (page, file_type, extraction_source, ocr_avg_confidence, ocr_low_confidence).
- Không âm thầm che giấu lỗi khi ảnh hỏng hoặc OCR backend không khả dụng.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import io
import logging
import math
from pathlib import Path
import re
import time
from typing import Any

from PIL import Image, ImageStat

from app.core.config import settings
from app.document_processing import ocr_engine
from app.document_processing.ocr_engine import OCRResult

logger = logging.getLogger("app.document_processing.document_parser")

# Hỗ trợ trực tiếp các định dạng ảnh phổ biến theo State 8.1
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg"})
_ALLOWED_PIL_FORMATS: frozenset[str] = frozenset({"PNG", "JPEG"})
_MIN_EMBEDDED_IMAGE_AREA = 8_000
_MAX_EMBEDDED_IMAGE_ASPECT_RATIO = 12.0
_MIN_EMBEDDED_IMAGE_STDDEV = 6.0
_OCR_WORD_RE = re.compile(r"[A-Za-zÀ-ỹ0-9]{2,}")

# Export alias để tương thích với các test monkeypatch `document_parser.extract_text_from_image`
extract_text_from_image = ocr_engine.extract_text_from_image


# ---------------------------------------------------------------------------
# Data structures trung gian
# ---------------------------------------------------------------------------

@dataclass
class PageText:
    """Văn bản thô của một trang/section kèm thông tin nguồn trích xuất."""

    page: int                          # 1-indexed
    raw_text: str                      # chưa làm sạch
    file_type: str                     # "pdf" | "docx" | "image"
    extraction_source: str = "native"  # "native" | "ocr" | "hybrid_ocr"
    ocr_used: bool = False
    ocr_avg_confidence: float | None = None
    ocr_low_confidence: bool = False
    ocr_backend: str | None = None
    ocr_notes: tuple[str, ...] = ()


@dataclass
class OCRParseStats:
    """Audit statistics cho quá trình OCR của một tài liệu."""

    ocr_enabled: bool = True
    ocr_used: bool = False
    ocr_backend: str | None = None
    ocr_device: str | None = None
    ocr_pages_processed: int = 0
    ocr_pages_skipped_limit: int = 0
    ocr_pages_skipped_oversize: int = 0
    ocr_images_processed: int = 0
    ocr_images_skipped_filter: int = 0
    ocr_images_skipped_duplicate: int = 0
    ocr_images_skipped_limit: int = 0
    ocr_error_count: int = 0
    ocr_timed_out: bool = False
    ocr_unavailable: bool = False
    ocr_partial: bool = False
    ocr_low_confidence_pages: int = 0
    ocr_avg_confidence: float | None = None
    ocr_duration_ms: float = 0.0
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class _OCRBudget:
    """Enforces per-document OCR page, embedded-image, and soft wall-clock budgets.

    Note: ``timeout_seconds`` is a **soft deadline** checked before starting each
    OCR page/image call; it stops subsequent OCR work rather than forcibly
    preempting an in-flight EasyOCR inference call.
    """

    def __init__(self, *, max_pages: int, max_images: int, timeout_seconds: float):
        self.max_pages = max_pages
        self.max_images = max_images
        self.deadline = time.monotonic() + timeout_seconds
        self.started_at = time.monotonic()
        self.confidences: list[float] = []

    def timed_out(self) -> bool:
        return time.monotonic() >= self.deadline

    def record_confidence(self, conf: float | None) -> None:
        if conf is not None:
            self.confidences.append(conf)

    def finalize(self, stats: OCRParseStats) -> None:
        if (
            stats.ocr_used
            or stats.ocr_pages_processed
            or stats.ocr_images_processed
            or stats.ocr_error_count
            or stats.ocr_pages_skipped_oversize
        ):
            stats.ocr_duration_ms = round((time.monotonic() - self.started_at) * 1000.0, 2)
        if self.confidences:
            stats.ocr_avg_confidence = round(sum(self.confidences) / len(self.confidences), 4)
        stats.ocr_partial = bool(
            stats.ocr_pages_skipped_limit > 0
            or stats.ocr_pages_skipped_oversize > 0
            or stats.ocr_images_skipped_limit > 0
            or stats.ocr_timed_out
            or stats.ocr_unavailable
            or stats.ocr_error_count > 0
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_meaningful_ocr(text: str, min_chars: int = 15, min_words: int = 3) -> bool:
    cleaned = text.strip()
    if len(cleaned) < min_chars:
        return False
    return len(_OCR_WORD_RE.findall(cleaned)) >= min_words


def _run_ocr_call(image_bytes: bytes) -> OCRResult:
    """Invoke OCR respecting monkeypatches on either extract_text_from_image or extract_image_ocr."""
    if extract_text_from_image is not ocr_engine.extract_text_from_image:
        txt = str(extract_text_from_image(image_bytes) or "").strip()
        return OCRResult(
            text=txt,
            status="ok" if txt else "empty",
            avg_confidence=0.85 if txt else None,
            low_confidence=False,
            backend="mock",
            device="cpu",
            box_count=1 if txt else 0,
        )
    return ocr_engine.extract_image_ocr(image_bytes)


def _append_unique_warning(stats: OCRParseStats, message: str) -> None:
    if message and message not in stats.warnings:
        stats.warnings.append(message)


def _record_result_stats(result: OCRResult, stats: OCRParseStats, budget: _OCRBudget) -> None:
    if result.status == "unavailable":
        stats.ocr_unavailable = True
        _append_unique_warning(stats, "OCR backend hiện không khả dụng trên máy chủ.")
    elif result.status == "error":
        stats.ocr_error_count += 1
        _append_unique_warning(stats, "OCR engine gặp lỗi trong quá trình xử lý một phần tài liệu.")
    if result.backend and result.backend != "none" and not stats.ocr_backend:
        stats.ocr_backend = result.backend
    if result.device and result.device != "none" and not stats.ocr_device:
        stats.ocr_device = result.device
    if result.status == "ok":
        stats.ocr_used = True
        budget.record_confidence(result.avg_confidence)


def _ocr_bytes_cached(
    image_bytes: bytes,
    cache: dict[str, OCRResult],
    stats: OCRParseStats,
    budget: _OCRBudget,
    *,
    skipped_limit_digests: set[str] | None = None,
) -> OCRResult | None:
    digest = hashlib.sha1(image_bytes).hexdigest()
    if digest in cache:
        stats.ocr_images_skipped_duplicate += 1
        return cache[digest]
    if budget.timed_out():
        if not stats.ocr_timed_out:
            stats.ocr_timed_out = True
            _append_unique_warning(stats, "OCR đã dừng sớm do đạt giới hạn thời gian xử lý tài liệu.")
        return None
    if stats.ocr_images_processed >= budget.max_images:
        if skipped_limit_digests is not None:
            if digest in skipped_limit_digests:
                stats.ocr_images_skipped_duplicate += 1
                return None
            skipped_limit_digests.add(digest)
        stats.ocr_images_skipped_limit += 1
        return None

    result = _run_ocr_call(image_bytes)
    stats.ocr_images_processed += 1
    _record_result_stats(result, stats, budget)
    cache[digest] = result
    return result


def _inspect_image_dimensions(image_bytes: bytes) -> tuple[int, int] | None:
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            return img.size
    except Exception:
        return None


def _passes_embedded_image_size(width: int, height: int) -> bool:
    if width < settings.OCR_MIN_IMAGE_WIDTH or height < settings.OCR_MIN_IMAGE_HEIGHT:
        return False
    if (width * height) < _MIN_EMBEDDED_IMAGE_AREA:
        return False
    aspect = max(width / float(max(height, 1)), height / float(max(width, 1)))
    return aspect <= _MAX_EMBEDDED_IMAGE_ASPECT_RATIO


def _is_informative_embedded_image_bytes(image_bytes: bytes) -> bool:
    """Reject flat/solid decorative shapes, blank slide masks, and extreme banners (<0.5ms).

    Preserves diagrams, charts, tables, and code screenshots that contain readable text.
    """
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            w, h = img.size
            if not _passes_embedded_image_size(w, h):
                return False
            if w * h > settings.OCR_MAX_IMAGE_PIXELS:
                return False
            gray = img.convert("L")
            if max(w, h) > 256:
                gray.thumbnail((256, 256), Image.Resampling.BILINEAR)
            stddev = float(ImageStat.Stat(gray).stddev[0])
            return stddev >= _MIN_EMBEDDED_IMAGE_STDDEV
    except Exception:
        return False


# ---------------------------------------------------------------------------
# PDF Parser (PyMuPDF native-first + bounded OCR)
# ---------------------------------------------------------------------------

def _count_xref_pages(doc: Any) -> dict[int, int]:
    """Đếm số trang mỗi image xref xuất hiện để lọc logo/watermark lặp lại."""
    counts: dict[int, int] = {}
    for page in doc:
        seen_on_page = {img[0] for img in page.get_images(full=False)}
        for xref in seen_on_page:
            counts[xref] = counts.get(xref, 0) + 1
    return counts


def _extract_pdf_embedded_images_ocr(
    doc: Any,
    page: Any,
    xref_page_counts: dict[int, int],
    image_ocr_cache: dict[str, OCRResult],
    stats: OCRParseStats,
    budget: _OCRBudget,
    *,
    filtered_xrefs: set[int] | None = None,
    skipped_limit_digests: set[str] | None = None,
) -> tuple[list[str], list[float], bool]:
    """Trích xuất và OCR các ảnh có ý nghĩa nằm trong một trang PDF."""
    num_pages = len(doc)
    repeat_threshold = max(3, min(8, int(num_pages * 0.25))) if num_pages >= 5 else num_pages + 1

    seen_xrefs: set[int] = set()
    extracted_texts: list[str] = []
    confidences: list[float] = []
    any_low_conf = False

    for img_info in page.get_images(full=True):
        xref = img_info[0]
        width = img_info[2] if len(img_info) > 2 else 0
        height = img_info[3] if len(img_info) > 3 else 0

        if xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)

        if filtered_xrefs is not None and xref in filtered_xrefs:
            stats.ocr_images_skipped_filter += 1
            continue
        if not _passes_embedded_image_size(width, height):
            if filtered_xrefs is not None:
                filtered_xrefs.add(xref)
            stats.ocr_images_skipped_filter += 1
            continue
        if xref_page_counts.get(xref, 0) >= repeat_threshold:
            if filtered_xrefs is not None:
                filtered_xrefs.add(xref)
            stats.ocr_images_skipped_filter += 1
            continue

        try:
            extracted = doc.extract_image(xref)
        except Exception as exc:
            logger.debug("Could not extract PDF image xref=%s: %s", xref, exc)
            continue

        img_bytes = extracted.get("image") if extracted else None
        if not img_bytes:
            continue

        if not _is_informative_embedded_image_bytes(img_bytes):
            if filtered_xrefs is not None:
                filtered_xrefs.add(xref)
            stats.ocr_images_skipped_filter += 1
            continue

        result = _ocr_bytes_cached(
            img_bytes,
            image_ocr_cache,
            stats,
            budget,
            skipped_limit_digests=skipped_limit_digests,
        )
        if result is None:
            continue
        if result.status == "ok" and _is_meaningful_ocr(result.text):
            extracted_texts.append(result.text.strip())
            if result.avg_confidence is not None:
                confidences.append(result.avg_confidence)
            if result.low_confidence:
                any_low_conf = True

    return extracted_texts, confidences, any_low_conf


def _parse_pdf(
    file_path: Path,
    *,
    use_ocr: bool,
    extract_embedded_images: bool,
    ocr_dpi: int,
    min_page_text_chars: int,
    stats: OCRParseStats,
    budget: _OCRBudget,
) -> list[PageText]:
    """Two-pass priority PDF parser:
    Pass 1: Extract ALL native text and OCR scanned/low-text pages across the entire PDF first.
    Pass 2: Spend remaining image/time budget on filtered, deduplicated embedded images.
    """
    try:
        import pymupdf
    except ImportError as exc:
        raise ImportError("Cài đặt PyMuPDF: pip install pymupdf") from exc

    image_ocr_cache: dict[str, OCRResult] = {}
    filtered_xrefs: set[int] = set()
    skipped_limit_digests: set[str] = set()

    with pymupdf.open(str(file_path)) as doc:
        xref_page_counts = _count_xref_pages(doc) if (use_ocr and extract_embedded_images) else {}
        zoom = ocr_dpi / 72.0
        matrix = pymupdf.Matrix(zoom, zoom)

        # Intermediate per-page state preserving exact 1..N page ordering
        page_states: list[dict[str, Any]] = []
        embedded_candidate_indices: list[int] = []

        # --- PASS 1: Native text + Scanned full-page OCR across ALL pages ---
        for i, page in enumerate(doc):
            native_text = page.get_text("text").strip()
            page_images = page.get_images(full=True) if use_ocr else []
            has_visual_content = bool(page_images) or (use_ocr and bool(page.get_drawings()))

            final_text = native_text
            extraction_source = "native"
            page_ocr_used = False
            page_conf: float | None = None
            page_low_conf = False
            page_notes: list[str] = []

            if use_ocr and len(native_text) < min_page_text_chars and has_visual_content:
                # Trang scan hoặc trang ảnh ít text chọn được — ưu tiên OCR trước ảnh nhúng
                rect = page.rect
                projected_w = max(1, int(math.ceil(float(rect.width) * zoom)))
                projected_h = max(1, int(math.ceil(float(rect.height) * zoom)))
                projected_pixels = projected_w * projected_h

                if budget.timed_out():
                    if not stats.ocr_timed_out:
                        stats.ocr_timed_out = True
                        _append_unique_warning(stats, "OCR đã dừng sớm do đạt giới hạn thời gian xử lý tài liệu.")
                    page_notes.append("ocr_timeout_skipped")
                elif projected_pixels > settings.OCR_MAX_IMAGE_PIXELS:
                    stats.ocr_pages_skipped_oversize += 1
                    logger.warning(
                        "Skipping full-page OCR on %s page %d: projected pixmap %dx%d (%d px) exceeds limit %d",
                        file_path.name,
                        i + 1,
                        projected_w,
                        projected_h,
                        projected_pixels,
                        settings.OCR_MAX_IMAGE_PIXELS,
                    )
                    page_notes.append("ocr_oversize_skipped")
                elif stats.ocr_pages_processed >= budget.max_pages:
                    stats.ocr_pages_skipped_limit += 1
                    page_notes.append("ocr_page_limit_skipped")
                else:
                    try:
                        pix = page.get_pixmap(matrix=matrix, alpha=False)
                        result = _run_ocr_call(pix.tobytes("png"))
                        stats.ocr_pages_processed += 1
                        _record_result_stats(result, stats, budget)
                    except Exception as exc:
                        logger.warning("Full-page OCR failed on %s page %d: %s", file_path.name, i + 1, exc)
                        result = OCRResult(text="", status="error")
                        stats.ocr_pages_processed += 1
                        _record_result_stats(result, stats, budget)

                    if result.status == "ok" and result.text.strip():
                        ocr_txt = result.text.strip()
                        final_text = ocr_txt if len(native_text) < 10 else f"{native_text}\n\n[OCR Page]\n{ocr_txt}"
                        extraction_source = "ocr" if len(native_text) < 10 else "hybrid_ocr"
                        page_ocr_used = True
                        page_conf = result.avg_confidence
                        page_low_conf = result.low_confidence
                        if page_low_conf:
                            stats.ocr_low_confidence_pages += 1
                            page_notes.append("ocr_low_confidence")
            elif use_ocr and extract_embedded_images and page_images:
                # Hàng đợi Pass 2 cho ảnh nhúng trên trang đã có native text
                embedded_candidate_indices.append(i)

            page_states.append(
                {
                    "page": i + 1,
                    "native_text": native_text,
                    "final_text": final_text,
                    "extraction_source": extraction_source,
                    "ocr_used": page_ocr_used,
                    "ocr_avg_confidence": page_conf,
                    "ocr_low_confidence": page_low_conf,
                    "ocr_notes": page_notes,
                }
            )

        # --- PASS 2: Embedded image OCR using remaining image & wall-clock budget ---
        for idx in embedded_candidate_indices:
            page = doc[idx]
            st = page_states[idx]
            embedded_ocr, confs, any_low = _extract_pdf_embedded_images_ocr(
                doc,
                page,
                xref_page_counts,
                image_ocr_cache,
                stats,
                budget,
                filtered_xrefs=filtered_xrefs,
                skipped_limit_digests=skipped_limit_digests,
            )
            if embedded_ocr:
                joined = "\n\n".join(embedded_ocr)
                native_text = st["native_text"]
                st["final_text"] = f"{native_text}\n\n[OCR Image]\n{joined}" if native_text else joined
                st["extraction_source"] = "hybrid_ocr" if native_text else "ocr"
                st["ocr_used"] = True
                st["ocr_avg_confidence"] = round(sum(confs) / len(confs), 4) if confs else None
                st["ocr_low_confidence"] = any_low
                if any_low:
                    stats.ocr_low_confidence_pages += 1
                    st["ocr_notes"].append("ocr_low_confidence")

        pages: list[PageText] = []
        for st in page_states:
            if st["final_text"].strip():
                pages.append(
                    PageText(
                        page=st["page"],
                        raw_text=st["final_text"],
                        file_type="pdf",
                        extraction_source=st["extraction_source"],
                        ocr_used=st["ocr_used"],
                        ocr_avg_confidence=st["ocr_avg_confidence"],
                        ocr_low_confidence=st["ocr_low_confidence"],
                        ocr_backend=stats.ocr_backend if st["ocr_used"] else None,
                        ocr_notes=tuple(st["ocr_notes"]),
                    )
                )

    if stats.ocr_pages_skipped_limit > 0:
        _append_unique_warning(
            stats,
            f"Đã bỏ qua OCR cho {stats.ocr_pages_skipped_limit} trang do vượt giới hạn tối đa {budget.max_pages} trang OCR/tài liệu.",
        )
    if stats.ocr_pages_skipped_oversize > 0:
        _append_unique_warning(
            stats,
            f"Đã bỏ qua OCR cho {stats.ocr_pages_skipped_oversize} trang do kích thước render dự kiến vượt giới hạn {settings.OCR_MAX_IMAGE_PIXELS:,} pixel.",
        )
    if stats.ocr_images_skipped_limit > 0:
        _append_unique_warning(
            stats,
            f"Đã bỏ qua OCR cho {stats.ocr_images_skipped_limit} ảnh nhúng do vượt giới hạn tối đa {budget.max_images} ảnh/tài liệu.",
        )
    return pages


# ---------------------------------------------------------------------------
# DOCX Parser (python-docx — giữ đúng thứ tự paragraph/table/image)
# ---------------------------------------------------------------------------

def _iter_docx_body_blocks(doc: Any):
    """Yield Paragraph and Table objects in exact document body XML order."""
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    body = doc.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            yield "paragraph", Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield "table", Table(child, doc)


def _count_docx_image_digests(doc: Any) -> dict[str, int]:
    """Đếm số lần mỗi ảnh xuất hiện trong body DOCX để lọc logo lặp nhiều lần."""
    counts: dict[str, int] = {}
    r_ids = doc.element.body.xpath(".//*[local-name()='blip']/@*[local-name()='embed']")
    for r_id in r_ids:
        part = doc.part.related_parts.get(r_id)
        blob = getattr(part, "blob", None) if part is not None else None
        if not blob:
            continue
        digest = hashlib.sha1(blob).hexdigest()
        counts[digest] = counts.get(digest, 0) + 1
    return counts


def _extract_docx_element_images_ocr(
    doc: Any,
    element: Any,
    *,
    seen_digests: set[str],
    digest_counts: dict[str, int],
    repeat_threshold: int,
    image_ocr_cache: dict[str, OCRResult],
    stats: OCRParseStats,
    budget: _OCRBudget,
) -> tuple[list[str], list[float], bool]:
    """Trích xuất và OCR các ảnh nhúng trong một XML element (paragraph hoặc table)."""
    r_ids = element.xpath(".//*[local-name()='blip']/@*[local-name()='embed']")
    texts: list[str] = []
    confs: list[float] = []
    any_low = False

    for r_id in r_ids:
        part = doc.part.related_parts.get(r_id)
        if part is None:
            continue
        blob = getattr(part, "blob", None)
        if not blob:
            continue
        digest = hashlib.sha1(blob).hexdigest()
        if digest in seen_digests:
            stats.ocr_images_skipped_duplicate += 1
            continue
        seen_digests.add(digest)

        if digest_counts.get(digest, 0) >= repeat_threshold:
            stats.ocr_images_skipped_filter += 1
            continue
        if not _is_informative_embedded_image_bytes(blob):
            stats.ocr_images_skipped_filter += 1
            continue

        result = _ocr_bytes_cached(blob, image_ocr_cache, stats, budget)
        if result is None:
            continue
        if result.status == "ok" and _is_meaningful_ocr(result.text):
            texts.append(result.text.strip())
            if result.avg_confidence is not None:
                confs.append(result.avg_confidence)
            if result.low_confidence:
                any_low = True

    return texts, confs, any_low


def _format_docx_table(table: Any) -> str:
    """Chuyển đổi bảng DOCX thành văn bản Markdown/pipe gọn, khử ô gộp trùng liên tiếp."""
    table_rows: list[str] = []
    for row in table.rows:
        cells: list[str] = []
        last_tc = None
        for cell in row.cells:
            if cell._tc is last_tc:
                continue
            last_tc = cell._tc
            cells.append(" ".join(cell.text.split()))
        if any(cells):
            table_rows.append(" | ".join(cells))
    return "\n".join(table_rows)


def _parse_docx(
    file_path: Path,
    *,
    use_ocr: bool,
    extract_embedded_images: bool,
    stats: OCRParseStats,
    budget: _OCRBudget,
) -> list[PageText]:
    """Trích xuất DOCX theo đúng thứ tự nội dung: paragraph, bảng biểu, ảnh nhúng."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError("Cài đặt python-docx: pip install python-docx") from exc

    doc = Document(str(file_path))

    pages: list[PageText] = []
    current_lines: list[str] = []
    current_page = 1
    page_has_native = False
    page_has_ocr = False
    page_confs: list[float] = []
    page_low_conf = False

    seen_digests: set[str] = set()
    image_ocr_cache: dict[str, OCRResult] = {}
    digest_counts = _count_docx_image_digests(doc) if (use_ocr and extract_embedded_images) else {}
    repeat_threshold = 3

    def _flush_page() -> None:
        nonlocal current_lines, current_page, page_has_native, page_has_ocr, page_confs, page_low_conf
        if not current_lines:
            return
        if page_has_ocr and page_has_native:
            source = "hybrid_ocr"
        elif page_has_ocr:
            source = "ocr"
        else:
            source = "native"
        avg_conf = round(sum(page_confs) / len(page_confs), 4) if page_confs else None
        notes = ("ocr_low_confidence",) if page_low_conf else ()
        if page_low_conf:
            stats.ocr_low_confidence_pages += 1
        pages.append(
            PageText(
                page=current_page,
                raw_text="\n".join(current_lines),
                file_type="docx",
                extraction_source=source,
                ocr_used=page_has_ocr,
                ocr_avg_confidence=avg_conf,
                ocr_low_confidence=page_low_conf,
                ocr_backend=stats.ocr_backend if page_has_ocr else None,
                ocr_notes=notes,
            )
        )
        current_lines = []
        current_page += 1
        page_has_native = False
        page_has_ocr = False
        page_confs = []
        page_low_conf = False

    for kind, block in _iter_docx_body_blocks(doc):
        if kind == "paragraph":
            text = block.text.strip()
            style_name = getattr(getattr(block, "style", None), "name", "") or ""
            if text and style_name.startswith("Heading 1") and current_lines:
                _flush_page()

            if text:
                current_lines.append(text)
                page_has_native = True

            if use_ocr and extract_embedded_images:
                img_texts, confs, any_low = _extract_docx_element_images_ocr(
                    doc,
                    block._element,
                    seen_digests=seen_digests,
                    digest_counts=digest_counts,
                    repeat_threshold=repeat_threshold,
                    image_ocr_cache=image_ocr_cache,
                    stats=stats,
                    budget=budget,
                )
                for ocr_txt in img_texts:
                    current_lines.append(f"[OCR Image]\n{ocr_txt}")
                    page_has_ocr = True
                page_confs.extend(confs)
                page_low_conf = page_low_conf or any_low

        elif kind == "table":
            table_txt = _format_docx_table(block)
            if table_txt:
                current_lines.append(table_txt)
                page_has_native = True
            if use_ocr and extract_embedded_images:
                img_texts, confs, any_low = _extract_docx_element_images_ocr(
                    doc,
                    block._element,
                    seen_digests=seen_digests,
                    digest_counts=digest_counts,
                    repeat_threshold=repeat_threshold,
                    image_ocr_cache=image_ocr_cache,
                    stats=stats,
                    budget=budget,
                )
                for ocr_txt in img_texts:
                    current_lines.append(f"[OCR Image]\n{ocr_txt}")
                    page_has_ocr = True
                page_confs.extend(confs)
                page_low_conf = page_low_conf or any_low

    # Kiểm tra các ảnh còn lại trong relationships (ví dụ nằm trong DrawingML/textbox)
    if use_ocr and extract_embedded_images:
        for rel in doc.part.rels.values():
            target = getattr(rel, "target_part", None)
            content_type = getattr(target, "content_type", "")
            if not content_type.startswith("image/"):
                continue
            blob = getattr(target, "blob", None)
            if not blob:
                continue
            digest = hashlib.sha1(blob).hexdigest()
            if digest in seen_digests:
                continue
            seen_digests.add(digest)
            if digest_counts.get(digest, 0) >= repeat_threshold:
                stats.ocr_images_skipped_filter += 1
                continue
            if not _is_informative_embedded_image_bytes(blob):
                stats.ocr_images_skipped_filter += 1
                continue
            result = _ocr_bytes_cached(blob, image_ocr_cache, stats, budget)
            if result is not None and result.status == "ok" and _is_meaningful_ocr(result.text):
                current_lines.append(f"[OCR Image]\n{result.text.strip()}")
                page_has_ocr = True
                if result.avg_confidence is not None:
                    page_confs.append(result.avg_confidence)
                page_low_conf = page_low_conf or result.low_confidence

    _flush_page()

    if stats.ocr_images_skipped_limit > 0:
        stats.warnings.append(
            f"Đã bỏ qua OCR cho {stats.ocr_images_skipped_limit} ảnh nhúng do vượt giới hạn tối đa {budget.max_images} ảnh/tài liệu."
        )
    return pages


# ---------------------------------------------------------------------------
# Standalone Image Parser (PNG / JPG / JPEG)
# ---------------------------------------------------------------------------

def _validate_standalone_image_bytes(raw_bytes: bytes, filename: str) -> None:
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in _ALLOWED_PIL_FORMATS:
                raise ValueError(f"Ảnh '{filename}' không đúng định dạng PNG/JPEG hợp lệ.")
            w, h = img.size
            if w <= 0 or h <= 0:
                raise ValueError(f"Kích thước ảnh '{filename}' không hợp lệ.")
            if w * h > settings.OCR_MAX_IMAGE_PIXELS:
                raise ValueError(
                    f"Ảnh '{filename}' vượt quá giới hạn độ phân giải cho phép ({settings.OCR_MAX_IMAGE_PIXELS} pixels)."
                )
            img.verify()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Không thể đọc tệp ảnh '{filename}' (tệp bị hỏng hoặc sai định dạng).") from exc


def _parse_image(
    file_path: Path,
    *,
    use_ocr: bool,
    stats: OCRParseStats,
    budget: _OCRBudget,
) -> list[PageText]:
    raw_bytes = file_path.read_bytes()
    _validate_standalone_image_bytes(raw_bytes, file_path.name)

    if not use_ocr:
        stats.warnings.append("OCR đang tắt nên không thể trích xuất văn bản từ tệp ảnh.")
        return []

    result = _run_ocr_call(raw_bytes)
    stats.ocr_images_processed += 1
    _record_result_stats(result, stats, budget)

    if result.status == "unavailable":
        _append_unique_warning(stats, "OCR backend hiện không khả dụng trên máy chủ.")
        return []
    if result.status == "invalid_image":
        raise ValueError(f"Không thể đọc tệp ảnh '{file_path.name}'.")
    if result.status == "error":
        _append_unique_warning(stats, "OCR engine gặp lỗi khi xử lý tệp ảnh.")
        return []

    text = result.text.strip()
    if not text:
        return []

    notes = ("ocr_low_confidence",) if result.low_confidence else ()
    if result.low_confidence:
        stats.ocr_low_confidence_pages += 1
        stats.warnings.append("Độ tin cậy OCR thấp; vui lòng kiểm tra lại kết quả nhận diện.")

    return [
        PageText(
            page=1,
            raw_text=text,
            file_type="image",
            extraction_source="ocr",
            ocr_used=True,
            ocr_avg_confidence=result.avg_confidence,
            ocr_low_confidence=result.low_confidence,
            ocr_backend=result.backend if result.backend != "none" else stats.ocr_backend,
            ocr_notes=notes,
        )
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_document_with_stats(
    file_path: str | Path,
    *,
    use_ocr: bool | None = None,
    extract_embedded_images: bool | None = None,
    ocr_dpi: int | None = None,
    min_page_text_chars: int | None = None,
    max_ocr_pages: int | None = None,
    max_ocr_images: int | None = None,
    ocr_timeout_seconds: float | None = None,
) -> tuple[list[PageText], OCRParseStats]:
    """Parse PDF/DOCX/PNG/JPG and return ``(pages, ocr_stats)``."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File không tìm thấy: {file_path}")

    ocr_enabled = settings.OCR_ENABLED if use_ocr is None else use_ocr
    embedded_enabled = (
        settings.OCR_EXTRACT_EMBEDDED_IMAGES
        if extract_embedded_images is None
        else extract_embedded_images
    )
    dpi = settings.OCR_DPI if ocr_dpi is None else ocr_dpi
    min_chars = settings.OCR_MIN_PAGE_TEXT_CHARS if min_page_text_chars is None else min_page_text_chars
    stats = OCRParseStats(ocr_enabled=ocr_enabled)
    budget = _OCRBudget(
        max_pages=settings.OCR_MAX_PAGES if max_ocr_pages is None else max_ocr_pages,
        max_images=settings.OCR_MAX_IMAGES if max_ocr_images is None else max_ocr_images,
        timeout_seconds=settings.OCR_TIMEOUT_SECONDS if ocr_timeout_seconds is None else ocr_timeout_seconds,
    )

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        pages = _parse_pdf(
            path,
            use_ocr=ocr_enabled,
            extract_embedded_images=embedded_enabled,
            ocr_dpi=dpi,
            min_page_text_chars=min_chars,
            stats=stats,
            budget=budget,
        )
    elif suffix in (".docx", ".doc"):
        pages = _parse_docx(
            path,
            use_ocr=ocr_enabled,
            extract_embedded_images=embedded_enabled,
            stats=stats,
            budget=budget,
        )
    elif suffix in IMAGE_EXTENSIONS:
        pages = _parse_image(path, use_ocr=ocr_enabled, stats=stats, budget=budget)
    else:
        raise ValueError(
            f"Định dạng không hỗ trợ: {suffix}. Chỉ hỗ trợ .pdf, .docx và ảnh ({', '.join(sorted(IMAGE_EXTENSIONS))})"
        )

    budget.finalize(stats)
    return pages, stats


def parse_document(
    file_path: str | Path,
    *,
    use_ocr: bool | None = None,
    extract_embedded_images: bool | None = None,
    ocr_dpi: int | None = None,
    min_page_text_chars: int | None = None,
    max_ocr_pages: int | None = None,
    max_ocr_images: int | None = None,
    ocr_timeout_seconds: float | None = None,
) -> list[PageText]:
    """Backward-compatible entry point returning ``list[PageText]``."""
    pages, _ = parse_document_with_stats(
        file_path,
        use_ocr=use_ocr,
        extract_embedded_images=extract_embedded_images,
        ocr_dpi=ocr_dpi,
        min_page_text_chars=min_page_text_chars,
        max_ocr_pages=max_ocr_pages,
        max_ocr_images=max_ocr_images,
        ocr_timeout_seconds=ocr_timeout_seconds,
    )
    return pages
