"""Phase B1 Real PostgreSQL 16 test: distinct non-superuser migrator vs runtime roles for Learning 6c02."""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from app.auth.database import auth_engine
from app.learning.schema import EXPECTED_LEARNING_SCHEMA_VERSION, learning_schema_status

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"


def test_postgres_distinct_migrator_and_least_privilege_runtime_roles_cli():
    """Prove AUTH_MIGRATION_DATABASE_URL creates/upgrades/grants 6c02 and runtime role has zero DDL rights."""
    admin_url_raw = os.getenv("AUTH_TEST_POSTGRES_URL")
    if not admin_url_raw:
        pytest.skip("AUTH_TEST_POSTGRES_URL is required for real PostgreSQL 16 role tests")

    suffix = uuid4().hex[:10]
    db_name = f"phase_b_roles_{suffix}"
    mig_role = f"mig_{suffix}"
    run_role = f"run_{suffix}"
    mig_pw = secrets.token_hex(16)
    run_pw = secrets.token_hex(16)

    admin = auth_engine(admin_url_raw)
    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql(f'CREATE ROLE "{mig_role}" LOGIN PASSWORD \'{mig_pw}\' NOSUPERUSER NOCREATEDB NOCREATEROLE')
            conn.exec_driver_sql(f'CREATE ROLE "{run_role}" LOGIN PASSWORD \'{run_pw}\' NOSUPERUSER NOCREATEDB NOCREATEROLE')
            conn.exec_driver_sql(f'CREATE DATABASE "{db_name}" OWNER "{mig_role}"')

        db_admin_url = make_url(admin_url_raw).set(database=db_name)
        db_admin = auth_engine(db_admin_url.render_as_string(hide_password=False))
        try:
            with db_admin.begin() as conn:
                conn.exec_driver_sql("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
                conn.exec_driver_sql(f'GRANT ALL ON SCHEMA public TO "{mig_role}"')
                conn.exec_driver_sql(f'GRANT USAGE ON SCHEMA public TO "{run_role}"')
        finally:
            db_admin.dispose()

        mig_url = db_admin_url.set(username=mig_role, password=mig_pw).render_as_string(hide_password=False)
        run_url = db_admin_url.set(username=run_role, password=run_pw).render_as_string(hide_password=False)

        env = dict(os.environ)
        env["PYTHONPATH"] = str(BACKEND_DIR)
        env["AUTH_MIGRATION_DATABASE_URL"] = mig_url
        env["AUTH_DATABASE_URL"] = run_url

        # 1. Unified migration via CLI using AUTH_MIGRATION_DATABASE_URL (NOT superuser!)
        p1 = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=str(BACKEND_DIR), env=env, capture_output=True, text=True)
        assert p1.returncode == 0, p1.stderr
        p2 = subprocess.run(
            [sys.executable, "-m", "app.learning.schema", "upgrade", "--grant-role", run_role],
            cwd=str(BACKEND_DIR), env=env, capture_output=True, text=True,
        )
        assert p2.returncode == 0, p2.stderr

        # 2. Idempotent re-run + alembic check PASS
        p3 = subprocess.run(
            [sys.executable, "-m", "app.learning.schema", "upgrade", "--grant-role", run_role],
            cwd=str(BACKEND_DIR), env=env, capture_output=True, text=True,
        )
        assert p3.returncode == 0, p3.stderr
        p_check = subprocess.run([sys.executable, "-m", "alembic", "check"], cwd=str(BACKEND_DIR), env=env, capture_output=True, text=True)
        assert p_check.returncode == 0, p_check.stdout + p_check.stderr

        # 3. Runtime role read-only status check via CLI succeeds
        p_status = subprocess.run([sys.executable, "-m", "app.learning.schema", "status"], cwd=str(BACKEND_DIR), env=env, capture_output=True, text=True)
        assert p_status.returncode == 0, p_status.stderr

        # 4. Runtime role has ZERO DDL rights (CREATE/DROP rejected) but CAN read learning_schema_status & DML
        run_engine = auth_engine(run_url)
        try:
            st = learning_schema_status(run_engine)
            assert st["ready"] is True
            assert st["current_version"] == EXPECTED_LEARNING_SCHEMA_VERSION

            with pytest.raises(ProgrammingError):
                with run_engine.begin() as conn:
                    conn.execute(text("CREATE TABLE unauthorized_ddl_test (id int)"))

            with pytest.raises(ProgrammingError):
                with run_engine.begin() as conn:
                    conn.execute(text("DROP TABLE learning_workspaces"))

            with run_engine.connect() as conn:
                assert conn.execute(text("SELECT count(*) FROM learning_workspaces")).scalar() == 0
        finally:
            run_engine.dispose()
    finally:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
            conn.exec_driver_sql(f'DROP ROLE IF EXISTS "{run_role}"')
            conn.exec_driver_sql(f'DROP ROLE IF EXISTS "{mig_role}"')
        admin.dispose()
