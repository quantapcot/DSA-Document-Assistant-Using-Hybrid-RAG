from base64 import b64decode, b64encode
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
import logging
import os
from threading import Event
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.practice.execution_worker import Lease, Worker, YieldLease, run_worker
from app.practice.judge0 import Judge0, Judge0Deletion, JudgeResult, ResourceLimit
from app.practice.judging import JudgingCatalog, JudgingEngine, case_verdict, public_output
from app.practice.models import Problem, ProblemVersion, TestCase as CatalogCase, VersionLanguage
from app.practice.output_checker import matches_output
from test_execution_queue import bank, practice_roles  # noqa: F401
from test_execution_worker import clients, eventually


@pytest.mark.parametrize(("checker", "actual", "expected", "matches"), [
    ("tokens", b" 1\r\n2\t", "1 2", True),
    ("tokens", b"1 2 3", "1 2", False),
    ("tokens", b"", " \n\t", True),
    ("tokens", b"", "1", False),
    ("tokens", b"1\xc2\xa02", "1 2", False),
    ("tokens", b"02", "2", False),
    ("exact", b"", "", True),
    ("exact", b"\n", "", False),
    ("exact", b"2\r\n", "2\n", False),
    ("exact", b"\xc4\x91\n", "đ\n", True),
    ("exact", b"\xff", "\ufffd", False),
])
def test_golden_checker(checker, actual, expected, matches):
    assert matches_output(checker, actual, expected) == matches


@pytest.mark.parametrize(("status", "proof", "output", "verdict"), [
    (3, None, b"ok", "AC"),
    (3, None, b"bad", "WA"),
    (4, None, b"ok", "WA"),
    (5, None, b"", "TLE"),
    (6, None, b"", "CE"),
    (7, None, b"", "RE"),
    (8, None, b"", "RE"),
    (11, None, b"", "RE"),
    (11, ResourceLimit.MEMORY, b"", "MLE"),
    (11, ResourceLimit.OUTPUT, b"", "OLE"),
    (11, ResourceLimit.UNSPECIFIED, b"", "RESOURCE_LIMIT"),
    (13, ResourceLimit.OUTPUT, b"", "INTERNAL_ERROR"),
    (14, None, b"", "RE"),
])
def test_verdict_requires_evidence(status, proof, output, verdict):
    result = JudgeResult(status, 10, 262144, output, proof)
    assert case_verdict(result, "tokens", "ok") == verdict


def test_stdout_preview_does_not_change_checker_bytes():
    assert public_output(b"one\x00\x1b\r\ntwo\t\xff") == "one\ntwo\t\ufffd"
    assert len(public_output(b"\xff" * 65536).encode("utf-8")) <= 65536
    assert not matches_output("exact", b"one\x00", "one")


PUBLIC = (("public", 2, "1", "2"), ("public", 9, "3", "6"))
HIDDEN = (("hidden", 37, "45791", "91582"), ("hidden", 42, "5913", "11826"))
PYTHON = "print(int(input()) * 2)"
CPP = "#include <iostream>\nint main(){int x; std::cin >> x; std::cout << x*2 << '\\n';}"


def publish(b, number=2, *, checker="tokens", cpu_limit=1200, memory_limit=65536,
            cases=PUBLIC + HIDDEN):
    with Session(b.admin) as db, db.begin():
        problem = db.get(Problem, b.problem)
        version = ProblemVersion(problem_id=problem.id, version=number, title="Synthetic fixture",
                                 difficulty="easy", description_md="", input_md="", output_md="",
                                 constraints_md="", checker=checker, cpu_limit_ms=cpu_limit,
                                 memory_limit_kib=memory_limit)
        db.add(version)
        db.flush()
        db.add_all(VersionLanguage(version_id=version.id, language=language, starter_source="",
                                   reference_source="reference-private") for language in ("python3", "cpp17"))
        # Reverse insertion order to check ordering independently of physical rows.
        db.add_all(CatalogCase(version_id=version.id, visibility=scope, position=pos, stdin=stdin,
                               expected_stdout=expected) for scope, pos, stdin, expected in reversed(cases))
        db.flush()
        version.published_at = datetime.now(UTC)
        db.flush()
        problem.published_version_id = version.id
        return version.id


def enqueue(b, version, *, action="run", index=0, source=PYTHON, profile="python3"):
    return b.api.enqueue(b.users[index], b.problem, version, profile, action, source, str(uuid4()))


