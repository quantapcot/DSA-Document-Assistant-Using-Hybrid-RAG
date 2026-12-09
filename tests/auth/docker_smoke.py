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


def smoke(api: httpx.Client, mail: httpx.Client, headers: dict[str, str]) -> dict[str, str]:
    eventually(
        lambda: api.get(f"{PREFIX}/me").status_code == 401,
        "Auth did not become ready after migration",
    )
    eventually(lambda: mail.get("/api/v1/messages").status_code == 200, "Mailpit did not become ready")
    credentials = {"email": "docker-smoke@example.com", "password": secrets.token_urlsafe(24)}
    require_status(api.post(f"{PREFIX}/register", json=credentials), 202)
    token = eventually(lambda: verification_token(mail), "Verification mail did not arrive in Mailpit")
    require_status(api.post(f"{PREFIX}/verify-email", json={"token": token, "password": credentials["password"]}), 204)
    require_status(api.post(f"{PREFIX}/login", headers=headers, json=credentials), 200)
    original = api.cookies["dsa_refresh"]
    for invalid_headers in ({"Origin": headers["Origin"]}, {**headers, "Origin": "http://untrusted.example"}):
        require_status(api.post(f"{PREFIX}/refresh", headers=invalid_headers), 403)
    refreshed = api.post(f"{PREFIX}/refresh", headers=headers)
    require_status(refreshed, 200)
    if api.cookies["dsa_refresh"] == original:
        raise RuntimeError("Refresh cookie did not rotate")
    bearer = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    require_status(api.get(f"{PREFIX}/me", headers=bearer), 200)
    require_status(api.post(f"{PREFIX}/logout", headers=headers), 204)
    require_status(api.get(f"{PREFIX}/me", headers=bearer), 401)
    return credentials


def gateway_smoke(api: httpx.Client) -> None:
    index = api.get("/")
    require_status(index, 200)
    for path in ("/login", "/register", "/account"):
        route = api.get(path)
        require_status(route, 200)
        assert route.content == index.content and route.headers["Cache-Control"] == "no-cache"
    asset = re.search(r'src="(/assets/[^\"]+\.js)"', index.text)
    assert asset, "Nginx did not serve the compiled Vite bundle"
    script = api.get(asset[1])
    require_status(script, 200)
    assert "immutable" in script.headers["Cache-Control"] and "127.0.0.1:8000" not in script.text
    require_status(api.get("/assets/missing.js"), 404)
    require_status(api.get("/nginx-health"), 200)
    require_status(api.get("/health"), 200)
    rejected = api.get("/api/auth/me")
    require_status(rejected, 401)
    assert "no-store" in rejected.headers["Cache-Control"]


def study_smoke(api: httpx.Client) -> dict[str, str]:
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
    return study


def learning_smoke(api: httpx.Client, study: dict[str, str]) -> None:
    import fitz

    headers = {"Authorization": f"Bearer {study['token']}"}
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((60, 55), "Breadth-First Search (BFS)", fontsize=20)
        page.insert_textbox(fitz.Rect(60, 75, 540, 215), (
            "Breadth-First Search (BFS) is a graph traversal algorithm that uses a queue. "
            "BFS starts at a source vertex and visits every neighbor at the current distance "
            "before visiting the next level. A queue processes vertices in first-in first-out order. "
            "The visited set avoids revisiting vertices. BFS finds shortest paths in an unweighted graph."
        ), fontsize=12)
        pdf = document.tobytes()
    require_status(api.post("/api/upload", headers=headers, files={"file": ("BFS.pdf", pdf)}), 200)
    for size, reaches_backend in ((15 * 1024**2 + 1, True), (16 * 1024**2 + 1, False)):
        upload = api.post("/api/upload", headers=headers, files={"file": ("BFS.pdf", b"x" * size)})
        require_status(upload, 413)
        if reaches_backend:
            assert "15 MB" in upload.json()["detail"]

    check_uploaded_document(api, study)
    other = study_smoke(api)
    other_headers = {"X-Study-Session-Token": other["token"]}
    assert not api.get("/api/documents", headers=other_headers).json()["documents"]
    require_status(api.get("/api/documents", headers=other_headers, params={"workspace_id": study["workspace_id"]}), 403)
    check_chat(api, study)
    quiz = api.post("/api/quiz", headers=headers, json={"topic": "BFS", "num_questions": 1})
    require_status(quiz, 200)
    assert quiz.json()["requested_count"] == 1 and quiz.json()["generation_error"] == "not_configured"
    topics = api.post("/api/study-topics", headers=headers, json={})
    require_status(topics, 200)
    assert topics.json()["topics"], "Study Topics did not find topics in the document"
    roadmap = api.post("/api/roadmap", headers=headers, json={"topic": "BFS"})
    require_status(roadmap, 200)
    result = roadmap.json()
    assert result["generation_mode"] == "unavailable" and result["generation_error"] == "not_configured"
    print("PASS: Nginx guest API, PDF ingestion, upload limits, isolation, Chat citations, Study Topics and provider-unavailable contracts for Quiz/Roadmap", flush=True)


