"""Phase B1 & B2 regression tests: readiness HTTP 503 semantics and migration CLI role resolution."""
from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import health
from app.learning import schema as learning_schema


def _make_app(*, learning_status=None, auth_service=None, tutor_rag_adapter=None, execution_api=None):
    app = FastAPI()
    app.include_router(health.router)
    app.state.retrieval_engine = SimpleNamespace(
        client=SimpleNamespace(get_collections=lambda: SimpleNamespace(collections=[])),
        config=SimpleNamespace(
            reranker_model="BAAI/bge-reranker-v2-m3",
            collection="dsa_chunks_v2_e5",
            embedding_model="intfloat/multilingual-e5-small",
        ),
    )
    app.state.auth_service = auth_service
    app.state.learning_schema_status = learning_status
    app.state.tutor_rag_adapter = tutor_rag_adapter
    app.state.execution_api = execution_api
    return app


def test_ready_returns_503_when_learning_schema_missing_or_wrong_version(monkeypatch):
    monkeypatch.setattr(health.settings, "TUTOR_RAG_ENABLED", False)
    monkeypatch.setattr(health.settings, "PRACTICE_EXECUTION_ENABLED", False)

    # 1. Missing tables -> HTTP 503
    app_missing = _make_app(
        learning_status={
            "ready": False,
            "current_version": None,
            "expected_version": "6c02",
            "missing_tables": ["learning_workspaces"],
        }
    )
    resp = TestClient(app_missing).get("/ready")
    assert resp.status_code == 503
    assert resp.json()["detail"] == "learning_schema_unavailable"

    # 2. Wrong version (6c01 instead of 6c02) -> HTTP 503
    app_old = _make_app(
        learning_status={
            "ready": False,
            "current_version": "6c01",
            "expected_version": "6c02",
            "missing_tables": [],
        }
    )
    resp_old = TestClient(app_old).get("/ready")
    assert resp_old.status_code == 503
    assert resp_old.json()["detail"] == "learning_schema_unavailable"


def test_ready_returns_503_when_enabled_optional_feature_is_unavailable(monkeypatch):
    # Tutor RAG enabled but adapter missing -> 503
    monkeypatch.setattr(health.settings, "TUTOR_RAG_ENABLED", True)
    monkeypatch.setattr(health.settings, "PRACTICE_EXECUTION_ENABLED", False)
    app_rag = _make_app(learning_status={"ready": True, "current_version": "6c02"}, tutor_rag_adapter=None)
    r_rag = TestClient(app_rag).get("/ready")
    assert r_rag.status_code == 503
    assert r_rag.json()["detail"] == "tutor_rag_unavailable"

    # Execution enabled but execution_api unavailable -> 503
    monkeypatch.setattr(health.settings, "TUTOR_RAG_ENABLED", False)
    monkeypatch.setattr(health.settings, "PRACTICE_EXECUTION_ENABLED", True)
    app_exec = _make_app(learning_status={"ready": True, "current_version": "6c02"}, execution_api=None)
    r_exec = TestClient(app_exec).get("/ready")
    assert r_exec.status_code == 503
    assert r_exec.json()["detail"] == "execution_unavailable"


def test_ready_returns_200_for_healthy_core_stack_when_optional_features_disabled(monkeypatch):
    monkeypatch.setattr(health.settings, "TUTOR_RAG_ENABLED", False)
    monkeypatch.setattr(health.settings, "PRACTICE_EXECUTION_ENABLED", False)
    app = _make_app(learning_status={"ready": True, "current_version": "6c02"})
    resp = TestClient(app).get("/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["learning_schema_ready"] is True
    assert body["learning_schema_version"] == "6c02"
    assert body["execution_enabled"] is False
    assert body["tutor_rag_enabled"] is False


def test_learning_cli_resolves_migration_url_for_ddl_and_runtime_url_for_status(monkeypatch):
    monkeypatch.setenv("AUTH_MIGRATION_DATABASE_URL", "postgresql+psycopg://migrator:pw@127.0.0.1:5432/db")
    monkeypatch.setenv("AUTH_DATABASE_URL", "postgresql+psycopg://runtime:pw@127.0.0.1:5432/db")

    assert "migrator" in (learning_schema._resolve_cli_database_url("upgrade") or "")
    assert "migrator" in (learning_schema._resolve_cli_database_url("downgrade") or "")
    assert "migrator" in (learning_schema._resolve_cli_database_url("grant") or "")
    assert "runtime" in (learning_schema._resolve_cli_database_url("status") or "")
