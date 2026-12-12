"""A2/A1: Document Management API — liệt kê và xóa tài liệu đã nạp trong workspace.

Endpoints:
  GET  /api/documents            — Danh sách tài liệu trong workspace/corpus.
  DELETE /api/documents/{doc_id} — Xóa tất cả chunks của một document_id khỏi Qdrant
                                   và file vật lý tương ứng trên ổ đĩa.
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from pathlib import Path
from threading import Lock
import time

from fastapi import APIRouter, HTTPException, Query, Request

from app.api.routes.upload import get_upload_backend, physical_upload, resolve_upload_dir, validate_mutable_scope
from app.core.config import settings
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


def _record_orphan_file(runtime_root: Path, file_path: Path) -> None:
    """Record a physical file that could not be unlinked after Qdrant deletion for controlled recovery (C59)."""
    reg = _orphan_registry_path(runtime_root)
    with _ORPHAN_LOCK:
        reg.parent.mkdir(parents=True, exist_ok=True)
        existing: list[str] = []
        if reg.exists():
            try:
                loaded = json.loads(reg.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    existing = [str(p) for p in loaded if isinstance(p, str)]
            except (OSError, ValueError):
                existing = []
        target = str(file_path.resolve())
        if target not in existing:
            existing.append(target)
        reg.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


def retry_orphan_cleanup(runtime_root: Path, allowed_root: Path) -> dict[str, list[str]]:
    """Retry removing previously recorded orphan upload files strictly contained under `allowed_root` (C59)."""
    reg = _orphan_registry_path(runtime_root)
    resolved_allowed = allowed_root.resolve()
    removed: list[str] = []
    remaining: list[str] = []
    with _ORPHAN_LOCK:
        if not reg.exists():
            return {"removed": [], "remaining": []}
        try:
            entries = json.loads(reg.read_text(encoding="utf-8"))
            if not isinstance(entries, list):
                entries = []
        except (OSError, ValueError):
            entries = []
        for raw in entries:
            if not isinstance(raw, str):
                continue
            cand = Path(raw)
            try:
                resolved = cand.resolve()
                if not resolved.is_relative_to(resolved_allowed):
                    continue
                resolved.unlink()
                removed.append(resolved.name)
            except FileNotFoundError:
                removed.append(cand.name)
            except OSError:
                remaining.append(raw)
        if remaining:
            reg.write_text(json.dumps(remaining, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            reg.unlink(missing_ok=True)
    return {"removed": removed, "remaining": [Path(p).name for p in remaining]}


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
                        _record_orphan_file(runtime_root, path)
                        pending_cleanup.append(path.name)
        retry_orphan_cleanup(runtime_root, root)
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
