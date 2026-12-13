"""Add the private PostgreSQL execution queue and its transactional interface."""

from pathlib import Path

from alembic import op
import sqlalchemy as sa

from app.practice.execution_schema_v1 import define_tables

revision = "6a04"
down_revision = "6a03"
branch_labels = None
depends_on = None


def upgrade():
    # Resolve external FKs without importing future app models or creating catalog tables.
    metadata = sa.MetaData()
    for name, columns in (
        ("auth_users", ["id"]),
        ("practice_problem_versions", ["problem_id", "id"]),
        ("practice_version_languages", ["version_id", "language"]),
        ("practice_test_cases", ["version_id", "visibility", "position"]),
    ):
        sa.Table(name, metadata, *(sa.Column(column, sa.Uuid) for column in columns),
                 schema=None if name == "auth_users" else "practice")
    tables = define_tables(metadata)
    op.execute("CREATE SCHEMA practice_execution")
    op.execute("REVOKE ALL ON SCHEMA practice_execution FROM PUBLIC")
    metadata.create_all(op.get_bind(), tables=list(tables), checkfirst=False)
    op.execute("INSERT INTO practice_execution.slots(id) VALUES (1),(2)")
    for part in ("admission", "queue", "dispatch"):
        sql = Path(__file__).with_name(f"6a04_{part}.sql").read_text(encoding="utf-8")
        op.execute(sql)
    op.execute("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA practice_execution FROM PUBLIC")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA practice_execution FROM PUBLIC")


def downgrade():
    # Never silently discard history, pending work or outstanding deletion obligations.
    op.execute("""
        DO $$ BEGIN
            LOCK TABLE practice_execution.execution_jobs, practice_execution.dispatches IN ACCESS EXCLUSIVE MODE;
            IF EXISTS (SELECT FROM practice_execution.execution_jobs)
               OR EXISTS (SELECT FROM practice_execution.dispatches) THEN
                RAISE EXCEPTION 'Keep 6a04 and roll back application binaries while execution data exists';
            END IF;
        END $$;
    """)
    op.execute("DROP SCHEMA practice_execution CASCADE")
