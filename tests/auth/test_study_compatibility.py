from contextlib import asynccontextmanager, closing
from types import SimpleNamespace

from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app import main
from app.orchestration.study_sessions import SessionRegistry

from test_api import API_URL, COOKIE_HEADERS, EMAIL, PASSWORD, _activate, _bearer, _login


def test_main_routes_separate_account_and_anonymous_sessions(
    monkeypatch, tmp_path, api_settings, smtp_capture,
):
    @asynccontextmanager
    async def no_models(app):
        with closing(QdrantClient(":memory:")) as client:
            monkeypatch.setitem(
                app.state._state, "retrieval_engine",
                SimpleNamespace(client=client, config=SimpleNamespace(collection="study-compatibility-test")),
            )
            yield

    monkeypatch.setattr(main, "study_lifespan", no_models)
    monkeypatch.setitem(main.app.state._state, "auth_settings", api_settings)
    monkeypatch.setitem(main.app.state._state, "study_sessions", SessionRegistry(tmp_path, 300))
    monkeypatch.setattr(main.settings, "ENV", "production")

    with TestClient(main.app, base_url=API_URL) as api:
        _activate(api, smtp_capture)
        account = _bearer(_login(api, EMAIL, PASSWORD, headers=COOKIE_HEADERS).json()["access_token"])
        first = api.post("/api/sessions").json()
        second = api.post("/api/sessions").json()
        legacy = _bearer(first["token"])
        explicit = {"X-Study-Session-Token": first["token"]}
        mixed = {**account, **explicit}
        for headers in (legacy, explicit, mixed, {**legacy, **explicit}):
            result = api.get("/api/documents", headers=headers)
            assert result.status_code == 200
            assert result.json()["workspace_id"] == first["workspace_id"]
        assert api.get("/api/documents", headers=account).status_code == 401
        assert api.get("/api/documents", params={"workspace_id": "arbitrary"}).status_code == 401
        assert api.get("/api/documents", headers={**mixed, "X-Workspace-Id": second["workspace_id"]}).status_code == 403
        assert api.get("/api/documents", headers=mixed, params={"workspace_id": second["workspace_id"]}).status_code == 403
        conflicting = {**_bearer(second["token"]), **explicit}
        assert api.get("/api/documents", headers=conflicting).status_code == 401
        assert api.get("/api/auth/me", headers=legacy).status_code == 401
        assert api.get("/api/auth/me", headers=explicit).status_code == 401
        assert api.get("/api/auth/me", headers=mixed).status_code == 200
        assert api.delete("/api/sessions/current", headers=mixed).status_code == 200
        assert api.get("/api/documents", headers=legacy).status_code == 401
        assert api.get("/api/documents", headers=_bearer(second["token"])).status_code == 200
        assert api.get("/api/auth/me", headers=account).status_code == 200
        assert api.post("/api/auth/logout-all", headers={**account, **COOKIE_HEADERS}).status_code == 204
        assert api.get("/api/auth/me", headers=account).status_code == 401
        assert api.get("/api/documents", headers=_bearer(second["token"])).status_code == 200
