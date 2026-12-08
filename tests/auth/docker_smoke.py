"""Run Authentication or the full backend in an isolated Compose project."""
import argparse
import base64
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "/api/auth"
HEADERS = {"Origin": "http://127.0.0.1:5173", "X-CSRF-Protection": "1"}


def loopback_ports(count: int) -> list[int]:
    with ExitStack() as resources:
        listeners = [resources.enter_context(socket.socket()) for _ in range(count)]
        for listener in listeners:
            listener.bind(("127.0.0.1", 0))
        return [listener.getsockname()[1] for listener in listeners]


def eventually(probe, description: str, seconds: int = 45):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = probe()
        except httpx.TransportError:
            result = None
        if result:
            return result
        time.sleep(0.5)
    raise RuntimeError(description)


def require_status(response: httpx.Response, expected: int) -> None:
    if response.status_code != expected:
        raise RuntimeError(f"{response.request.method} {response.url.path} returned {response.status_code}, expected {expected}")


def verification_token(mail: httpx.Client) -> str | None:
    listing = mail.get("/api/v1/messages")
    require_status(listing, 200)
    for message in listing.json()["messages"] or []:
        if message["Subject"] == "Verify your DSA account":
            details = mail.get(f"/api/v1/message/{message['ID']}")
            require_status(details, 200)
            token = re.search(r"/verify-email#token=([A-Za-z0-9_-]{43})", details.json()["Text"])
            if token:
                return token[1]
    return None


def smoke(api: httpx.Client, mail: httpx.Client) -> None:
    eventually(
        lambda: api.get(f"{PREFIX}/me").status_code == 401,
        "Auth did not become ready after migration",
    )
    eventually(lambda: mail.get("/api/v1/messages").status_code == 200, "Mailpit did not become ready")
    credentials = {"email": "docker-smoke@example.com", "password": secrets.token_urlsafe(24)}
    require_status(api.post(f"{PREFIX}/register", json=credentials), 202)
    token = eventually(lambda: verification_token(mail), "Verification mail did not arrive in Mailpit")
    require_status(api.post(f"{PREFIX}/verify-email", json={"token": token, "password": credentials["password"]}), 204)
    require_status(api.post(f"{PREFIX}/login", headers=HEADERS, json=credentials), 200)
    original = api.cookies["dsa_refresh"]
    refreshed = api.post(f"{PREFIX}/refresh", headers=HEADERS)
    require_status(refreshed, 200)
    if api.cookies["dsa_refresh"] == original:
        raise RuntimeError("Refresh cookie did not rotate")
    bearer = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    require_status(api.get(f"{PREFIX}/me", headers=bearer), 200)
    require_status(api.post(f"{PREFIX}/logout", headers=HEADERS), 204)
    require_status(api.get(f"{PREFIX}/me", headers=bearer), 401)


def study_smoke(api: httpx.Client) -> None:
    response = api.get("/ready")
    require_status(response, 200)
    if response.json().get("qdrant") != "ready":
        raise RuntimeError("Qdrant readiness was not reported")
    session = api.post("/api/sessions")
    require_status(session, 201)
    study = session.json()
    docs = api.get("/api/documents", headers={"X-Study-Session-Token": study["token"]})
    require_status(docs, 200)
    if docs.json()["workspace_id"] != study["workspace_id"]:
        raise RuntimeError("Study workspace was not isolated")


def model_warmup_completed(compose: list[str], env: dict[str, str]) -> bool:
    logs = subprocess.run(
        [*compose, "logs", "--no-color", "backend"], cwd=ROOT, env=env,
        check=True, capture_output=True, encoding="utf-8", errors="replace", timeout=20,
    )
    for line in logs.stdout.splitlines():
        if "Model warmup notice:" in line:
            raise RuntimeError(line)
    return "Models preloaded (warmup) successfully." in logs.stdout


