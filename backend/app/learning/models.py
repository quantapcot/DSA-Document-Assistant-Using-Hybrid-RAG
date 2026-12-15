"""SQLAlchemy models for State 6.7 Learning Integration (6.7.1–6.7.5).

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


class LearningSchemaVersion(LearningBase):
    __tablename__ = "learning_schema_versions"

    version: Mapped[str] = mapped_column(String(32), primary_key=True)
    description: Mapped[str] = mapped_column(Text)
    applied_at: Mapped[datetime] = mapped_column(server_default=func.now())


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
    quiz_generation_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolved_topic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    topic_scope_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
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
    question_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    question_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    cognitive_level: Mapped[str | None] = mapped_column(String(32), nullable=True)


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


# ==========================================
# STATE 6.7.3 — PERSISTENT LEARNING HISTORY
# ==========================================

class ChatConversation(LearningBase):
    __tablename__ = "learning_conversations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    workspace_id: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class ChatMessageRecord(LearningBase):
    __tablename__ = "learning_chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_learning_chat_msg_role"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("learning_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    citations_json: Mapped[list[dict]] = mapped_column(JSON, default=list)
    generation_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    generation_error: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provenance: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_abstained: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TutorInteractionRecord(LearningBase):
    __tablename__ = "learning_tutor_interactions"
    __table_args__ = (
        CheckConstraint("source_code_stored = 0", name="ck_learning_tutor_no_raw_source"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    workspace_id: Mapped[str] = mapped_column(String(64))
    problem_slug: Mapped[str | None] = mapped_column(String(120), nullable=True)
    mode: Mapped[str] = mapped_column(String(64))
    question_summary: Mapped[str | None] = mapped_column(String(300), nullable=True)
    response_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str] = mapped_column(String(64), server_default="ai_analysis")
    generation_status: Mapped[str] = mapped_column(String(32), server_default="ok")
    source_code_stored: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class LearningActivityRecord(LearningBase):
    __tablename__ = "learning_activities"
    __table_args__ = (
        CheckConstraint(
            "activity_type IN ('quiz_submitted', 'chat_turn', 'tutor_session', 'roadmap_saved', 'roadmap_item_completed')",
            name="ck_learning_activity_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    activity_type: Mapped[str] = mapped_column(String(32))
    topic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    canonical_concept_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


# ==========================================
# STATE 6.7.4 — LEARNING PROGRESS & MASTERY
# ==========================================

class TopicProgressRecord(LearningBase):
    __tablename__ = "learning_topic_progress"
    __table_args__ = (
        CheckConstraint(
            "estimated_mastery_level IN ('insufficient_evidence', 'needs_review', 'developing', 'proficient')",
            name="ck_learning_mastery_level",
        ),
        UniqueConstraint("user_id", "canonical_topic", name="uq_learning_topic_progress_user_topic"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    canonical_topic: Mapped[str] = mapped_column(String(120))
    display_topic: Mapped[str] = mapped_column(String(200))
    quiz_attempts_count: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    questions_answered: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    questions_correct: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    quiz_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    study_activities_count: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    roadmap_items_completed: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    estimated_mastery_level: Mapped[str] = mapped_column(
        String(24), server_default="insufficient_evidence", default="insufficient_evidence"
    )
    last_activity_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


# ==========================================
# STATE 6.7.5 — ROADMAP PERSISTENCE
# ==========================================

class SavedRoadmapRecord(LearningBase):
    __tablename__ = "learning_saved_roadmaps"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    workspace_id: Mapped[str] = mapped_column(String(64))
    topic: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(200))
    version: Mapped[int] = mapped_column(Integer, server_default="1", default=1)
    snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class SavedRoadmapItemRecord(LearningBase):
    __tablename__ = "learning_roadmap_items"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "item_key", name="uq_learning_roadmap_item_key"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roadmap_id: Mapped[UUID] = mapped_column(
        ForeignKey("learning_saved_roadmaps.id", ondelete="CASCADE"), index=True
    )
    item_key: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    objective: Mapped[str] = mapped_column(Text)
    prerequisites_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    key_knowledge_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)
