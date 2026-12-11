"""Lifecycle and permission checks for the Practice catalog connection."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.database import auth_engine


logger = logging.getLogger("app.practice")

# Inspect privileges through PostgreSQL metadata before issuing a catalog query.
_CHECK_READER = text("""
    SELECT current_user = session_user
       AND has_schema_privilege(current_user, 'practice', 'USAGE')
       AND has_table_privilege(current_user, 'practice.practice_public_test_cases', 'SELECT')
       AND has_column_privilege(current_user, 'practice.practice_version_languages', 'starter_source', 'SELECT')
       AND NOT EXISTS (
           SELECT 1 FROM pg_roles AS role
           WHERE (role.rolname = current_user OR pg_has_role(current_user, role.oid, 'SET'))
             AND (
                 role.rolsuper
                 OR has_schema_privilege(role.oid, 'practice', 'CREATE')
                 OR has_any_column_privilege(role.oid, 'public.auth_users', 'SELECT')
                 OR has_any_column_privilege(role.oid, 'practice.practice_test_cases', 'SELECT')
                 OR has_column_privilege(role.oid, 'practice.practice_version_languages', 'reference_source', 'SELECT')
                 OR EXISTS (
                     SELECT 1
                     FROM pg_class AS relation
                     JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
                     WHERE namespace.nspname = 'practice' AND relation.relkind IN ('r', 'p', 'v')
                       AND (
                           relation.relowner = role.oid
                           OR has_any_column_privilege(role.oid, relation.oid, 'INSERT, UPDATE')
                           OR has_table_privilege(role.oid, relation.oid, 'DELETE, TRUNCATE, TRIGGER')
                       )
                 )
             )
       )
""")


def is_practice_reader(session: Session) -> bool:
    return bool(session.execute(_CHECK_READER).scalar_one())


@asynccontextmanager
async def practice_lifespan(app: FastAPI, database_url: SecretStr | None):
    engine = None
    if database_url and database_url.get_secret_value():
        try:
            engine = auth_engine(database_url.get_secret_value())
            engine.update_execution_options(postgresql_readonly=True)
        except (ValueError, SQLAlchemyError) as error:
            logger.warning("practice_database_config_error type=%s", type(error).__name__)
    app.state.practice_engine = engine
    try:
        yield
    finally:
        app.state.practice_engine = None
        if engine is not None:
            await run_in_threadpool(engine.dispose)
