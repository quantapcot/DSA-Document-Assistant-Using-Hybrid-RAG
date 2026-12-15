"""State 6.7.2: Deterministic server-side Quiz Attempt persistence & grading."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.learning.models import QuizAttempt, QuizAttemptAnswer, QuizAttemptQuestion
from app.learning.progress import update_progress_from_quiz_submission
from app.schemas.contracts import QuizResponse


class QuizAttemptNotFoundError(Exception):
    """Raised when a quiz attempt ID does not exist."""


class QuizAttemptForbiddenError(Exception):
    """Raised when a user tries to access or submit another user's attempt."""


class QuizValidationError(ValueError):
    """Raised when submitted quiz answers violate index or uniqueness rules."""


def _serialize_question(
    q: QuizAttemptQuestion,
    *,
    reveal_answers: bool,
    answer: QuizAttemptAnswer | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "question_index": q.question_index,
        "topic": q.topic,
        "question": q.question_text,
        "options": list(q.options_json or []),
        # C62: In exam mode before submission, hide evidence snippets too so answers cannot leak.
        "evidence": list(q.evidence_json or []) if reveal_answers else [],
        # Non-leaking provenance metadata persisted in DB (None for pre-6c03 historical rows; never fabricated).
        "question_source": q.question_source,
        "question_type": q.question_type,
        "cognitive_level": q.cognitive_level,
    }
    if reveal_answers:
        item["correct_index"] = q.correct_index
        item["explanation"] = q.explanation
    else:
        item["correct_index"] = None
        item["explanation"] = None
    if answer is not None:
        item["selected_index"] = answer.selected_index
        item["is_correct"] = answer.is_correct
    else:
        item["selected_index"] = None
        item["is_correct"] = None
    return item


def _build_attempt_payload(
    attempt: QuizAttempt,
    questions: list[QuizAttemptQuestion],
    answers_by_index: dict[int, QuizAttemptAnswer],
    *,
    idempotent_replay: bool = False,
) -> dict[str, Any]:
    reveal_answers = (attempt.status == "submitted") or (attempt.mode == "practice")
    return {
        "attempt_id": str(attempt.id),
        "workspace_id": attempt.workspace_id,
        "topic": attempt.topic,
        "mode": attempt.mode,
        "quiz_generation_mode": attempt.quiz_generation_mode,
        "resolved_topic": attempt.resolved_topic,
        "topic_scope_status": attempt.topic_scope_status,
        "status": attempt.status,
        "requested_count": attempt.requested_count,
        "generated_count": attempt.generated_count,
        "answered_count": attempt.answered_count,
        "correct_count": attempt.correct_count,
        "score_percent": attempt.score_percent if attempt.status == "submitted" else None,
        "created_at": attempt.created_at,
        "submitted_at": attempt.submitted_at,
        "idempotent_replay": idempotent_replay,
        "questions": [
            _serialize_question(
                q,
                reveal_answers=reveal_answers,
                answer=answers_by_index.get(q.question_index),
            )
            for q in questions
        ],
    }


