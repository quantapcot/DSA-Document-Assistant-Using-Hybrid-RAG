"""A2/A1: Document Management API — liệt kê và xóa tài liệu đã nạp trong workspace.

Endpoints:
  GET  /api/documents            — Danh sách tài liệu trong workspace/corpus.
  DELETE /api/documents/{doc_id} — Xóa tất cả chunks của một document_id khỏi Qdrant
                                   và file vật lý tương ứng trên ổ đĩa.
"""
from __future__ import annotations

import json
import logging
import os
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
import time

from fastapi import APIRouter, HTTPException, Query, Request

from app.api.routes.upload import get_upload_backend, physical_upload, resolve_upload_dir, validate_mutable_scope
from app.core.config import settings
from app.learning.workspaces import ACCOUNT_CORPUS, account_upload_dir
from app.orchestration.concept_inventory import invalidate_concept_cache
from app.orchestration.debug_chunks import remove_debug_document
from app.orchestration.study_sessions import SESSION_CORPUS, resolve_scope
from app.retrieval.indexing import document_filter, delete_document_from_index, scope_mutation_lock

logger = logging.getLogger("app.api.routes.documents")

router = APIRouter()
UPLOAD_DIR = settings.upload_dir
_ORPHAN_LOCK = Lock()


def _orphan_registry_path(runtime_root: Path) -> Path:
    return runtime_root.resolve() / "pending_cleanup.json"


