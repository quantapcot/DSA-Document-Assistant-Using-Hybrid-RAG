"""Regression tests for Windows PowerShell 5.1 local launcher helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1 launcher test")
def test_windows_launcher_overrides_docker_hosts_and_preserves_explicit_native_urls(tmp_path):
    profile = tmp_path / "settings.json"
    profile.write_text(
        json.dumps(
            {
                "AUTH_DATABASE_URL": "postgresql+psycopg://dsa_auth:pw@127.0.0.1:55432/dsa_auth",
                "PRACTICE_API_DATABASE_URL": "postgresql+psycopg://practice_api:pw@127.0.0.1:55432/dsa_auth",
                "PRACTICE_EXECUTION_API_DATABASE_URL": "postgresql+psycopg://exec_api:pw@127.0.0.1:55432/dsa_auth",
                "PRACTICE_EXECUTION_WORKER_DATABASE_URL": "postgresql+psycopg://worker:pw@127.0.0.1:55432/dsa_auth",
                "AUTH_SMTP_HOST": "127.0.0.1",
                "ENV": "development",
            }
        ),
        encoding="utf-8",
    )
    common = (REPO_ROOT / "scripts" / "state65" / "local-common.ps1").as_posix()
    script = f"""
. '{common}'
$env:AUTH_DATABASE_URL = 'postgresql+psycopg://dsa_auth:pw@postgres:5432/dsa_auth'
$env:PRACTICE_API_DATABASE_URL = 'postgresql+psycopg://practice_api:pw@127.0.0.1:59999/test_db'
$env:PRACTICE_EXECUTION_API_DATABASE_URL = 'postgresql+psycopg://exec_api:pw@postgres:5432/dsa_auth'
$env:PRACTICE_EXECUTION_WORKER_DATABASE_URL = 'postgresql+psycopg://worker:pw@postgres:5432/dsa_auth'
$env:AUTH_SMTP_HOST = 'mailpit'
$env:ENV = 'docker-local'

$loaded = @(Import-LocalCredentials '{profile.as_posix()}')
Assert-NativeDatabaseUrls @('AUTH_DATABASE_URL','PRACTICE_API_DATABASE_URL','PRACTICE_EXECUTION_API_DATABASE_URL','PRACTICE_EXECUTION_WORKER_DATABASE_URL')

$result = @{{
    auth = $env:AUTH_DATABASE_URL
    practice = $env:PRACTICE_API_DATABASE_URL
    exec_api = $env:PRACTICE_EXECUTION_API_DATABASE_URL
    worker = $env:PRACTICE_EXECUTION_WORKER_DATABASE_URL
    smtp = $env:AUTH_SMTP_HOST
    env = $env:ENV
}}
foreach ($s in $loaded) {{ [Environment]::SetEnvironmentVariable($s.Name, $s.PreviousValue) }}
$result.restored_auth = $env:AUTH_DATABASE_URL
$result | ConvertTo-Json -Compress
"""
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    data = json.loads(proc.stdout.strip())
    # Docker-internal values were replaced with native profile values
    assert "@127.0.0.1:55432/" in data["auth"]
    assert "@127.0.0.1:55432/" in data["exec_api"]
    assert "@127.0.0.1:55432/" in data["worker"]
    assert data["smtp"] == "127.0.0.1"
    assert data["env"] == "development"
    # Explicit non-Docker native URL (e.g. test harness) was preserved
    assert "@127.0.0.1:59999/test_db" in data["practice"]
    # Cleanup restored original shell env
    assert "@postgres:5432/" in data["restored_auth"]


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1 launcher test")
def test_windows_launcher_assert_native_db_urls_rejects_docker_postgres():
    common = (REPO_ROOT / "scripts" / "state65" / "local-common.ps1").as_posix()
    script = f"""
. '{common}'
$env:PRACTICE_EXECUTION_API_DATABASE_URL = 'postgresql+psycopg://exec_api:pw@postgres:5432/dsa_auth'
Assert-NativeDatabaseUrls @('PRACTICE_EXECUTION_API_DATABASE_URL')
"""
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode != 0
    assert "127.0.0.1:55432" in proc.stderr


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1 stderr retry test")
def test_powershell_51_native_stderr_does_not_abort_wait_retry(tmp_path):
    counter = tmp_path / "attempt.txt"
    probe_py = tmp_path / "probe.py"
    probe_py.write_text(
        f"import pathlib, sys\n"
        f"p = pathlib.Path(r'{counter}')\n"
        f"n = int(p.read_text()) if p.exists() else 0\n"
        f"n += 1\n"
        f"p.write_text(str(n))\n"
        f"if n < 2:\n"
        f"    sys.stderr.write('transient readiness stderr\\n')\n"
        f"    raise SystemExit(1)\n"
        f"raise SystemExit(0)\n",
        encoding="utf-8",
    )
    common = (REPO_ROOT / "scripts" / "state65" / "local-common.ps1").as_posix()
    script = f"""
. '{common}'
function Test-Probe {{
    $ErrorActionPreference = 'Continue'
    $null = & '{sys.executable}' '{probe_py.as_posix()}' 2>$null
    $LASTEXITCODE -eq 0
}}
Wait-LocalCondition 10 {{ Test-Probe }} 'retry failed'
Write-Output 'RETRY_OK'
"""
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    assert "RETRY_OK" in proc.stdout
    assert int(counter.read_text(encoding="utf-8")) == 2
