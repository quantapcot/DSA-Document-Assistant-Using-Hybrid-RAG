"""Worker lifecycle on real PostgreSQL with mock or opt-in private Judge0."""

from base64 import b64decode
import json
import logging
import os
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest

from app.practice.execution_worker import QualificationProcessor, Worker, _run_qualification
from app.practice.judge0 import Judge0, Judge0Deletion, JudgeError, UncertainSubmission
from test_execution_queue import bank, practice_roles  # noqa: F401

ORIGIN = "http://127.0.0.1:12358"
AUTH = "synthetic-auth"
DELETE = "synthetic-delete"


def eventually(predicate, timeout=12):
    stop = monotonic() + timeout
    while monotonic() < stop:
        if predicate():
            return
        sleep(0.1)
    pytest.fail("Worker condition exceeded test deadline")


def clients(handler):
    def route(request):
        if request.url.path == "/languages":
            return httpx.Response(200, json=[
                {"id": 71, "name": "Python (3.8.1)"}, {"id": 54, "name": "C++ (GCC 9.2.0)"},
            ])
        return handler(request)

    transport = httpx.MockTransport(route)
    return Judge0(ORIGIN, AUTH, transport=transport), Judge0Deletion(ORIGIN, AUTH, DELETE, transport=transport)


def launch(bank, judge, deletion):
    stop = Event()
    processor = QualificationProcessor(judge, {bank.version})
    worker = Worker(bank.worker, processor, deletion, stop)
    thread = Thread(target=worker.run, daemon=True)
    thread.start()
    return stop, thread


def halt(stop, thread):
    stop.set()
    thread.join(12)
    assert not thread.is_alive()


def submit(bank, index=0, profile="python3"):
    return bank.add(index, kind="run", language=profile, source=QualificationProcessor.SOURCES[profile])


def test_adapter_privacy_bounds_and_no_post_retry(caplog):
    token = str(uuid4())
    requests = []

    def reply(request):
        requests.append(request)
        assert request.headers["X-Auth-Token"] == AUTH
        if request.method == "POST":
            raise httpx.ReadTimeout("sensitive remote payload", request=request)
        if request.method == "DELETE":
            assert request.headers["X-Auth-User"] == DELETE
            return httpx.Response(404, json={"error": "submission not found"})
        assert "X-Auth-User" not in request.headers
        return httpx.Response(200, json={"status": {"id": 7}, "time": "0.125", "memory": 262144})

    judge, cleanup = clients(reply)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(UncertainSubmission, match="could not be confirmed"):
            judge.create("cpp17", "private-source", "private-input", cpu_ms=2000, memory_kib=262144)
        assert judge.poll(token, stdout=True).status == 7
        cleanup.delete(token)
    assert [r.method for r in requests] == ["POST", "GET", "DELETE"]
    payload = json.loads(requests[0].content)
    assert payload["compiler_options"] == "-std=c++17"
    assert b64decode(payload["source_code"]) == b"private-source"
    assert payload["language_id"] == 54 and payload["enable_network"] is False
    assert requests[2].url.params.get("fields") == "token"
    assert token not in requests[2].url.query.decode()
    assert token not in caplog.text and AUTH not in caplog.text and DELETE not in caplog.text
    assert "private-source" not in caplog.text and "private-input" not in caplog.text
    with pytest.raises(JudgeError):
        judge.create("cpp23", "", "", cpu_ms=2000, memory_kib=262144)
    with pytest.raises(JudgeError):
        Judge0("http://192.168.56.247:2358", AUTH)
    with pytest.raises(JudgeError):
        judge.poll("invalid/path")


