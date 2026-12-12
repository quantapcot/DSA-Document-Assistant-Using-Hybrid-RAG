"""State 6.7.5: Personal Dashboard Aggregation, Rule-Based Recommendations & Account Cleanup (0 LLM calls)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.engine import Engine

from app.learning.history import (
    list_conversations,
    list_quiz_attempt_history,
    list_tutor_interactions,
)
from app.learning.progress import get_learning_progress
from app.learning.roadmaps import list_roadmaps
from app.learning.workspaces import ACCOUNT_CORPUS, account_upload_dir, account_workspace_id


def build_rule_based_recommendations(
    *,
    progress: dict[str, Any],
    roadmaps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deterministic, rule-based study recommendations from real persisted data (0 LLM calls).

    Returns an empty list for brand-new accounts with no real activity (never fabricates data).
    """
    recommendations: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    # Rule 1: Weak quiz topics (minimum evidence met & accuracy < 60%)
    for topic in progress.get("weak_topics", []):
        key = f"weak:{topic['canonical_topic']}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        acc = topic["assessment"]["quiz_accuracy"]
        recommendations.append(
            {
                "rule_code": "weak_quiz_topic",
                "priority": "high",
                "topic": topic["display_topic"],
                "canonical_topic": topic["canonical_topic"],
                "title": f"Ôn tập lại chủ đề {topic['display_topic']}",
                "reason": (
                    f"Độ chính xác bài kiểm tra hiện tại là {acc:.1f}% "
                    f"({topic['assessment']['questions_correct']}/{topic['assessment']['questions_graded']} câu đúng)."
                ),
                "suggested_action": "review_and_retake_quiz",
            }
        )

    # Rule 2: Next unlocked prerequisite item in saved roadmaps
    for rm in roadmaps:
        items = rm.get("items") or []
        completed_keys = {i["item_key"] for i in items if i.get("completed")}
        completed_titles = {i["title"].casefold() for i in items if i.get("completed")}
        for item in items:
            if item.get("completed"):
                continue
            prereqs = item.get("prerequisites") or []
            prereqs_met = all(
                (p in completed_keys) or (p.casefold() in completed_titles)
                for p in prereqs
            )
            if prereqs_met:
                key = f"rm:{rm['roadmap_id']}:{item['item_key']}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    recommendations.append(
                        {
                            "rule_code": "roadmap_next_prerequisite",
                            "priority": "medium",
                            "topic": item["title"],
                            "canonical_topic": None,
                            "title": f"Tiếp tục lộ trình \"{rm['title']}\": {item['title']}",
                            "reason": (
                                "Các kiến thức tiên quyết đã hoàn thành."
                                if prereqs
                                else "Bước tiếp theo chưa hoàn thành trong lộ trình đã lưu."
                            ),
                            "suggested_action": "continue_roadmap",
                            "roadmap_id": rm["roadmap_id"],
                            "item_key": item["item_key"],
                        }
                    )
                break

    # Rule 3: Developing topics (60% <= accuracy < 80%)
    for topic in progress.get("topics", []):
        if topic.get("estimated_mastery_level") != "developing":
            continue
        key = f"dev:{topic['canonical_topic']}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        acc = topic["assessment"]["quiz_accuracy"]
        recommendations.append(
            {
                "rule_code": "developing_topic",
                "priority": "medium",
                "topic": topic["display_topic"],
                "canonical_topic": topic["canonical_topic"],
                "title": f"Củng cố chủ đề {topic['display_topic']}",
                "reason": f"Độ chính xác đạt {acc:.1f}% — cần luyện thêm để đạt mức thành thạo (>= 80%).",
                "suggested_action": "targeted_quiz",
            }
        )

    # Rule 4: Engaged topics with insufficient exam assessment evidence (< 3 graded questions)
    for topic in progress.get("topics", []):
        if topic.get("estimated_mastery_level") != "insufficient_evidence":
            continue
        if topic["engagement"]["study_activities_count"] <= 0:
            continue
        key = f"assess:{topic['canonical_topic']}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        recommendations.append(
            {
                "rule_code": "insufficient_assessment",
                "priority": "low",
                "topic": topic["display_topic"],
                "canonical_topic": topic["canonical_topic"],
                "title": f"Làm bài kiểm tra đánh giá cho {topic['display_topic']}",
                "reason": (
                    f"Bạn đã có {topic['engagement']['study_activities_count']} hoạt động học tập "
                    f"nhưng mới kiểm tra {topic['assessment']['questions_graded']}/3 câu tối thiểu."
                ),
                "suggested_action": "take_exam_quiz",
            }
        )

    return recommendations[:8]


