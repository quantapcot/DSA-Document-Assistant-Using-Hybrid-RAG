"""State 6.7.1: Account-scoped study workspace unit & integration tests (0 live LLM calls)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.api.routes import documents, learning, upload
from app.auth.dependencies import get_current_user
from app.auth.models import AccountStatus, Role, User
from app.auth.service import Principal
from app.learning.models import LearningWorkspace
from app.learning.schema import upgrade_learning_schema
from app.learning.workspaces import (
    ACCOUNT_CORPUS,
    account_upload_dir,
    account_workspace_id,
    ensure_account_workspace,
    is_account_workspace_id,
)
from app.orchestration.study_sessions import SESSION_CORPUS, SessionRegistry, resolve_scope


class _FakeAccessTokens:
    def __init__(self, mapping: dict[str, UUID]):
        self._mapping = mapping

    def decode(self, token: str):
        if token not in self._mapping:
            raise ValueError("revoked or unknown token")
        return SimpleNamespace(user_id=self._mapping[token])


class _FakeAuthService:
    def __init__(self, engine, users: dict[UUID, User], tokens: dict[str, UUID]):
        self.engine = engine
        self._users = users
        self.access = _FakeAccessTokens(tokens)

    def principal(self, identity):
        user = self._users[identity.user_id]
        return Principal(identity=identity, user=user)


def _make_sqlite_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE auth_users (id CHAR(32) PRIMARY KEY, email VARCHAR(254) UNIQUE NOT NULL)"
        )
    upgrade_learning_schema(engine)
    return engine


def _seed_user(engine, email: str) -> User:
    user = User(
        id=uuid4(),
        email=email.lower(),
        password_hash="not-a-real-hash",
        role=Role.USER,
        status=AccountStatus.ACTIVE,
        verified_at=datetime.now(timezone.utc),
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO auth_users (id, email) VALUES (?, ?)",
            (user.id.hex, user.email),
        )
    return user


def _make_jwt_like(tag: str) -> str:
    return f"eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiJ{tag}In0.sig{tag}"


class _FakeQdrantClient:
    def __init__(self):
        self.deleted_filters = []
        self.points = []

    def collection_exists(self, _name: str) -> bool:
        return True

    def delete(self, collection_name: str, points_selector, wait: bool = True):
        self.deleted_filters.append((collection_name, points_selector))


class _FakeRetrievalEngine:
    def __init__(self):
        self.client = _FakeQdrantClient()
        self.config = SimpleNamespace(collection="test_collection")


def test_account_workspace_id_format_and_persistence():
    engine = _make_sqlite_engine()
    user = _seed_user(engine, "alice@example.com")

    ws_id = account_workspace_id(user.id)
    assert ws_id.startswith("acct-")
    assert len(ws_id) == 5 + 32
    assert is_account_workspace_id(ws_id)
    assert not is_account_workspace_id("session-1234567890abcdef")

    first = ensure_account_workspace(engine, user.id)
    second = ensure_account_workspace(engine, user.id)
    assert first.workspace_id == ws_id
    assert first.corpus_id == ACCOUNT_CORPUS
    assert second.id == first.id


def test_get_account_workspace_endpoint_provisions_and_requires_auth():
    engine = _make_sqlite_engine()
    user = _seed_user(engine, "bob@example.com")
    token = _make_jwt_like("bob1")

    app = FastAPI()
    app.include_router(learning.router)
    app.state.auth_service = _FakeAuthService(engine, {user.id: user}, {token: user.id})

    # Unauthenticated -> 401
    client = TestClient(app)
    res_unauth = client.get("/api/learning/workspace")
    assert res_unauth.status_code == 401

    # Authenticated via dependency override
    app.dependency_overrides[get_current_user] = lambda: Principal(
        identity=SimpleNamespace(user_id=user.id),
        user=user,
    )
    res_ok = client.get("/api/learning/workspace")
    assert res_ok.status_code == 200
    body = res_ok.json()
    assert body["workspace_id"] == account_workspace_id(user.id)
    assert body["corpus_id"] == ACCOUNT_CORPUS
    assert body["user_id"] == str(user.id)
    assert body["persistent"] is True
    assert body["created_at"] is not None


def test_resolve_scope_account_opt_in_isolation_and_compat(tmp_path: Path):
    engine = _make_sqlite_engine()
    alice = _seed_user(engine, "alice@example.com")
    bob = _seed_user(engine, "bob@example.com")
    tok_alice = _make_jwt_like("alice1")
    tok_alice_relogin = _make_jwt_like("alice2")
    tok_bob = _make_jwt_like("bob1")

    tokens = {tok_alice: alice.id, tok_bob: bob.id}
    app = FastAPI()
    app.state.auth_service = _FakeAuthService(engine, {alice.id: alice, bob.id: bob}, tokens)
    app.state.study_sessions = SessionRegistry(tmp_path, ttl_seconds=3600)

    def _req(headers: dict[str, str]):
        from starlette.requests import Request
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/documents",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "app": app,
        }
        return Request(scope)

    # 1. Account JWT WITHOUT opt-in -> 401 (State 6.1 compatibility contract!)
    with pytest.raises(Exception) as exc:
        resolve_scope(_req({"Authorization": f"Bearer {tok_alice}"}))
    assert getattr(exc.value, "status_code", None) == 401

    # 2. Account JWT WITH X-Workspace-Scope: account -> resolves to Alice's persistent workspace
    ws, corpus = resolve_scope(
        _req({"Authorization": f"Bearer {tok_alice}", "X-Workspace-Scope": "account"})
    )
    assert ws == account_workspace_id(alice.id)
    assert corpus == ACCOUNT_CORPUS

    # 3. Cross-account spoofing -> 403
    with pytest.raises(Exception) as exc:
        resolve_scope(
            _req({
                "Authorization": f"Bearer {tok_alice}",
                "X-Workspace-Scope": "account",
                "X-Workspace-Id": account_workspace_id(bob.id),
            })
        )
    assert getattr(exc.value, "status_code", None) == 403

    # 4. System KB spoofing -> 403
    with pytest.raises(Exception) as exc:
        resolve_scope(
            _req({
                "Authorization": f"Bearer {tok_alice}",
                "X-Workspace-Scope": "account",
                "X-Corpus-Id": "system_dsa_v1",
            })
        )
    assert getattr(exc.value, "status_code", None) == 403

    # 5. Unauthenticated spoofing of acct-* or account-study -> 401
    with pytest.raises(Exception) as exc:
        resolve_scope(_req({"X-Workspace-Id": account_workspace_id(alice.id)}))
    assert getattr(exc.value, "status_code", None) == 401
    with pytest.raises(Exception) as exc:
        resolve_scope(_req({"X-Corpus-Id": ACCOUNT_CORPUS}))
    assert getattr(exc.value, "status_code", None) == 401

    # 6. Logout revokes old token, re-login gets new token -> same persistent workspace!
    del tokens[tok_alice]
    with pytest.raises(Exception) as exc:
        resolve_scope(_req({"Authorization": f"Bearer {tok_alice}", "X-Workspace-Scope": "account"}))
    assert getattr(exc.value, "status_code", None) == 401

    tokens[tok_alice_relogin] = alice.id
    ws_after, corpus_after = resolve_scope(
        _req({"Authorization": f"Bearer {tok_alice_relogin}", "X-Workspace-Scope": "account"})
    )
    assert ws_after == ws
    assert corpus_after == ACCOUNT_CORPUS

    # 7. Guest session with explicit X-Study-Session-Token still resolves to guest even with account JWT
    guest = app.state.study_sessions.create()
    ws_guest, corpus_guest = resolve_scope(
        _req({
            "Authorization": f"Bearer {tok_alice_relogin}",
            "X-Study-Session-Token": guest["token"],
        })
    )
    assert ws_guest == guest["workspace_id"]
    assert corpus_guest == SESSION_CORPUS


def test_guest_cleanup_never_deletes_account_uploads(tmp_path: Path):
    now = [1000.0]
    registry = SessionRegistry(tmp_path, ttl_seconds=60, clock=lambda: now[0])
    guest = registry.create()
    guest_file = registry.directory(guest["workspace_id"]) / "uploads" / "guest.md"
    guest_file.parent.mkdir(parents=True, exist_ok=True)
    guest_file.write_text("# Guest notes", encoding="utf-8")

    # Account workspace upload in isolated accounts/ tree
    acct_ws = account_workspace_id(uuid4())
    acct_dir = account_upload_dir(tmp_path, acct_ws)
    acct_dir.mkdir(parents=True, exist_ok=True)
    acct_file = acct_dir / "lecture.md"
    acct_file.write_text("# Account persistent lecture", encoding="utf-8")

    # Expire guest session and run cleanup
    now[0] = 2000.0
    fake_engine = _FakeRetrievalEngine()
    registry.cleanup(fake_engine)

    # Guest file purged; account file completely untouched!
    assert not guest_file.exists()
    assert acct_file.exists()
    assert acct_file.read_text(encoding="utf-8") == "# Account persistent lecture"
