"""Run one local service with an out-of-band graceful stop marker on Windows."""

from pathlib import Path
import logging
import os
import sys
from threading import Event, Thread


def stop_when_requested(marker: Path, stop: Event):
    while not stop.wait(0.25):
        if marker.is_file():
            stop.set()


def main():
    kind, path, port = sys.argv[1:]
    stop = Event()
    Thread(target=stop_when_requested, args=(Path(path), stop), daemon=True).start()
    logging.basicConfig(level=logging.INFO)
    if kind == "worker":
        from app.practice.execution_worker import run_worker
        return run_worker(stop)
    if kind == "api":
        import uvicorn
        server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=int(port)))

        def stop_api():
            stop.wait()
            server.should_exit = True

        Thread(target=stop_api, daemon=True).start()
        server.run()
        return 0 if server.started else 1
    raise ValueError("Unknown local service")


def probe(kind, port):
    import httpx

    def require(condition, message):
        if not condition:
            raise RuntimeError(message)

    with httpx.Client(trust_env=False, timeout=3) as client:
        if kind == "probe-judge":
            url = f"http://127.0.0.1:{port}"
            require(client.get(f"{url}/languages").status_code == 401, "Anonymous Judge0 access")
            response = client.get(f"{url}/config_info",
                                  headers={"X-Auth-Token": os.environ["PRACTICE_JUDGE0_AUTH_TOKEN"]})
            response.raise_for_status()
            config = response.json()
            require(config["enable_network"] is False and config["allow_enable_network"] is False,
                    "Judge0 network policy mismatch")
            require(config["max_memory_limit"] >= 262144, "Judge0 memory ceiling mismatch")
            from app.practice.judge0 import Judge0, Judge0Deletion
            Judge0(url, os.environ["PRACTICE_JUDGE0_AUTH_TOKEN"]).check()
            Judge0Deletion(url, os.environ["PRACTICE_JUDGE0_AUTH_TOKEN"],
                           os.environ["PRACTICE_JUDGE0_DELETE_TOKEN"]).check()
        else:
            require(client.get(f"http://127.0.0.1:{port}/ready").json()["status"] == "ready",
                    "Backend is not ready")
            from app.auth.database import auth_engine
            from app.practice.execution_api_database import ExecutionAPIStore
            db = auth_engine(os.environ["PRACTICE_EXECUTION_API_DATABASE_URL"])
            try:
                require(ExecutionAPIStore(db, os.environ["PRACTICE_EXECUTION_WORKER_ROLE"]).ready(),
                        "Execution Worker heartbeat is unavailable")
            finally:
                db.dispose()
    return 0


if __name__ == "__main__":
    try:
        code = probe(*sys.argv[1:]) if sys.argv[1].startswith("probe-") else main()
    except Exception as exc:
        logging.error("Local service operation failed (%s)", type(exc).__name__)
        code = 1
    raise SystemExit(code)

