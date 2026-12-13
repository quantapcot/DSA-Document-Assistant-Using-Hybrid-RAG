"""Dedicated Execution API login and a PostgreSQL-backed admission gate."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth.database import auth_engine

from .execution_queue import ExecutionStore
from .execution_readiness import worker_is_ready

log = logging.getLogger(__name__)

_API_ROLE = text("""
    SELECT current_user=session_user AND current_user<>:worker
       AND EXISTS (
           SELECT 1 FROM pg_roles w WHERE w.rolname=:worker AND w.rolcanlogin
             AND has_function_privilege(w.oid, 'practice_execution.claim()', 'EXECUTE')
             AND NOT has_function_privilege(w.oid, 'practice_execution.enqueue(uuid,uuid,uuid,text,text,text,text)',
                                            'EXECUTE')
       )
       AND EXISTS (
           SELECT 1 FROM pg_roles r
           WHERE r.rolname=current_user AND r.rolcanlogin
             AND NOT (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb OR r.rolreplication OR r.rolbypassrls)
             AND NOT EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid)
       )
       AND has_function_privilege('practice_execution.enqueue(uuid,uuid,uuid,text,text,text,text)', 'EXECUTE')
       AND has_function_privilege('practice_execution.read_execution(uuid,uuid)', 'EXECUTE')
       AND has_function_privilege('practice_execution.history(uuid,uuid,timestamptz,uuid,integer)', 'EXECUTE')
       AND NOT has_function_privilege('practice_execution.claim()', 'EXECUTE')
       AND NOT has_function_privilege('practice_execution.take_cleanup()', 'EXECUTE')
       AND NOT has_function_privilege('practice_execution.confirm_drained(uuid)', 'EXECUTE')
       AND NOT EXISTS (
           SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
           WHERE c.relkind IN ('r','p','v','m')
             AND (n.nspname IN ('practice','practice_execution')
                  OR (n.nspname='public' AND starts_with(c.relname,'auth_')))
             AND (has_any_column_privilege(c.oid,'SELECT, INSERT, UPDATE, REFERENCES')
                  OR has_table_privilege(c.oid,'DELETE, TRUNCATE, TRIGGER'))
       )
""")


class ExecutionUnavailable(Exception):
    pass


class ExecutionAPIStore(ExecutionStore):
    def __init__(self, engine, worker_role):
        super().__init__(engine)
        self.worker_role = worker_role

    def _check_role(self, db):
        db.exec_driver_sql("SET LOCAL statement_timeout = '4s'")
        if not self.worker_role or not db.scalar(_API_ROLE, {"worker": self.worker_role}):
            raise ExecutionUnavailable

    def ready(self):
        with self.engine.begin() as db:
            self._check_role(db)
            return worker_is_ready(db, self.worker_role)

    def create(self, account, problem, version, language, kind, source, key):
        with self.engine.begin() as db:
            self._check_role(db)
            if not worker_is_ready(db, self.worker_role):
                raise ExecutionUnavailable
            id_ = self._enqueue(db, account, problem, version, language, kind, source, key)
            return self._read(db, account, id_)

    def _rows(self, statement: str, **values):
        with self.engine.begin() as db:
            self._check_role(db)
            return db.execute(text(statement), values).mappings().all()


@dataclass(frozen=True)
class ExecutionAPI:
    enabled: bool
    store: ExecutionAPIStore | None


@asynccontextmanager
async def execution_lifespan(app, database_url, *, enabled: bool, worker_role: str):
    engine = None
    if database_url and database_url.get_secret_value():
        try:
            engine = auth_engine(database_url.get_secret_value())
        except (SQLAlchemyError, ValueError):
            log.warning("Execution API database configuration rejected")
    app.state.execution_api = ExecutionAPI(enabled, ExecutionAPIStore(engine, worker_role) if engine else None)
    try:
        yield
    finally:
        app.state.execution_api = None
        if engine is not None:
            await run_in_threadpool(engine.dispose)