def create_quiz_attempt(
    engine: Engine,
    *,
    user_id: UUID,
    workspace_id: str,
    topic: str,
    quiz: QuizResponse,
    mode: str = "exam",
) -> dict[str, Any]:
    """Persist a generated QuizResponse as an owned QuizAttempt.

    In ``exam`` mode, ``correct_index`` and ``explanation`` are stored server-side
    and omitted from the returned payload until ``submit_quiz_attempt`` completes.
    """
    if mode not in {"exam", "practice"}:
        raise QuizValidationError("Chế độ quiz phải là 'exam' hoặc 'practice'.")

    requested = max(1, int(quiz.requested_count or len(quiz.questions) or 1))
    generated = len(quiz.questions)

    with Session(engine) as db:
        attempt = QuizAttempt(
            user_id=user_id,
            workspace_id=workspace_id,
            topic=topic[:200],
            mode=mode,
            quiz_generation_mode=getattr(quiz, "quiz_generation_mode", None),
            resolved_topic=(getattr(quiz, "resolved_topic", None) or topic)[:200],
            topic_scope_status=getattr(quiz, "topic_scope_status", None),
            status="created",
            requested_count=requested,
            generated_count=generated,
            answered_count=0,
            correct_count=0,
            score_percent=0.0,
            submitted_at=None,
        )
        db.add(attempt)
        db.flush()

        q_rows: list[QuizAttemptQuestion] = []
        for idx, q in enumerate(quiz.questions):
            q_row = QuizAttemptQuestion(
                attempt_id=attempt.id,
                question_index=idx,
                topic=q.topic[:200],
                question_text=q.question,
                options_json=list(q.options),
                correct_index=int(q.correct_index),
                explanation=q.explanation,
                evidence_json=[c.model_dump() for c in q.evidence],
                question_source=getattr(q, "question_source", None),
                question_type=getattr(q, "question_type", None),
                cognitive_level=getattr(q, "cognitive_level", None),
            )
            db.add(q_row)
            q_rows.append(q_row)

        db.commit()
        db.refresh(attempt)
        return _build_attempt_payload(attempt, q_rows, {})


def list_recent_quiz_stems(
    engine: Engine,
    *,
    user_id: UUID,
    workspace_id: str,
    topic: str,
    limit: int = 15,
) -> list[str]:
    """Return recent question stems from THIS user's own attempts in THIS workspace for anti-repeat diversity.

    Strictly isolated by (user_id, workspace_id): never leaks or shares history across accounts.
    """
    safe_limit = max(1, min(int(limit), 30))
    norm_topic = " ".join((topic or "").strip().casefold().split())
    if not norm_topic:
        return []
    with Session(engine) as db:
        rows = db.execute(
            select(QuizAttemptQuestion.question_text, QuizAttempt.topic)
            .join(QuizAttempt, QuizAttemptQuestion.attempt_id == QuizAttempt.id)
            .where(
                QuizAttempt.user_id == user_id,
                QuizAttempt.workspace_id == workspace_id,
            )
            .order_by(QuizAttempt.created_at.desc(), QuizAttemptQuestion.question_index.asc())
            .limit(safe_limit * 4)
        ).all()
    stems: list[str] = []
    seen: set[str] = set()
    for q_text, attempt_topic in rows:
        a_norm = " ".join((attempt_topic or "").strip().casefold().split())
        if a_norm != norm_topic and norm_topic not in a_norm and a_norm not in norm_topic:
            continue
        clean = " ".join(str(q_text or "").split())
        if not clean or clean in seen:
            continue
        seen.add(clean)
        stems.append(clean[:240])
        if len(stems) >= safe_limit:
            break
    return stems


def get_quiz_attempt(
    engine: Engine,
    *,
    user_id: UUID,
    attempt_id: UUID,
) -> dict[str, Any]:
    """Fetch a persisted QuizAttempt with strict account ownership enforcement."""
    with Session(engine) as db:
        attempt = db.get(QuizAttempt, attempt_id)
        if attempt is None:
            raise QuizAttemptNotFoundError("Không tìm thấy lượt làm bài quiz.")
        if attempt.user_id != user_id:
            raise QuizAttemptForbiddenError("Bạn không có quyền truy cập lượt làm bài này.")

        questions = list(
            db.scalars(
                select(QuizAttemptQuestion)
                .where(QuizAttemptQuestion.attempt_id == attempt.id)
                .order_by(QuizAttemptQuestion.question_index.asc())
            )
        )
        answers = list(
            db.scalars(
                select(QuizAttemptAnswer)
                .where(QuizAttemptAnswer.attempt_id == attempt.id)
            )
        )
        answers_by_index = {a.question_index: a for a in answers}
        return _build_attempt_payload(attempt, questions, answers_by_index)


