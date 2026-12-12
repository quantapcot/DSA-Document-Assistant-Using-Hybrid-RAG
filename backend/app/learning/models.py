"""SQLAlchemy models for State 6.7 Learning Integration (6.7.1 Workspaces, 6.7.2 Quiz Grading).

Uses an independent ``LearningBase`` metadata registry so ``app.auth.models.Base`` and
the published State 6.1/6.3 Alembic chain (6a01 -> 6a02 -> 6a03) remain 100% decoupled
and conflict-free with pending State 6.5 migrations.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class LearningBase(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}


class LearningWorkspace(LearningBase):
    __tablename__ = "learning_workspaces"
    __table_args__ = (
        CheckConstraint("length(workspace_id) = 37 AND workspace_id LIKE 'acct-%'", name="ck_learning_workspace_id"),
        CheckConstraint("corpus_id = 'account-study'", name="ck_learning_workspace_corpus"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(unique=True, index=True)
    workspace_id: Mapped[str] = mapped_column(String(64), unique=True)
    corpus_id: Mapped[str] = mapped_column(String(64), server_default="account-study")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class QuizAttempt(LearningBase):
    __tablename__ = "learning_quiz_attempts"
    __table_args__ = (
        CheckConstraint("mode IN ('exam', 'practice')", name="ck_learning_quiz_mode"),
        CheckConstraint("status IN ('created', 'submitted')", name="ck_learning_quiz_status"),
        CheckConstraint("requested_count >= 1 AND generated_count >= 0", name="ck_learning_quiz_counts"),
        CheckConstraint("answered_count >= 0 AND correct_count >= 0", name="ck_learning_quiz_scores"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    workspace_id: Mapped[str] = mapped_column(String(64))
    topic: Mapped[str] = mapped_column(String(200))
    mode: Mapped[str] = mapped_column(String(16), server_default="exam")
    status: Mapped[str] = mapped_column(String(16), server_default="created")
    requested_count: Mapped[int] = mapped_column(Integer)
    generated_count: Mapped[int] = mapped_column(Integer)
    answered_count: Mapped[int] = mapped_column(Integer, server_default="0")
    correct_count: Mapped[int] = mapped_column(Integer, server_default="0")
    score_percent: Mapped[float] = mapped_column(Float, server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    submitted_at: Mapped[datetime | None] = mapped_column(nullable=True)


class QuizAttemptQuestion(LearningBase):
    __tablename__ = "learning_quiz_questions"
    __table_args__ = (
        CheckConstraint("question_index >= 0", name="ck_learning_quiz_q_index"),
        CheckConstraint("correct_index >= 0 AND correct_index <= 3", name="ck_learning_quiz_q_correct"),
        UniqueConstraint("attempt_id", "question_index", name="uq_learning_quiz_q_attempt_idx"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("learning_quiz_attempts.id", ondelete="CASCADE"), index=True)
    question_index: Mapped[int] = mapped_column(Integer)
    topic: Mapped[str] = mapped_column(String(200))
    question_text: Mapped[str] = mapped_column(Text)
    options_json: Mapped[list[str]] = mapped_column(JSON)
    correct_index: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text)
    evidence_json: Mapped[list[dict]] = mapped_column(JSON)


class QuizAttemptAnswer(LearningBase):
    __tablename__ = "learning_quiz_answers"
    __table_args__ = (
        CheckConstraint("question_index >= 0", name="ck_learning_quiz_a_index"),
        CheckConstraint(
            "selected_index IS NULL OR (selected_index >= 0 AND selected_index <= 3)",
            name="ck_learning_quiz_a_selected",
        ),
        UniqueConstraint("attempt_id", "question_index", name="uq_learning_quiz_a_attempt_idx"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("learning_quiz_attempts.id", ondelete="CASCADE"), index=True)
    question_index: Mapped[int] = mapped_column(Integer)
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_at: Mapped[datetime] = mapped_column(server_default=func.now())
