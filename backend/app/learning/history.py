"""State 6.7.3: Persistent Account Learning History (Chat, Quiz History, Tutor History, Activities).

Privacy & integrity guarantees:
- Strict server-derived account ownership (404 missing, 403 cross-account).
- Persists response provenance and generation_mode.
- Failed/abstained responses are stored for user auditability with `is_abstained=True`
  and NEVER recorded as learning achievement.
- Tutor interaction history NEVER persists raw source code (`source_code_stored=False`),
  secrets, hidden testcases, or reference solutions.
- Handles deleted source documents gracefully by annotating citations with `source_available`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.learning.models import (
    ChatConversation,
    ChatMessageRecord,
    LearningActivityRecord,
    QuizAttempt,
    TutorInteractionRecord,
)
from app.learning.progress import record_engagement_activity


class HistoryNotFoundError(Exception):
    """Raised when a history record does not exist."""


class HistoryForbiddenError(Exception):
    """Raised when a user tries to access or mutate another user's history record."""


def _serialize_conversation(conv: ChatConversation, *, message_count: int | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "conversation_id": str(conv.id),
        "workspace_id": conv.workspace_id,
        "title": conv.title,
        "created_at": conv.created_at,
        "updated_at": conv.updated_at,
    }
    if message_count is not None:
        data["message_count"] = message_count
    return data


def _annotate_citations(
    citations: list[dict[str, Any]],
    active_filenames: set[str] | None,
) -> list[dict[str, Any]]:
    result = []
    for c in citations or []:
        item = dict(c)
        fname = str(item.get("filename") or "").strip()
        if active_filenames is not None and fname:
            item["source_deleted"] = fname not in active_filenames
        else:
            item["source_deleted"] = False
        result.append(item)
    return result