def submit_quiz_attempt(
    engine: Engine,
    *,
    user_id: UUID,
    attempt_id: UUID,
    submitted_answers: list[dict[str, int | None]],
) -> dict[str, Any]:
    """Deterministically grade a QuizAttempt on the server (0 LLM calls).

    Uses row-level locking (``SELECT ... FOR UPDATE``) so duplicate or concurrent
    submissions are strictly idempotent and never mutate persisted scores.
    """
    with Session(engine) as db:
        stmt = select(QuizAttempt).where(QuizAttempt.id == attempt_id).with_for_update()
        attempt = db.scalars(stmt).first()
        if attempt is None:
            raise QuizAttemptNotFoundError("Không tìm thấy lượt làm bài quiz.")
        if attempt.user_id != user_id:
            raise QuizAttemptForbiddenError("Bạn không có quyền nộp lượt làm bài này.")

        questions = list(
            db.scalars(
                select(QuizAttemptQuestion)
                .where(QuizAttemptQuestion.attempt_id == attempt.id)
                .order_by(QuizAttemptQuestion.question_index.asc())
            )
        )

        # Idempotent replay if already submitted
        if attempt.status == "submitted":
            existing_answers = list(
                db.scalars(
                    select(QuizAttemptAnswer)
                    .where(QuizAttemptAnswer.attempt_id == attempt.id)
                )
            )
            return _build_attempt_payload(
                attempt,
                questions,
                {a.question_index: a for a in existing_answers},
                idempotent_replay=True,
            )

        questions_by_index = {q.question_index: q for q in questions}
        submitted_map: dict[int, int | None] = {}
        for item in submitted_answers:
            q_idx = item.get("question_index")
            sel_idx = item.get("selected_index")
            if not isinstance(q_idx, int) or isinstance(q_idx, bool) or q_idx not in questions_by_index:
                raise QuizValidationError(f"Chỉ số câu hỏi không hợp lệ: {q_idx}.")
            if q_idx in submitted_map:
                raise QuizValidationError(f"Trùng lặp câu trả lời cho câu hỏi #{q_idx}.")
            if sel_idx is not None:
                if not isinstance(sel_idx, int) or isinstance(sel_idx, bool):
                    raise QuizValidationError(f"Chỉ số đáp án không hợp lệ cho câu hỏi #{q_idx}.")
                num_options = len(questions_by_index[q_idx].options_json or [])
                if sel_idx < 0 or sel_idx >= num_options:
                    raise QuizValidationError(
                        f"Chỉ số đáp án {sel_idx} vượt ngoài phạm vi [0, {max(0, num_options - 1)}] cho câu hỏi #{q_idx}."
                    )
            submitted_map[q_idx] = sel_idx

        answered_count = 0
        correct_count = 0
        answer_rows: dict[int, QuizAttemptAnswer] = {}

        for q in questions:
            sel = submitted_map.get(q.question_index, None)
            if sel is not None:
                answered_count += 1
            is_correct = (sel is not None) and (sel == q.correct_index)
            if is_correct:
                correct_count += 1
            ans_row = QuizAttemptAnswer(
                attempt_id=attempt.id,
                question_index=q.question_index,
                selected_index=sel,
                is_correct=is_correct,
            )
            db.add(ans_row)
            answer_rows[q.question_index] = ans_row

        total = len(questions)
        score_percent = round((100.0 * correct_count) / total, 2) if total > 0 else 0.0

        attempt.status = "submitted"
        attempt.answered_count = answered_count
        attempt.correct_count = correct_count
        attempt.score_percent = score_percent
        attempt.submitted_at = datetime.now(timezone.utc)
        db.flush()

        # State 6.7.4: Atomically record learning activity & topic progress inside the same transaction.
        # On idempotent_replay (early return above), this is NEVER called, preventing double-counting.
        update_progress_from_quiz_submission(
            db,
            user_id=user_id,
            attempt=attempt,
            questions=questions,
            answers_by_index=answer_rows,
        )

        db.commit()
        db.refresh(attempt)
        return _build_attempt_payload(attempt, questions, answer_rows, idempotent_replay=False)