def check_uploaded_document(api: httpx.Client, study: dict[str, str]) -> None:
    docs = api.get("/api/documents", headers={"X-Study-Session-Token": study["token"]})
    require_status(docs, 200)
    assert {item["filename"] for item in docs.json()["documents"]} == {"BFS.pdf"}


def check_chat(api: httpx.Client, study: dict[str, str]) -> None:
    chat = api.post("/api/chat", headers={"X-Study-Session-Token": study["token"]},
                    json={"query": "How does Breadth-First Search (BFS) use a queue?"})
    require_status(chat, 200)
    assert {item["filename"] for item in chat.json()["citations"]} == {"BFS.pdf"}


def model_warmup_completed(compose: list[str], env: dict[str, str], runs: int = 1) -> bool:
    logs = subprocess.run(
        [*compose, "logs", "--no-color", "backend"], cwd=ROOT, env=env,
        check=True, capture_output=True, encoding="utf-8", errors="replace", timeout=20,
    )
    for line in logs.stdout.splitlines():
        if "Model warmup notice:" in line:
            raise RuntimeError(line)
    return logs.stdout.count("Models preloaded (warmup) successfully.") >= runs


def persistence_smoke(compose, env, api, study, credentials, headers) -> None:
    def cached_weights():
        return subprocess.check_output([
            *compose, "exec", "-T", "backend", "python", "-c",
            "from pathlib import Path; "
            "print(sorted((str(f), f.stat().st_size, f.stat().st_mtime_ns) "
            "for f in Path('/root/.cache/huggingface/hub').glob('*/blobs/*') "
            "if f.is_file() and f.stat().st_size > 1024**2))",
        ], cwd=ROOT, env=env, text=True, timeout=20).strip()

    before = cached_weights()
    assert before != "[]", "No model weights in the Hugging Face volume"
    # Restart each service independently with its original volumes attached.
    for service in ("backend", "frontend", "postgres", "qdrant"):
        subprocess.run([*compose, "restart", service], cwd=ROOT, env=env, check=True, timeout=120)
        eventually(lambda: api.get("/ready").status_code == 200, f"Readiness failed after restart of {service}", seconds=90)
        check_uploaded_document(api, study)
        if service == "backend":
            eventually(lambda: model_warmup_completed(compose, env, runs=2), "Cached model warmup failed", seconds=180)
            assert cached_weights() == before, "Cached model weights changed on restart"
    gateway_smoke(api)
    check_chat(api, study)
    require_status(api.post(f"{PREFIX}/login", headers=headers, json=credentials), 200)
    require_status(api.post(f"{PREFIX}/logout", headers=headers), 204)
    print("PASS: Backend, Nginx, PostgreSQL and Qdrant restarts preserved account, Study data and model weight cache", flush=True)


