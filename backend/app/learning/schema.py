"""Independent schema bootstrap & rollback for State 6.7 Learning Integration (6c01).

Keeps the published State 6.1/6.3 Alembic chain (6a01 -> 6a02 -> 6a03) and least-privilege
Practice migrator role 100% untouched, while enforcing full PostgreSQL foreign keys
(``REFERENCES auth_users(id) ON DELETE CASCADE``), CHECK constraints, and indexes.
"""
from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.learning.models import LearningBase

LEARNING_TABLES = (
    "learning_workspaces",
    "learning_quiz_attempts",
    "learning_quiz_questions",
    "learning_quiz_answers",
)

_PG_UPGRADE_STATEMENTS = (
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
)

_PG_DOWNGRADE_STATEMENTS = (
    "DROP TABLE IF EXISTS learning_quiz_answers CASCADE",
    "DROP TABLE IF EXISTS learning_quiz_questions CASCADE",
    "DROP TABLE IF EXISTS learning_quiz_attempts CASCADE",
    "DROP TABLE IF EXISTS learning_workspaces CASCADE",
)


def upgrade_learning_schema(engine: Engine) -> None:
    """Idempotently create State 6.7 learning tables (PostgreSQL DDL with FKs, or SQLite metadata)."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            for stmt in _PG_UPGRADE_STATEMENTS:
                conn.execute(text(stmt))
    else:
        LearningBase.metadata.create_all(engine)


def downgrade_learning_schema(engine: Engine) -> None:
    """Drop State 6.7 learning tables without touching auth or practice schemas."""
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            for stmt in _PG_DOWNGRADE_STATEMENTS:
                conn.execute(text(stmt))
    else:
        LearningBase.metadata.drop_all(engine)


def learning_schema_ready(engine: Engine) -> bool:
    """Return True iff all 4 State 6.7 learning tables exist."""
    existing = set(inspect(engine).get_table_names())
    return set(LEARNING_TABLES).issubset(existing)
