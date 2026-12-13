"""Automated preflight and health verification for State 6.5 / 6.9 Execution & Judge0.

Never prints DSNs, passwords, or provider tokens. Classifies every check as:
  PASS | FAIL | BLOCKED | NOT_RUN
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_WORKER_ENV_VARS = (
    "PRACTICE_EXECUTION_WORKER_DATABASE_URL",
    "PRACTICE_EXECUTION_WORKER_ROLE",
    "PRACTICE_JUDGE0_URL",
    "PRACTICE_JUDGE0_AUTH_TOKEN",
    "PRACTICE_JUDGE0_DELETE_TOKEN",
)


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
        return {"status": "PASS", "detail": f"execution profile valid ({len(services)} services, includes execution-worker)"}
    except Exception as exc:
        return {"status": "BLOCKED", "detail": f"compose check unavailable: {type(exc).__name__}"}


def _check_judge0_config_and_tunnel() -> dict:
    missing = [name for name in REQUIRED_WORKER_ENV_VARS if not os.environ.get(name, "").strip()]
    raw_url = os.environ.get("PRACTICE_JUDGE0_URL", "").strip()
    if missing:
        # Still probe default loopback port 2358 to report tunnel reachability accurately.
        tunnel_open = _tcp_probe("127.0.0.1", 2358)
        return {
            "status": "BLOCKED",
            "detail": (
                f"Missing required worker/Judge0 env vars: {', '.join(missing)}; "
                f"default loopback 127.0.0.1:2358 reachable={tunnel_open}"
            ),
            "missing_env_vars": missing,
            "default_tunnel_reachable": tunnel_open,
        }

    parsed = urlparse(raw_url)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "::1") or not parsed.port:
        return {
            "status": "FAIL",
            "detail": "PRACTICE_JUDGE0_URL must be an http loopback SSH forward (127.0.0.1 or ::1) with explicit port",
        }
    tunnel_open = _tcp_probe(parsed.hostname, parsed.port)
    if not tunnel_open:
        return {
            "status": "BLOCKED",
            "detail": f"Loopback SSH tunnel {parsed.hostname}:{parsed.port} is not accepting TCP connections",
        }
    return {
        "status": "PASS",
        "detail": f"All required worker/Judge0 env vars present and loopback tunnel {parsed.hostname}:{parsed.port} reachable",
    }


def _tcp_probe(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def run_preflight() -> dict:
    checks = {
        "docker_engine": _check_docker_engine(),
        "compose_execution_profile": _check_compose_execution_profile(),
        "judge0_tunnel_and_secrets": _check_judge0_config_and_tunnel(),
    }
    statuses = [c["status"] for c in checks.values()]
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "BLOCKED" in statuses:
        overall = "BLOCKED"
    else:
        overall = "PASS"
    return {
        "overall_status": overall,
        "checks": checks,
        "live_judge0_ready": checks["judge0_tunnel_and_secrets"]["status"] == "PASS",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify State 6.5 / 6.9 execution & Judge0 preflight.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON only.")
    args = parser.parse_args(argv)
    report = run_preflight()
    print(json.dumps(report, indent=2))
    return 0 if report["overall_status"] == "PASS" else 2 if report["overall_status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
