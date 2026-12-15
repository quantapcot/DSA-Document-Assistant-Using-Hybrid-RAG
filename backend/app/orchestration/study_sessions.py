"""Persistent leases for anonymous, isolated study workspaces."""
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import logging
import re
import secrets
import shutil
import sqlite3
import time
from uuid import uuid4

from fastapi import HTTPException

from app.core.config import settings
from app.learning.workspaces import ACCOUNT_CORPUS, account_workspace_id
from qdrant_client import models

from app.retrieval.hybrid_search import invalidate_all_bm25_caches
from app.retrieval.indexing import scope_mutation_lock
from app.retrieval.vector_store import scope_filter
from .debug_chunks import remove_debug_workspace

SESSION_CORPUS = "study-sessions"
_WORKSPACE = re.compile(r"session-[0-9a-f]{32}\Z")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
_JWT_SHAPE = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\Z")
logger = logging.getLogger(__name__)


def _denied():
    return HTTPException(401, {
        "code": "invalid_session", "message": "Phiên học không hợp lệ hoặc đã hết hạn.",
    }, headers={"WWW-Authenticate": "Bearer"})


class SessionRegistry:
    def __init__(self, runtime_root, ttl_seconds, *, clock=time.time):
        self.root = Path(runtime_root)
        self.ttl_seconds = ttl_seconds
        self.clock = clock

    @contextmanager
    def database(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.root / "study_sessions.sqlite3")) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS study_sessions (
                    workspace TEXT PRIMARY KEY,
                    token_hash TEXT NOT NULL UNIQUE,
                    expires REAL NOT NULL,
                    deleting INTEGER NOT NULL DEFAULT 0
                )
            """)
            yield connection

    def create(self):
        workspace = f"session-{uuid4().hex}"
        token = secrets.token_urlsafe(32)
        expires = self.clock() + self.ttl_seconds
        with self.database() as db:
            db.execute("INSERT INTO study_sessions (workspace, token_hash, expires) VALUES (?, ?, ?)",
                       (workspace, sha256(token.encode("ascii")).hexdigest(), expires))
        return {"token": token, "workspace_id": workspace, "corpus_id": SESSION_CORPUS, "expires_at": expires}

    def authenticate(self, token):
        if not _TOKEN.fullmatch(token):
            raise _denied()
        with self.database() as db:
            row = db.execute(
                "SELECT workspace FROM study_sessions WHERE token_hash = ? AND expires > ? AND deleting = 0",
                (sha256(token.encode("ascii")).hexdigest(), self.clock()),
            ).fetchone()
        if row is None or not _WORKSPACE.fullmatch(row[0]):
            raise _denied()
        return row[0]

    def ensure_active(self, workspace):
        with self.database() as db:
            row = db.execute("SELECT 1 FROM study_sessions WHERE workspace = ? AND expires > ? AND deleting = 0",
                             (workspace, self.clock())).fetchone()
        if row is None:
            raise _denied()

    def mark_deleted(self, workspace):
        with self.database() as db:
            db.execute("UPDATE study_sessions SET deleting = 1 WHERE workspace = ?", (workspace,))

    def pending_cleanup(self):
        with self.database() as db:
            db.execute("UPDATE study_sessions SET deleting = 1 WHERE expires <= ?", (self.clock(),))
            return [row[0] for row in db.execute("SELECT workspace FROM study_sessions WHERE deleting = 1")]

    def directory(self, workspace):
        if not _WORKSPACE.fullmatch(workspace):
            raise ValueError("Invalid session workspace")
        base = self.root.resolve() / "sessions"
        directory = base / workspace
        if base.is_symlink() or directory.is_symlink() or directory.resolve().parent != base:
            raise ValueError("Invalid session directory")
        return directory

    def purge(self, workspace, engine):
        directory = self.directory(workspace)
        client, collection = engine.client, engine.config.collection
        with scope_mutation_lock(collection, SESSION_CORPUS, workspace):
            with self.database() as db:
                if not db.execute("SELECT 1 FROM study_sessions WHERE workspace = ? AND deleting = 1",
                                  (workspace,)).fetchone():
                    return
            if client.collection_exists(collection):
                client.delete(
                    collection_name=collection,
                    points_selector=models.FilterSelector(filter=scope_filter(SESSION_CORPUS, workspace)),
                    wait=True,
                )
            invalidate_all_bm25_caches(collection, SESSION_CORPUS, workspace)
            from .concept_inventory import invalidate_concept_cache
            invalidate_concept_cache(workspace, SESSION_CORPUS)
            from .conversation_context import conversation_context_store
            conversation_context_store.invalidate_scope(workspace, SESSION_CORPUS)
            remove_debug_workspace(self.root, workspace)
            if directory.exists():
                shutil.rmtree(directory)
            with self.database() as db:
                db.execute("DELETE FROM study_sessions WHERE workspace = ? AND deleting = 1", (workspace,))

    def cleanup(self, engine):
        for workspace in self.pending_cleanup():
            try:
                self.purge(workspace, engine)
            except Exception as exc:
                logger.warning("Session cleanup will retry error=%s", type(exc).__name__)


def resolve_scope(request, workspace=None, corpus=None, *, require_session=False):
    """Use bearer identity for session scopes and preserve the legacy scope API."""
    workspaces = [str(value).strip() for value in (workspace, request.headers.get("X-Workspace-Id"))
                  if value is not None]
    corpora = [str(value).strip() for value in (corpus, request.headers.get("X-Corpus-Id")) if value is not None]
    auth_headers = request.headers.getlist("Authorization")
    study_headers = request.headers.getlist("X-Study-Session-Token")
    scope_mode = (request.headers.get("X-Workspace-Scope") or "").strip().casefold()
    if len(auth_headers) > 1 or len(study_headers) > 1:
        raise _denied()
    auth = next(iter(auth_headers), None)
    study_token = next(iter(study_headers), None)
    account_opt_in = (
        study_token is None
        and (scope_mode == "account" or ACCOUNT_CORPUS in corpora)
    )
    if auth is not None:
        scheme, _, bearer = auth.partition(" ")
        if scheme.casefold() != "bearer":
            raise _denied()
        if account_opt_in and _JWT_SHAPE.fullmatch(bearer):
            auth_service = getattr(request.app.state, "auth_service", None)
            if auth_service is None:
                raise HTTPException(503, "Dịch vụ xác thực hiện chưa sẵn sàng.")
            try:
                identity = auth_service.access.decode(bearer)
                principal = auth_service.principal(identity)
            except Exception:
                raise _denied() from None
            actual = account_workspace_id(principal.user.id)
            if any(value != actual for value in workspaces) or any(value != ACCOUNT_CORPUS for value in corpora):
                raise HTTPException(403, "Yêu cầu không thuộc không gian học tập của tài khoản hiện tại.")
            return actual, ACCOUNT_CORPUS
        if study_token is None:
            study_token = bearer
        elif bearer != study_token and not _JWT_SHAPE.fullmatch(bearer):
            raise _denied()
        # An account JWT can accompany an explicit Study token. Only the Study token grants scope.
    elif account_opt_in:
        raise _denied()
    if study_token is not None:
        actual = request.app.state.study_sessions.authenticate(study_token)
        if any(value != actual for value in workspaces) or any(value != SESSION_CORPUS for value in corpora):
            raise HTTPException(403, "Yêu cầu không thuộc phiên học hiện tại.")
        return actual, SESSION_CORPUS
    # Legacy workspaces have no ownership token. They are for local development
    # and historical evaluation only, never for public deployments.
    if settings.ENV.strip().casefold() not in {"development", "test"}:
        raise _denied()
    if require_session or any(
        value.casefold().startswith(("session-", "acct-")) for value in workspaces
    ) or any(
        value.casefold() in {SESSION_CORPUS, ACCOUNT_CORPUS} for value in corpora
    ):
        raise _denied()
    if "" in workspaces or "" in corpora:
        raise HTTPException(400, "Workspace và corpus không được để trống.")
    return next(iter(workspaces), "default-workspace"), next(iter(corpora), "user-uploads")
