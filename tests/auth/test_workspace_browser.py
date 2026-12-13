"""Opt-in browser acceptance with a disposable catalog and qualified Judge0 tunnel."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
from threading import Event

from fastapi import FastAPI
import httpx
from pydantic import SecretStr
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes import executions, practice
from app.auth.application import auth_lifespan, install_auth
from app.auth.security import hash_password
from app.practice.database import practice_lifespan
from app.practice.execution_api_database import execution_lifespan
from app.practice.execution_worker import run_worker
from app.practice.models import Problem, ProblemVersion, TestCase as CatalogCase, VersionLanguage
from test_execution_api import wire_client
from test_execution_queue import bank, practice_roles  # noqa: F401
from test_execution_worker import eventually

WEB = Path(__file__).resolve().parents[2] / "frontend" / "web"


def seed(bank, password):
    with Session(bank.admin) as db, db.begin():
        problem = db.get(Problem, bank.problem)
        version = ProblemVersion(problem_id=problem.id, version=2, title="Execution browser fixture", difficulty="easy",
                                 description_md="Double the input.", input_md="One integer.",
                                 output_md="One integer.", constraints_md="Use standard input and output.")
        db.add(version)
        db.flush()
        db.add_all([
            VersionLanguage(version_id=version.id, language=profile, starter_source=starter,
                            reference_source="SYNTHETIC_REFERENCE_PRIVATE")
            for profile, starter in (("python3", "# synthetic Python starter"),
                                     ("cpp17", "// synthetic C++ starter"))
        ])
        db.add_all([
            CatalogCase(version_id=version.id, visibility=visibility, position=position,
                        stdin=stdin, expected_stdout=expected)
            for visibility, position, stdin, expected in (
                ("public", 2, "1", "2"), ("public", 9, "3", "6"),
                ("hidden", 37, "45791", "91582"), ("hidden", 42, "5913", "11826"),
            )
        ])
        db.execute(text("UPDATE auth_users SET password_hash=:password"), {"password": hash_password(password)})
        db.flush()
        version.published_at = datetime.now(UTC)
        db.flush()
        problem.published_version_id = version.id


def disposable_app(bank, auth_settings, web_url, ready_probe):
    def dsn(engine):
        return SecretStr(engine.url.render_as_string(hide_password=False))

    settings = auth_settings.model_copy(update={
        "AUTH_DATABASE_URL": dsn(bank.admin), "AUTH_APP_URL": web_url,
        "AUTH_CORS_ORIGINS": [web_url], "AUTH_COOKIE_SECURE": False,
    })

    @asynccontextmanager
    async def lifespan(app):
        async with (
            auth_lifespan(app),
            practice_lifespan(app, dsn(bank.engines["api"])),
            execution_lifespan(app, dsn(bank.engines["execution"]), enabled=True,
                               worker_role=bank.names["worker"]),
        ):
            yield

    app = FastAPI(lifespan=lifespan)
    install_auth(app, settings)
    app.include_router(practice.router)
    app.include_router(executions.router)

    @app.middleware("http")
    async def observe_readiness(request, call_next):
        response = await call_next(request)
        if request.url.path == "/api/practice/execution-capabilities" and response.status_code == 200:
            ready_probe.set()
        return response

    return app


def test_live_workspace_browser(bank, auth_settings, monkeypatch):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the qualified Judge0 host-only tunnel")
    node = shutil.which("node")
    assert node, "Node.js is needed for the browser test"
    password = secrets.token_urlsafe(32)
    seed(bank, password)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    web_url = f"http://127.0.0.1:{port}"
    ready_probe, stop = Event(), Event()
    app = disposable_app(bank, auth_settings, web_url, ready_probe)
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_DATABASE_URL",
                       bank.engines["worker"].url.render_as_string(hide_password=False))
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_ROLE", bank.names["worker"])

    def worker_after_first_probe():
        assert ready_probe.wait(60), "Browser never reached the authenticated capabilities endpoint"
        if not stop.is_set():
            return run_worker(stop)
        return 0

    with wire_client(app) as api, ThreadPoolExecutor(max_workers=1) as pool:
        # The browser only gets synthetic account credentials. Judge0 and DB secrets stay in Python.
        env = {name: value for name, value in os.environ.items()
               if not name.startswith(("PRACTICE_", "AUTH_"))}
        env.update({
            "E2E_BACKEND_URL": str(api.base_url).rstrip("/"), "E2E_WEB_URL": web_url,
            "E2E_EXECUTION_FIXTURE": "1", "E2E_EXECUTION_PASSWORD": password,
            "VITE_API_BASE_URL": "/", "VITE_USE_MOCK_API": "false",
        })
        vite = subprocess.Popen([node, "node_modules/vite/bin/vite.js", "--port", str(port), "--strictPort"],
                                cwd=WEB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        future = pool.submit(worker_after_first_probe)
        try:
            with httpx.Client(trust_env=False, timeout=2) as web:
                def started():
                    if vite.poll() is not None:
                        pytest.fail("Vite exited before the browser test")
                    try:
                        return web.get(web_url).is_success
                    except httpx.RequestError:
                        return False

                eventually(started, 20)
            result = subprocess.run(
                [node, "node_modules/@playwright/test/cli.js", "test", "--workers=1",
                 "--grep", "live Workspace execution"],
                cwd=WEB, env=env, timeout=175, check=False,
            )
            assert result.returncode == 0
            assert bank.sql("SELECT count(*) FROM submissions") == 2
            assert bank.sql("SELECT count(*) FROM execution_jobs WHERE state='completed'") == 4
            eventually(lambda: bank.sql("SELECT count(*) FROM dispatches") == 0, 25)
        finally:
            stop.set()
            ready_probe.set()
            vite.terminate()
            try:
                vite.wait(8)
            except subprocess.TimeoutExpired:
                vite.kill()
                vite.wait(5)
        assert future.result(timeout=20) == 0

