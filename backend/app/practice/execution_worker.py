"""Execution worker for Practice jobs, with an opt-in qualification mode."""

from collections.abc import Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
import logging
import os
import signal
from threading import Event
from time import monotonic, sleep
from uuid import UUID

from sqlalchemy.exc import DBAPIError

from app.auth.database import auth_engine

from .execution_queue import ExecutionQueue, HEARTBEAT_SECONDS
from .execution_readiness import WorkerHeartbeat, WORKER_PULSE_SECONDS
from .judge0 import Judge0, Judge0Deletion, JudgeError, MissingSubmission, UncertainSubmission
from .judging import JudgingCatalog, JudgingEngine

log = logging.getLogger(__name__)
SLOTS = 2
POLL_SECONDS = 0.5
MAINTENANCE_SECONDS = 1
HEALTH_SECONDS = 15


class YieldLease(Exception):
    """Leave the persisted checkpoint to the next holder."""


@dataclass
class Active:
    job: UUID
    generation: int
    cancelled: Event
    future: Future
    next_heartbeat: float


class Lease:
    def __init__(self, queue: ExecutionQueue, claim: Mapping, stop: Event, cancelled: Event):
        self.queue = queue
        self.claim = claim
        self.job = claim["execution_id"]
        self.generation = claim["fence"]
        self.stop = stop
        self.cancelled = cancelled
        self.resume_intent = claim["intent_id"]
        self.deadline = monotonic() + (claim["deadline_at"] - datetime.now(UTC)).total_seconds()

    def check(self):
        if self.stop.is_set() or self.cancelled.is_set() or monotonic() >= self.deadline:
            raise YieldLease

    def wait_for_poll(self):
        self.stop.wait(POLL_SECONDS)
        self.check()

    def _persist_token(self, intent, token):
        # Persist even if the worker is stopping or the lease has expired. Retrying this
        # idempotent transaction is safe, including when the previous commit was ambiguous.
        until = monotonic() + 20
        while True:
            try:
                return self.queue.record_token(self.job, self.generation, intent, token)
            except DBAPIError as exc:
                code = getattr(exc.orig, "sqlstate", "") or ""
                if monotonic() >= until or (code and not code.startswith("08") and code not in ("57P01", "57014")):
                    raise
                sleep(0.5)

    def run_case(self, judge, visibility, position, stdin, *, cpu_ms, memory_kib,
                 public_stdout=False, private_stdout=False):
        self.check()
        intent = self.resume_intent
        token = self.claim["provider_token"] if intent is not None else None
        if intent is None:
            while True:
                self.check()
                try:
                    judge.check()
                    break
                except JudgeError:
                    self.wait_for_poll()
            self.check()
            intent = self.queue.begin_dispatch(self.job, self.generation, visibility, position)
            # A successful intent must be followed by at most one POST. If it outlives
            # the lease, a reply is still accepted by the ledger for deletion only.
            token = judge.create(self.claim["profile"], self.claim["source"], stdin,
                                 cpu_ms=cpu_ms, memory_kib=memory_kib)
            if not self._persist_token(intent, token):
                raise YieldLease
        elif token is None or not any(
            case["visibility"] == visibility and case["position"] == position and case["verdict"] is None
            for case in self.claim["progress"]
        ):
            raise YieldLease
        while True:
            self.check()
            try:
                if visibility == "hidden":
                    result = judge.poll(token, stdout=private_stdout, metrics=False)
                else:
                    result = judge.poll(token, stdout=public_stdout)
            except MissingSubmission:
                raise
            except JudgeError:
                # GET can be retried with the same token after a transport failure.
                self.wait_for_poll()
                continue
            if result.status > 2:
                self.check()
                # Subsequent cases use fresh intents. A failed checkpoint write exits
                # the processor and a new claim re-reads durable state.
                self.resume_intent = None
                return intent, result
            self.wait_for_poll()


