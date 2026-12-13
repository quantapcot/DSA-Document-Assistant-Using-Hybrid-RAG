"""Exercise account-authenticated HTTP admission and execution projections."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from functools import partial
import json
import logging
import os
import socket
from threading import Event, Thread
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
from pydantic import SecretStr
import pytest
from sqlalchemy.orm import Session
import uvicorn

from app.api.routes.executions import ExecutionAccessFilter, router
from app.auth.application import auth_lifespan, install_auth
from app.auth.models import AccountSession
from app.auth.security import AccessIdentity, AccessTokens
from app.practice.execution_api_database import ExecutionAPI, ExecutionAPIStore, execution_lifespan
from app.practice.execution_readiness import WorkerHeartbeat
from app.practice import execution_worker
from app.practice.execution_worker import run_worker
from app.practice.judge0 import Judge0, Judge0Deletion
from test_execution_queue import bank, practice_roles  # noqa: F401
from test_execution_worker import eventually
from test_judging_engine import CPP, PYTHON, Provider, publish

BASE = "/api/practice"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def problem_body(b, version=None, **updates):
    return {"problemId": str(b.problem), "problemVersionId": str(version or b.version),
            "language": "python3", "sourceCode": PYTHON, **updates}


def build_app(b, auth_settings, *, enabled=True, engine=None):
    settings = auth_settings.model_copy(update={
        "AUTH_DATABASE_URL": SecretStr(b.admin.url.render_as_string(hide_password=False)),
    })
    url = (engine or b.engines["execution"]).url.render_as_string(hide_password=False)

    @asynccontextmanager
    async def lifespan(app):
        async with (
            auth_lifespan(app),
            execution_lifespan(app, SecretStr(url), enabled=enabled, worker_role=b.names["worker"]),
        ):
            yield

    app = FastAPI(lifespan=lifespan)
    install_auth(app, settings)
    app.include_router(router)
    expires = datetime.now(UTC) + timedelta(minutes=5)
    with Session(b.admin) as db, db.begin():
        tokens = []
        for user in b.users[:3]:
            session = AccountSession(user_id=user, expires_at=expires)
            db.add(session)
            db.flush()
            tokens.append(AccessTokens(settings).issue(AccessIdentity(user, session.id), expires)[0])
    return app, tokens


@pytest.fixture
def api(bank, auth_settings):
    app, tokens = build_app(bank, auth_settings)
    heartbeat = WorkerHeartbeat(bank.engines["worker"])
    try:
        with TestClient(app) as client:
            yield client, app, tokens, heartbeat
    finally:
        heartbeat.close()


def post(client, path, token, body, key=None):
    headers = bearer(token)
    if key is not None:
        headers["Idempotency-Key"] = key
    return client.post(BASE + path, json=body, headers=headers)


def rejects(response, status, code):
    assert response.status_code == status
    assert response.json() == {"detail": {"code": code, "message": response.json()["detail"]["message"]}}
    assert response.headers["cache-control"] == "private, no-store"


def test_authentication_revocation_and_owner_isolation(bank, api):
    client, _, tokens, pulse = api
    pulse.publish()
    b = bank
    for route, method in (
        ("/execution-capabilities", "GET"), ("/run", "POST"), ("/submit", "POST"),
        (f"/executions/{uuid4()}", "GET"), (f"/submissions?problemId={b.problem}", "GET"),
    ):
        options = {"json": problem_body(b), "headers": {"Idempotency-Key": "test"}} if method == "POST" else {}
        rejects(client.request(method, BASE + route, **options), 401, "invalid_access_token")
    rejects(client.get(BASE + "/execution-capabilities", headers=bearer("not-an-account-jwt")), 401,
            "invalid_access_token")
    created = post(client, "/submit", tokens[0], problem_body(b), "isolation")
    assert created.status_code == 202 and created.headers["cache-control"] == "private, no-store"
    assert created.json()["status"] == "queued"
    path = created.headers["location"]
    not_owner = client.get(path, headers=bearer(tokens[1]))
    rejects(not_owner, 404, "execution_not_found")
    assert not_owner.json() == client.get(f"{BASE}/executions/{uuid4()}", headers=bearer(tokens[1])).json()
    assert client.get(path, headers=bearer(tokens[0])).json()["kind"] == "submit"
    other_history = client.get(BASE + "/submissions", params={"problemId": b.problem}, headers=bearer(tokens[1]))
    assert other_history.json() == {"items": [], "nextCursor": None}
    b.sql("UPDATE auth_sessions SET revoked_at=now() WHERE user_id=:i", i=b.users[0])
    rejects(client.get(path, headers=bearer(tokens[0])), 401, "invalid_access_token")


def test_ready_requires_a_fresh_worker_session_for_this_database_and_role(bank, api):
    client, app, tokens, pulse = api
    b = bank
    ready_path = BASE + "/execution-capabilities"

    def ready():
        response = client.get(ready_path, headers=bearer(tokens[0]))
        assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
        assert set(response.json()["languages"]) == {"python3", "cpp17"}
        return response.json()["ready"]

    assert ready() is False
    from app.auth.database import auth_engine
    another_database = auth_engine(b.engines["worker"].url.set(database="postgres")
                                   .render_as_string(hide_password=False))
    foreign_pulse = WorkerHeartbeat(another_database)
    try:
        foreign_pulse.publish()
        assert ready() is False
    finally:
        foreign_pulse.close()
        another_database.dispose()
    without_heartbeat = post(client, "/run", tokens[0], problem_body(b), "test")
    rejects(without_heartbeat, 503, "execution_unavailable")
    with b.engines["execution"].begin() as db:
        db.exec_driver_sql("""
            SELECT set_config('application_name',
                'dsa-judge-worker-v1:' || floor(extract(epoch FROM clock_timestamp()))::bigint, false)
        """)
        assert ready() is False
    pulse.publish()
    assert ready() is True
    with pulse.connection.begin():
        pulse.connection.exec_driver_sql("""
            SELECT set_config('application_name',
                'dsa-judge-worker-v1:' || (floor(extract(epoch FROM clock_timestamp()))::bigint - 60), false)
        """)
    assert ready() is False
    pulse.publish()
    app.state.execution_api = ExecutionAPI(False, app.state.execution_api.store)
    assert ready() is False
    rejects(post(client, "/run", tokens[0], problem_body(b), "disabled"), 503, "execution_unavailable")
    app.state.execution_api = ExecutionAPI(True, ExecutionAPIStore(b.engines["worker"], b.names["worker"]))
    assert ready() is False
    rejects(post(client, "/submit", tokens[0], problem_body(b), "wrong-role"), 503, "execution_unavailable")
    assert b.sql("SELECT count(*) FROM execution_jobs") == 0


def test_heartbeat_close_and_execution_db_unavailable(bank, api):
    from app.auth.database import auth_engine
    client, app, tokens, pulse = api
    b = bank
    created_path = BASE + "/execution-capabilities"
    pulse.publish()
    assert client.get(created_path, headers=bearer(tokens[0])).json()["ready"] is True
    pulse.close()
    eventually(lambda: client.get(created_path, headers=bearer(tokens[0])).json()["ready"] is False)
    bad_engine = auth_engine(b.engines["execution"].url.set(database="missing_state655_probe")
                             .render_as_string(hide_password=False))
    try:
        app.state.execution_api = ExecutionAPI(True, ExecutionAPIStore(bad_engine, b.names["worker"]))
        assert client.get(created_path, headers=bearer(tokens[0])).json()["ready"] is False
        rejects(post(client, "/run", tokens[0], problem_body(b), "database-down"), 503, "execution_unavailable")
        rejects(client.get(f"{BASE}/executions/{uuid4()}", headers=bearer(tokens[0])), 503,
                "execution_unavailable")
    finally:
        bad_engine.dispose()


@pytest.mark.parametrize("key", [None, "x" * 257, "white space", "joined,keys", ""])
def test_invalid_idempotency_keys(bank, api, key):
    client, _, tokens, pulse = api
    pulse.publish()
    rejects(post(client, "/run", tokens[0], problem_body(bank), key), 422, "invalid_input")


def test_validation_size_and_no_payload_in_errors_or_logs(bank, api, caplog):
    client, _, tokens, pulse = api
    b = bank
    hdr = bearer(tokens[0]) | {"Idempotency-Key": "one"}
    pulse.publish()
    preflight = client.options(BASE + "/submit", headers={
        "Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization, Content-Type, Idempotency-Key",
    })
    assert preflight.status_code == 200
    assert "idempotency-key" in preflight.headers["Access-Control-Allow-Headers"].lower()
    for updates in (
        {"language": "cpp20"}, {"language": "cpp23"}, {"problemId": "invalid"},
        {"sourceCode": ""}, {"sourceCode": "é" * 32769}, {"sourceCode": "\x00private-source"},
        {"accountId": str(b.users[1])}, {"stdin": "private-test-input"},
        {"runtimeId": 54}, {"compilerOptions": "private-option"}, {"memoryLimit": 10},
        {"publicExamplePositions": [1]}, {"callbackUrl": "https://invalid.example"},
    ):
        rejects(post(client, "/run", tokens[0], problem_body(b, **updates), "one"), 422, "invalid_input")
    duplicate = list(hdr.items()) + [("Idempotency-Key", "two")]
    rejects(client.post(BASE + "/run", headers=duplicate, json=problem_body(b)), 422, "invalid_input")
    rejects(client.post(BASE + "/run", headers=hdr, content=b'{"secret":"private-invalid"'),
            422, "invalid_input")
    rejects(client.post(BASE + "/run", headers=hdr, content=b"x" * (512 * 1024 + 1)),
            413, "request_too_large")
    body = json.dumps(problem_body(b)).encode()
    rejects(client.post(BASE + "/run", headers=hdr, content=iter([body, b" " * (512 * 1024)])),
            413, "request_too_large")
    assert b.sql("SELECT count(*) FROM execution_jobs") == 0
    assert not any(s in caplog.text for s in ("private-source", "private-test-input", "private-option",
                                             "private-invalid", tokens[0]))
    # Exactly 64 KiB of UTF-8 must still pass the application and queue byte bounds.
    assert post(client, "/run", tokens[0], problem_body(b, sourceCode="é" * 32768), "max").status_code == 202


def test_admission_replay_status_version_and_rate_limit(bank, api):
    client, _, tokens, pulse = api
    b = bank
    pulse.publish()
    payload = problem_body(b)
    response = post(client, "/run", tokens[0], payload, "same")
    job = response.json()["id"]
    assert response.status_code == 202
    assert post(client, "/run", tokens[0], payload, "same").json()["id"] == job
    rejects(post(client, "/submit", tokens[0], payload, "same"), 409, "idempotency_conflict")
    rejects(post(client, "/run", tokens[0], payload, "other"), 409, "account_busy")
    rejects(post(client, "/run", tokens[1], problem_body(b, uuid4()), "wrong-version"), 409,
            "version_unavailable")
    claim = b.worker.claim()
    assert client.get(response.headers["location"], headers=bearer(tokens[0])).json()["status"] == "running"
    b.worker.finish(claim["execution_id"], claim["fence"], "WA")
    replay = post(client, "/run", tokens[0], payload, "same")
    assert replay.json() == {"id": job, "status": "completed"}
    for i in range(9):
        created = post(client, "/run", tokens[0], payload, str(i))
        assert created.status_code == 202
        claim = b.worker.claim()
        b.worker.finish(claim["execution_id"], claim["fence"], "AC")
    rejects(post(client, "/run", tokens[0], payload, "another"), 429, "rate_limited")
    assert post(client, "/run", tokens[0], payload, "8").status_code == 202
    b.sql("UPDATE execution_jobs SET accepted_at=now()-interval '25 hours' WHERE id=CAST(:j AS uuid)", j=job)
    rejects(client.get(response.headers["location"], headers=bearer(tokens[0])), 404, "execution_not_found")


def test_global_queue_capacity_from_database(bank, api):
    client, _, tokens, pulse = api
    pulse.publish()
    for i in range(3, 35):
        bank.add(i)
    rejects(post(client, "/submit", tokens[0], problem_body(bank), "full"), 429, "queue_full")


def test_history_keyset_and_projection(bank, api):
    client, _, tokens, pulse = api
    b = bank
    pulse.publish()
    ids = []
    for kind in ("/run", "/submit", "/submit", "/submit"):
        obj = post(client, kind, tokens[0], problem_body(b, sourceCode="private-source"), str(uuid4()))
        assert obj.status_code == 202
        item = b.worker.claim()
        b.worker.finish(item["execution_id"], item["fence"], "AC")
        if kind == "/submit":
            ids.append(obj.json()["id"])
    # All submissions share a timestamp. UUID must break ties without duplicates.
    b.sql("UPDATE execution_jobs SET accepted_at=date_trunc('minute',now())")
    hdr = bearer(tokens[0])
    uri = BASE + "/submissions"
    parameters = {"problemId": str(b.problem), "pageSize": 2}
    page = client.get(uri, params=parameters, headers=hdr).json()
    cursor = page["nextCursor"]
    tail = client.get(uri, params={**parameters, "cursor": cursor}, headers=hdr).json()
    assert [row["id"] for row in page["items"] + tail["items"]] == sorted(ids, reverse=True)
    assert tail["nextCursor"] is None
    assert set(page["items"][0]) == {"id", "language", "acceptedAt", "status", "verdict", "runtimeMs", "memoryKiB"}
    assert "private-source" not in str(page)
    assert client.get(uri, params={**parameters, "cursor": cursor}, headers=bearer(tokens[1])).json()["items"] == []
    rejects(client.get(uri, params={**parameters, "cursor": "AAAA"}, headers=hdr), 422, "invalid_input")
    rejects(client.get(uri, params={**parameters, "accountId": str(b.users[1])}, headers=hdr), 422, "invalid_input")


def test_openapi_and_uvicorn_access_log_projection(api):
    client, _, _, _ = api
    schema = client.get("/openapi.json").json()
    model = schema["components"]["schemas"]["ExecutionInput"]
    assert set(model["properties"]) == {"problemId", "problemVersionId", "language", "sourceCode"}
    assert model["additionalProperties"] is False and "examples" not in model
    assert schema["paths"][BASE + "/submit"]["post"]["security"] == [{"AccountBearer": []}]
    assert "compile_output" not in json.dumps(schema)
    log = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%s %s %s %s %d",
                            ("loopback", "GET", BASE + "/executions/private-id?token=private-token", "1.1", 200),
                            None)
    ExecutionAccessFilter().filter(log)
    assert "private" not in log.getMessage() and "/executions/{id}" in log.getMessage()


@contextmanager
def wire_client(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            eventually(lambda: server.started)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=5) as client:
                yield client
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def test_live_execution_http(bank, auth_settings, monkeypatch):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the qualified Judge0 host-only tunnel")
    exercise_execution_http(bank, auth_settings, monkeypatch)


def test_mock_execution_http(bank, auth_settings, monkeypatch):
    provider = Provider({"1": (3, b"2"), "3": (3, b"6"), "45791": (3, b"91582"),
                         "5913": (3, b"11826")})

    def reply(request):
        assert request.headers["X-Auth-Token"] == "synthetic-api-auth"
        if request.url.path == "/languages":
            return httpx.Response(200, json=[
                {"id": 71, "name": "Python (3.8.1)"}, {"id": 54, "name": "C++ (GCC 9.2.0)"},
            ])
        if request.url.path == "/authorize":
            assert request.headers["X-Auth-User"] == "synthetic-api-admin"
            return httpx.Response(200)
        return provider(request)

    transport = httpx.MockTransport(reply)
    monkeypatch.setattr(execution_worker, "Judge0", partial(Judge0, transport=transport))
    monkeypatch.setattr(execution_worker, "Judge0Deletion", partial(Judge0Deletion, transport=transport))
    monkeypatch.setenv("PRACTICE_JUDGE0_URL", "http://127.0.0.1:12358")
    monkeypatch.setenv("PRACTICE_JUDGE0_AUTH_TOKEN", "synthetic-api-auth")
    monkeypatch.setenv("PRACTICE_JUDGE0_DELETE_TOKEN", "synthetic-api-admin")
    exercise_execution_http(bank, auth_settings, monkeypatch)
    assert len(provider.posts) == 6 and len(provider.deleted) == 6


def exercise_execution_http(bank, auth_settings, monkeypatch):
    b = bank
    version = publish(b)
    app, tokens = build_app(b, auth_settings)
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_DATABASE_URL",
                       b.engines["worker"].url.render_as_string(hide_password=False))
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_ROLE", b.names["worker"])
    stop = Event()
    with wire_client(app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        caps = BASE + "/execution-capabilities"
        assert client.get(caps, headers=bearer(tokens[0])).json()["ready"] is False
        worker = pool.submit(run_worker, stop)
        try:
            eventually(lambda: worker.done() or client.get(caps, headers=bearer(tokens[0])).json()["ready"], 35)
            if worker.done():
                worker.result()
                pytest.fail("Worker exited before accepting work")
            paths = []
            for index, kind, profile, source in (
                (0, "/run", "python3", PYTHON), (1, "/submit", "cpp17", CPP),
            ):
                body = problem_body(b, version, language=profile, sourceCode=source)
                response = post(client, kind, tokens[index], body, f"live-{profile}")
                assert response.status_code == 202
                assert post(client, kind, tokens[index], body, f"live-{profile}").json()["id"] == response.json()["id"]
                paths.append(response.headers["location"])
            results = []

            def finished():
                results[:] = [client.get(path, headers=bearer(tokens[i])).json() for i, path in enumerate(paths)]
                return all(row.get("verdict") == "accepted" for row in results)

            eventually(finished, 45)
            assert all([row["position"] for row in item["publicTestcases"]] == [2, 9] for item in results)
            assert all(value not in str(results) for value in ("45791", "91582", "expectedOutput", "providerToken"))
            rejects(client.get(paths[1], headers=bearer(tokens[0])), 404, "execution_not_found")
            history = client.get(BASE + "/submissions", params={"problemId": b.problem}, headers=bearer(tokens[1]))
            assert [entry["id"] for entry in history.json()["items"]] == [results[1]["id"]]
            eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0, 20)
        finally:
            stop.set()
        assert worker.result(timeout=12) == 0
        eventually(lambda: client.get(caps, headers=bearer(tokens[0])).json()["ready"] is False)
