"""Automated preflight and health verification for State 6.5 / 6.9 Execution & Judge0.

Reconciles the State 6.5 local launcher topology:
  - Guest Judge0 API inside Ubuntu VM: 127.0.0.1:2358 (private loopback only)
  - Host SSH tunnel from `start-local.ps1`: 127.0.0.1:12358 (default)
  - Native Windows worker (`start-local.ps1`): connects to host loopback 127.0.0.1:12358

Strictly separates preflight stages so a reachable TCP socket or registered VM NEVER
misleadingly implies full sandbox qualification:
  1. configuration_present
  2. vm_registered
  3. vm_running
  4. tunnel_reachable
  5. authenticated_judge0_health
  6. worker_readiness
  7. sandbox_isolation_qualified
  8. actual_execution_verified

Never prints DSNs, passwords, or provider tokens. Classifies every check as:
  PASS | FAIL | BLOCKED | NOT_RUN
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_NATIVE_TUNNEL_PORT = 12358
DEFAULT_GUEST_JUDGE0_PORT = 2358
DEFAULT_VM_NAME = "dsa-judge0-ubuntu22"

REQUIRED_WORKER_ENV_VARS = (
    "PRACTICE_EXECUTION_WORKER_DATABASE_URL",
    "PRACTICE_EXECUTION_WORKER_ROLE",
    "PRACTICE_JUDGE0_URL",
    "PRACTICE_JUDGE0_AUTH_TOKEN",
    "PRACTICE_JUDGE0_DELETE_TOKEN",
)


def _tcp_probe(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _find_vboxmanage() -> str | None:
    vbox = shutil.which("VBoxManage")
    if vbox:
        return vbox
    default_win = Path(r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe")
    return str(default_win) if default_win.exists() else None


def _check_docker_engine() -> dict:
    try:
        proc = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return {"status": "PASS", "detail": f"Docker Engine reachable (v{proc.stdout.strip()})"}
        return {"status": "BLOCKED", "detail": "Docker Engine not reachable"}
    except FileNotFoundError:
        return {"status": "BLOCKED", "detail": "docker CLI not installed"}
    except subprocess.TimeoutExpired:
        return {"status": "BLOCKED", "detail": "docker info timed out"}


def _check_compose_execution_profile() -> dict:
    env = dict(os.environ)
    env.setdefault("AUTH_POSTGRES_PASSWORD", "preflight-validation-placeholder")
    try:
        proc = subprocess.run(
            ["docker", "compose", "--profile", "execution", "config", "--services"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode != 0:
            return {"status": "FAIL", "detail": "docker compose --profile execution config failed"}
        services = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        if "execution-worker" not in services:
            return {"status": "FAIL", "detail": "execution-worker service missing from execution profile"}
        return {
            "status": "PASS",
            "detail": f"execution profile valid ({len(services)} services, includes execution-worker)",
            "topology_note": (
                "Inside Docker containers 127.0.0.1 is container-local, not host loopback. "
                "For local Judge0 VM execution via SSH tunnel (127.0.0.1:12358 -> VM 127.0.0.1:2358), "
                "use the verified native worker launcher `start-local.ps1`."
            ),
        }
    except Exception as exc:
        return {"status": "BLOCKED", "detail": f"compose check unavailable: {type(exc).__name__}"}


def _check_judge0_stages() -> dict[str, dict]:
    missing = [name for name in REQUIRED_WORKER_ENV_VARS if not os.environ.get(name, "").strip()]
    raw_url = os.environ.get("PRACTICE_JUDGE0_URL", "").strip()
    native_12358 = _tcp_probe("127.0.0.1", DEFAULT_NATIVE_TUNNEL_PORT)
    guest_2358 = _tcp_probe("127.0.0.1", DEFAULT_GUEST_JUDGE0_PORT)

    # 1. Configuration present
    if missing:
        cfg_stage = {
            "status": "BLOCKED",
            "detail": f"Missing required worker/Judge0 env vars: {', '.join(missing)}",
            "missing_env_vars": missing,
        }
    else:
        parsed = urlparse(raw_url)
        if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "::1") or not parsed.port:
            cfg_stage = {
                "status": "FAIL",
                "detail": "PRACTICE_JUDGE0_URL must be an http loopback SSH forward (127.0.0.1 or ::1) with explicit port",
            }
        else:
            cfg_stage = {"status": "PASS", "detail": f"All required env vars present (loopback port {parsed.port})"}

    # 2 & 3. VM registered & VM running
    vbox = _find_vboxmanage()
    if not vbox:
        vm_reg = {"status": "BLOCKED", "detail": "VirtualBox (VBoxManage) is not installed on this host"}
        vm_run = {"status": "BLOCKED", "detail": "VirtualBox not installed"}
    else:
        try:
            all_vms = subprocess.run([vbox, "list", "vms"], capture_output=True, text=True, timeout=10).stdout
            run_vms = subprocess.run([vbox, "list", "runningvms"], capture_output=True, text=True, timeout=10).stdout
            reg = DEFAULT_VM_NAME in all_vms
            running = DEFAULT_VM_NAME in run_vms
            vm_reg = {"status": "PASS" if reg else "BLOCKED", "detail": f"VM '{DEFAULT_VM_NAME}' registered={reg}"}
            vm_run = {"status": "PASS" if running else "BLOCKED", "detail": f"VM '{DEFAULT_VM_NAME}' running={running}"}
        except Exception as exc:
            vm_reg = {"status": "BLOCKED", "detail": f"VBoxManage error: {type(exc).__name__}"}
            vm_run = {"status": "BLOCKED", "detail": "VM state unknown"}

    # 4. Tunnel reachable
    if cfg_stage["status"] == "PASS":
        parsed = urlparse(raw_url)
        t_open = _tcp_probe(parsed.hostname or "127.0.0.1", int(parsed.port or DEFAULT_NATIVE_TUNNEL_PORT))
        tunnel = {
            "status": "PASS" if t_open else "BLOCKED",
            "detail": f"Configured loopback tunnel {parsed.hostname}:{parsed.port} reachable={t_open}",
        }
    else:
        tunnel = {
            "status": "BLOCKED",
            "detail": (
                f"Native tunnel 127.0.0.1:{DEFAULT_NATIVE_TUNNEL_PORT} reachable={native_12358}, "
                f"alt loopback 127.0.0.1:{DEFAULT_GUEST_JUDGE0_PORT} reachable={guest_2358}"
            ),
        }

    # 5-8. Authenticated health, worker readiness, sandbox isolation & actual execution
    # Preflight NEVER fabricates these as PASS; they require live authenticated probes & qualification runs.
    auth_health = {"status": "NOT_RUN", "detail": "Requires reachable tunnel + authenticated Judge0 /system_info probe"}
    worker_ready = {"status": "NOT_RUN", "detail": "Requires live execution worker heartbeat in PostgreSQL"}
    sandbox_qual = {"status": "NOT_RUN", "detail": "Requires live Judge0 sandbox isolation qualification suite"}
    actual_exec = {"status": "NOT_RUN", "detail": "Requires live Python 3 & C++17 execution tests (6 test_live_* + workspace-execution.real.spec.ts)"}

    return {
        "configuration_present": cfg_stage,
        "vm_registered": vm_reg,
        "vm_running": vm_run,
        "tunnel_reachable": tunnel,
        "authenticated_judge0_health": auth_health,
        "worker_readiness": worker_ready,
        "sandbox_isolation_qualified": sandbox_qual,
        "actual_execution_verified": actual_exec,
    }


def run_preflight() -> dict:
    judge_stages = _check_judge0_stages()
    checks = {
        "docker_engine": _check_docker_engine(),
        "compose_execution_profile": _check_compose_execution_profile(),
        **judge_stages,
    }
    statuses = [c["status"] for c in checks.values()]
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "BLOCKED" in statuses:
        overall = "BLOCKED"
    elif "NOT_RUN" in statuses:
        overall = "PARTIAL"
    else:
        overall = "PASS"
    return {
        "overall_status": overall,
        "checks": checks,
        "supported_local_judge0_topology": {
            "guest_judge0_port": DEFAULT_GUEST_JUDGE0_PORT,
            "host_ssh_tunnel_port": DEFAULT_NATIVE_TUNNEL_PORT,
            "launcher": "start-local.ps1",
        },
        "preflight_transport_ready": (
            judge_stages["configuration_present"]["status"] == "PASS"
            and judge_stages["vm_running"]["status"] == "PASS"
            and judge_stages["tunnel_reachable"]["status"] == "PASS"
        ),
        "live_judge0_qualified": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify State 6.5 / 6.9 execution & Judge0 preflight.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON only.")
    args = parser.parse_args(argv)
    report = run_preflight()
    print(json.dumps(report, indent=2))
    return 0 if report["overall_status"] == "PASS" else 2 if report["overall_status"] in {"BLOCKED", "PARTIAL"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