class Provider:
    def __init__(self, outputs):
        self.outputs = outputs
        self.posts = []
        self.values = {}
        self.polls = []
        self.deleted = []
        self.fail_poll = False

    def __call__(self, request):
        token = request.url.path.rsplit("/", 1)[-1]
        if request.method == "POST":
            data = json.loads(request.content)
            stdin = b64decode(data["stdin"]).decode()
            self.posts.append((stdin, data))
            token = str(uuid4())
            self.values[token] = stdin
            return httpx.Response(201, json={"token": token})
        stdin = self.values[token]
        if request.method == "GET":
            self.polls.append((stdin, request.url.params["fields"]))
            if self.fail_poll:
                raise httpx.ConnectError("provider unreachable")
            status, output = self.outputs[stdin]
            return httpx.Response(200, json={
                "status": {"id": status}, "stdout": b64encode(output).decode(),
                "time": "0.333" if stdin in ("45791", "5913") else "0.025",
                "memory": 246891 if stdin in ("45791", "5913") else 2048,
                "message": "private-provider-diagnostic", "resource_limit": "memory",
            })
        self.deleted.append(token)
        return httpx.Response(200, json={"token": token})


def engine(b, provider):
    judge, deletion = clients(provider)
    return JudgingEngine(judge, JudgingCatalog(b.engines["worker"])), deletion


def process(b, processor, stop=None):
    claim = b.worker.claim()
    assert claim
    processor(Lease(b.worker, claim, stop or Event(), Event()))


def test_run_checks_all_public_cases_against_pinned_version(bank):
    b = bank
    version = publish(b, checker="exact")
    job = enqueue(b, version)
    publish(b, number=3, checker="tokens", cpu_limit=600, memory_limit=32768)
    provider = Provider({"1": (3, b"2\n"), "3": (3, b"6")})
    processor, _ = engine(b, provider)
    with b.engines["worker"].connect() as db:
        assert db.exec_driver_sql("SELECT language FROM practice.practice_version_languages LIMIT 1").scalar()
        for field in ("reference_source", "starter_source"):
            with pytest.raises(DBAPIError, match="permission denied"), db.begin_nested():
                db.exec_driver_sql(f"SELECT {field} FROM practice.practice_version_languages")
    process(b, processor)
    row = b.api.read(b.users[0], job)
    assert row["version_id"] == version and row["verdict"] == "WA"
    assert [(r["position"], r["verdict"], r["output"]) for r in row["examples"]] == [
        (2, "WA", "2\n"), (9, "AC", "6"),
    ]
    assert [s for s, _ in provider.posts] == ["1", "3"]
    for _, payload in provider.posts:
        assert (payload["language_id"], payload["cpu_time_limit"], payload["memory_limit"]) == (71, 1.2, 65536)


@pytest.mark.parametrize(("first_actual", "expected_order"), [
    (b"wrong", ["1"]),
    (b" 2\n", ["1", "3", "45791"]),
])
def test_submit_fail_fast_and_no_hidden_data_in_api_or_logs(bank, caplog, first_actual, expected_order):
    b = bank
    version = publish(b)
    job = enqueue(b, version, action="submit")
    provider = Provider({"1": (3, first_actual), "3": (3, b"6"),
                         "45791": (3, b"hidden-actual"), "5913": (3, b"11826")})
    processor, deletion = engine(b, provider)
    caplog.set_level(logging.DEBUG)
    process(b, processor)
    row = b.api.read(b.users[0], job)
    history = b.api.history(b.users[0], b.problem)
    assert row["verdict"] == history[0]["verdict"] == "WA"
    assert row["runtime_ms"] == 25 and row["memory_kib"] == 2048
    assert [s for s, _ in provider.posts] == expected_order
    assert {r["position"] for r in row["examples"]} == ({2} if len(expected_order) == 1 else {2, 9})
    assert all(set(fields.split(",")) == {"status", "stdout"} for stdin, fields in provider.polls
               if stdin == "45791")
    private = ("45791", "91582", "hidden-actual", "246891", "private-provider-diagnostic",
               PYTHON, *provider.values)
    assert all(value not in caplog.text and value not in str((row, history)) for value in private)
    worker = Worker(b.worker, processor, deletion, Event())
    for _ in provider.posts:
        worker._maintenance()
    assert len(provider.deleted) == len(provider.posts)
    assert b.sql("SELECT count(*) FROM dispatches") == 0


