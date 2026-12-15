"""A1: coordinate document processing (B1) and indexing (C1)."""
from __future__ import annotations

import logging
from hashlib import sha256
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, is_zipfile

from app.core.config import settings
from app.document_processing.chunker import chunk_text, chunk_text_token_aware
from app.document_processing.document_parser import IMAGE_EXTENSIONS, parse_document_with_stats
from app.document_processing.metadata import build_chunk
from app.document_processing.source_quality import inspect_passage_source_quality
from app.document_processing.text_cleaner import clean_pages_with_audit, is_valid_chunk_text
from app.retrieval.config import RetrievalConfig
from app.retrieval.indexing import build_index
from .debug_chunks import export_debug_chunks, remove_debug_document

logger = logging.getLogger("app.orchestration.ingestion_flow")


class InvalidDocumentError(ValueError):
    """The uploaded file cannot produce searchable text."""


class OCRUnavailableError(RuntimeError):
    """OCR was required to extract text from a scan/image, but no OCR backend is available."""


class OCREngineError(RuntimeError):
    """OCR engine encountered a runtime error and could not extract text."""


def upload_document_id(filename: str) -> str:
    return sha256(filename.encode("utf-8")).hexdigest()


def _embedding_token_counter(cfg: RetrievalConfig | None):
    """Return a token counter backed by the active embedding tokenizer (including special tokens)."""
    try:
        from app.retrieval.embeddings import _get_model
        active_cfg = cfg if cfg is not None else RetrievalConfig.from_env()
        model = _get_model(active_cfg.embedding_model, device=active_cfg.embedding_device)
        tokenizer = getattr(model, "tokenizer", None)
        if tokenizer is not None:
            def _count(text: str) -> int:
                return len(tokenizer.encode(text, add_special_tokens=True, truncation=False))
            return _count
    except Exception:
        logger.debug("Embedding tokenizer unavailable; falling back to subword estimator")
    return None


