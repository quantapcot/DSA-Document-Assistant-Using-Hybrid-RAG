"""Independent schema governance, bootstrap & rollback for State 6.7 Learning Integration (C64).

Keeps the published State 6.1/6.3 Alembic chain (6a01 -> 6a02 -> 6a03) and least-privilege
Practice migrator role 100% untouched, while enforcing full PostgreSQL foreign keys
(``REFERENCES auth_users(id) ON DELETE CASCADE``), CHECK constraints, indexes, and
explicit schema version tracking (`6c01`, `6c02`).

CLI usage (under admin/migration role — runtime roles do NOT need DDL privileges):
    python -m app.learning.schema upgrade
    python -m app.learning.schema status
    python -m app.learning.schema downgrade
"""
from __future__ import annotations

import json
import sys
from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.learning.models import LearningBase

EXPECTED_LEARNING_SCHEMA_VERSION = "6c03"

LEARNING_TABLES = (
    "learning_schema_versions",
    "learning_workspaces",
    "learning_quiz_attempts",
    "learning_quiz_questions",
    "learning_quiz_answers",
    "learning_conversations",
    "learning_chat_messages",
    "learning_tutor_interactions",
    "learning_activities",
    "learning_topic_progress",
    "learning_saved_roadmaps",
    "learning_roadmap_items",
)

