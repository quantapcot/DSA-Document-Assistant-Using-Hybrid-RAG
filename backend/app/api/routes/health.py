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
        "study_request_timeouts": {
            task: settings.request_timeout(task)
            for task in ("chat", "quiz", "revision")
        },
        "upload_timeout_seconds": int(settings.OCR_TIMEOUT_SECONDS) + 90,
    }


@router.get("/ready", tags=["System Health"])
async def readiness_check(request: Request):
    """Return 503 when any required backend dependency is unavailable.

    Required dependencies:
      - RetrievalEngine & Qdrant client
      - Auth DB connection (when auth_service is configured)
      - Learning schema `6c02` (when auth_service or learning_schema_status is active)
      - Tutor RAG adapter (only when TUTOR_RAG_ENABLED=true)
      - Execution API store (only when PRACTICE_EXECUTION_ENABLED=true)

    Disabled optional features (PRACTICE_EXECUTION_ENABLED=false, TUTOR_RAG_ENABLED=false)
    do NOT block Core Learning readiness.
    """
    engine = getattr(request.app.state, "retrieval_engine", None)
    if engine is None or getattr(engine, "client", None) is None:
        raise HTTPException(503, detail="retrieval_unavailable")
    try:
        await run_in_threadpool(engine.client.get_collections)
    except Exception as exc:
        logger.warning("Qdrant readiness failed: %s", type(exc).__name__)
        raise HTTPException(503, detail="qdrant_unavailable") from None

    auth = getattr(request.app.state, "auth_service", None)
    learning_status = getattr(request.app.state, "learning_schema_status", None)

    if auth is not None:
        try:
            await run_in_threadpool(auth.check_connection)
        except SQLAlchemyError as exc:
            logger.warning("Authentication readiness failed: %s", type(exc).__name__)
            raise HTTPException(503, detail="auth_unavailable") from None

        # Perform a live read-only Learning schema check when a DB engine is bound so
        # readiness never relies solely on a stale startup snapshot.
        auth_sessions = getattr(auth, "sessions", None)
        db_engine = getattr(auth_sessions, "kw", {}).get("bind")
        if db_engine is not None:
            try:
                from app.learning.schema import learning_schema_status as _check_learning
                learning_status = await run_in_threadpool(_check_learning, db_engine)
                request.app.state.learning_schema_status = learning_status
            except Exception as exc:
                logger.warning("Learning schema live readiness check failed: %s", type(exc).__name__)
                raise HTTPException(503, detail="learning_schema_unavailable") from None

    if isinstance(learning_status, dict) and not bool(learning_status.get("ready", False)):
        logger.warning(
            "Learning schema not ready (current=%s, expected=%s).",
            learning_status.get("current_version"),
            learning_status.get("expected_version"),
        )
        raise HTTPException(503, detail="learning_schema_unavailable")

    if settings.TUTOR_RAG_ENABLED and getattr(request.app.state, "tutor_rag_adapter", None) is None:
        raise HTTPException(503, detail="tutor_rag_unavailable")

    execution_api = getattr(request.app.state, "execution_api", None)
    if settings.PRACTICE_EXECUTION_ENABLED and (
        execution_api is None or not getattr(execution_api, "enabled", False)
    ):
        raise HTTPException(503, detail="execution_unavailable")

    config = getattr(engine, "config", None)
    payload = {
        "status": "ready",
        "retrieval": "ready",
        "qdrant": "ready",
        "auth": "ready" if auth is not None else "disabled",
        "reranker_configured": bool(getattr(config, "reranker_model", None)),
        "collection": getattr(config, "collection", None),
        "embedding_model": getattr(config, "embedding_model", None),
        "execution_enabled": bool(settings.PRACTICE_EXECUTION_ENABLED),
        "tutor_rag_enabled": bool(settings.TUTOR_RAG_ENABLED),
    }
    if isinstance(learning_status, dict):
        payload["learning_schema_ready"] = True
        payload["learning_schema_version"] = learning_status.get("current_version")
    return payload
