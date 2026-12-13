"""Opt-in verification of Windows launchers with an already-owned private VM session."""

import json
import os
from pathlib import Path
import subprocess
import sys

import httpx
import pytest

from test_execution_queue import bank, practice_roles  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]


def test_live_local_launcher(bank, auth_settings, tmp_path):
    state = os.getenv("PRACTICE_TEST_LAUNCHER_STATE")
    if not state or os.name != "nt":
        pytest.skip("Requires the explicit Windows launcher state directory of the test VM")
    state_dir = Path(state)
    assert state_dir.is_absolute() and (state_dir / "state.json").is_file()
    owner = json.loads((state_dir / "state.json").read_text(encoding="utf-8-sig"))
    assert Path(owner["Worktree"]) == ROOT
    assert owner["Vm"] == "dsa-judge0-ubuntu22"
    port = int(owner["WebPort"])
    origin = f"http://127.0.0.1:{port}"

    def url(engine):
        return engine.url.render_as_string(hide_password=False)

    env = dict(os.environ, ENV="test", AUTH_DATABASE_URL=url(bank.admin),
               AUTH_SECRET_KEY=auth_settings.AUTH_SECRET_KEY.get_secret_value(),
               AUTH_EMAIL_OUTBOX_KEY=auth_settings.AUTH_EMAIL_OUTBOX_KEY.get_secret_value(),
               AUTH_APP_URL=origin, AUTH_CORS_ORIGINS=json.dumps([origin]), AUTH_COOKIE_SECURE="false",
               AUTH_SMTP_HOST="127.0.0.1", AUTH_SMTP_FROM="dsa@example.com", AUTH_SMTP_MODE="plain",
               PRACTICE_API_DATABASE_URL=url(bank.engines["api"]),
               PRACTICE_EXECUTION_API_DATABASE_URL=url(bank.engines["execution"]),
               PRACTICE_EXECUTION_WORKER_DATABASE_URL=url(bank.engines["worker"]),
               PRACTICE_EXECUTION_WORKER_ROLE=bank.names["worker"],
               QDRANT_MODE="memory", GROQ_API_KEY="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               SESSION_RUNTIME_DIR=str(tmp_path / "runtime"))

    def run(script, *args, timeout=150):
        return subprocess.run(
            ["powershell.exe", "-NoProfile", "-File", str(ROOT / script),
             "-StateDirectory", state, *args],
            env=env, cwd=ROOT, timeout=timeout, check=False,
        )

    try:
        for _ in range(2):
            result = run("start-local.ps1", "-Python", sys.executable,
                         "-ApiPort", str(owner["ApiPort"]), "-WebPort", str(port),
                         "-TunnelPort", str(owner["TunnelPort"]))
            assert result.returncode == 0
        with httpx.Client(trust_env=False, timeout=4) as client:
            assert client.get(f"{origin}/").status_code == 200
            assert client.get(f"{origin}/ready").json()["status"] == "ready"
    finally:
        stopped = run("stop-local.ps1", timeout=200)
        assert stopped.returncode == 0
    assert run("stop-local.ps1", timeout=10).returncode == 0