def create_conversation(
    engine: Engine,
    *,
    user_id: UUID,
    workspace_id: str,
    title: str,
) -> dict[str, Any]:
    clean_title = " ".join((title or "").strip().split())[:200] or "Cuộc hội thoại mới"
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        conv = ChatConversation(
            user_id=user_id,
            workspace_id=workspace_id,
            title=clean_title,
            created_at=now,
            updated_at=now,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return _serialize_conversation(conv, message_count=0)


def list_conversations(
    engine: Engine,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    with Session(engine) as db:
        total = int(
            db.scalar(
                select(func.count())
                .select_from(ChatConversation)
                .where(ChatConversation.user_id == user_id)
            )
            or 0
        )
        convs = list(
            db.scalars(
                select(ChatConversation)
                .where(ChatConversation.user_id == user_id)
                .order_by(ChatConversation.updated_at.desc(), ChatConversation.created_at.desc())
                .offset(safe_offset)
                .limit(safe_limit)
            )
        )
        conv_ids = [c.id for c in convs]
        counts: dict[UUID, int] = {}
        if conv_ids:
            rows = db.execute(
                select(ChatMessageRecord.conversation_id, func.count())
                .where(ChatMessageRecord.conversation_id.in_(conv_ids))
                .group_by(ChatMessageRecord.conversation_id)
            ).all()
            counts = {cid: int(cnt) for cid, cnt in rows}
        return {
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "items": [_serialize_conversation(c, message_count=counts.get(c.id, 0)) for c in convs],
        }


def get_conversation(
    engine: Engine,
    *,
    user_id: UUID,
    conversation_id: UUID,
    active_filenames: set[str] | None = None,
) -> dict[str, Any]:
    with Session(engine) as db:
        conv = db.get(ChatConversation, conversation_id)
        if conv is None:
            raise HistoryNotFoundError("Không tìm thấy cuộc hội thoại.")
        if conv.user_id != user_id:
            raise HistoryForbiddenError("Bạn không có quyền truy cập cuộc hội thoại này.")
        msgs = list(
            db.scalars(
                select(ChatMessageRecord)
                .where(ChatMessageRecord.conversation_id == conv.id)
                .order_by(ChatMessageRecord.created_at.asc())
            )
        )
        payload = _serialize_conversation(conv, message_count=len(msgs))
        payload["messages"] = [
            {
                "message_id": str(m.id),
                "role": m.role,
                "content": m.content,
                "citations": _annotate_citations(list(m.citations_json or []), active_filenames),
                "generation_mode": m.generation_mode,
                "generation_error": m.generation_error,
                "provenance": m.provenance,
                "is_abstained": bool(m.is_abstained),
                "created_at": m.created_at,
            }
            for m in msgs
        ]
        return payload


_ALLOWED_GENERATION_MODES = frozenset({"llm", "extractive", "abstained", "unavailable", "error"})
_ALLOWED_TUTOR_STATUSES = frozenset({"ok", "abstained", "unavailable", "failed", "error"})


def append_chat_message(
    engine: Engine,
    *,
    user_id: UUID,
    conversation_id: UUID,
    role: str,
    content: str,
    citations: list[dict[str, Any]] | None = None,
    generation_mode: str | None = None,
    generation_error: str | None = None,
    provenance: str | None = None,
    topic_hint: str | None = None,
    server_verified: bool = False,
) -> dict[str, Any]:
    if role not in {"user", "assistant"}:
        raise ValueError("role phải là 'user' hoặc 'assistant'.")
    norm_mode = (generation_mode or "").strip().casefold() or None
    if norm_mode is not None and norm_mode not in _ALLOWED_GENERATION_MODES:
        norm_mode = "unavailable"
    is_abstained = bool(
        generation_error is not None
        or norm_mode in {"abstained", "unavailable", "error"}
    )
    # C66: Never trust client-supplied provenance claims (e.g. rag_grounded / judge_confirmed)
    if server_verified:
        safe_provenance = provenance or ("rag_chat" if role == "assistant" else "user_input")
    else:
        safe_provenance = "client_reported_chat" if role == "assistant" else "user_input"
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        conv = db.get(ChatConversation, conversation_id)
        if conv is None:
            raise HistoryNotFoundError("Không tìm thấy cuộc hội thoại.")
        if conv.user_id != user_id:
            raise HistoryForbiddenError("Bạn không có quyền ghi vào cuộc hội thoại này.")

        msg = ChatMessageRecord(
            conversation_id=conv.id,
            role=role,
            content=content,
            citations_json=list(citations or []),
            generation_mode=norm_mode,
            generation_error=generation_error,
            provenance=safe_provenance,
            is_abstained=is_abstained,
            created_at=now,
        )
        db.add(msg)
        conv.updated_at = now
        db.flush()

        # Failed/abstained assistant responses are NEVER logged as learning achievement.
        if role == "assistant" and not is_abstained:
            record_engagement_activity(
                db,
                user_id=user_id,
                activity_type="chat_turn",
                topic=topic_hint,
                reference_id=str(conv.id),
                dedupe_key=f"chat_msg:{msg.id}",
                metadata={"generation_mode": generation_mode or "llm"},
            )

        db.commit()
        db.refresh(msg)
        return {
            "message_id": str(msg.id),
            "conversation_id": str(conv.id),
            "role": msg.role,
            "content": msg.content,
            "citations": list(msg.citations_json or []),
            "generation_mode": msg.generation_mode,
            "generation_error": msg.generation_error,
            "provenance": msg.provenance,
            "is_abstained": msg.is_abstained,
            "created_at": msg.created_at,
        }


def rename_conversation(
    engine: Engine,
    *,
    user_id: UUID,
    conversation_id: UUID,
    title: str,
) -> dict[str, Any]:
    clean_title = " ".join((title or "").strip().split())[:200]
    if not clean_title:
        raise ValueError("Tiêu đề cuộc hội thoại không được để trống.")
    with Session(engine) as db:
        conv = db.get(ChatConversation, conversation_id)
        if conv is None:
            raise HistoryNotFoundError("Không tìm thấy cuộc hội thoại.")
        if conv.user_id != user_id:
            raise HistoryForbiddenError("Bạn không có quyền đổi tên cuộc hội thoại này.")
        conv.title = clean_title
        conv.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(conv)
        return _serialize_conversation(conv)


def delete_conversation(
    engine: Engine,
    *,
    user_id: UUID,
    conversation_id: UUID,
) -> bool:
    with Session(engine) as db:
        conv = db.get(ChatConversation, conversation_id)
        if conv is None:
            raise HistoryNotFoundError("Không tìm thấy cuộc hội thoại.")
        if conv.user_id != user_id:
            raise HistoryForbiddenError("Bạn không có quyền xóa cuộc hội thoại này.")
        db.delete(conv)
        db.commit()
        return True


def list_quiz_attempt_history(
    engine: Engine,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    with Session(engine) as db:
        total = int(
            db.scalar(
                select(func.count())
                .select_from(QuizAttempt)
                .where(QuizAttempt.user_id == user_id)
            )
            or 0
        )
        attempts = list(
            db.scalars(
                select(QuizAttempt)
                .where(QuizAttempt.user_id == user_id)
                .order_by(QuizAttempt.created_at.desc())
                .offset(safe_offset)
                .limit(safe_limit)
            )
        )
        return {
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "items": [
                {
                    "attempt_id": str(a.id),
                    "workspace_id": a.workspace_id,
                    "topic": a.topic,
                    "mode": a.mode,
                    "quiz_generation_mode": a.quiz_generation_mode,
                    "resolved_topic": a.resolved_topic,
                    "topic_scope_status": a.topic_scope_status,
                    "status": a.status,
                    "requested_count": a.requested_count,
                    "generated_count": a.generated_count,
                    "answered_count": a.answered_count,
                    "correct_count": a.correct_count,
                    "score_percent": a.score_percent if a.status == "submitted" else None,
                    "created_at": a.created_at,
                    "submitted_at": a.submitted_at,
                }
                for a in attempts
            ],
        }


def record_tutor_interaction(
    engine: Engine,
    *,
    user_id: UUID,
    workspace_id: str,
    mode: str,
    problem_slug: str | None = None,
    question_summary: str | None = None,
    response_summary: str | None = None,
    provenance: str = "client_reported_tutor",
    generation_status: str = "ok",
    topic_hint: str | None = None,
    server_verified: bool = False,
) -> dict[str, Any]:
    """Persist Tutor interaction metadata WITHOUT raw source code (`source_code_stored=False`)."""
    now = datetime.now(timezone.utc)
    clean_q = " ".join((question_summary or "").strip().split())[:300] or None
    clean_r = (response_summary or "").strip()[:1000] or None
    norm_status = (generation_status or "ok").strip().casefold()
    if norm_status not in _ALLOWED_TUTOR_STATUSES:
        norm_status = "error"
    is_failed = norm_status in {"failed", "error", "abstained", "unavailable"}
    safe_provenance = (provenance[:64] if server_verified else "client_reported_tutor")

    with Session(engine) as db:
        row = TutorInteractionRecord(
            user_id=user_id,
            workspace_id=workspace_id,
            problem_slug=(problem_slug or "").strip()[:120] or None,
            mode=mode[:64],
            question_summary=clean_q,
            response_summary=clean_r,
            provenance=safe_provenance,
            generation_status=norm_status[:32],
            source_code_stored=False,
            created_at=now,
        )
        db.add(row)
        db.flush()

        if not is_failed:
            record_engagement_activity(
                db,
                user_id=user_id,
                activity_type="tutor_session",
                topic=topic_hint or problem_slug,
                reference_id=str(row.id),
                dedupe_key=f"tutor_interaction:{row.id}",
                metadata={"mode": mode, "provenance": provenance},
            )
        db.commit()
        db.refresh(row)
        return {
            "interaction_id": str(row.id),
            "workspace_id": row.workspace_id,
            "problem_slug": row.problem_slug,
            "mode": row.mode,
            "question_summary": row.question_summary,
            "response_summary": row.response_summary,
            "provenance": row.provenance,
            "generation_status": row.generation_status,
            "source_code_stored": False,
            "created_at": row.created_at,
        }


def list_tutor_interactions(
    engine: Engine,
    *,
    user_id: UUID,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    with Session(engine) as db:
        total = int(
            db.scalar(
                select(func.count())
                .select_from(TutorInteractionRecord)
                .where(TutorInteractionRecord.user_id == user_id)
            )
            or 0
        )
        rows = list(
            db.scalars(
                select(TutorInteractionRecord)
                .where(TutorInteractionRecord.user_id == user_id)
                .order_by(TutorInteractionRecord.created_at.desc())
                .offset(safe_offset)
                .limit(safe_limit)
            )
        )
        return {
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "items": [
                {
                    "interaction_id": str(r.id),
                    "workspace_id": r.workspace_id,
                    "problem_slug": r.problem_slug,
                    "mode": r.mode,
                    "question_summary": r.question_summary,
                    "response_summary": r.response_summary,
                    "provenance": r.provenance,
                    "generation_status": r.generation_status,
                    "source_code_stored": False,
                    "created_at": r.created_at,
                }
                for r in rows
            ],
        }


def delete_tutor_interaction(
    engine: Engine,
    *,
    user_id: UUID,
    interaction_id: UUID,
) -> bool:
    with Session(engine) as db:
        row = db.get(TutorInteractionRecord, interaction_id)
        if row is None:
            raise HistoryNotFoundError("Không tìm thấy lịch sử Tutor.")
        if row.user_id != user_id:
            raise HistoryForbiddenError("Bạn không có quyền xóa lịch sử Tutor này.")
        db.delete(row)
        db.commit()
        return True
