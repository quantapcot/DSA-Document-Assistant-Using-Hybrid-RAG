"""Regression tests for Windows PowerShell 5.1 local launcher helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import stat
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


def test_judge0_systemd_unit_enforces_clean_shutdown_lifecycle():
    unit_path = REPO_ROOT / "scripts" / "state65" / "guest" / "dsa-judge0-local.service"
    text = unit_path.read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # Shutdown ordering: After=docker.service ensures systemd stops Judge0 BEFORE docker.service.
    assert "Requires=docker.service" in lines
    assert "After=docker.service" in lines
    assert "Before=shutdown.target reboot.target halt.target" in lines
    assert "Conflicts=shutdown.target" in lines
    # KillMode=process signals only run-judge0.sh so its EXIT trap can finish `compose down`.
    assert "KillMode=process" in lines
    assert "KillMode=mixed" not in lines
    assert "TimeoutStopSec=45s" in lines


def test_judge0_runner_stale_cleanup_is_project_scoped_and_preserves_volumes():
    runner_path = REPO_ROOT / "scripts" / "state65" / "guest" / "run-judge0.sh"
    text = runner_path.read_text(encoding="utf-8")

    project_filter = "docker ps -aq --filter label=com.docker.compose.project=dsa-judge0-qualification"
    precheck = 'test -z "$(docker ps -aq)"'
    assert project_filter in text
    assert precheck in text
    # Stale project cleanup must happen strictly BEFORE the global empty-container invariant check.
    assert text.index(project_filter) < text.index(precheck)
    assert "docker network rm dsa-judge0-qualification_default" in text
    assert "compose down --timeout 10 --remove-orphans" in text
    assert 'systemctl is-system-running' in text
    assert '"stopping"' in text

    # Never prune or delete Docker volumes or foreign containers.
    for forbidden in (
        "docker volume rm",
        "docker volume prune",
        "docker system prune",
        "docker rm -v",
        "compose down -v",
        "--volumes",
    ):
        assert forbidden not in text


def _find_native_bash() -> str | None:
    if os.name == "nt":
        for candidate in (
            r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
        ):
            if Path(candidate).is_file():
                return candidate
        return None
    return shutil.which("bash")


def test_judge0_stale_cleanup_behavior_with_mock_docker(tmp_path):
    """Execute the exact stale-cleanup block from run-judge0.sh against a fake docker CLI."""
    bash = _find_native_bash()
    if not bash:
        pytest.skip("native bash not available on this host")

    runner_text = (REPO_ROOT / "scripts" / "state65" / "guest" / "run-judge0.sh").read_text(encoding="utf-8")
    runner_text = runner_text.replace("\r\n", "\n")
    start_marker = "stale_judge0="
    end_marker = 'test -z "$(docker ps -aq)"'
    start_idx = runner_text.index(start_marker)
    end_idx = runner_text.index(end_marker) + len(end_marker)
    cleanup_snippet = runner_text[start_idx:end_idx]

    def _run_case(initial_containers: list[str], case_name: str):
        case_dir = tmp_path / case_name
        bin_dir = case_dir / "bin"
        bin_dir.mkdir(parents=True)
        state_file = case_dir / "state"
        log_file = case_dir / "log"
        state_file.write_text("\n".join(initial_containers) + "\n", encoding="utf-8", newline="\n")
        log_file.write_text("", encoding="utf-8", newline="\n")

        fake_docker = bin_dir / "docker"
        fake_docker.write_text(
            """#!/bin/bash
set -euo pipefail
dir="$(cd "$(dirname "$0")/.." && pwd)"
state="$dir/state"
log="$dir/log"
echo "$*" >> "$log"
cmd="$1"; shift
if [[ "$cmd" == "ps" ]]; then
    filter=""
    for arg in "$@"; do
        if [[ "$arg" == label=com.docker.compose.project=* ]]; then
            filter="${arg#label=com.docker.compose.project=}"
        fi
    done
    while IFS=: read -r cid proj; do
        [[ -z "$cid" ]] && continue
        if [[ -z "$filter" || "$proj" == "$filter" ]]; then
            echo "$cid"
        fi
    done < "$state"
elif [[ "$cmd" == "rm" ]]; then
    shift # -f
    tmp="${state}.tmp"
    cp "$state" "$tmp"
    for target in "$@"; do
        grep -v "^${target}:" "$tmp" > "${tmp}.next" || true
        mv "${tmp}.next" "$tmp"
    done
    mv "$tmp" "$state"
elif [[ "$cmd" == "network" && "$1" == "rm" ]]; then
    exit 0
else
    echo "unexpected docker command: $cmd $*" >&2
    exit 99
fi
""",
            encoding="utf-8",
            newline="\n",
        )
        fake_docker.chmod(fake_docker.stat().st_mode | stat.S_IXUSR)

        harness = case_dir / "run_case.sh"
        harness.write_text(
            f'#!/bin/bash\nset -euo pipefail\ndir="$(cd "$(dirname "$0")" && pwd)"\nexport PATH="$dir/bin:$PATH"\n{cleanup_snippet}\n',
            encoding="utf-8",
            newline="\n",
        )
        harness.chmod(harness.stat().st_mode | stat.S_IXUSR)

        proc = subprocess.run(
            [bash, harness.as_posix()],
            capture_output=True,
            text=True,
            timeout=15,
        )
        remaining = [line for line in state_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        calls = log_file.read_text(encoding="utf-8")
        return proc, remaining, calls

    # Case 1: Dirty shutdown left 4 stale Judge0 containers -> all 4 removed, precheck passes.
    proc1, rem1, calls1 = _run_case(
        [
            "c_srv:dsa-judge0-qualification",
            "c_wrk:dsa-judge0-qualification",
            "c_db:dsa-judge0-qualification",
            "c_red:dsa-judge0-qualification",
        ],
        "dirty_judge0_only",
    )
    assert proc1.returncode == 0, proc1.stderr
    assert rem1 == []
    assert "network rm dsa-judge0-qualification_default" in calls1
    assert "volume" not in calls1

    # Case 2: Foreign container exists alongside stale Judge0 container -> only Judge0 removed,
    # foreign container preserved, and global `test -z "$(docker ps -aq)"` still fails cleanly.
    proc2, rem2, calls2 = _run_case(
        [
            "c_srv:dsa-judge0-qualification",
            "c_other:unrelated-project",
        ],
        "foreign_container_preserved",
    )
    assert proc2.returncode != 0
    assert rem2 == ["c_other:unrelated-project"]
    assert "c_other" not in calls2
    assert "volume" not in calls2
