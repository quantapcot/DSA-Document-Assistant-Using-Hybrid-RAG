"""State 6.7.4: Deterministic Learning Progress & Mastery Tracking (0 LLM calls).

Strictly separates:
- Engagement / study activities (`study_activities_count`, `roadmap_items_completed`)
- Assessment performance (`quiz_attempts_count`, `questions_answered`, `questions_correct`, `quiz_accuracy`)
- Estimated mastery (`estimated_mastery_level`), which requires >= MIN_ASSESSMENT_QUESTIONS
  graded quiz questions and NEVER upgrades from chat/page engagement alone.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.learning.models import (
    LearningActivityRecord,
    QuizAttempt,
    QuizAttemptAnswer,
    QuizAttemptQuestion,
    TopicProgressRecord,
)

MIN_ASSESSMENT_QUESTIONS = 3
WEAK_ACCURACY_THRESHOLD = 60.0
PROFICIENT_ACCURACY_THRESHOLD = 80.0

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def canonicalize_topic(raw_topic: str) -> tuple[str, str]:
    """Normalize a topic name into (canonical_topic_id, display_topic).

    Reuses canonical concept IDs from `app.orchestration.concept_inventory` when
    a known DSA concept alias matches; falls back to deterministic lowercase slug.
    """
    display = " ".join((raw_topic or "").strip().split()) or "general-dsa"
    lowered = display.casefold()
    try:
        from app.orchestration.concept_inventory import CANONICAL_CONCEPTS

        for concept in CANONICAL_CONCEPTS:
            cid = str(concept.get("canonical_id", "")).strip()
            cname = str(concept.get("name", "")).strip()
            aliases = [str(a).strip().casefold() for a in concept.get("aliases", [])]
            if lowered == cid.casefold() or lowered == cname.casefold() or lowered in aliases:
                return cid, cname
    except Exception:
        pass
    slug = _SLUG_RE.sub("_", lowered).strip("_")[:120] or "general_dsa"
    return slug, display[:200]


def compute_estimated_mastery(questions_answered: int, quiz_accuracy: float | None) -> str:
    """Deterministic mastery estimator with explicit minimum-evidence gate."""
    if questions_answered < MIN_ASSESSMENT_QUESTIONS or quiz_accuracy is None:
        return "insufficient_evidence"
    if quiz_accuracy < WEAK_ACCURACY_THRESHOLD:
        return "needs_review"
    if quiz_accuracy < PROFICIENT_ACCURACY_THRESHOLD:
        return "developing"
    return "proficient"


def _get_or_create_topic_row(
    db: Session,
    *,
    user_id: UUID,
    canonical_topic: str,
    display_topic: str,
    now: datetime,
) -> TopicProgressRecord:
    stmt = (
        select(TopicProgressRecord)
        .where(
            TopicProgressRecord.user_id == user_id,
            TopicProgressRecord.canonical_topic == canonical_topic,
        )
        .with_for_update()
    )
    row = db.scalars(stmt).first()
    if row is None:
        row = TopicProgressRecord(
            user_id=user_id,
            canonical_topic=canonical_topic,
            display_topic=display_topic[:200],
            quiz_attempts_count=0,
            questions_answered=0,
            questions_correct=0,
            quiz_accuracy=None,
            study_activities_count=0,
            roadmap_items_completed=0,
            estimated_mastery_level="insufficient_evidence",
            last_activity_at=now,
            updated_at=now,
        )
        db.add(row)
        db.flush()
    return row


def update_progress_from_quiz_submission(
    db: Session,
    *,
    user_id: UUID,
    attempt: QuizAttempt,
    questions: list[QuizAttemptQuestion],
    answers_by_index: dict[int, QuizAttemptAnswer],
) -> None:
    """Atomically update topic progress inside the quiz submission transaction.

    Only called on first submission (never on `idempotent_replay=True`), and skips
    `practice` mode from independent assessment mastery so practice answers cannot
    inflate exam mastery metrics (C62).
    """
    now = datetime.now(timezone.utc)
    dedupe_key = f"quiz_submitted:{attempt.id}"

    existing_activity = db.scalars(
        select(LearningActivityRecord).where(LearningActivityRecord.dedupe_key == dedupe_key)
    ).first()
    if existing_activity is not None:
        return

    attempt_cid, attempt_display = canonicalize_topic(attempt.topic)
    db.add(
        LearningActivityRecord(
            user_id=user_id,
            activity_type="quiz_submitted",
            topic=attempt_display,
            canonical_concept_id=attempt_cid,
            reference_id=str(attempt.id),
            dedupe_key=dedupe_key,
            metadata_json={
                "mode": attempt.mode,
                "requested_count": attempt.requested_count,
                "generated_count": attempt.generated_count,
                "answered_count": attempt.answered_count,
                "correct_count": attempt.correct_count,
                "score_percent": attempt.score_percent,
            },
            created_at=now,
        )
    )

    # Practice mode records engagement activity only — never counts as independent exam mastery.
    if attempt.mode != "exam":
        row = _get_or_create_topic_row(
            db, user_id=user_id, canonical_topic=attempt_cid, display_topic=attempt_display, now=now
        )
        row.study_activities_count += 1
        row.last_activity_at = now
        row.updated_at = now
        return

    # Aggregate per-question topic performance (denominator = total graded questions in exam attempt)
    by_topic: dict[str, dict[str, Any]] = {}
    for q in questions:
        cid, disp = canonicalize_topic(q.topic or attempt.topic)
        bucket = by_topic.setdefault(cid, {"display": disp, "total": 0, "correct": 0})
        bucket["total"] += 1
        ans = answers_by_index.get(q.question_index)
        if ans is not None and ans.is_correct:
            bucket["correct"] += 1

    for cid, stats in by_topic.items():
        row = _get_or_create_topic_row(
            db, user_id=user_id, canonical_topic=cid, display_topic=stats["display"], now=now
        )
        row.quiz_attempts_count += 1
        row.questions_answered += stats["total"]
        row.questions_correct += stats["correct"]
        row.quiz_accuracy = (
            round((100.0 * row.questions_correct) / row.questions_answered, 2)
            if row.questions_answered > 0
            else None
        )
        row.estimated_mastery_level = compute_estimated_mastery(
            row.questions_answered, row.quiz_accuracy
        )
        row.last_activity_at = now
        row.updated_at = now


def record_engagement_activity(
    db: Session,
    *,
    user_id: UUID,
    activity_type: str,
    topic: str | None = None,
    reference_id: str | None = None,
    dedupe_key: str | None = None,
    metadata: dict[str, Any] | None = None,
    roadmap_delta: int = 0,
) -> bool:
    """Record a non-assessment study activity (engagement only; never upgrades mastery)."""
    if dedupe_key is not None:
        exists = db.scalars(
            select(LearningActivityRecord).where(LearningActivityRecord.dedupe_key == dedupe_key)
        ).first()
        if exists is not None:
            return False

    now = datetime.now(timezone.utc)
    cid, disp = canonicalize_topic(topic) if topic else (None, None)

    db.add(
        LearningActivityRecord(
            user_id=user_id,
            activity_type=activity_type,
            topic=disp,
            canonical_concept_id=cid,
            reference_id=reference_id,
            dedupe_key=dedupe_key,
            metadata_json=dict(metadata or {}),
            created_at=now,
        )
    )

    if cid and disp:
        row = _get_or_create_topic_row(
            db, user_id=user_id, canonical_topic=cid, display_topic=disp, now=now
        )
        row.study_activities_count += 1
        if roadmap_delta != 0:
            row.roadmap_items_completed = max(0, row.roadmap_items_completed + roadmap_delta)
        row.last_activity_at = now
        row.updated_at = now
    return True


def serialize_topic_progress(row: TopicProgressRecord) -> dict[str, Any]:
    return {
        "canonical_topic": row.canonical_topic,
        "display_topic": row.display_topic,
        "assessment": {
            "quiz_attempts_count": row.quiz_attempts_count,
            "questions_graded": row.questions_answered,
            "questions_correct": row.questions_correct,
            "quiz_accuracy": row.quiz_accuracy,
            "minimum_evidence_met": row.questions_answered >= MIN_ASSESSMENT_QUESTIONS,
            "minimum_evidence_threshold": MIN_ASSESSMENT_QUESTIONS,
        },
        "engagement": {
            "study_activities_count": row.study_activities_count,
            "roadmap_items_completed": row.roadmap_items_completed,
        },
        "estimated_mastery_level": row.estimated_mastery_level,
        "is_weak_topic": row.estimated_mastery_level == "needs_review",
        "last_activity_at": row.last_activity_at,
        "updated_at": row.updated_at,
    }


def get_learning_progress(engine: Engine, *, user_id: UUID, recent_limit: int = 15) -> dict[str, Any]:
    """Compute account-scoped learning progress from persisted real records (0 LLM calls)."""
    with Session(engine) as db:
        rows = list(
            db.scalars(
                select(TopicProgressRecord)
                .where(TopicProgressRecord.user_id == user_id)
                .order_by(TopicProgressRecord.last_activity_at.desc())
            )
        )
        recent = list(
            db.scalars(
                select(LearningActivityRecord)
                .where(LearningActivityRecord.user_id == user_id)
                .order_by(LearningActivityRecord.created_at.desc())
                .limit(max(1, min(recent_limit, 50)))
            )
        )

        total_graded = sum(r.questions_answered for r in rows)
        total_correct = sum(r.questions_correct for r in rows)
        overall_accuracy = (
            round((100.0 * total_correct) / total_graded, 2) if total_graded > 0 else None
        )
        serialized = [serialize_topic_progress(r) for r in rows]
        weak_topics = [t for t in serialized if t["is_weak_topic"]]

        return {
            "summary": {
                "tracked_topics_count": len(rows),
                "total_exam_attempts": sum(r.quiz_attempts_count for r in rows),
                "total_questions_graded": total_graded,
                "total_questions_correct": total_correct,
                "overall_quiz_accuracy": overall_accuracy,
                "total_study_activities": sum(r.study_activities_count for r in rows),
                "total_roadmap_items_completed": sum(r.roadmap_items_completed for r in rows),
                "weak_topics_count": len(weak_topics),
                "proficient_topics_count": sum(
                    1 for r in rows if r.estimated_mastery_level == "proficient"
                ),
            },
            "metric_definitions": {
                "minimum_evidence_questions": MIN_ASSESSMENT_QUESTIONS,
                "weak_topic_threshold_percent": WEAK_ACCURACY_THRESHOLD,
                "proficient_threshold_percent": PROFICIENT_ACCURACY_THRESHOLD,
                "denominator": "Total graded questions across submitted exam-mode quiz attempts",
                "engagement_note": "Chat, Tutor, and practice activities track engagement only and do not upgrade mastery.",
            },
            "topics": serialized,
            "weak_topics": weak_topics,
            "recent_activities": [
                {
                    "activity_id": str(a.id),
                    "activity_type": a.activity_type,
                    "topic": a.topic,
                    "canonical_concept_id": a.canonical_concept_id,
                    "reference_id": a.reference_id,
                    "metadata": dict(a.metadata_json or {}),
                    "created_at": a.created_at,
                }
                for a in recent
            ],
        }