def frontend_e2e(docker: str, nginx_container: str) -> None:
    subprocess.run([
        docker, "exec", nginx_container, "sh", "-ec",
        "nginx -t && ! command -v node && test ! -e /usr/share/nginx/html/mockServiceWorker.js",
    ], check=True, timeout=20)
    frontend = ROOT / "frontend" / "web"
    package_lock = json.loads((frontend / "package-lock.json").read_text(encoding="utf-8"))
    version = package_lock["packages"]["node_modules/@playwright/test"]["version"]
    subprocess.run([
        docker, "run", "--rm", "--init", "--network", f"container:{nginx_container}", "--ipc", "private",
        "--shm-size", "1g", "--mount", f"type=bind,src={frontend},dst=/source,readonly",
        "--workdir", "/app", "-e", "CI=true", "-e", "E2E_WEB_URL=http://127.0.0.1",
        "-e", "E2E_MAIL_URL=http://mailpit:8025", f"mcr.microsoft.com/playwright:v{version}-noble",
        "sh", "-ec", "tar -C /source --exclude=node_modules --exclude=dist -cf - . | tar -xf - && npm ci --no-audit --no-fund && npm run test:e2e",
    ], check=True, timeout=300)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-backend", action="store_true", help="Also start Qdrant and warm up the configured models")
    parser.add_argument("--with-frontend", action="store_true", help="Run real Playwright Auth tests in the full stack")
    args = parser.parse_args()
    if args.with_frontend and not args.full_backend:
        parser.error("--with-frontend requires --full-backend")
    docker = os.getenv("DOCKER_CLI") or shutil.which("docker")
    if docker is None:
        raise SystemExit("BLOCKED: Docker CLI was not found")
    subprocess.run([docker, "info", "--format", "{{.ServerVersion}}"], check=True, timeout=20)
    api_port, smtp_port, mail_port, pg_port, legacy_port = loopback_ports(5)
    api_origin = f"http://127.0.0.1:{api_port}"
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
        gateway_prefix = f"10.216.{secrets.randbelow(256)}"
        config.update(
            DSA_BACKEND_ENV="docker-local", WEB_PORT=api_port, LEGACY_PORT=legacy_port,
            WEB_PROXY_SUBNET=f"{gateway_prefix}.0/28", WEB_PROXY_IP=f"{gateway_prefix}.2",
            WEB_PROXY_DYNAMIC_RANGE=f"{gateway_prefix}.8/29",
            AUTH_SMOKE_APP_URL="http://127.0.0.1",
            AUTH_SMOKE_ORIGINS=json.dumps([api_origin, "http://127.0.0.1"]),
        )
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
        if args.with_frontend:
            compose += ["--profile", "legacy"]
        print(f"Running isolated project {project}", flush=True)
        try:
            subprocess.run([*compose, "config", "--quiet"], cwd=ROOT, env=env, check=True, timeout=30)
            up = ["up", "--detach", "--build"]
            if args.full_backend:
                up += ["--wait", "--wait-timeout", "360"]
            subprocess.run([*compose, *up], cwd=ROOT, env=env, check=True, timeout=1200)
            with (
                httpx.Client(base_url=api_origin, trust_env=False, timeout=300) as api,
                httpx.Client(base_url=f"http://127.0.0.1:{mail_port}", trust_env=False) as mail,
            ):
                headers = {**HEADERS, "Origin": api_origin} if args.full_backend else HEADERS
                credentials = smoke(api, mail, headers)
                print("PASS: Docker auth migration, SMTP verification, login, CSRF, refresh and logout", flush=True)
                if args.full_backend:
                    gateway_smoke(api)
                    study = study_smoke(api)
                    print("PASS: Nginx static assets, SPA routes, cache policy, API readiness and scoped Study Session", flush=True)
                    if args.with_frontend:
                        with httpx.Client(base_url=f"http://127.0.0.1:{legacy_port}", trust_env=False) as legacy:
                            require_status(legacy.get("/_stcore/health"), 200)
                        print("PASS: Streamlit legacy profile started", flush=True)
                        nginx_container = subprocess.check_output(
                            [*compose, "ps", "-q", "frontend"], cwd=ROOT, env=env, text=True, timeout=20,
                        ).strip()
                        frontend_e2e(docker, nginx_container)
                    eventually(lambda: model_warmup_completed(compose, env), "Model warmup did not complete", seconds=720)
                    print("PASS: Embedding and reranker model warmup", flush=True)
                    if args.with_frontend:
                        learning_smoke(api, study)
                        persistence_smoke(compose, env, api, study, credentials, headers)
        except (AssertionError, RuntimeError, subprocess.SubprocessError):
            subprocess.run([*compose, "ps", "--all"], cwd=ROOT, env=env, timeout=30)
            subprocess.run([*compose, "logs", "--no-color", "--tail", "25"],
                           cwd=ROOT, env=env, timeout=30)
            raise
        finally:
            subprocess.run([*compose, "down"],
                           cwd=ROOT, env=env, check=True, timeout=120)


if __name__ == "__main__":
    main()
