"""State 6.7.5: Persistent Learning Roadmaps & Topic Completion Tracking (0 LLM calls).

Preserves versioned snapshots so regenerating a roadmap for the same topic creates
version N+1 without wiping progress from earlier saved roadmaps. Items always start
with `completed=False` (LLM generation never auto-completes progress).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.learning.models import LearningWorkspace, SavedRoadmapItemRecord, SavedRoadmapRecord
from app.learning.progress import record_engagement_activity, sync_roadmap_completed_count_for_topic


class RoadmapNotFoundError(Exception):
    """Raised when a saved roadmap or item does not exist."""


class RoadmapForbiddenError(Exception):
    """Raised when a user tries to access or modify another user's roadmap."""


def _serialize_roadmap(
    roadmap: SavedRoadmapRecord,
    items: list[SavedRoadmapItemRecord],
) -> dict[str, Any]:
    total = len(items)
    completed_count = sum(1 for i in items if i.completed)
    completion_percent = round((100.0 * completed_count) / total, 2) if total > 0 else 0.0
    return {
        "roadmap_id": str(roadmap.id),
        "workspace_id": roadmap.workspace_id,
        "topic": roadmap.topic,
        "title": roadmap.title,
        "version": roadmap.version,
        "total_items": total,
        "completed_items": completed_count,
        "completion_percent": completion_percent,
        "snapshot": dict(roadmap.snapshot_json or {}),
        "created_at": roadmap.created_at,
        "updated_at": roadmap.updated_at,
        "items": [
            {
                "item_key": i.item_key,
                "position": i.position,
                "title": i.title,
                "objective": i.objective,
                "prerequisites": list(i.prerequisites_json or []),
                "key_knowledge": list(i.key_knowledge_json or []),
                "completed": bool(i.completed),
                "completed_at": i.completed_at,
            }
            for i in items
        ],
    }