def get_personal_dashboard(engine: Engine, *, user_id: UUID) -> dict[str, Any]:
    """Aggregate real account learning data for the Personal Dashboard (0 LLM calls)."""
    progress = get_learning_progress(engine, user_id=user_id, recent_limit=10)
    quiz_history = list_quiz_attempt_history(engine, user_id=user_id, limit=10, offset=0)
    roadmaps_page = list_roadmaps(engine, user_id=user_id, limit=10, offset=0)
    conversations_page = list_conversations(engine, user_id=user_id, limit=10, offset=0)
    tutor_page = list_tutor_interactions(engine, user_id=user_id, limit=10, offset=0)

    roadmaps = roadmaps_page["items"]
    recommendations = build_rule_based_recommendations(progress=progress, roadmaps=roadmaps)

    is_empty = (
        progress["summary"]["tracked_topics_count"] == 0
        and quiz_history["total"] == 0
        and roadmaps_page["total"] == 0
        and conversations_page["total"] == 0
        and tutor_page["total"] == 0
    )

    return {
        "is_empty": is_empty,
        "overview": {
            **progress["summary"],
            "saved_roadmaps_count": roadmaps_page["total"],
            "conversations_count": conversations_page["total"],
            "tutor_interactions_count": tutor_page["total"],
        },
        "metric_definitions": progress["metric_definitions"],
        "recent_quiz_attempts": quiz_history["items"],
        "weak_topics": progress["weak_topics"],
        "topic_progress": progress["topics"],
        "saved_roadmaps": roadmaps,
        "recent_conversations": conversations_page["items"],
        "recent_tutor_interactions": tutor_page["items"],
        "recent_activities": progress["recent_activities"],
        "recommendations": recommendations,
        "coding_practice_integration": {
            "status": "blocked_pending_state_6_5",
            "message": "Tiến độ Coding Practice & Judge sẽ được tích hợp sau khi State 6.4/6.5 bàn giao.",
        },
    }


def cleanup_account_external_data(
    *,
    user_id: UUID,
    qdrant_client: Any | None,
    collection: str | None,
    runtime_root: Path | None,
) -> dict[str, Any]:
    """Explicit cleanup for non-PostgreSQL account data (Qdrant points + physical upload files).

    SQL `ON DELETE CASCADE` deletes PostgreSQL `learning_*` rows when `auth_users` is deleted,
    but does NOT delete Qdrant vectors, BM25/Concept caches, or physical files on disk.
    This helper must be invoked alongside account deletion to ensure complete lifecycle cleanup.
    """
    ws_id = account_workspace_id(user_id)
    qdrant_deleted = False
    files_deleted = False

    if qdrant_client is not None and collection:
        from qdrant_client import models
        from app.retrieval.indexing import scope_filter

        if qdrant_client.collection_exists(collection):
            qdrant_client.delete(
                collection_name=collection,
                points_selector=models.FilterSelector(filter=scope_filter(ACCOUNT_CORPUS, ws_id)),
                wait=True,
            )
            qdrant_deleted = True

    if runtime_root is not None:
        acct_root = account_upload_dir(runtime_root, ws_id).parent
        if acct_root.exists() and acct_root.is_dir():
            shutil.rmtree(acct_root)
            files_deleted = True

    return {
        "workspace_id": ws_id,
        "corpus_id": ACCOUNT_CORPUS,
        "qdrant_deleted": qdrant_deleted,
        "files_deleted": files_deleted,
    }