def test_two_slots_and_cleanup_retry(bank):
    b = bank
    jobs = [submit(b), submit(b, 1, "cpp17")]
    both_posting = Barrier(2, timeout=6)
    tokens = {}
    failed = Event()
    attempts = []

    def reply(request):
        if request.method == "POST":
            payload = json.loads(request.content)
            token = str(uuid4())
            tokens[token] = payload["language_id"]
            if payload["language_id"] == 71:
                assert "compiler_options" not in payload
            both_posting.wait()
            return httpx.Response(201, json={"token": token})
        token = request.url.path.rsplit("/", 1)[1]
        assert token in tokens
        if request.method == "GET":
            return httpx.Response(200, json={"status": {"id": 3}, "stdout": "NjUzCg==", "memory": 4096})
        attempts.append(token)
        if len(attempts) == 1:
            failed.set()
            return httpx.Response(503)
        return httpx.Response(200, json={"token": token})

    stop, thread = launch(b, *clients(reply))
    try:
        eventually(lambda: all(b.api.read(b.users[i], job)["verdict"] == "AC" for i, job in enumerate(jobs)))
        assert set(tokens.values()) == {71, 54}
        assert failed.wait(5)
        eventually(lambda: len(attempts) == 2)
        b.sql("UPDATE dispatches SET cleanup_at=clock_timestamp() WHERE attempts=1")
        eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0)
        assert len(attempts) == 3 and attempts.count(attempts[0]) == 2
    finally:
        halt(stop, thread)


def test_graceful_shutdown_then_recover_known_token(bank):
    b = bank
    job = submit(b)
    token = str(uuid4())
    polling = Event()
    online = Event()
    posts = []

    def reply(request):
        if request.method == "POST":
            posts.append(1)
            return httpx.Response(201, json={"token": token})
        assert request.url.path.endswith(token)
        if request.method == "DELETE":
            return httpx.Response(200, json={"token": token})
        polling.set()
        if not online.is_set():
            raise httpx.ConnectError("simulated disconnect")
        return httpx.Response(200, json={"status": {"id": 7}, "memory": 262144})

    judge, deletion = clients(reply)
    stop, thread = launch(b, judge, deletion)
    try:
        assert polling.wait(5)
    finally:
        halt(stop, thread)
    assert b.sql("SELECT generation FROM execution_jobs") == 1
    assert b.api.read(b.users[0], job)["state"] == "running"
    b.expire(job)
    online.set()
    stop, thread = launch(b, judge, deletion)
    try:
        eventually(lambda: b.api.read(b.users[0], job)["verdict"] == "RE")
        assert b.sql("SELECT generation FROM execution_jobs") == 2 and len(posts) == 1
        eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0)
    finally:
        halt(stop, thread)


@pytest.mark.parametrize("late", [False, True])
def test_uncertain_post_is_not_repeated(bank, late):
    b = bank
    job = submit(b)
    entered, unblock = Event(), Event()
    token = str(uuid4())
    methods = []

    def reply(request):
        methods.append(request.method)
        if request.method == "POST":
            entered.set()
            if late:
                assert unblock.wait(10)
                return httpx.Response(201, json={"token": token})
            raise httpx.ReadTimeout("simulated lost response")
        assert request.method == "DELETE"
        return httpx.Response(200, json={"token": token})

    stop, thread = launch(b, *clients(reply))
    try:
        assert entered.wait(5)
        assert b.sql("SELECT count(*) FROM dispatches") == 1
        if late:
            b.expire(job)
            b.worker.maintain()
            assert b.api.read(b.users[0], job)["state"] == "failed"
            assert b.worker.health()["occupied"] == 1
            unblock.set()
            eventually(lambda: b.worker.health()["occupied"] == 0)
            assert methods == ["POST", "DELETE"]
        else:
            eventually(lambda: b.api.read(b.users[0], job)["state"] == "failed")
            assert b.worker.claim() is None and b.worker.health()["occupied"] == 1
            assert b.worker.take_cleanup() is None and methods == ["POST"]
    finally:
        unblock.set()
        halt(stop, thread)


def test_worker_renews_lease_at_ten_seconds(bank):
    b = bank
    job = submit(b)
    token = str(uuid4())
    waiting = Event()

    def reply(request):
        if request.method == "POST":
            return httpx.Response(201, json={"token": token})
        waiting.set()
        return httpx.Response(200, json={"status": {"id": 2}})

    stop, thread = launch(b, *clients(reply))
    try:
        assert waiting.wait(5)
        first = b.sql("SELECT heartbeat_at FROM execution_jobs WHERE id=:j", j=job)
        eventually(lambda: b.sql("SELECT heartbeat_at FROM execution_jobs WHERE id=:j", j=job) > first, 15)
        since = b.sql("SELECT heartbeat_at FROM execution_jobs WHERE id=:j", j=job) - first
        assert 9 <= since.total_seconds() <= 14
    finally:
        halt(stop, thread)


