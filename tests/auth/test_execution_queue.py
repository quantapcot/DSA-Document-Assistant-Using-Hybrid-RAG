"""Real PostgreSQL tests. Clock boundaries are moved only by the disposable database owner."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import os
from pathlib import Path
import subprocess
from threading import Barrier
from uuid import uuid4

from psycopg import sql
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.auth.database import ALEMBIC_INI, auth_engine, check_schema
from app.auth.models import User
from app.practice.execution_queue import ExecutionQueue, ExecutionStore, HEARTBEAT_SECONDS
from app.practice.models import TestCase as CatalogCase, VersionLanguage
from app.practice.schemas import SupportedLanguage
from test_practice_migrations import add_draft, practice_role_connections, practice_roles


def grant(content, names):
    path = Path(ALEMBIC_INI).parent / "alembic" / "execution_grants.sql"
    variables = {"practice_api_role": names["api"], "practice_worker_role": names["worker"],
                 "execution_api_role": names["execution"]}
    if psql := os.getenv("PRACTICE_TEST_PSQL"):
        url = content.url
        result = subprocess.run(
            [psql, "-X", "-1", "-w", "-v", "ON_ERROR_STOP=1", "-h", url.host, "-p", str(url.port),
             "-d", url.database, "-U", url.username, *(f"--set={k}={v}" for k, v in variables.items()),
             "-f", str(path)], env=dict(os.environ, PGPASSWORD=url.password), capture_output=True, timeout=20,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
    else:
        with content.begin() as db:
            query = path.read_text(encoding="utf-8")
            for k, v in variables.items():
                query = query.replace(f":'{k}'", sql.Literal(v).as_string(db.connection.driver_connection))
                query = query.replace(f':"{k}"', sql.Identifier(v).as_string(db.connection.driver_connection))
            db.exec_driver_sql(query.replace("%", "%%"))


class Bank:
    def __init__(self, admin, engines, names):
        self.admin, self.engines, self.names = admin, engines, names
        self.api = ExecutionStore(engines["execution"])
        self.worker = ExecutionQueue(engines["worker"])
        with Session(admin) as db, db.begin():
            users = [User(email=f"u{i}@example.com", password_hash="fixture", status="active",
                          verified_at=datetime.now(UTC)) for i in range(38)]
            db.add_all(users)
            problem, version = add_draft(db, "queue-fixture")
            db.add_all([VersionLanguage(version_id=version.id, language=lang, starter_source="starter",
                                        reference_source="reference")
                        for lang in ("python3", "cpp17", "cpp20", "cpp23")])
            db.add_all([CatalogCase(version_id=version.id, visibility=scope, position=pos,
                                    stdin="fixture", expected_stdout="ok")
                        for scope, pos in (("public", 1), ("hidden", 2))])
            db.flush()
            version.published_at = datetime.now(UTC)
            db.flush()
            problem.published_version_id = version.id
            self.problem, self.version, self.users = problem.id, version.id, [u.id for u in users]

    def add(self, index=0, key="k", kind="submit", language=SupportedLanguage.CPP17, source="fixture"):
        return self.api.enqueue(self.users[index], self.problem, self.version, language, kind, source, key)

    def sql(self, statement, **kwargs):
        with self.admin.begin() as db:
            db.exec_driver_sql("SET LOCAL search_path = practice_execution, public")
            result = db.execute(text(statement), kwargs)
            if result.returns_rows:
                return result.scalar()

    def expire(self, job):
        self.sql("UPDATE execution_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id=:j", j=job)


@pytest.fixture
def bank(postgres_database, migrate, practice_roles):
    names, password = practice_roles
    with practice_role_connections((names, password), postgres_database, migrate) as (admin, engines):
        grant(engines["content"], names)
        yield Bank(admin, engines, names)


def test_migration_roundtrip(postgres_database, migrate):
    admin = auth_engine(postgres_database)
    try:
        migrate(admin, revision="6a03")
        with Session(admin) as db, db.begin():
            db.add(User(email="existing@example.com", password_hash="fixture"))
            _, v = add_draft(db, "legacy")
            db.add(VersionLanguage(version_id=v.id, language="cpp23", starter_source="old", reference_source="ref"))
        for op, rev in (("upgrade", "6a04"), ("downgrade", "6a03"), ("upgrade", "6a04")):
            migrate(admin, op, rev)
            check_schema(admin)
            assert inspect(admin).has_schema("practice_execution") == (rev == "6a04")
            with admin.connect() as db:
                assert db.exec_driver_sql("SELECT language FROM practice.practice_version_languages").scalar() == "cpp23"
                assert db.exec_driver_sql("SELECT count(*) FROM auth_users").scalar() == 1
        migrate(admin, "check", None)
    finally:
        admin.dispose()


def test_boundary_and_history(bank, migrate):
    b = bank
    job = b.add()
    assert job == b.add()
    with pytest.raises(DBAPIError, match="idempotency_conflict"):
        b.add(source="changed")
    with pytest.raises(DBAPIError, match="account_busy"):
        b.add(key="other")
    assert b.api.read(b.users[1], job) is None
    assert b.api.history(b.users[1], b.problem) == []
    assert b.api.history(b.users[0], uuid4()) == []
    assert b.sql("SELECT count(*) FROM submissions") == 1
    with pytest.raises(DBAPIError, match="Keep 6a04"):
        migrate(b.admin, "downgrade", "6a03")
    for invalid in ("cpp20", "cpp23"):
        with pytest.raises(DBAPIError, match="invalid_request"):
            b.add(1, language=invalid)
    with pytest.raises(DBAPIError, match="invalid_request"):
        b.add(1, source="é" * 32769)
    with pytest.raises(DBAPIError, match="version_unavailable"):
        b.api.enqueue(b.users[1], b.problem, uuid4(), "python3", "run", "code", "request")
    assert b.worker.claim()["execution_id"] == job
    b.worker.finish(job, 1, "AC")
    newer = b.add(key="new", language="python3")
    first = b.api.history(b.users[0], b.problem, page_size=1)[0]
    assert first["id"] == newer
    rest = b.api.history(b.users[0], b.problem, (first["accepted_at"], newer))
    assert [r["id"] for r in rest] == [job]
    assert rest[0]["verdict"] == "AC"


def race(n, fn):
    gate = Barrier(n, timeout=15)

    def run(i):
        gate.wait()
        try:
            return fn(i)
        except DBAPIError as exc:
            return exc.orig.diag.message_primary

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(run, range(n)))


def test_races_and_limits(bank):
    b = bank
    jobs = race(6, lambda i: b.add())
    assert len(set(jobs)) == 1 and b.sql("SELECT count(*) FROM execution_jobs") == 1
    results = race(5, lambda i: b.add(1, key=str(i)))
    assert results.count("account_busy") == 4
    for i in range(2, 31):
        b.add(i)
    assert race(6, lambda i: b.add(i+31)).count("queue_full") == 5
    assert b.worker.health()["waiting"] == 32
    claimed = [row for row in race(6, lambda i: b.worker.claim()) if row]
    assert len(claimed) == len({row["execution_id"] for row in claimed}) == 2
    assert b.worker.health()["occupied"] == 2
    assert b.worker.claim() is None


def test_rate_and_transaction_rollback(bank):
    b = bank
    with b.engines["execution"].connect() as db:
        db.execute(text("SELECT practice_execution.enqueue(:a,:p,:v,'python3','submit','code','key')"),
                   dict(a=b.users[0], p=b.problem, v=b.version))
        db.rollback()
    assert b.sql("SELECT count(*) FROM submissions") == b.sql("SELECT count(*) FROM execution_jobs") == 0
    for i in range(10):
        job = b.add(key=str(i))
        assert b.worker.claim()["execution_id"] == job
        b.worker.finish(job, 1, "WA")
    assert b.add(key="9") == job
    with pytest.raises(DBAPIError, match="rate_limited"):
        b.add(key="next")
    b.sql("UPDATE execution_jobs SET accepted_at=accepted_at-interval '61 seconds'")
    assert b.add(key="next")

def test_lease_recovery_and_private_cases(bank):
    b, q = bank, bank.worker
    job = b.add()
    first = q.claim()
    assert HEARTBEAT_SECONDS == 10
    assert first["deadline_at"] - first["lease_end"] == timedelta(seconds=150)
    assert q.heartbeat(job, 1) > first["lease_end"]
    b.expire(job)
    with pytest.raises(DBAPIError, match="lease_lost"):
        q.heartbeat(job, 1)
    recovered = [row for row in race(4, lambda i: q.claim()) if row]
    assert len(recovered) == 1 and recovered[0]["fence"] == 2
    with pytest.raises(DBAPIError, match="lease_lost"):
        q.begin_dispatch(job, 1, "public", 1)
    intent = q.begin_dispatch(job, 2, "public", 1)
    assert q.record_token(job, 2, intent, "private-token")
    b.expire(job)
    resume = q.claim()
    assert resume["fence"] == 3 and resume["deadline_at"] == first["deadline_at"]
    assert resume["provider_token"] == "private-token" and resume["intent_id"] == intent
    with pytest.raises(DBAPIError, match="lease_lost"):
        q.complete_case(job, 2, intent, "AC")
    with pytest.raises(DBAPIError, match="dispatch_outstanding"):
        q.begin_dispatch(job, 3, "public", 1)
    q.complete_case(job, 3, intent, "AC", public_output="ok", runtime_ms=20, memory_kib=1024)
    with pytest.raises(DBAPIError, match="duplicate key"):
        q.begin_dispatch(job, 3, "public", 1)
    b.expire(job)
    assert q.claim()["progress"] == [{"visibility": "public", "position": 1, "verdict": "AC"}]
    hidden = q.begin_dispatch(job, 4, "hidden", 2)
    assert q.record_token(job, 4, hidden, "private-second")
    with pytest.raises(DBAPIError, match="private_case_payload"):
        q.complete_case(job, 4, hidden, "WA", public_output="secret", runtime_ms=31337)
    q.complete_case(job, 4, hidden, "WA")
    with pytest.raises(DBAPIError, match="lease_lost"):
        q.finish(job, 2, "AC")
    q.finish(job, 4, "WA")
    row = b.api.read(b.users[0], job)
    assert row["runtime_ms"] == 20 and row["memory_kib"] == 1024 and row["verdict"] == "WA"
    assert row["examples"] == [dict(position=1, output="ok", verdict="AC", runtime_ms=20, memory_kib=1024)]
    assert all(marker not in str(row) for marker in ("hidden", "private", "secret", "fixture", "31337"))
    assert q.health()["occupied"] == 0


def test_unknown_post_keeps_capacity_and_late_token_cleanup(bank):
    b, q = bank, bank.worker
    job = b.add()
    q.claim()
    intent = q.begin_dispatch(job, 1, "public", 1)
    b.expire(job)
    assert q.claim() is None and q.health()["occupied"] == 1
    assert b.api.read(b.users[0], job)["state"] == "failed"
    with pytest.raises(DBAPIError, match="account_busy"):
        b.add(key="again")
    assert q.take_cleanup() is None
    assert not q.record_token(job, 1, intent, "late-token")
    item = q.take_cleanup()
    assert item["provider_token"] == "late-token" and item["attempt"] == 1
    assert q.take_cleanup() is None
    b.sql("UPDATE dispatches SET cleanup_at=clock_timestamp()")
    assert q.take_cleanup()["attempt"] == 2
    with pytest.raises(DBAPIError, match="cleanup_lost"):
        q.confirm_deleted(intent, 1)
    assert q.health()["occupied"] == 1
    q.confirm_deleted(intent, 2)
    assert q.health()["occupied"] == 0
    assert b.add(key="again")


def test_expiry_and_drain(bank):
    b, q = bank, bank.worker
    job = b.add(kind="run")
    b.sql("UPDATE execution_jobs SET accepted_at=accepted_at-interval '6 minutes'")
    assert q.claim() is None and b.api.read(b.users[0], job)["state"] == "failed"
    run = b.add(kind="run", key="new")
    q.claim()
    with pytest.raises(DBAPIError, match="invalid_case"):
        q.begin_dispatch(run, 1, "hidden", 2)
    intent = q.begin_dispatch(run, 1, "public", 1)
    b.sql("UPDATE execution_jobs SET lease_until=now(),deadline=now() WHERE id=:j", j=run)
    q.maintain()
    assert q.health()["occupied"] == 1
    b.sql("UPDATE execution_jobs SET accepted_at=accepted_at-interval '25 hours'")
    assert b.api.read(b.users[0], run) is None
    q.maintain()
    assert b.sql("SELECT count(*) FROM execution_jobs") == 0
    assert q.health()["occupied"] == 1
    with pytest.raises(DBAPIError, match="account_busy"):
        b.add()
    b.sql("SELECT confirm_drained(:i)", i=intent)
    assert q.health()["occupied"] == 0
    assert b.api.history(b.users[0], b.problem) == []
    assert b.add()


def test_account_deletion_retains_only_cleanup(bank):
    b, q = bank, bank.worker
    job = b.add()
    q.claim()
    intent = q.begin_dispatch(job, 1, "hidden", 2)
    q.record_token(job, 1, intent, "detached")
    b.sql("DELETE FROM auth_users WHERE id=:a", a=b.users[0])
    for name in ("execution_jobs", "submissions", "case_progress", "execution_results", "public_testcase_results"):
        assert b.sql(f"SELECT count(*) FROM {name}") == 0
    assert b.sql("SELECT count(*) FROM slots WHERE account_id IS NOT NULL") == 0
    assert b.sql("SELECT count(*) FROM dispatches WHERE job_id IS NULL") == 1
    assert q.take_cleanup()["provider_token"] == "detached"
    q.confirm_deleted(intent, 1)
    assert b.sql("SELECT count(*) FROM dispatches") == 0 and q.health()["occupied"] == 0


def test_logins_and_grants(bank):
    b = bank
    for role in ("api", "execution", "worker"):
        with b.engines[role].connect() as db:
            assert db.exec_driver_sql("SELECT current_user").scalar() == b.names[role]
            for statement in (
                "SELECT source_code FROM practice_execution.execution_jobs",
                "SELECT token FROM practice_execution.dispatches",
                "SELECT email FROM auth_users",
                "SELECT reference_source FROM practice.practice_version_languages",
                "SELECT practice_execution.confirm_drained(gen_random_uuid())",
                "UPDATE practice_execution.execution_jobs SET generation=99",
                *(["SELECT stdin FROM practice.practice_test_cases", "SELECT practice_execution.claim()"]
                  if role != "worker" else []),
                *(["SELECT practice_execution.history(gen_random_uuid(),gen_random_uuid())"]
                  if role != "execution" else []),
            ):
                with pytest.raises(DBAPIError, match="permission denied"), db.begin_nested():
                    db.exec_driver_sql(statement)
            if role == "worker":
                assert db.exec_driver_sql(
                    "SELECT stdin FROM practice.practice_test_cases WHERE visibility='hidden'"
                ).scalar() == "fixture"
    b.sql(f'GRANT "{b.names["group"]}" TO "{b.names["execution"]}" WITH INHERIT FALSE, SET TRUE')
    try:
        with pytest.raises((DBAPIError, RuntimeError), match="Unsafe execution role"):
            grant(b.engines["content"], b.names)
    finally:
        b.sql(f'REVOKE "{b.names["group"]}" FROM "{b.names["execution"]}"')


def test_fifo_rollback_and_deadline_with_older_cleanup(bank):
    b, q = bank, bank.worker
    job = b.add()
    next_job = b.add(1)
    with b.engines["worker"].connect() as db:
        assert db.exec_driver_sql("SELECT execution_id FROM practice_execution.claim()").scalar() == job
        # The oldest row and its slot are locked. A second connection must make progress.
        assert q.claim()["execution_id"] == next_job
        db.rollback()
    assert q.claim()["execution_id"] == job
    q.finish(next_job, 1, "RE")
    earlier = q.begin_dispatch(job, 1, "public", 1)
    q.record_token(job, 1, earlier, "first")
    q.complete_case(job, 1, earlier, "AC")
    pending = q.begin_dispatch(job, 1, "hidden", 2)
    q.record_token(job, 1, pending, "second")
    b.sql("UPDATE execution_jobs SET lease_until=now(),deadline=now() WHERE id=:j", j=job)
    q.maintain()
    assert q.claim() is None
    assert b.api.read(b.users[0], job)["state"] == "failed"
    assert q.take_cleanup()["intent_id"] == earlier
    q.confirm_deleted(earlier, 1)
    assert q.health()["occupied"] == 1
    with pytest.raises(DBAPIError, match="account_busy"):
        b.add(key="blocked")
    assert q.take_cleanup()["intent_id"] == pending
    q.confirm_deleted(pending, 1)
    assert q.health()["occupied"] == 0
    b.sql("UPDATE execution_jobs SET accepted_at=accepted_at-interval '25 hours'")
    q.maintain()
    assert b.api.history(b.users[0], b.problem)[0]["id"] == job
    assert b.add(key="unblocked")


def test_late_token_before_sweep_and_after_account_deletion(bank):
    b, q = bank, bank.worker
    for index in (0, 1):
        job = b.add(index)
        q.claim()
        intent = q.begin_dispatch(job, 1, "public", 1)
        b.expire(job)
        if index:
            b.sql("DELETE FROM auth_users WHERE id=:a", a=b.users[index])
        assert not q.record_token(job, 1, intent, "late")
        assert q.claim() is None and q.health()["occupied"] == 1
        assert q.take_cleanup()["intent_id"] == intent
        q.confirm_deleted(intent, 1)
        assert q.health()["occupied"] == 0