_PG_UPGRADE_6C01 = (
    """
    CREATE TABLE IF NOT EXISTS learning_schema_versions (
        version VARCHAR(32) PRIMARY KEY,
        description TEXT NOT NULL,
        applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS learning_workspaces (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL UNIQUE REFERENCES auth_users(id) ON DELETE CASCADE,
        workspace_id VARCHAR(64) NOT NULL UNIQUE,
        corpus_id VARCHAR(64) NOT NULL DEFAULT 'account-study',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_workspace_id CHECK (workspace_id ~ '^acct-[0-9a-f]{32}$'),
        CONSTRAINT ck_learning_workspace_corpus CHECK (corpus_id = 'account-study')
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS learning_quiz_attempts (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        workspace_id VARCHAR(64) NOT NULL,
        topic VARCHAR(200) NOT NULL,
        mode VARCHAR(16) NOT NULL DEFAULT 'exam',
        status VARCHAR(16) NOT NULL DEFAULT 'created',
        requested_count INTEGER NOT NULL,
        generated_count INTEGER NOT NULL,
        answered_count INTEGER NOT NULL DEFAULT 0,
        correct_count INTEGER NOT NULL DEFAULT 0,
        score_percent DOUBLE PRECISION NOT NULL DEFAULT 0,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        submitted_at TIMESTAMPTZ NULL,
        CONSTRAINT ck_learning_quiz_mode CHECK (mode IN ('exam', 'practice')),
        CONSTRAINT ck_learning_quiz_status CHECK (status IN ('created', 'submitted')),
        CONSTRAINT ck_learning_quiz_counts CHECK (requested_count >= 1 AND generated_count >= 0),
        CONSTRAINT ck_learning_quiz_scores CHECK (answered_count >= 0 AND correct_count >= 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_quiz_attempts_user_id ON learning_quiz_attempts (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_quiz_questions (
        id UUID PRIMARY KEY,
        attempt_id UUID NOT NULL REFERENCES learning_quiz_attempts(id) ON DELETE CASCADE,
        question_index INTEGER NOT NULL,
        topic VARCHAR(200) NOT NULL,
        question_text TEXT NOT NULL,
        options_json JSONB NOT NULL,
        correct_index INTEGER NOT NULL,
        explanation TEXT NOT NULL,
        evidence_json JSONB NOT NULL,
        CONSTRAINT ck_learning_quiz_q_index CHECK (question_index >= 0),
        CONSTRAINT ck_learning_quiz_q_correct CHECK (correct_index >= 0 AND correct_index <= 3),
        CONSTRAINT uq_learning_quiz_q_attempt_idx UNIQUE (attempt_id, question_index)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_quiz_questions_attempt_id ON learning_quiz_questions (attempt_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_quiz_answers (
        id UUID PRIMARY KEY,
        attempt_id UUID NOT NULL REFERENCES learning_quiz_attempts(id) ON DELETE CASCADE,
        question_index INTEGER NOT NULL,
        selected_index INTEGER NULL,
        is_correct BOOLEAN NOT NULL DEFAULT FALSE,
        submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_quiz_a_index CHECK (question_index >= 0),
        CONSTRAINT ck_learning_quiz_a_selected CHECK (
            selected_index IS NULL OR (selected_index >= 0 AND selected_index <= 3)
        ),
        CONSTRAINT uq_learning_quiz_a_attempt_idx UNIQUE (attempt_id, question_index)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_quiz_answers_attempt_id ON learning_quiz_answers (attempt_id)",
    """
    INSERT INTO learning_schema_versions (version, description)
    VALUES ('6c01', 'Account-scoped learning workspaces and server-side quiz grading')
    ON CONFLICT (version) DO NOTHING
    """,
)

_PG_UPGRADE_6C02 = (
    """
    CREATE TABLE IF NOT EXISTS learning_conversations (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        workspace_id VARCHAR(64) NOT NULL,
        title VARCHAR(200) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_conversations_user_id ON learning_conversations (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_chat_messages (
        id UUID PRIMARY KEY,
        conversation_id UUID NOT NULL REFERENCES learning_conversations(id) ON DELETE CASCADE,
        role VARCHAR(16) NOT NULL,
        content TEXT NOT NULL,
        citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        generation_mode VARCHAR(32) NULL,
        generation_error VARCHAR(64) NULL,
        provenance VARCHAR(64) NULL,
        is_abstained BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_chat_msg_role CHECK (role IN ('user', 'assistant'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_chat_messages_conversation_id ON learning_chat_messages (conversation_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_tutor_interactions (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        workspace_id VARCHAR(64) NOT NULL,
        problem_slug VARCHAR(120) NULL,
        mode VARCHAR(64) NOT NULL,
        question_summary VARCHAR(300) NULL,
        response_summary TEXT NULL,
        provenance VARCHAR(64) NOT NULL DEFAULT 'ai_analysis',
        generation_status VARCHAR(32) NOT NULL DEFAULT 'ok',
        source_code_stored BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_tutor_no_raw_source CHECK (source_code_stored = FALSE)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_tutor_interactions_user_id ON learning_tutor_interactions (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_activities (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        activity_type VARCHAR(32) NOT NULL,
        topic VARCHAR(200) NULL,
        canonical_concept_id VARCHAR(120) NULL,
        reference_id VARCHAR(64) NULL,
        dedupe_key VARCHAR(128) NULL UNIQUE,
        metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_activity_type CHECK (
            activity_type IN ('quiz_submitted', 'chat_turn', 'tutor_session', 'roadmap_saved', 'roadmap_item_completed')
        )
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_activities_user_id ON learning_activities (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_topic_progress (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        canonical_topic VARCHAR(120) NOT NULL,
        display_topic VARCHAR(200) NOT NULL,
        quiz_attempts_count INTEGER NOT NULL DEFAULT 0,
        questions_answered INTEGER NOT NULL DEFAULT 0,
        questions_correct INTEGER NOT NULL DEFAULT 0,
        quiz_accuracy DOUBLE PRECISION NULL,
        study_activities_count INTEGER NOT NULL DEFAULT 0,
        roadmap_items_completed INTEGER NOT NULL DEFAULT 0,
        estimated_mastery_level VARCHAR(24) NOT NULL DEFAULT 'insufficient_evidence',
        last_activity_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT ck_learning_mastery_level CHECK (
            estimated_mastery_level IN ('insufficient_evidence', 'needs_review', 'developing', 'proficient')
        ),
        CONSTRAINT uq_learning_topic_progress_user_topic UNIQUE (user_id, canonical_topic)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_topic_progress_user_id ON learning_topic_progress (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_saved_roadmaps (
        id UUID PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES auth_users(id) ON DELETE CASCADE,
        workspace_id VARCHAR(64) NOT NULL,
        topic VARCHAR(200) NOT NULL,
        title VARCHAR(200) NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        snapshot_json JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT uq_learning_roadmap_user_topic_ver UNIQUE (user_id, topic, version)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_saved_roadmaps_user_id ON learning_saved_roadmaps (user_id)",
    """
    CREATE TABLE IF NOT EXISTS learning_roadmap_items (
        id UUID PRIMARY KEY,
        roadmap_id UUID NOT NULL REFERENCES learning_saved_roadmaps(id) ON DELETE CASCADE,
        item_key VARCHAR(120) NOT NULL,
        position INTEGER NOT NULL DEFAULT 0,
        title VARCHAR(200) NOT NULL,
        objective TEXT NOT NULL,
        prerequisites_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        key_knowledge_json JSONB NOT NULL DEFAULT '[]'::jsonb,
        completed BOOLEAN NOT NULL DEFAULT FALSE,
        completed_at TIMESTAMPTZ NULL,
        CONSTRAINT uq_learning_roadmap_item_key UNIQUE (roadmap_id, item_key)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_learning_roadmap_items_roadmap_id ON learning_roadmap_items (roadmap_id)",
    """
    INSERT INTO learning_schema_versions (version, description)
    VALUES ('6c02', 'Persistent learning history, topic progress, and saved roadmaps')
    ON CONFLICT (version) DO NOTHING
    """,
)

_PG_UPGRADE_6C03 = (
    "ALTER TABLE learning_quiz_attempts ADD COLUMN IF NOT EXISTS quiz_generation_mode VARCHAR(32) NULL",
    "ALTER TABLE learning_quiz_attempts ADD COLUMN IF NOT EXISTS resolved_topic VARCHAR(200) NULL",
    "ALTER TABLE learning_quiz_attempts ADD COLUMN IF NOT EXISTS topic_scope_status VARCHAR(32) NULL",
    "ALTER TABLE learning_quiz_questions ADD COLUMN IF NOT EXISTS question_source VARCHAR(32) NULL",
    "ALTER TABLE learning_quiz_questions ADD COLUMN IF NOT EXISTS question_type VARCHAR(32) NULL",
    "ALTER TABLE learning_quiz_questions ADD COLUMN IF NOT EXISTS cognitive_level VARCHAR(32) NULL",
    """
    INSERT INTO learning_schema_versions (version, description)
    VALUES ('6c03', 'State 8.4 quiz provenance and generation mode metadata persistence')
    ON CONFLICT (version) DO NOTHING
    """,
)

_PG_DOWNGRADE_STATEMENTS = (
    "DROP TABLE IF EXISTS learning_roadmap_items CASCADE",
    "DROP TABLE IF EXISTS learning_saved_roadmaps CASCADE",
    "DROP TABLE IF EXISTS learning_topic_progress CASCADE",
    "DROP TABLE IF EXISTS learning_activities CASCADE",
    "DROP TABLE IF EXISTS learning_tutor_interactions CASCADE",
    "DROP TABLE IF EXISTS learning_chat_messages CASCADE",
    "DROP TABLE IF EXISTS learning_conversations CASCADE",
    "DROP TABLE IF EXISTS learning_quiz_answers CASCADE",
    "DROP TABLE IF EXISTS learning_quiz_questions CASCADE",
    "DROP TABLE IF EXISTS learning_quiz_attempts CASCADE",
    "DROP TABLE IF EXISTS learning_workspaces CASCADE",
    "DROP TABLE IF EXISTS learning_schema_versions CASCADE",
)


def upgrade_learning_schema(engine: Engine) -> None:
    """Idempotently create/upgrade State 6.7 + State 8.4 learning tables (6c01 + 6c02 + 6c03)."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            for stmt in (*_PG_UPGRADE_6C01, *_PG_UPGRADE_6C02, *_PG_UPGRADE_6C03):
                conn.execute(text(stmt))
    else:
        LearningBase.metadata.create_all(engine)
        with engine.begin() as conn:
            for ver, desc in (
                ("6c01", "Account-scoped learning workspaces and server-side quiz grading"),
                ("6c02", "Persistent learning history, topic progress, and saved roadmaps"),
                ("6c03", "State 8.4 quiz provenance and generation mode metadata persistence"),
            ):
                conn.execute(
                    text(
                        "INSERT OR IGNORE INTO learning_schema_versions (version, description) "
                        "VALUES (:v, :d)"
                    ),
                    {"v": ver, "d": desc},
                )


def downgrade_learning_schema(engine: Engine) -> None:
    """Drop all State 6.7 learning tables without touching auth or practice schemas."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            for stmt in _PG_DOWNGRADE_STATEMENTS:
                conn.execute(text(stmt))
    else:
        LearningBase.metadata.drop_all(engine)


def learning_schema_ready(engine: Engine) -> bool:
    """Return True iff all State 6.7 learning tables exist."""
    existing = set(inspect(engine).get_table_names())
    return set(LEARNING_TABLES).issubset(existing)


def grant_learning_runtime_role(engine: Engine, runtime_role: str) -> None:
    """Grant least-privilege DML-only permissions on learning_* tables (C67).

    Runtime roles receive SELECT/INSERT/UPDATE/DELETE on operational learning tables
    and read-only SELECT on `learning_schema_versions`, with ZERO DDL (CREATE/DROP) rights.
    """
    import re
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,62}", runtime_role):
        raise ValueError(f"Invalid PostgreSQL role identifier: {runtime_role!r}")
    if engine.dialect.name != "postgresql":
        return
    dml_tables = [t for t in LEARNING_TABLES if t != "learning_schema_versions"]
    with engine.begin() as conn:
        conn.execute(text(f"GRANT USAGE ON SCHEMA public TO {runtime_role}"))
        conn.execute(text(f"GRANT SELECT ON learning_schema_versions TO {runtime_role}"))
        conn.execute(
            text(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(dml_tables)} TO {runtime_role}"
            )
        )


def learning_schema_status(engine: Engine) -> dict[str, Any]:
    """Inspect learning schema readiness and applied version history (C64)."""
    existing = set(inspect(engine).get_table_names())
    missing = sorted(set(LEARNING_TABLES) - existing)
    applied: list[str] = []
    if "learning_schema_versions" in existing:
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT version FROM learning_schema_versions ORDER BY version ASC")
            ).fetchall()
            applied = [str(r[0]) for r in rows]
    current = applied[-1] if applied else None
    return {
        "ready": len(missing) == 0 and current == EXPECTED_LEARNING_SCHEMA_VERSION,
        "current_version": current,
        "expected_version": EXPECTED_LEARNING_SCHEMA_VERSION,
        "applied_versions": applied,
        "missing_tables": missing,
    }


def _resolve_cli_database_url(action: str) -> str | None:
    """Resolve DB URL with strict role separation matching backend/alembic/env.py.

    - DDL actions (`upgrade`, `downgrade`, `grant`): prefer `AUTH_MIGRATION_DATABASE_URL`,
      falling back to `AUTH_DATABASE_URL` only for single-role dev compatibility.
    - Read-only `status`: prefer runtime `AUTH_DATABASE_URL`, falling back to migration URL.
    """
    import os
    from app.auth.config import AuthSettings

    settings = AuthSettings()
    mig_url = (os.environ.get("AUTH_MIGRATION_DATABASE_URL") or "").strip() or None
    runtime_url = (
        settings.AUTH_DATABASE_URL.get_secret_value()
        if settings.AUTH_DATABASE_URL is not None
        else (os.environ.get("AUTH_DATABASE_URL") or "").strip() or None
    )
    if action == "status":
        return runtime_url or mig_url
    return mig_url or runtime_url


def _main(argv: list[str]) -> int:
    import os
    from app.auth.database import auth_engine

    action = argv[1] if len(argv) > 1 else "status"
    if action not in {"upgrade", "downgrade", "status", "grant"}:
        print(f"Unknown action: {action}. Use upgrade|downgrade|status|grant.", file=sys.stderr)
        return 2

    db_url = _resolve_cli_database_url(action)
    if not db_url:
        print("AUTH_MIGRATION_DATABASE_URL or AUTH_DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    grant_role: str | None = None
    if action == "grant":
        if len(argv) < 3 or not argv[2].strip():
            print("Usage: python -m app.learning.schema grant <runtime_role>", file=sys.stderr)
            return 2
        grant_role = argv[2].strip()
    elif action == "upgrade":
        if "--grant-role" in argv:
            idx = argv.index("--grant-role")
            if idx + 1 >= len(argv) or not argv[idx + 1].strip():
                print("--grant-role requires a role name.", file=sys.stderr)
                return 2
            grant_role = argv[idx + 1].strip()
        else:
            grant_role = (os.environ.get("LEARNING_RUNTIME_ROLE") or "").strip() or None

    engine = auth_engine(db_url)
    try:
        if action == "upgrade":
            upgrade_learning_schema(engine)
            if grant_role:
                grant_learning_runtime_role(engine, grant_role)
            status = learning_schema_status(engine)
            print(json.dumps(status, indent=2))
            if not status.get("ready"):
                print("Learning schema upgrade completed but schema is not ready.", file=sys.stderr)
                return 1
            return 0
        if action == "grant":
            assert grant_role is not None
            grant_learning_runtime_role(engine, grant_role)
            print(json.dumps({"granted_role": grant_role, "status": "ok"}, indent=2))
            return 0
        if action == "downgrade":
            downgrade_learning_schema(engine)
            print(json.dumps(learning_schema_status(engine), indent=2))
            return 0
        status = learning_schema_status(engine)
        print(json.dumps(status, indent=2))
        return 0 if status.get("ready") else 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
