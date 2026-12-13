"""Database boundary only. No HTTP, scheduling, provider or judging code."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import Engine, text

from .schemas import SupportedLanguage

HEARTBEAT_SECONDS = 10


class _Transactions:
    def __init__(self, engine: Engine):
        if engine.echo or not engine.hide_parameters:
            raise ValueError("Execution requires SQL parameter redaction and disabled echo")
        self.engine = engine

    def _rows(self, statement: str, **values):
        with self.engine.begin() as db:
            return db.execute(text(statement), values).mappings().all()

    def _value(self, statement: str, **values):
        with self.engine.begin() as db:
            return db.execute(text(statement), values).scalar_one()


class ExecutionStore(_Transactions):
    """Use the execution API login. Account IDs must originate in verified server identity."""

    def enqueue(self, account: UUID, problem: UUID, version: UUID, language: SupportedLanguage,
                kind: Literal["run", "submit"], source: str, key: str) -> UUID:
        with self.engine.begin() as db:
            return self._enqueue(db, account, problem, version, language, kind, source, key)

    @staticmethod
    def _enqueue(db, account, problem, version, language, kind, source, key):
        return db.execute(text(
            "SELECT practice_execution.enqueue(:owner,:problem,:version,:language,:kind,:source,:key)"
        ), dict(owner=account, problem=problem, version=version, language=language,
                kind=kind, source=source, key=key)).scalar_one()

    @staticmethod
    def _read(db, account, job):
        return db.execute(text("SELECT * FROM practice_execution.read_execution(:owner,:job)"),
                          dict(owner=account, job=job)).mappings().one_or_none()

    def read(self, account: UUID, job: UUID):
        rows = self._rows("SELECT * FROM practice_execution.read_execution(:owner,:job)", owner=account, job=job)
        return rows[0] if rows else None

    def history(self, account: UUID, problem: UUID, cursor: tuple[datetime, UUID] | None = None,
                page_size: int = 20):
        timestamp, job = cursor or (None, None)
        return self._rows(
            "SELECT * FROM practice_execution.history(:owner,:problem,:ts,:job,:size)",
            owner=account, problem=problem, ts=timestamp, job=job, size=page_size,
        )


class ExecutionQueue(_Transactions):
    """Use only with the worker login. Return values from claim and cleanup are confidential."""

    def claim(self):
        rows = self._rows("SELECT * FROM practice_execution.claim()")
        return rows[0] if rows else None

    def heartbeat(self, job: UUID, fence: int) -> datetime:
        return self._value("SELECT practice_execution.heartbeat(:job,:fence)", job=job, fence=fence)

    def begin_dispatch(self, job: UUID, fence: int, visibility: str, position: int) -> UUID:
        return self._value("SELECT practice_execution.begin_dispatch(:job,:fence,:scope,:pos)",
                           job=job, fence=fence, scope=visibility, pos=position)

    def record_token(self, job: UUID, fence: int, intent: UUID, token: str) -> bool:
        """False means the token was recorded for deletion only. Do not poll it."""
        return self._value("SELECT practice_execution.record_token(:job,:fence,:intent,:token)",
                           job=job, fence=fence, intent=intent, token=token)

    def complete_case(self, job: UUID, fence: int, intent: UUID, verdict: str, *,
                      public_output: str | None = None, runtime_ms: int | None = None,
                      memory_kib: int | None = None) -> None:
        self._value("SELECT practice_execution.complete_case(:job,:fence,:intent,:v,:output,:ms,:kib)",
                    job=job, fence=fence, intent=intent, v=verdict, output=public_output, ms=runtime_ms, kib=memory_kib)

    def finish(self, job: UUID, fence: int, verdict: str) -> None:
        self._value("SELECT practice_execution.finish(:job,:fence,:v)", job=job, fence=fence, v=verdict)

    def maintain(self) -> None:
        self._value("SELECT practice_execution.maintain()")

    def take_cleanup(self):
        rows = self._rows("SELECT * FROM practice_execution.take_cleanup()")
        return rows[0] if rows else None

    def confirm_deleted(self, intent: UUID, attempt: int) -> None:
        self._value("SELECT practice_execution.confirm_deleted(:intent,:attempt)", intent=intent, attempt=attempt)

    def health(self):
        return self._rows("SELECT * FROM practice_execution.queue_health()")[0]
