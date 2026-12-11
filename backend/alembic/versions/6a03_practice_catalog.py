"""Add the versioned Coding Practice catalog."""

from alembic import op
import sqlalchemy as sa

revision = "6a03"
down_revision = "6a02"
branch_labels = None
depends_on = None

SCHEMA = "practice"
VERSION_ID = "practice.practice_problem_versions.id"
VERSION_CHILDREN = ("practice_version_topics", "practice_version_languages", "practice_test_cases")


def upgrade() -> None:
    op.execute("CREATE SCHEMA practice")
    op.execute("REVOKE ALL ON SCHEMA practice FROM PUBLIC")
    op.create_table(
        "practice_problems",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("published_version_id", sa.Uuid()),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_practice_problem_slug"),
        schema=SCHEMA,
    )
    op.create_table(
        "practice_problem_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "problem_id", sa.Uuid(), sa.ForeignKey("practice.practice_problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("difficulty", sa.String(8), nullable=False),
        sa.Column("description_md", sa.Text(), nullable=False),
        sa.Column("input_md", sa.Text(), nullable=False),
        sa.Column("output_md", sa.Text(), nullable=False),
        sa.Column("constraints_md", sa.Text(), nullable=False),
        sa.Column("checker", sa.String(16), server_default="tokens", nullable=False),
        sa.Column("cpu_limit_ms", sa.Integer(), server_default="2000", nullable=False),
        sa.Column("memory_limit_kib", sa.Integer(), server_default="262144", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("problem_id", "version", name="uq_practice_problem_version"),
        sa.UniqueConstraint("problem_id", "id", name="uq_practice_problem_version_owner"),
        sa.CheckConstraint("version > 0", name="ck_practice_version_positive"),
        sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_practice_version_difficulty"),
        sa.CheckConstraint("checker IN ('tokens', 'exact')", name="ck_practice_version_checker"),
        sa.CheckConstraint("cpu_limit_ms BETWEEN 1 AND 3000", name="ck_practice_version_cpu_limit"),
        sa.CheckConstraint("memory_limit_kib BETWEEN 1 AND 262144", name="ck_practice_version_memory_limit"),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_practice_problem_published_version", "practice_problems", "practice_problem_versions",
        ["id", "published_version_id"], ["problem_id", "id"], source_schema=SCHEMA, referent_schema=SCHEMA,
    )
    op.create_index(
        "ix_practice_version_difficulty_title", "practice_problem_versions", ["difficulty", "title", "id"],
        schema=SCHEMA,
    )
    op.create_table(
        "practice_topics",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("label", sa.String(100), nullable=False),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_practice_topic_slug"),
        schema=SCHEMA,
    )
    op.create_table(
        "practice_version_topics",
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey(VERSION_ID, ondelete="CASCADE"), primary_key=True),
        sa.Column("topic_id", sa.Uuid(), sa.ForeignKey("practice.practice_topics.id"), primary_key=True),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_practice_version_topic_reverse", "practice_version_topics", ["topic_id", "version_id"], schema=SCHEMA,
    )
    op.create_table(
        "practice_version_languages",
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey(VERSION_ID, ondelete="CASCADE"), primary_key=True),
        sa.Column("language", sa.String(16), primary_key=True),
        sa.Column("starter_source", sa.Text(), nullable=False),
        sa.Column("reference_source", sa.Text(), nullable=False),
        sa.CheckConstraint("language IN ('python3', 'cpp17', 'cpp20', 'cpp23')", name="ck_practice_language"),
        schema=SCHEMA,
    )
    op.create_table(
        "practice_test_cases",
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey(VERSION_ID, ondelete="CASCADE"), primary_key=True),
        sa.Column("visibility", sa.String(6), primary_key=True),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("stdin", sa.Text(), nullable=False),
        sa.Column("expected_stdout", sa.Text(), nullable=False),
        sa.Column("explanation_md", sa.Text()),
        sa.CheckConstraint("visibility IN ('public', 'hidden')", name="ck_practice_case_visibility"),
        sa.CheckConstraint("position > 0", name="ck_practice_case_position"),
        sa.CheckConstraint("visibility = 'public' OR explanation_md IS NULL", name="ck_practice_case_explanation"),
        schema=SCHEMA,
    )
    op.execute("""
        CREATE VIEW practice.practice_public_test_cases WITH (security_barrier = true) AS
        SELECT version_id, position, stdin, expected_stdout, explanation_md
        FROM practice.practice_test_cases
        WHERE visibility = 'public'
    """)
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA practice FROM PUBLIC")
    _add_publication_guards()


def _add_publication_guards() -> None:
    op.execute("""
        CREATE FUNCTION practice.guard_problem_version() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.published_at IS NOT NULL THEN
                    RAISE EXCEPTION 'Create problem versions as drafts' USING ERRCODE = '23514';
                END IF;
            ELSIF OLD.published_at IS NOT NULL THEN
                RAISE EXCEPTION 'Published problem versions are immutable' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE FUNCTION practice.guard_version_child() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        DECLARE
            old_version uuid;
            new_version uuid;
            publication timestamptz;
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                old_version := OLD.version_id;
            END IF;
            IF TG_OP <> 'DELETE' THEN
                new_version := NEW.version_id;
            END IF;
            -- Lock both versions in a stable order. This serializes edits with publication.
            FOR publication IN
                SELECT published_at FROM practice.practice_problem_versions
                WHERE id IN (old_version, new_version)
                ORDER BY id FOR UPDATE
            LOOP
                IF publication IS NOT NULL THEN
                    RAISE EXCEPTION 'Published problem content is immutable' USING ERRCODE = '23514';
                END IF;
            END LOOP;
            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE FUNCTION practice.guard_published_pointer() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM practice.practice_problem_versions
                WHERE id = NEW.published_version_id AND published_at IS NULL
            ) THEN
                RAISE EXCEPTION 'Current version must be published' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER guard_problem_version
        BEFORE INSERT OR UPDATE OR DELETE ON practice.practice_problem_versions
        FOR EACH ROW EXECUTE FUNCTION practice.guard_problem_version()
    """)
    for table in VERSION_CHILDREN:
        op.execute(f"""
            CREATE TRIGGER guard_version_child
            BEFORE INSERT OR UPDATE OR DELETE ON practice.{table}
            FOR EACH ROW EXECUTE FUNCTION practice.guard_version_child()
        """)
    op.execute("""
        CREATE TRIGGER guard_published_pointer
        BEFORE INSERT OR UPDATE OF published_version_id ON practice.practice_problems
        FOR EACH ROW EXECUTE FUNCTION practice.guard_published_pointer()
    """)
    op.execute("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA practice FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP VIEW practice.practice_public_test_cases")
    op.drop_constraint(
        "fk_practice_problem_published_version", "practice_problems", type_="foreignkey", schema=SCHEMA,
    )
    for table in (*VERSION_CHILDREN, "practice_problem_versions", "practice_topics", "practice_problems"):
        op.drop_table(table, schema=SCHEMA)
    for function in ("guard_problem_version", "guard_version_child", "guard_published_pointer"):
        op.execute(f"DROP FUNCTION practice.{function}()")
    op.execute("DROP SCHEMA practice")