def process_and_index_document(
    file_path: str | Path,
    *,
    workspace_id: str,
    corpus_id: str,
    config: RetrievalConfig | None = None,
    client: Any | None = None,
    original_filename: str | None = None,
    upload_metadata: dict | None = None,
    legacy_document_ids: tuple[str, ...] = (),
    runtime_root: Path | None = None,
) -> dict[str, Any]:
    """
    Chuỗi xử lý Ingestion:
    File PDF/DOCX -> B1 (parse -> clean -> chunk -> build DocumentChunk) -> C1 (build_index Qdrant).
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File không tìm thấy: {file_path}")

    filename = original_filename or path.name
    document_id = upload_document_id(filename)
    suffix = path.suffix.lower()
    if suffix == ".docx" and not is_zipfile(path):
        raise InvalidDocumentError(f"Cannot read '{filename}' as DOCX.")
    if suffix == ".pdf":
        with path.open("rb") as head_stream:
            head = head_stream.read(1024)
        if b"%PDF-" not in head:
            raise InvalidDocumentError(f"Cannot read '{filename}' as PDF.")
    if suffix in IMAGE_EXTENSIONS:
        with path.open("rb") as head_stream:
            head = head_stream.read(16)
        if suffix == ".png" and not head.startswith(b"\x89PNG\r\n\x1a\n"):
            raise InvalidDocumentError(f"Cannot read '{filename}' as PNG image.")
        if suffix in {".jpg", ".jpeg"} and not head.startswith(b"\xff\xd8\xff"):
            raise InvalidDocumentError(f"Cannot read '{filename}' as JPEG image.")
    logger.info("Bắt đầu trích xuất văn bản từ tài liệu: %s", filename)
    try:
        pages, ocr_stats = parse_document_with_stats(path)
    except (RuntimeError, ValueError, BadZipFile, KeyError) as exc:
        raise InvalidDocumentError(f"Cannot read '{filename}' as PDF, DOCX, or image.") from exc
    if not pages:
        if ocr_stats.ocr_unavailable:
            raise OCRUnavailableError(
                f"OCR backend is unavailable; cannot extract text from '{filename}'."
            )
        if ocr_stats.ocr_error_count > 0:
            raise OCREngineError(
                f"OCR engine failed while processing '{filename}'."
            )
        if suffix in IMAGE_EXTENSIONS and not ocr_stats.ocr_enabled:
            raise InvalidDocumentError(f"OCR is disabled; cannot extract text from image '{filename}'.")
        raise InvalidDocumentError(f"No readable text in '{filename}'.")

    all_chunks = []
    chunk_idx = 0
    cfg = config or RetrievalConfig.from_env()
    use_token_aware = settings.CHUNKING_STRATEGY == "token_aware"
    token_counter = _embedding_token_counter(cfg) if use_token_aware else None

    # 1. Pipeline xử lý và làm sạch văn bản B1 (cross-page header/footer + audit stats; giữ nguyên Recursive 512/100)
    cleaned_pages, cleaning_stats = clean_pages_with_audit(pages)
    source_warning_count = 0
    for page in cleaned_pages:
        cleaned = page.raw_text
        if not cleaned:
            continue

        if use_token_aware:
            # Reserve 2 tokens for [CLS]/[SEP] when tokenizer doesn't already include them
            max_tok = settings.CHUNK_MAX_TOKENS if token_counter is not None else max(32, settings.CHUNK_MAX_TOKENS - 2)
            raw_chunks = chunk_text_token_aware(
                cleaned,
                max_tokens=max_tok,
                overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
                token_counter=token_counter,
            )
        else:
            raw_chunks = chunk_text(cleaned, chunk_size=512, chunk_overlap=100)
        chunk_min_words = 5 if (page.file_type == "image" or page.extraction_source == "ocr") else 15
        for ch in raw_chunks:
            text = ch["text"]
            if not is_valid_chunk_text(text, min_words=chunk_min_words):
                continue

            extra_meta = {
                "file_type": page.file_type,
                "extraction_source": page.extraction_source,
                "ocr_used": page.ocr_used,
                "ocr_low_confidence": page.ocr_low_confidence,
                "ocr_partial": ocr_stats.ocr_partial,
                **(upload_metadata or {}),
            }
            if ocr_stats.warnings:
                extra_meta["ocr_warnings"] = list(ocr_stats.warnings)
            if page.ocr_avg_confidence is not None:
                extra_meta["ocr_avg_confidence"] = page.ocr_avg_confidence
            if page.ocr_backend:
                extra_meta["ocr_backend"] = page.ocr_backend
            doc_chunk = build_chunk(
                filename=filename,
                page=page.page,
                text=text,
                chunk_index=chunk_idx,
                section=ch.get("section"),
                extra_metadata=extra_meta,
            )
            # The B1 stem slug alone can collide across distinct filenames.
            doc_chunk.document_id = document_id
            doc_chunk.chunk_id = sha256(
                f"{document_id}:{doc_chunk.chunk_id}".encode("ascii")
            ).hexdigest()
            # Non-destructive source-quality inspection (never alters original text)
            sq_warnings = inspect_passage_source_quality({
                "chunk_id": doc_chunk.chunk_id,
                "filename": filename,
                "page": page.page,
                "text": text,
            })
            if sq_warnings:
                source_warning_count += len(sq_warnings)
                doc_chunk.metadata["source_quality_warnings"] = [w.to_dict() for w in sq_warnings]
            all_chunks.append(doc_chunk)
            chunk_idx += 1

    if not all_chunks:
        raise InvalidDocumentError(f"No searchable text in '{filename}'.")

    logger.info("Đã tạo %d chunks cho '%s'. Bắt đầu lập chỉ mục vào Vector DB (C1)...", len(all_chunks), filename)

    # 2. Lập chỉ mục vào C1 (dùng chung client với RetrievalEngine để tránh khóa file Qdrant local)
    index_result = build_index(
        chunks=all_chunks,
        corpus_id=corpus_id,
        workspace_id=workspace_id,
        client=client,
        config=cfg,
        rebuild=False,
        replace_document_id=document_id,
        legacy_document_ids=legacy_document_ids,
    )

    runtime_root = runtime_root if runtime_root is not None else settings.SESSION_RUNTIME_DIR
    if settings.EXPORT_DEBUG_CHUNKS:
        try:
            export_debug_chunks(runtime_root, workspace_id, document_id, all_chunks)
        except Exception as exc:
            # Qdrant has already committed this revision. A debug failure cannot roll it back.
            logger.warning("Debug chunks export failed: %s", type(exc).__name__)
    else:
        remove_debug_document(runtime_root, workspace_id, document_id)
    for old_id in legacy_document_ids:
        if old_id != document_id:
            remove_debug_document(runtime_root, workspace_id, old_id)

    logger.info("Hoàn tất nạp '%s': %d chunks đã được lưu.", filename, index_result["indexed"])
    return {
        "filename": filename,
        "document_id": document_id,
        "total_chunks": len(all_chunks),
        "indexed_chunks": index_result["indexed"],
        "scope_count": index_result["scope_count"],
        "corpus_id": corpus_id,
        "workspace_id": workspace_id,
        "cleaning_audit": cleaning_stats.to_dict(),
        "ocr_audit": ocr_stats.to_dict(),
        "source_quality_warning_count": source_warning_count,
    }
