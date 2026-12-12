"""State 6.7.1: Account-scoped persistent study workspace service."""
from __future__ import annotations

from pathlib import Path
import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import LearningWorkspace

ACCOUNT_CORPUS = "account-study"
_ACCOUNT_WORKSPACE_RE = re.compile(r"acct-[0-9a-f]{32}\Z")


def account_workspace_id(user_id: UUID) -> str:
    """Deterministic, non-guessable workspace identifier derived solely from verified user UUID."""
    return f"acct-{user_id.hex}"


def is_account_workspace_id(workspace_id: str) -> bool:
    return bool(_ACCOUNT_WORKSPACE_RE.fullmatch(workspace_id or ""))


def account_upload_dir(runtime_root: Path, workspace_id: str) -> Path:
    """Isolated physical upload folder for authenticated workspaces (disjoint from guest `sessions/`)."""
    if not is_account_workspace_id(workspace_id):
        raise ValueError("Invalid account workspace identifier")
    base = runtime_root.resolve() / "accounts"
    directory = base / workspace_id / "uploads"
    if base.is_symlink() or (base / workspace_id).is_symlink():
        raise ValueError("Invalid account workspace directory")
    if directory.resolve().parent.parent != base:
        raise ValueError("Account upload directory escapes runtime root")
    return directory


def ensure_account_workspace(engine, user_id: UUID) -> LearningWorkspace:
    """Idempotently fetch or create the authenticated user's persistent LearningWorkspace."""
    ws_id = account_workspace_id(user_id)
    with Session(engine, expire_on_commit=False) as db:
        existing = db.scalar(select(LearningWorkspace).where(LearningWorkspace.user_id == user_id))
        if existing is not None:
            return existing
        record = LearningWorkspace(user_id=user_id, workspace_id=ws_id, corpus_id=ACCOUNT_CORPUS)
        db.add(record)
        try:
            db.commit()
            db.refresh(record)
            return record
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(LearningWorkspace).where(LearningWorkspace.user_id == user_id))
            if existing is None:
                raise
            return existing