def _atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with NamedTemporaryFile(
            dir=path.parent, prefix=".pending-cleanup-", suffix=".tmp",
            mode="w", encoding="utf-8", newline="\n", delete=False,
        ) as stream:
            tmp_path = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _load_orphan_entries(reg: Path) -> list[dict[str, str]] | None:
    """Load pending orphan records; returns None on corrupt JSON so caller never wipes records (C61)."""
    if not reg.exists():
        return []
    try:
        loaded = json.loads(reg.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("Orphan cleanup registry unreadable/corrupt; preserving existing file without overwriting")
        return None
    if not isinstance(loaded, list):
        return None
    normalized: list[dict[str, str]] = []
    for item in loaded:
        if isinstance(item, str):
            normalized.append({"path": item})
        elif isinstance(item, dict) and isinstance(item.get("path"), str):
            normalized.append({k: str(v) for k, v in item.items() if v is not None})
    return normalized


def _record_orphan_file(
    runtime_root: Path,
    file_path: Path,
    *,
    workspace_id: str | None = None,
    corpus_id: str | None = None,
    document_id: str | None = None,
    revision: str | None = None,
) -> None:
    """Record a physical file that could not be unlinked after Qdrant deletion (C59/C61)."""
    reg = _orphan_registry_path(runtime_root)
    with _ORPHAN_LOCK:
        existing = _load_orphan_entries(reg)
        if existing is None:
            # Corrupt registry: back it up rather than silently losing pending records
            backup = reg.with_suffix(".corrupt.json")
            try:
                os.replace(reg, backup)
            except OSError:
                return
            existing = []
        target = str(file_path.resolve())
        if not any(entry.get("path") == target for entry in existing):
            rec: dict[str, str] = {"path": target}
            if workspace_id:
                rec["workspace_id"] = workspace_id
            if corpus_id:
                rec["corpus_id"] = corpus_id
            if document_id:
                rec["document_id"] = document_id
            if revision:
                rec["revision"] = revision
            existing.append(rec)
        _atomic_write_json(reg, existing)


def retry_orphan_cleanup(
    runtime_root: Path,
    allowed_root: Path,
    *,
    workspace_id: str | None = None,
    corpus_id: str | None = None,
    active_paths: set[Path] | None = None,
) -> dict[str, list[str]]:
    """Retry removing recorded orphan files under `allowed_root`, preserving records for other workspaces (C61)."""
    reg = _orphan_registry_path(runtime_root)
    resolved_allowed = allowed_root.resolve()
    resolved_active = {p.resolve() for p in (active_paths or set())}
    removed: list[str] = []
    remaining: list[dict[str, str]] = []
    preserved_other_scope: list[str] = []
    with _ORPHAN_LOCK:
        entries = _load_orphan_entries(reg)
        if entries is None:
            return {"removed": [], "remaining": [], "preserved_other_scope": []}
        if not entries:
            return {"removed": [], "remaining": [], "preserved_other_scope": []}
        for entry in entries:
            raw = entry["path"]
            cand = Path(raw)
            # Preserve records belonging to a different workspace/corpus untouched
            if workspace_id and entry.get("workspace_id") and entry["workspace_id"] != workspace_id:
                remaining.append(entry)
                preserved_other_scope.append(cand.name)
                continue
            if corpus_id and entry.get("corpus_id") and entry["corpus_id"] != corpus_id:
                remaining.append(entry)
                preserved_other_scope.append(cand.name)
                continue
            try:
                resolved = cand.resolve()
                if not resolved.is_relative_to(resolved_allowed):
                    # Preserve out-of-scope record rather than silently dropping it
                    remaining.append(entry)
                    preserved_other_scope.append(cand.name)
                    continue
                if resolved in resolved_active:
                    # Never unlink a file currently referenced by an active revision
                    continue
                resolved.unlink()
                removed.append(resolved.name)
            except FileNotFoundError:
                removed.append(cand.name)
            except OSError:
                remaining.append(entry)
        if remaining:
            _atomic_write_json(reg, remaining)
        else:
            reg.unlink(missing_ok=True)
    return {
        "removed": removed,
        "remaining": [Path(e["path"]).name for e in remaining],
        "preserved_other_scope": preserved_other_scope,
    }


# ---------------------------------------------------------------------------
# GET /api/documents
# ---------------------------------------------------------------------------

@router.get("/api/documents", tags=["Document Management"])
def list_documents(
    request: Request,
    workspace_id: str | None = Query(None, description="Workspace legacy"),
    corpus_id: str | None = Query(None, description="Corpus legacy"),
):
    """Trả về danh sách tài liệu đã lập chỉ mục trong workspace/corpus chỉ định.

    Dữ liệu được đọc trực tiếp từ payload của Qdrant (không cần CSDL phụ).
    Mỗi document được tổng hợp từ các chunks có cùng ``document_id``.
    """
    workspace_id, corpus_id = resolve_scope(request, workspace_id, corpus_id)
    client, config = get_upload_backend(request)

    if not client.collection_exists(config.collection):
        return {"documents": [], "total": 0, "workspace_id": workspace_id, "corpus_id": corpus_id}

    # Scroll toàn bộ payload của scope này
    from app.retrieval.vector_store import scope_filter
    scope = scope_filter(corpus_id, workspace_id)

    docs: dict[str, dict] = defaultdict(lambda: {
        "document_id": "",
        "filename": "",
        "chunk_count": 0,
        "pages": set(),
        "file_type": "unknown",
        "size_kb": None,
        "uploaded_at": None,
        "document_sha256": None,
        "embedding_model": None,
        "source_quality_warning_count": 0,
        "ocr_used": False,
        "ocr_low_confidence": False,
        "ocr_partial": False,
        "ocr_warnings": [],
        "extraction_sources": set(),
    })

    offset = None
    while True:
        points, offset = client.scroll(
            config.collection,
            scroll_filter=scope,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for p in points:
            payload = p.payload or {}
            doc_id = payload.get("document_id", "")
            if not doc_id:
                continue
            d = docs[doc_id]
            d["document_id"] = doc_id
            d["filename"] = payload.get("filename", "")
            d["chunk_count"] += 1
            meta = payload.get("metadata") or {}
            d["size_kb"] = meta.get("size_kb")
            d["uploaded_at"] = meta.get("uploaded_at")
            if meta.get("document_sha256"):
                d["document_sha256"] = meta.get("document_sha256")
            if payload.get("embedding_model"):
                d["embedding_model"] = payload.get("embedding_model")
            sq_list = meta.get("source_quality_warnings")
            if isinstance(sq_list, list):
                d["source_quality_warning_count"] += len(sq_list)
            if meta.get("ocr_used"):
                d["ocr_used"] = True
            if meta.get("ocr_low_confidence"):
                d["ocr_low_confidence"] = True
            if meta.get("ocr_partial"):
                d["ocr_partial"] = True
            raw_ocr_warnings = meta.get("ocr_warnings")
            if isinstance(raw_ocr_warnings, list):
                for warn in raw_ocr_warnings:
                    if isinstance(warn, str) and warn and warn not in d["ocr_warnings"]:
                        d["ocr_warnings"].append(warn)
            src = meta.get("extraction_source")
            if isinstance(src, str) and src:
                d["extraction_sources"].add(src)
            page = payload.get("page")
            if page:
                d["pages"].add(page)
            if not d["file_type"] or d["file_type"] == "unknown":
                d["file_type"] = meta.get("file_type", payload.get("file_type", "unknown"))
        if offset is None:
            break

    # Serialize để trả JSON
    result = []
    for d in docs.values():
        sources = d["extraction_sources"]
        if "hybrid_ocr" in sources or ({"native", "ocr"} <= sources):
            extraction_source = "hybrid_ocr"
        elif "ocr" in sources:
            extraction_source = "ocr"
        else:
            extraction_source = "native"
        result.append({
            "document_id": d["document_id"],
            "filename": d["filename"],
            "chunk_count": d["chunk_count"],
            "page_count": len(d["pages"]),
            "file_type": d["file_type"],
            "size_kb": d["size_kb"],
            "uploaded_at": d["uploaded_at"],
            "document_sha256": d["document_sha256"],
            "embedding_model": d["embedding_model"],
            "source_quality_warning_count": d["source_quality_warning_count"],
            "ocr_used": d["ocr_used"],
            "ocr_low_confidence": d["ocr_low_confidence"],
            "ocr_partial": d["ocr_partial"],
            "ocr_warnings": d["ocr_warnings"],
            "extraction_source": extraction_source,
        })

    result.sort(key=lambda x: x["filename"])
    return {
        "documents": result,
        "total": len(result),
        "workspace_id": workspace_id,
        "corpus_id": corpus_id,
    }


# ---------------------------------------------------------------------------
# DELETE /api/documents/{document_id}
# ---------------------------------------------------------------------------

@router.delete("/api/documents/{document_id}", tags=["Document Management"])
def delete_document(
    document_id: str,
    request: Request,
    workspace_id: str | None = Query(None),
    corpus_id: str | None = Query(None),
):
    """Xóa tất cả chunks của ``document_id`` khỏi Qdrant và file vật lý tương ứng.

    Sau khi xóa thành công, BM25 cache của scope được invalidate tự động.
    """
    if not document_id or not document_id.strip() or any(ord(c) < 32 for c in document_id):
        raise HTTPException(status_code=400, detail="Invalid document_id.")
    workspace_id, corpus_id = resolve_scope(request, workspace_id, corpus_id)
    validate_mutable_scope(corpus_id, workspace_id)
    client, config = get_upload_backend(request)
    selector = document_filter(document_id, corpus_id, workspace_id)
    with scope_mutation_lock(config.collection, corpus_id, workspace_id):
        root = resolve_upload_dir(UPLOAD_DIR)
        runtime_root = Path(settings.SESSION_RUNTIME_DIR)
        if corpus_id == SESSION_CORPUS:
            registry = request.app.state.study_sessions
            registry.ensure_active(workspace_id)
            root = registry.directory(workspace_id) / "uploads"
            runtime_root = registry.root
        elif corpus_id == ACCOUNT_CORPUS:
            root = account_upload_dir(runtime_root, workspace_id)
        points = []
        if client.collection_exists(config.collection):
            points, _ = client.scroll(
                config.collection, scroll_filter=selector, limit=1,
                with_payload=True, with_vectors=False,
            )
        if not points:
            raise HTTPException(status_code=404, detail="Document not found in this scope.")
        payload = points[0].payload or {}
        path = physical_upload(root, corpus_id, workspace_id, payload)
        deleted_chunks = delete_document_from_index(
            document_id, corpus_id=corpus_id, workspace_id=workspace_id,
            client=client, config=config,
        )
        invalidate_concept_cache(workspace_id, corpus_id)
        from app.orchestration.conversation_context import conversation_context_store
        conversation_context_store.invalidate_scope(workspace_id, corpus_id)
        remove_debug_document(runtime_root, workspace_id, document_id)
        deleted_files = []
        pending_cleanup = []
        if path is not None:
            for attempt in range(2):
                try:
                    path.unlink()
                    deleted_files.append(path.name)
                    break
                except FileNotFoundError:
                    break
                except OSError:
                    if attempt == 0:
                        time.sleep(0.02)
                    else:
                        logger.warning("Could not remove upload %s; queued for controlled orphan cleanup", path.name)
                        _record_orphan_file(
                            runtime_root,
                            path,
                            workspace_id=workspace_id,
                            corpus_id=corpus_id,
                            document_id=document_id,
                            revision=(payload.get("metadata") or {}).get("upload_revision"),
                        )
                        pending_cleanup.append(path.name)
        retry_orphan_cleanup(runtime_root, root, workspace_id=workspace_id, corpus_id=corpus_id)
    filename = payload.get("filename", "")
    return {
        "status": "deleted_with_pending_file_cleanup" if pending_cleanup else "deleted",
        "document_id": document_id,
        "filename": filename,
        "workspace_id": workspace_id,
        "corpus_id": corpus_id,
        "deleted_chunks": deleted_chunks,
        "deleted_physical_files": deleted_files,
        "pending_file_cleanup": pending_cleanup,
        "message": f"Deleted '{filename}'.",
    }