def test_resume_multiple_cases_without_reposting_and_fence_old_worker(bank):
    b = bank
    version = publish(b)
    job = enqueue(b, version, action="submit")
    provider = Provider({"1": (3, b"2"), "3": (3, b"6"), "45791": (3, b"91582"),
                         "5913": (3, b"11826")})
    processor, deletion = engine(b, provider)
    first = b.worker.claim()
    intent = b.worker.begin_dispatch(job, first["fence"], "public", 2)
    token = processor.judge.create("python3", PYTHON, "1", cpu_ms=1200, memory_kib=65536)
    assert b.worker.record_token(job, first["fence"], intent, token)
    b.worker.complete_case(job, first["fence"], intent, "AC", public_output="2")
    pending = b.worker.begin_dispatch(job, first["fence"], "public", 9)
    pending_token = processor.judge.create("python3", PYTHON, "3", cpu_ms=1200, memory_kib=65536)
    assert b.worker.record_token(job, first["fence"], pending, pending_token)
    b.expire(job)
    with pytest.raises(DBAPIError, match="lease_lost"):
        b.worker.complete_case(job, first["fence"], pending, "AC")
    process(b, processor)
    assert b.sql("SELECT generation FROM execution_jobs") == 2
    assert [s for s, _ in provider.posts] == ["1", "3", "45791", "5913"]
    assert b.api.read(b.users[0], job)["verdict"] == "AC"
    worker = Worker(b.worker, processor, deletion, Event())
    for _ in provider.posts:
        worker._maintenance()
    assert len(provider.deleted) == 4


def test_deadline_quarantines_known_submission_until_cleanup(bank, monkeypatch):
    b = bank
    version = publish(b)
    job = enqueue(b, version)
    provider = Provider({"1": (1, b"")})
    processor, deletion = engine(b, provider)
    lease = Lease(b.worker, b.worker.claim(), Event(), Event())

    def deadline():
        b.sql("UPDATE execution_jobs SET deadline=now(), lease_until=now() WHERE id=:j", j=job)
        lease.deadline = 0
        lease.check()

    monkeypatch.setattr(lease, "wait_for_poll", deadline)
    with pytest.raises(YieldLease):
        processor(lease)
    b.worker.maintain()
    assert [s for s, _ in provider.posts] == ["1"]
    assert b.api.read(b.users[0], job)["verdict"] == "INTERNAL_ERROR"
    assert b.worker.health()["occupied"] == 1
    Worker(b.worker, processor, deletion, Event())._maintenance()
    assert b.worker.health()["occupied"] == 0


def test_provider_nzec_and_measured_output_limit(bank):
    b = bank
    version = publish(b)
    job = enqueue(b, version)
    output_overflow = b"x" * 65537
    provider = Provider({"1": (11, b""), "3": (3, output_overflow)})
    processor, _ = engine(b, provider)
    process(b, processor)
    row = b.api.read(b.users[0], job)
    assert row["verdict"] == "RE"
    assert [case["verdict"] for case in row["examples"]] == ["RE", "OLE"]
    assert all(case["output"] is None for case in row["examples"])


def test_internal_error_takes_precedence_over_a_previous_run_failure(bank):
    b = bank
    version = publish(b)
    job = enqueue(b, version)
    provider = Provider({"1": (3, b"wrong"), "3": (13, b"provider-internal-private")})
    processor, deletion = engine(b, provider)
    process(b, processor)
    row = b.api.read(b.users[0], job)
    assert row["state"] == "failed" and row["verdict"] == "INTERNAL_ERROR"
    assert row["examples"] == []
    for _ in provider.posts:
        Worker(b.worker, processor, deletion, Event())._maintenance()
    assert b.sql("SELECT count(*) FROM dispatches") == 0


