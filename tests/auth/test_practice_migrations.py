import os
import re
import subprocess
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from psycopg import sql
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.auth.database import ALEMBIC_INI, auth_engine, check_schema
from app.auth.models import AccountSession, EmailOutboxMessage, User
from app.practice.models import Problem, ProblemVersion, TestCase as PracticeCase, Topic, VersionLanguage, VersionTopic


def add_draft(db, slug):
    problem = Problem(slug=slug)
    db.add(problem)
    db.flush()
    version = ProblemVersion(
        problem_id=problem.id, version=1, title=slug, difficulty="easy",
        description_md="Description", input_md="Input", output_md="Output", constraints_md="Constraints",
    )
    db.add(version)
    db.flush()
    return problem, version


def test_upgrade_from_auth_head_preserves_auth_records(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        for revision in ("6a01", "6a02"):
            migrate(engine, revision=revision)
            with engine.connect() as db:
                assert MigrationContext.configure(db).get_current_revision() == revision
        tables_before = set(inspect(engine).get_table_names(schema="public"))
        with engine.begin() as db:
            db.exec_driver_sql("CREATE SCHEMA legacy")
            db.exec_driver_sql("CREATE TABLE legacy.saved_data (value int)")
            db.exec_driver_sql("INSERT INTO legacy.saved_data VALUES (42)")
        expires = datetime.now(UTC) + timedelta(minutes=10)
        with Session(engine, expire_on_commit=False) as db, db.begin():
            user = User(email="practice-upgrade@example.com", password_hash="fixture")
            db.add(user)
            db.flush()
            session = AccountSession(user_id=user.id, expires_at=expires)
            outbox = EmailOutboxMessage(token_hash="a" * 64, token_expires_at=expires, payload=b"fixture")
            db.add_all([session, outbox])

        for operation, revision in (("upgrade", "6a03"), ("downgrade", "6a02"), ("upgrade", "6a03")):
            migrate(engine, operation, revision)
            assert set(inspect(engine).get_table_names(schema="public")) == tables_before
            assert inspect(engine).has_schema("practice") == (revision == "6a03")
            with Session(engine) as db:
                assert MigrationContext.configure(db.connection()).get_current_revision() == revision
                assert db.get(User, user.id).email == user.email
                assert db.get(AccountSession, session.id).user_id == user.id
                assert db.get(EmailOutboxMessage, outbox.id).payload == b"fixture"
                assert db.scalar(text("SELECT value FROM legacy.saved_data")) == 42
            if revision == "6a03":
                check_schema(engine)
                # Metadata comparison runs at head in test_migrations.
                with Session(engine) as db, db.begin():
                    add_draft(db, "round-trip")
    finally:
        engine.dispose()


def test_fresh_catalog_constraints_and_published_content(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        catalog = inspect(engine)
        assert set(catalog.get_table_names(schema="practice")) == {
            "practice_problems", "practice_problem_versions", "practice_topics",
            "practice_version_topics", "practice_version_languages", "practice_test_cases",
        }
        assert catalog.get_view_names(schema="practice") == ["practice_public_test_cases"]
        assert {index["name"] for index in catalog.get_indexes("practice_problem_versions", schema="practice")} >= {
            "ix_practice_version_difficulty_title", "uq_practice_problem_version",
        }
        with Session(engine) as db, db.begin():
            problem, draft = add_draft(db, "pair-sum")
            other, _ = add_draft(db, "other")
            topic = Topic(slug="arrays", label="Arrays")
            db.add(topic)
            db.flush()
            db.add(VersionTopic(version_id=draft.id, topic_id=topic.id))
            db.add_all([
                VersionLanguage(version_id=draft.id, language=key, starter_source="starter", reference_source="ref")
                for key in ("python3", "cpp17", "cpp20", "cpp23")
            ])
            db.add(PracticeCase(version_id=draft.id, visibility="public", position=1, stdin="1", expected_stdout="2"))
            db.flush()

            def rejected(statement, params, constraint=None):
                with pytest.raises(IntegrityError) as error, db.begin_nested():
                    db.execute(text(statement), params)
                if constraint:
                    assert error.value.orig.diag.constraint_name == constraint

            params = {"problem": problem.id, "other": other.id, "version": draft.id, "id": uuid4()}
            pointer = "UPDATE practice.practice_problems SET published_version_id = :version WHERE id = :problem"
            rejected(pointer, params)
            rejected("INSERT INTO practice.practice_problems (id, slug) VALUES (:id, 'pair-sum')", params)
            rejected(
                "INSERT INTO practice.practice_problem_versions "
                "(id, problem_id, version, title, difficulty, description_md, input_md, output_md, constraints_md) "
                "VALUES (:id, :problem, 1, 'duplicate', 'easy', '', '', '', '')", params,
                "uq_practice_problem_version",
            )
            rejected(
                "UPDATE practice.practice_problem_versions SET difficulty = 'expert' WHERE id = :version",
                params, "ck_practice_version_difficulty",
            )
            rejected(
                "INSERT INTO practice.practice_version_languages "
                "VALUES (:version, 'cpp26', 'starter', 'ref')", params, "ck_practice_language",
            )
            rejected(
                "INSERT INTO practice.practice_test_cases (version_id, visibility, position, stdin, expected_stdout) "
                "VALUES (:version, 'secret', 1, '', '')", params, "ck_practice_case_visibility",
            )
            rejected(
                "INSERT INTO practice.practice_test_cases (version_id, visibility, position, stdin, expected_stdout) "
                "VALUES (:version, 'public', 1, '', '')", params, "practice_test_cases_pkey",
            )
            rejected(
                "INSERT INTO practice.practice_test_cases (version_id, visibility, position, stdin, expected_stdout) "
                "VALUES (:id, 'public', 1, '', '')", params, "practice_test_cases_version_id_fkey",
            )
            draft.published_at = datetime.now(UTC)
            db.flush()
            rejected(pointer, dict(params, problem=other.id), "fk_practice_problem_published_version")
            db.execute(text(pointer), params)

            for statement in (
                "UPDATE practice.practice_problem_versions SET title = 'Changed' WHERE id = :version",
                "UPDATE practice.practice_problem_versions SET published_at = NULL WHERE id = :version",
                "DELETE FROM practice.practice_problem_versions WHERE id = :version",
                "DELETE FROM practice.practice_problems WHERE id = :problem",
                "UPDATE practice.practice_version_languages SET reference_source = 'Changed' WHERE version_id = :version",
                "DELETE FROM practice.practice_version_topics WHERE version_id = :version",
                "INSERT INTO practice.practice_test_cases (version_id, visibility, position, stdin, expected_stdout) "
                "VALUES (:version, 'hidden', 1, '', '')",
            ):
                rejected(statement, params)
            assert len(db.scalars(select(VersionLanguage).where(VersionLanguage.version_id == draft.id)).all()) == 4
    finally:
        engine.dispose()


def test_delete_draft_cascades_to_catalog_children(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        with Session(engine) as db, db.begin():
            problem, draft = add_draft(db, "draft-can-be-deleted")
            topic = Topic(slug="cascade-topic", label="Topic survives")
            db.add(topic)
            db.flush()
            db.add_all([
                VersionTopic(version_id=draft.id, topic_id=topic.id),
                VersionLanguage(version_id=draft.id, language="cpp17", starter_source="", reference_source=""),
                PracticeCase(version_id=draft.id, visibility="public", position=1, stdin="", expected_stdout=""),
                PracticeCase(version_id=draft.id, visibility="hidden", position=1, stdin="", expected_stdout=""),
            ])
            db.flush()
            db.delete(problem)
            db.flush()
            db.expire_all()
            for model in (ProblemVersion, VersionTopic, VersionLanguage, PracticeCase):
                assert db.scalars(select(model)).all() == []
            assert db.get(Topic, topic.id) is not None
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def practice_roles():
    admin_url = os.getenv("AUTH_TEST_POSTGRES_URL")
    if not admin_url:
        pytest.skip("AUTH_TEST_POSTGRES_URL is required for role tests")
    names = {key: f"p63_{key}_{uuid4().hex}" for key in ("api", "worker", "content", "group", "execution")}
    password = uuid4().hex
    admin = auth_engine(admin_url)

    try:
        with admin.begin() as db:
            for key, name in names.items():
                options = "NOLOGIN" if key == "group" else f"LOGIN PASSWORD '{password}'"
                db.exec_driver_sql(f'CREATE ROLE "{name}" {options}')
        yield names, password
        with admin.begin() as db:
            for name in names.values():
                db.exec_driver_sql(f'DROP ROLE "{name}"')
    finally:
        admin.dispose()


def apply_practice_grants(content, roles):
    grants_path = Path(ALEMBIC_INI).parent / "alembic" / "practice_grants.sql"
    grant_values = {"practice_api_role": roles["api"], "practice_worker_role": roles["worker"]}
    psql = os.getenv("PRACTICE_TEST_PSQL")
    if psql:
        url = content.url
        return subprocess.run(
            [
                psql, "--no-psqlrc", "--no-password", "--single-transaction", "--set=ON_ERROR_STOP=1",
                "--host", url.host, "--port", str(url.port or 5432), "--dbname", url.database, "--username", url.username,
                *(f"--set={name}={value}" for name, value in grant_values.items()),
                "--file", str(grants_path),
            ],
            env=dict(os.environ, PGPASSWORD=url.password),
            capture_output=True, text=True, timeout=30,
        )

    with content.begin() as db:
        raw = db.connection.driver_connection

        def substitute(match):
            formatter = sql.Identifier if match[1] == '"' else sql.Literal
            return formatter(grant_values[match[2]]).as_string(raw)

        grants = grants_path.read_text(encoding="utf-8")
        db.exec_driver_sql(re.sub(r""":(["'])(practice_\w+_role)\1""", substitute, grants))


@contextmanager
def practice_role_connections(practice_roles, postgres_database, migrate):
    roles, password = practice_roles
    database = make_url(postgres_database)
    admin = auth_engine(database.render_as_string(hide_password=False))
    engines = {
        key: auth_engine(database.set(username=name, password=password).render_as_string(hide_password=False))
        for key, name in roles.items() if key != "group"
    }
    try:
        migrate(admin, revision="6a02")
        with admin.begin() as db:
            db.exec_driver_sql(f"""GRANT CREATE ON DATABASE "{database.database}" TO "{roles['content']}" """)
            db.exec_driver_sql(f"""GRANT SELECT, UPDATE ON alembic_version TO "{roles['content']}" """)
            db.exec_driver_sql(f'GRANT REFERENCES (id) ON auth_users TO "{roles["content"]}"')
        migrate(engines["content"])
        result = apply_practice_grants(engines["content"], roles)
        if result is not None:
            assert result.returncode == 0, result.stderr
        yield admin, engines
    finally:
        for engine in engines.values():
            engine.dispose()
        admin.dispose()


def test_catalog_role_permissions_through_separate_logins(practice_roles, postgres_database, migrate):
    roles, _ = practice_roles
    with practice_role_connections(practice_roles, postgres_database, migrate) as (admin, engines):
        with engines["content"].begin() as db:
            owner = db.scalar(text("SELECT nspowner::regrole::text FROM pg_namespace WHERE nspname = 'practice'"))
            assert owner == roles["content"]

        with Session(engines["content"]) as db, db.begin():
            _, draft = add_draft(db, "permission-test")
            db.add(VersionLanguage(
                version_id=draft.id, language="cpp17", starter_source="starter", reference_source="private-reference",
            ))
            db.add_all([
                PracticeCase(version_id=draft.id, visibility=visibility, position=1, stdin=visibility, expected_stdout="")
                for visibility in ("public", "hidden")
            ])

        with engines["api"].connect() as db:
            assert db.exec_driver_sql("SELECT current_user").scalar_one() == roles["api"]
            assert db.exec_driver_sql("SELECT slug FROM practice.practice_problems").scalar_one() == "permission-test"
            assert db.exec_driver_sql("SELECT stdin FROM practice.practice_public_test_cases").scalars().all() == ["public"]
            assert db.exec_driver_sql("SELECT starter_source FROM practice.practice_version_languages").scalar_one() == "starter"
            for statement in (
                "SELECT stdin FROM practice.practice_test_cases",
                "SELECT stdin FROM practice.practice_test_cases WHERE visibility = 'public'",
                "SELECT reference_source FROM practice.practice_version_languages",
                "DELETE FROM practice.practice_public_test_cases",
                "UPDATE practice.practice_problems SET slug = 'changed'",
            ):
                with pytest.raises(DBAPIError) as error, db.begin_nested():
                    db.exec_driver_sql(statement)
                assert error.value.orig.sqlstate == "42501"

        with engines["worker"].connect() as db:
            assert db.exec_driver_sql("SELECT current_user").scalar_one() == roles["worker"]
            assert db.exec_driver_sql(
                "SELECT checker, cpu_limit_ms, memory_limit_kib FROM practice.practice_problem_versions",
            ).one() == ("tokens", 2000, 262144)
            assert db.exec_driver_sql("SELECT stdin FROM practice.practice_test_cases ORDER BY stdin").scalars().all() == [
                "hidden", "public",
            ]
            for statement in (
                "SELECT reference_source FROM practice.practice_version_languages",
                "SELECT email FROM auth_users",
                "DELETE FROM practice.practice_test_cases",
            ):
                with pytest.raises(DBAPIError) as error, db.begin_nested():
                    db.exec_driver_sql(statement)
                assert error.value.orig.sqlstate == "42501"

        group = sql.Identifier(roles["group"])
        for login, privileges, relation, inherits in (
            ("api", "SELECT (stdin)", "practice.practice_test_cases", False),
            ("api", "UPDATE (slug)", "practice.practice_problems", True),
            ("worker", "SELECT (email)", "public.auth_users", True),
            ("worker", "SELECT (reference_source)", "practice.practice_version_languages", False),
            ("worker", "DELETE", "practice.practice_test_cases", True),
        ):
            member = sql.Identifier(roles[login])
            with admin.begin() as db:
                raw = db.connection.driver_connection
                db.exec_driver_sql(f"GRANT {privileges} ON {relation} TO {group.as_string(raw)}")
                membership = sql.SQL("WITH INHERIT TRUE, SET FALSE" if inherits else "WITH INHERIT FALSE, SET TRUE")
                db.exec_driver_sql(
                    sql.SQL("GRANT {} TO {} {}").format(group, member, membership).as_string(raw),
                )
            try:
                if os.getenv("PRACTICE_TEST_PSQL"):
                    result = apply_practice_grants(engines["content"], roles)
                    assert result.returncode != 0, (login, privileges, relation)
                    assert "Practice roles must be separate" in result.stderr
                else:
                    with pytest.raises(DBAPIError, match="Practice roles must be separate"):
                        apply_practice_grants(engines["content"], roles)
            finally:
                with admin.begin() as db:
                    raw = db.connection.driver_connection
                    db.exec_driver_sql(sql.SQL("REVOKE {} FROM {}").format(group, member).as_string(raw))
                    db.exec_driver_sql(f"REVOKE {privileges} ON {relation} FROM {group.as_string(raw)}")