class QualificationProcessor:
    """Exercise one public case on explicitly identified synthetic catalog versions."""

    SOURCES = {
        "python3": "print(653)",
        "cpp17": "#include <iostream>\n#include <optional>\n"
                 "int main(){std::cout << std::optional<int>{653}.value() << '\\n';}",
    }
    VERDICTS = {4: "WA", 5: "TLE", 6: "CE", 7: "RE", 8: "RE", 9: "RE", 10: "RE", 11: "RE", 12: "RE"}

    def __init__(self, judge: Judge0, versions: set[UUID]):
        if not versions:
            raise ValueError("Qualification requires explicitly identified synthetic versions")
        self.judge = judge
        self.versions = frozenset(versions)

    def __call__(self, lease: Lease):
        claim = lease.claim
        if claim["version"] not in self.versions or claim["source"] != self.SOURCES.get(claim["profile"]):
            log.error("Worker received a job outside the synthetic qualification fixtures")
            raise YieldLease
        completed = [case["verdict"] for case in claim["progress"]
                     if case["visibility"] == "public" and case["position"] == 1 and case["verdict"]]
        if completed:
            lease.queue.finish(lease.job, lease.generation, completed[0])
            return
        intent, result = lease.run_case(self.judge, "public", 1, "", cpu_ms=2000, memory_kib=262144,
                                        public_stdout=True)
        verdict = self.VERDICTS.get(result.status, "INTERNAL_ERROR")
        if result.status == 3:
            verdict = "AC" if result.stdout.rstrip(b"\r\n") == b"653" else "WA"
        # Only synthetic metrics and verdicts are needed. Provider output is never persisted here.
        lease.queue.complete_case(lease.job, lease.generation, intent, verdict,
                                  runtime_ms=result.runtime_ms, memory_kib=result.memory_kib)
        lease.queue.finish(lease.job, lease.generation, verdict)


class Worker:
    def __init__(self, queue, process, deletion, stop: Event, *, readiness=None, check_judge=None):
        self.queue = queue
        self.process = process
        self.deletion = deletion
        self.stop = stop
        self.readiness = readiness
        self.check_judge = check_judge
        self.next_pulse = 0.0

    def _execute(self, lease):
        try:
            lease.check()
            self.process(lease)
        except YieldLease:
            pass
        except (UncertainSubmission, MissingSubmission):
            # With an outstanding intent, the database keeps the slot until reconciliation.
            log.warning("Judge0 dispatch requires reconciliation")
            try:
                self.queue.finish(lease.job, lease.generation, "INTERNAL_ERROR")
            except DBAPIError:
                log.warning("Could not finish execution; persisted intent will be recovered")
        except Exception:
            log.warning("Execution interrupted; persisted state will be recovered")

    def _refresh_readiness(self):
        if self.readiness is None or self.stop.is_set() or monotonic() < self.next_pulse:
            return
        self.next_pulse = monotonic() + WORKER_PULSE_SECONDS
        try:
            self.check_judge()
            self.deletion.check()
            if not self.stop.is_set():
                self.readiness.publish()
        except (DBAPIError, JudgeError):
            self.readiness.close()
            log.warning("Execution worker qualification probe failed")

    def _maintenance(self):
        try:
            self.queue.maintain()
        except DBAPIError:
            if self.readiness is not None:
                self.readiness.close()
            log.warning("Execution maintenance deferred")
            return
        self._refresh_readiness()
        try:
            item = self.queue.take_cleanup()
            if item:
                self.deletion.delete(item["provider_token"])
                self.queue.confirm_deleted(item["intent_id"], item["attempt"])
        except (DBAPIError, JudgeError):
            log.warning("Execution maintenance or cleanup deferred")

    def _report_health(self, active):
        try:
            row = self.queue.health()
            log.info("Execution worker local=%d waiting=%d occupied=%d oldest=%s heartbeat=%s cleanup=%s",
                     len(active), row["waiting"], row["occupied"], row["oldest"],
                     row["last_heartbeat"], row["cleanup_due"])
        except DBAPIError:
            log.warning("Execution queue health unavailable")

    def run(self):
        active = []
        maintenance = None
        health_at = maintain_at = 0.0
        with ThreadPoolExecutor(max_workers=SLOTS, thread_name_prefix="execution") as slots, \
                ThreadPoolExecutor(max_workers=1, thread_name_prefix="execution-maintenance") as scheduler:
            while not self.stop.is_set():
                active = [item for item in active if not item.future.done()]
                for item in active:
                    if not item.cancelled.is_set() and monotonic() >= item.next_heartbeat:
                        try:
                            self.queue.heartbeat(item.job, item.generation)
                            item.next_heartbeat = monotonic() + HEARTBEAT_SECONDS
                        except DBAPIError:
                            item.cancelled.set()
                            log.warning("Execution lease lost or heartbeat unavailable")
                if monotonic() >= maintain_at and (maintenance is None or maintenance.done()):
                    maintenance = scheduler.submit(self._maintenance)
                    maintain_at = monotonic() + MAINTENANCE_SECONDS

                try:
                    while len(active) < SLOTS and not self.stop.is_set():
                        claim = self.queue.claim()
                        if claim is None:
                            break
                        cancelled = Event()
                        lease = Lease(self.queue, claim, self.stop, cancelled)
                        tick = monotonic()
                        future = slots.submit(self._execute, lease)
                        active.append(Active(lease.job, lease.generation, cancelled, future, tick + HEARTBEAT_SECONDS))
                except DBAPIError:
                    log.warning("Execution claim deferred")

                if monotonic() >= health_at:
                    self._report_health(active)
                    health_at = monotonic() + HEALTH_SECONDS
                self.stop.wait(0.25)
        # In-flight POSTs persist a returned token before the pool exits. Pending GETs
        # stop at their next checkpoint. No lease is force-released here.
        self._maintenance()
        log.info("Execution worker stopped")