def frontend_e2e(docker: str, project: str) -> None:
    frontend = ROOT / "frontend" / "web"
    package_lock = json.loads((frontend / "package-lock.json").read_text(encoding="utf-8"))
    version = package_lock["packages"]["node_modules/@playwright/test"]["version"]
    subprocess.run([
        docker, "run", "--rm", "--init", "--network", f"{project}_default", "--ipc", "private",
        "--shm-size", "1g", "--mount", f"type=bind,src={frontend},dst=/source,readonly",
        "--workdir", "/app", "-e", "CI=true", "-e", "E2E_BACKEND_URL=http://backend:8000",
        "-e", "E2E_MAIL_URL=http://mailpit:8025", f"mcr.microsoft.com/playwright:v{version}-noble",
        "sh", "-ec", "cp -a /source/. /app/ && npm ci --no-audit --no-fund && npm run test:e2e",
    ], check=True, timeout=300)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-backend", action="store_true", help="Also start Qdrant and warm up the configured models")
    parser.add_argument("--with-frontend", action="store_true", help="Run real Playwright Auth tests in the full stack")
    args = parser.parse_args()
    if args.with_frontend and not args.full_backend:
        parser.error("--with-frontend requires --full-backend")
    docker = shutil.which("docker")
    if docker is None:
        raise SystemExit("BLOCKED: Docker CLI was not found")
    subprocess.run([docker, "info", "--format", "{{.ServerVersion}}"], check=True, timeout=20)
    api_port, smtp_port, mail_port, pg_port = loopback_ports(4)
    project = f"dsa-auth-smoke-{secrets.token_hex(5)}"
    config = {
        "AUTH_POSTGRES_DB": "dsa_auth",
        "AUTH_POSTGRES_USER": "dsa_auth",
        "AUTH_POSTGRES_PASSWORD": secrets.token_hex(24),
        "AUTH_SMOKE_SECRET_KEY": secrets.token_hex(32),
        "AUTH_SMOKE_OUTBOX_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "AUTH_SMOKE_IMAGE": f"{project}-backend:smoke",
        "AUTH_SMOKE_API_PORT": api_port,
        "AUTH_MAILPIT_SMTP_PORT": smtp_port,
        "AUTH_MAILPIT_UI_PORT": mail_port,
        "AUTH_POSTGRES_DEV_PORT": pg_port,
    }
    if args.full_backend:
        config.update(DSA_BACKEND_ENV="test")
        if args.with_frontend:
            config.update(AUTH_SMOKE_APP_URL="http://127.0.0.1:4173")
        files = ["-f", "docker-compose.yml", "-f", "tests/auth/docker-compose.full-smoke.yml"]
    else:
        files = ["-f", "docker-compose.auth-dev.yml", "-f", "tests/auth/docker-compose.smoke.yml"]
    env = {name: value for name, value in os.environ.items() if name not in config}
    with tempfile.TemporaryDirectory(prefix=project) as directory:
        env_file = Path(directory) / "smoke.env"
        env_file.write_text("".join(f"{key}={value}\n" for key, value in config.items()), encoding="utf-8")
        compose = [
            docker, "compose", "--project-name", project, "--env-file", str(env_file), *files,
        ]
        try:
            up = ["up", "--detach", "--build"]
            if args.full_backend:
                up += ["--wait", "--wait-timeout", "360", "backend"]
            subprocess.run([*compose, *up], cwd=ROOT, env=env, check=True, timeout=1200)
            with (
                httpx.Client(base_url=f"http://127.0.0.1:{api_port}", trust_env=False) as api,
                httpx.Client(base_url=f"http://127.0.0.1:{mail_port}", trust_env=False) as mail,
            ):
                smoke(api, mail)
                print("PASS: Docker auth migration, SMTP verification, login, refresh and logout", flush=True)
                if args.full_backend:
                    study_smoke(api)
                    print("PASS: Full backend readiness and scoped Study Session on Qdrant", flush=True)
                    if args.with_frontend:
                        frontend_e2e(docker, project)
                    eventually(lambda: model_warmup_completed(compose, env), "Model warmup did not complete", seconds=720)
                    print("PASS: Embedding and reranker model warmup", flush=True)
        finally:
            subprocess.run([*compose, "down", "--volumes", "--rmi", "local"],
                           cwd=ROOT, env=env, check=True, timeout=120)


if __name__ == "__main__":
    main()