def test_unknown_second_post_keeps_checkpoint_and_quarantine(bank):
    b = bank
    version = publish(b)
    job = enqueue(b, version, action="submit")
    provider = Provider({"1": (3, b"2")})
    unknown_posts = []

    def reply(request):
        if request.method == "POST" and provider.posts:
            unknown_posts.append(request.method)
            raise httpx.ReadTimeout("Simulated lost POST reply")
        return provider(request)

    processor, deletion = engine(b, reply)
    active = b.worker.claim()
    lease = Lease(b.worker, active, Event(), Event())
    worker = Worker(b.worker, processor, deletion, Event())
    worker._execute(lease)
    worker._maintenance()
    assert b.worker.claim() is None and b.worker.health()["occupied"] == 1
    assert b.api.read(b.users[0], job)["verdict"] == "INTERNAL_ERROR"
    assert b.sql("SELECT count(*) FROM case_progress WHERE verdict='AC'") == 1
    assert b.sql("SELECT count(*) FROM dispatches WHERE token IS NULL") == 1
    assert unknown_posts == ["POST"]


def test_live_judging_engine(bank, monkeypatch):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the private qualification Judge0 tunnel")
    b = bank
    version = publish(b)
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_DATABASE_URL",
                       b.engines["worker"].url.render_as_string(hide_password=False))
    monkeypatch.setenv("PRACTICE_EXECUTION_WORKER_ROLE", b.names["worker"])
    jobs = (
        (0, enqueue(b, version)),
        (1, enqueue(b, version, index=1, action="submit", profile="cpp17", source=CPP)),
        (2, enqueue(b, version, index=2, action="submit", source="x=int(input()); print(x*2 if x < 100 else 0)")),
        (3, enqueue(b, version, index=3, profile="cpp17", source="this is not C++ code")),
        (4, enqueue(b, version, index=4, source="raise SystemExit(1)")),
        (5, enqueue(b, version, index=5, source="while True: pass")),
    )
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(run_worker, stop)
        try:
            eventually(lambda: worker.done() or all(b.api.read(b.users[i], job)["verdict"]
                                                   for i, job in jobs), 75)
            if worker.done():
                worker.result()
                pytest.fail("Worker stopped unexpectedly")
            results = [b.api.read(b.users[i], job) for i, job in jobs]
            assert [r["verdict"] for r in results] == ["AC", "AC", "WA", "CE", "RE", "TLE"]
            counts = [b.sql("SELECT count(*) FROM case_progress WHERE job_id=:j", j=job) for _, job in jobs]
            assert counts == [2, 4, 3, 2, 2, 2]
            assert all([case["position"] for case in row["examples"]] == [2, 9] for row in results)
            assert all("45791" not in str(row) and "91582" not in str(row) for row in results)
            eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0, 45)
        finally:
            stop.set()
        assert worker.result(timeout=12) == 0


def test_live_judging_recovers_multiple_cases(bank):
    if os.getenv("PRACTICE_TEST_JUDGE0") != "1":
        pytest.skip("Requires the private qualification Judge0 tunnel")
    b = bank
    origin, auth, admin = (os.environ[name] for name in (
        "PRACTICE_JUDGE0_URL", "PRACTICE_JUDGE0_AUTH_TOKEN", "PRACTICE_JUDGE0_DELETE_TOKEN"))
    judge = Judge0(origin, auth)
    deletion = Judge0Deletion(origin, auth, admin)
    version = publish(b)
    job = enqueue(b, version, action="submit")
    attempts = []

    class LostPolling:
        check = judge.check

        def create(self, language, source, stdin, **limits):
            attempts.append(stdin)
            return judge.create(language, source, stdin, **limits)

        def poll(self, token, **options):
            if len(attempts) == 2:
                raise YieldLease
            return judge.poll(token, **options)

    catalog = JudgingCatalog(b.engines["worker"])
    with pytest.raises(YieldLease):
        process(b, JudgingEngine(LostPolling(), catalog))
    assert attempts == ["1", "3"]
    assert b.sql("SELECT count(*) FROM case_progress WHERE verdict='AC'") == 1
    b.expire(job)

    class Resumed:
        check = judge.check
        poll = judge.poll

        def create(self, language, source, stdin, **limits):
            attempts.append(stdin)
            return judge.create(language, source, stdin, **limits)

    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(Worker(b.worker, JudgingEngine(Resumed(), catalog), deletion, stop).run)
        try:
            eventually(lambda: b.api.read(b.users[0], job)["verdict"] == "AC", 25)
            assert b.sql("SELECT generation FROM execution_jobs WHERE id=:j", j=job) == 2
            assert attempts == ["1", "3", "45791", "5913"]
            eventually(lambda: b.sql("SELECT count(*) FROM dispatches") == 0, 15)
        finally:
            stop.set()
        worker.result(timeout=12)