def main():
    """Run the Practice execution worker with its database login and private Judge0 tunnel."""
    from argparse import ArgumentParser

    parser = ArgumentParser(description=main.__doc__)
    parser.add_argument("--synthetic-version", type=UUID, action="append",
                        help="Use the legacy one-case qualification processor for these fixture versions")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    stop = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    try:
        return run_worker(stop, synthetic_versions=args.synthetic_version)
    except Exception:
        # DSN, SQL driver details and HTTP payloads can contain confidential data.
        log.error("Execution worker could not start or stopped unexpectedly")
        return 1


def _run_qualification(versions, stop):
    return run_worker(stop, synthetic_versions=versions)


def run_worker(stop, *, synthetic_versions=None):
    from contextlib import ExitStack
    from sqlalchemy import event, text

    with ExitStack() as resources:
        engine = auth_engine(os.environ["PRACTICE_EXECUTION_WORKER_DATABASE_URL"])
        resources.callback(engine.dispose)

        @event.listens_for(engine, "do_connect")
        def configure_worker_connection(dialect, record, args, params):
            params["options"] = "-c statement_timeout=4000 -c lock_timeout=3500"
            params["tcp_user_timeout"] = 8000
            params["keepalives"] = 1
            params["keepalives_idle"] = 5
            params["keepalives_interval"] = 2
            params["keepalives_count"] = 3

        origin = os.environ["PRACTICE_JUDGE0_URL"]
        auth = os.environ["PRACTICE_JUDGE0_AUTH_TOKEN"]
        judge = Judge0(origin, auth)
        deletion = Judge0Deletion(origin, auth, os.environ["PRACTICE_JUDGE0_DELETE_TOKEN"])
        with engine.begin() as db:
            role = os.environ["PRACTICE_EXECUTION_WORKER_ROLE"]
            verified = db.scalar(text("""
                SELECT current_user::text=:role AND current_user=session_user
                  AND has_function_privilege('practice_execution.claim()', 'EXECUTE')
                  AND has_function_privilege('practice_execution.take_cleanup()', 'EXECUTE')
                  AND has_column_privilege('practice.practice_version_languages', 'version_id', 'SELECT')
                  AND has_column_privilege('practice.practice_version_languages', 'language', 'SELECT')
                  AND has_column_privilege('practice.practice_test_cases', 'stdin', 'SELECT')
                  AND has_column_privilege('practice.practice_test_cases', 'expected_stdout', 'SELECT')
                  AND has_column_privilege('practice.practice_problem_versions', 'checker', 'SELECT')
                  AND NOT has_function_privilege('practice_execution.confirm_drained(uuid)', 'EXECUTE')
                  AND NOT has_any_column_privilege('practice_execution.execution_jobs', 'SELECT')
                  AND NOT has_any_column_privilege('practice_execution.dispatches', 'SELECT')
                  AND NOT has_column_privilege('practice.practice_version_languages', 'reference_source', 'SELECT')
                  AND NOT has_any_column_privilege('public.auth_users', 'SELECT')
            """), {"role": role})
            if not verified:
                raise RuntimeError("Unexpected worker role")
        judge.check()
        if synthetic_versions is None:
            process = JudgingEngine(judge, JudgingCatalog(engine))
        else:
            process = QualificationProcessor(judge, set(synthetic_versions))
        readiness = None if synthetic_versions is not None else WorkerHeartbeat(engine)
        if readiness is not None:
            resources.callback(readiness.close)
        Worker(ExecutionQueue(engine), process, deletion, stop,
               readiness=readiness, check_judge=judge.check).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