def save_roadmap(
    engine: Engine,
    *,
    user_id: UUID,
    workspace_id: str,
    topic: str,
    title: str | None,
    items: list[dict[str, Any]],
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Save a generated roadmap as a new versioned snapshot (`completed=False` for all items)."""
    clean_topic = " ".join((topic or "").strip().split())[:200] or "DSA Roadmap"
    clean_title = " ".join((title or "").strip().split())[:200] or f"Lộ trình: {clean_topic}"
    if not items:
        raise ValueError("Lộ trình lưu trữ phải có ít nhất một mục học tập.")

    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        # C66: Serialize concurrent version assignments per user by locking the workspace row
        db.scalars(
            select(LearningWorkspace).where(LearningWorkspace.user_id == user_id).with_for_update()
        ).first()
        max_ver = db.scalar(
            select(func.max(SavedRoadmapRecord.version)).where(
                SavedRoadmapRecord.user_id == user_id,
                SavedRoadmapRecord.topic == clean_topic,
            )
        )
        next_version = int(max_ver or 0) + 1

        rm = SavedRoadmapRecord(
            user_id=user_id,
            workspace_id=workspace_id,
            topic=clean_topic,
            title=clean_title,
            version=next_version,
            snapshot_json=dict(snapshot or {"topic": clean_topic, "version": next_version}),
            created_at=now,
            updated_at=now,
        )
        db.add(rm)
        db.flush()

        seen_keys: set[str] = set()
        item_rows: list[SavedRoadmapItemRecord] = []
        for idx, raw in enumerate(items):
            key = str(raw.get("item_key") or raw.get("id") or f"step-{idx + 1}").strip()[:120]
            if not key or key in seen_keys:
                key = f"step-{idx + 1}"
            seen_keys.add(key)
            row = SavedRoadmapItemRecord(
                roadmap_id=rm.id,
                item_key=key,
                position=idx,
                title=str(raw.get("title") or key).strip()[:200],
                objective=str(raw.get("objective") or "").strip() or "Hoàn thành mục tiêu học tập.",
                prerequisites_json=[str(p).strip() for p in (raw.get("prerequisites") or []) if str(p).strip()],
                key_knowledge_json=[str(k).strip() for k in (raw.get("key_knowledge") or []) if str(k).strip()],
                # Never auto-complete LLM-generated items
                completed=False,
                completed_at=None,
            )
            db.add(row)
            item_rows.append(row)

        record_engagement_activity(
            db,
            user_id=user_id,
            activity_type="roadmap_saved",
            topic=clean_topic,
            reference_id=str(rm.id),
            dedupe_key=f"roadmap_saved:{rm.id}",
            metadata={"version": next_version, "items_count": len(item_rows)},
        )

        db.commit()
        db.refresh(rm)
        return _serialize_roadmap(rm, item_rows)


def list_roadmaps(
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
                .select_from(SavedRoadmapRecord)
                .where(SavedRoadmapRecord.user_id == user_id)
            )
            or 0
        )
        roadmaps = list(
            db.scalars(
                select(SavedRoadmapRecord)
                .where(SavedRoadmapRecord.user_id == user_id)
                .order_by(SavedRoadmapRecord.updated_at.desc(), SavedRoadmapRecord.created_at.desc())
                .offset(safe_offset)
                .limit(safe_limit)
            )
        )
        results = []
        for rm in roadmaps:
            items = list(
                db.scalars(
                    select(SavedRoadmapItemRecord)
                    .where(SavedRoadmapItemRecord.roadmap_id == rm.id)
                    .order_by(SavedRoadmapItemRecord.position.asc())
                )
            )
            results.append(_serialize_roadmap(rm, items))
        return {
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "items": results,
        }


def get_roadmap(
    engine: Engine,
    *,
    user_id: UUID,
    roadmap_id: UUID,
) -> dict[str, Any]:
    with Session(engine) as db:
        rm = db.get(SavedRoadmapRecord, roadmap_id)
        if rm is None:
            raise RoadmapNotFoundError("Không tìm thấy lộ trình học tập.")
        if rm.user_id != user_id:
            raise RoadmapForbiddenError("Bạn không có quyền truy cập lộ trình này.")
        items = list(
            db.scalars(
                select(SavedRoadmapItemRecord)
                .where(SavedRoadmapItemRecord.roadmap_id == rm.id)
                .order_by(SavedRoadmapItemRecord.position.asc())
            )
        )
        return _serialize_roadmap(rm, items)


def update_roadmap_item_completion(
    engine: Engine,
    *,
    user_id: UUID,
    roadmap_id: UUID,
    item_key: str,
    completed: bool,
) -> dict[str, Any]:
    """Toggle completion status of a roadmap topic item (atomic & owner-verified)."""
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        rm = db.scalars(
            select(SavedRoadmapRecord).where(SavedRoadmapRecord.id == roadmap_id).with_for_update()
        ).first()
        if rm is None:
            raise RoadmapNotFoundError("Không tìm thấy lộ trình học tập.")
        if rm.user_id != user_id:
            raise RoadmapForbiddenError("Bạn không có quyền cập nhật lộ trình này.")

        items = list(
            db.scalars(
                select(SavedRoadmapItemRecord)
                .where(SavedRoadmapItemRecord.roadmap_id == rm.id)
                .order_by(SavedRoadmapItemRecord.position.asc())
            )
        )
        target = next((i for i in items if i.item_key == item_key), None)
        if target is None:
            raise RoadmapNotFoundError(f"Không tìm thấy mục '{item_key}' trong lộ trình.")

        was_completed = bool(target.completed)
        if was_completed != bool(completed):
            target.completed = bool(completed)
            target.completed_at = now if completed else None
            rm.updated_at = now
            db.flush()
            if completed:
                record_engagement_activity(
                    db,
                    user_id=user_id,
                    activity_type="roadmap_item_completed",
                    topic=target.title,
                    reference_id=f"{rm.id}:{target.item_key}",
                    dedupe_key=f"roadmap_item_done:{rm.id}:{target.item_key}",
                    metadata={"roadmap_id": str(rm.id), "item_key": target.item_key},
                    roadmap_delta=0,
                )
            # C66: Always recompute active completed items independently of historical engagement dedupe
            sync_roadmap_completed_count_for_topic(db, user_id=user_id, topic=target.title)
            db.commit()
            db.refresh(rm)

        return _serialize_roadmap(rm, items)


def delete_roadmap(
    engine: Engine,
    *,
    user_id: UUID,
    roadmap_id: UUID,
) -> bool:
    with Session(engine) as db:
        rm = db.get(SavedRoadmapRecord, roadmap_id)
        if rm is None:
            raise RoadmapNotFoundError("Không tìm thấy lộ trình học tập.")
        if rm.user_id != user_id:
            raise RoadmapForbiddenError("Bạn không có quyền xóa lộ trình này.")
        affected_titles = list(
            db.scalars(
                select(SavedRoadmapItemRecord.title).where(
                    SavedRoadmapItemRecord.roadmap_id == rm.id,
                    SavedRoadmapItemRecord.completed.is_(True),
                )
            )
        )
        db.delete(rm)
        db.flush()
        # C66: Recompute active completed roadmap items for any affected topics after deletion
        for title in set(affected_titles):
            sync_roadmap_completed_count_for_topic(db, user_id=user_id, topic=title)
        db.commit()
        return True