def test_live_worker_python_cpp(bank, monkeypatch):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the private, isolated Judge0 qualification tunnel")
    b = bank
    origin, auth, admin = (os.environ[name] for name in (
        "PRACTICE_JUDGE0_URL", "PRACTICE_JUDGE0_AUTH_TOKEN", "PRACTICE_JUDGE0_DELETE_TOKEN"))
    guest = os.environ["PRACTICE_TEST_JUDGE0_GUEST"]
    for port in (22, 2358):
        with pytest.raises(OSError), socket.create_connection((guest, port), timeout=1):
            pytest.fail("Direct guest access must be blocked")
    with httpx.Client(base_url=origin, trust_env=False, timeout=3) as unauthenticated:
        assert unauthenticated.get("/languages").status_code == 401
        assert unauthenticated.get("/languages", headers={"X-Auth-Token": "synthetic-wrong"}).status_code == 401
    assert auth and admin
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_DATABASE_URL",
                       b.engines["worker"].url.render_as_string(hide_password=False))
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_ROLE", b.names["worker"])
    jobs = [submit(b), submit(b, 1, "cpp17")]
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_run_qualification, [b.version], stop)
        try:
            eventually(lambda: future.done() or all(
                b.api.read(b.users[i], job)["verdict"] == "AC" for i, job in enumerate(jobs)), 40)
            if future.done():
                future.result()
                pytest.fail("Worker stopped before requested")
            eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0, 15)
        finally:
            stop.set()
        assert future.result(timeout=12) == 0


def test_live_worker_reconciles_a_late_real_token(bank):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the private, isolated Judge0 qualification tunnel")
    b = bank
    origin, auth, admin = (os.environ[name] for name in (
        "PRACTICE_JUDGE0_URL", "PRACTICE_JUDGE0_AUTH_TOKEN", "PRACTICE_JUDGE0_DELETE_TOKEN"))
    judge = Judge0(origin, auth)
    deletion = Judge0Deletion(origin, auth, admin)
    job = submit(b)
    entered, deliver = Event(), Event()
    posts = []

    class LateReply:
        check = judge.check

        def create(self, *args, **kwargs):
            posts.append(1)
            token = judge.create(*args, **kwargs)
            entered.set()
            if not deliver.wait(15):
                raise UncertainSubmission("Test stopped before delivering the response")
            return token

        def poll(self, *args, **kwargs):
            pytest.fail("A stale worker tried to poll the late token")

    stop, thread = launch(b, LateReply(), deletion)
    try:
        assert entered.wait(10)
        b.expire(job)
        b.worker.maintain()
        assert b.worker.health()["occupied"] == 1
        assert b.api.read(b.users[0], job)["state"] == "failed"
        assert b.worker.claim() is None and posts == [1]
        deliver.set()
        eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0, 35)
        assert b.worker.health()["occupied"] == 0 and posts == [1]
    finally:
        deliver.set()
        halt(stop, thread)


def test_live_worker_resumes_real_token(bank):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the private, isolated Judge0 qualification tunnel")
    b = bank
    origin, auth, admin = (os.environ[name] for name in (
        "PRACTICE_JUDGE0_URL", "PRACTICE_JUDGE0_AUTH_TOKEN", "PRACTICE_JUDGE0_DELETE_TOKEN"))
    judge = Judge0(origin, auth)
    deletion = Judge0Deletion(origin, auth, admin)
    job = submit(b)
    disconnected = Event()

    class FirstWorker:
        check = judge.check
        create = judge.create

        def poll(self, token, *, stdout):
            # Interrupt the connection after a real POST and durable token commit.
            disconnected.set()
            raise JudgeError("Simulated interruption before GET")

    stop, thread = launch(b, FirstWorker(), deletion)
    try:
        assert disconnected.wait(10)
        assert b.sql("SELECT count(*) FROM dispatches WHERE token IS NOT NULL") == 1
    finally:
        halt(stop, thread)
    b.expire(job)

    class RestartedWorker:
        poll = judge.poll

        def create(self, *args, **kwargs):
            pytest.fail("Recovered worker attempted another POST")

    stop, thread = launch(b, RestartedWorker(), deletion)
    try:
        eventually(lambda: b.api.read(b.users[0], job)["verdict"] == "AC", 20)
        assert b.sql("SELECT generation FROM execution_jobs") == 2
        eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0)
    finally:
        halt(stop, thread)
