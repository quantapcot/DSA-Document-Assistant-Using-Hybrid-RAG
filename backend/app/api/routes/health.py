# dsa_ai_agent/backend/app/api/routes/health.py
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/health", tags=["System Health"])
async def health_check():
    """Endpoint kiểm tra trạng thái hoạt động của Server."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.ENV,
        "version": "1.0.0",
        "study_request_timeouts": {task: settings.request_timeout(task)
                                   for task in ("chat", "quiz", "revision")},
    }


@router.get("/ready", tags=["System Health"])
async def readiness_check(request: Request):
    """Return 503 when a configured backend dependency is unavailable."""
    engine = getattr(request.app.state, "retrieval_engine", None)
    if engine is None or getattr(engine, "client", None) is None:
        raise HTTPException(503, detail="retrieval_unavailable")
    try:
        await run_in_threadpool(engine.client.get_collections)
    except Exception as exc:
        logger.warning("Qdrant readiness failed: %s", type(exc).__name__)
        raise HTTPException(503, detail="qdrant_unavailable") from None
    auth = getattr(request.app.state, "auth_service", None)
    if auth is not None:
        try:
            await run_in_threadpool(auth.check_connection)
        except SQLAlchemyError as exc:
            logger.warning("Authentication readiness failed: %s", type(exc).__name__)
            raise HTTPException(503, detail="auth_unavailable") from None
    config = getattr(engine, "config", None)
    learning_status = getattr(request.app.state, "learning_schema_status", None)
    payload = {
        "status": "ready",
        "retrieval": "ready",
        "qdrant": "ready",
        "reranker_configured": bool(getattr(config, "reranker_model", None)),
        "collection": getattr(config, "collection", None),
        "embedding_model": getattr(config, "embedding_model", None),
    }
    if isinstance(learning_status, dict):
        payload["learning_schema_ready"] = bool(learning_status.get("ready", False))
        payload["learning_schema_version"] = learning_status.get("current_version")
        if not payload["learning_schema_ready"]:
            payload["status"] = "degraded_learning_schema"
    return payload
