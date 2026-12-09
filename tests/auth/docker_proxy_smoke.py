"""Verify the built Nginx gateway against a test-only HTTP upstream."""

import argparse
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time


class TestUpstream(BaseHTTPRequestHandler):
    def do_POST(self):
        headers = self.headers
        body = self.rfile.read(int(headers["Content-Length"]))
        result = json.dumps({
            "path": self.path, "payload": json.loads(body),
            "headers": {name.lower(): headers.get(name) for name in (
                "Authorization", "Cookie", "Origin", "X-CSRF-Protection", "Host", "Content-Type",
                "X-Forwarded-For", "X-Real-IP", "X-Forwarded-Proto", "Forwarded", "X-Forwarded-Host",
            )},
        }).encode()
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Probe", "gateway")
        self.send_header("Set-Cookie", "proxy_probe=ok; Path=/api/auth; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(result)

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b"data: first\n\n")
        self.wfile.flush()
        time.sleep(1.25)
        self.wfile.write(b"data: second\n\n")


def smoke(api) -> None:
    from docker_smoke import eventually, require_status

    eventually(lambda: api.get("/nginx-health").status_code == 200, "Nginx did not become ready")
    origin = str(api.base_url).rstrip("/")
    headers = {
        "Authorization": "Bearer fixture", "Cookie": "proxy_fixture=ok", "Origin": origin,
        "X-CSRF-Protection": "1", "X-Forwarded-For": "192.0.2.8", "X-Real-IP": "192.0.2.8",
        "X-Forwarded-Proto": "https", "Forwarded": "for=192.0.2.8", "X-Forwarded-Host": "fixture.invalid",
    }
    response = api.post("/api/proxy-probe?q=one%2Ftwo", headers=headers, json={"value": "fixture"})
    require_status(response, 201)
    assert response.headers["X-Probe"] == "gateway"
    assert response.cookies["proxy_probe"] == "ok"
    assert response.headers["Content-Type"] == "application/json"
    assert "no-store" in response.headers["Cache-Control"]
    result = response.json()
    assert result["path"] == "/api/proxy-probe?q=one%2Ftwo" and result["payload"] == {"value": "fixture"}
    seen = result["headers"]
    for name in ("Authorization", "Cookie", "Origin", "X-CSRF-Protection"):
        assert seen[name.lower()] == headers[name]
    assert seen["host"] == api.base_url.netloc.decode() and seen["content-type"] == "application/json"
    assert seen["x-forwarded-for"] == seen["x-real-ip"] != headers["X-Forwarded-For"]
    assert seen["x-forwarded-proto"] == "http" and seen["forwarded"] is None and seen["x-forwarded-host"] is None

    with api.stream("GET", "/api/proxy-stream") as stream:
        require_status(stream, 200)
        assert stream.headers["Content-Type"] == "text/event-stream"
        events = (line for line in stream.iter_lines() if line.startswith("data:"))
        assert next(events) == "data: first"
        first = time.monotonic()
        assert next(events) == "data: second"
        assert time.monotonic() - first >= 0.8, "Nginx buffered both SSE events"
    print("PASS: Nginx preserved method, query, body, cookies and API headers, replaced forwarded headers and streamed SSE", flush=True)


def main() -> None:
    import httpx

    from docker_smoke import loopback_ports

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="dsa-react-gateway:smoke")
    args = parser.parse_args()
    docker = os.getenv("DOCKER_CLI") or shutil.which("docker")
    if not docker:
        raise SystemExit("BLOCKED: Docker CLI was not found")
    script = Path(__file__).resolve()
    name = f"dsa-proxy-smoke-{secrets.token_hex(5)}"
    (port,) = loopback_ports(1)

    def run(*command):
        subprocess.run([docker, *command], check=True, timeout=120)

    with ExitStack() as stack:
        run("network", "create", name)
        stack.callback(run, "network", "rm", name)
        run("run", "--detach", "--rm", "--name", f"{name}-upstream", "--network", name, "--network-alias", "backend",
            "--mount", f"type=bind,src={script},dst=/probe.py,readonly", "python:3.11-slim", "python", "/probe.py", "--upstream")
        stack.callback(run, "stop", f"{name}-upstream")
        run("run", "--detach", "--rm", "--name", f"{name}-nginx", "--network", name,
            "--publish", f"127.0.0.1:{port}:80", args.image)
        stack.callback(run, "stop", f"{name}-nginx")
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as api:
            smoke(api)


if __name__ == "__main__":
    if sys.argv[1:] == ["--upstream"]:
        ThreadingHTTPServer(("0.0.0.0", 8000), TestUpstream).serve_forever()
    else:
        main()
