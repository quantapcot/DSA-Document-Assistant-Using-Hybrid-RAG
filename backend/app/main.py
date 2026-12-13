# dsa_ai_agent/backend/app/main.py
from contextlib import asynccontextmanager
from dataclasses import replace
import asyncio
import os
import logging
from pathlib import Path
from fastapi import FastAPI
from app.core.config import settings
from app.api.routes import health, chat, executions, learning, practice, quiz, revision, study_topics, tutor, upload, documents, sessions
from app.api.middleware.observability import ObservabilityMiddleware
from app.auth.application import auth_lifespan, install_auth
from app.auth.config import AuthSettings
from app.practice.database import practice_lifespan
from app.practice.execution_api_database import execution_lifespan
from app.retrieval.config import RetrievalConfig, load_retrieval_config as _shared_load_retrieval_config
from app.retrieval.hybrid_search import RetrievalEngine
from app.tutor.rag_adapter import build_runtime_tutor_rag_adapter
from app.orchestration.study_sessions import SessionRegistry

logger = logging.getLogger("app.main")


async def _sweep_sessions(app, stopping):
    while not stopping.is_set():
        try:
            await asyncio.to_thread(app.state.study_sessions.cleanup, app.state.retrieval_engine)
        except Exception as exc:
            logger.warning("Session sweep failed error=%s", type(exc).__name__)
        try:
            await asyncio.wait_for(stopping.wait(), timeout=settings.SESSION_CLEANUP_SECONDS)
        except TimeoutError:
            continue


def load_retrieval_config() -> RetrievalConfig:
    """Honor a mounted config file and Docker Qdrant environment overrides."""
    return _shared_load_retrieval_config(config_dir=Path(__file__).resolve().parents[2] / "configs")

def _warmup_models(retrieval_config: RetrievalConfig) -> None:
    """Preload embedding and reranker weights in a background thread."""
    try:
        from app.retrieval.embeddings import _get_model as get_emb_model
        get_emb_model(retrieval_config.embedding_model, retrieval_config.embedding_device)

        if retrieval_config.reranker_model:
            from app.retrieval.reranker import _get_model as get_rerank_model
            get_rerank_model(
                retrieval_config.reranker_model,
                retrieval_config.reranker_device,
                retrieval_config.reranker_max_length,
            )
        logger.info("Models preloaded (warmup) successfully.")
    except Exception as warm_exc:
        logger.warning("Model warmup notice: %s", warm_exc)


@asynccontextmanager
async def study_lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    # Khởi tạo RetrievalEngine Singleton một lần duy nhất khi ứng dụng khởi động
    logger.info("Initializing Retrieval Engine Singleton...")
    retrieval_config = load_retrieval_config()

    app.state.retrieval_config = retrieval_config
    app.state.tutor_rag_adapter = None
    warmup_task = None
    try:
        app.state.retrieval_engine = RetrievalEngine(config=retrieval_config)
        logger.info("Retrieval Engine singleton initialized successfully.")

        if settings.TUTOR_RAG_ENABLED:
            try:
                app.state.tutor_rag_adapter = build_runtime_tutor_rag_adapter(
                    app.state.retrieval_engine,
                    manifest_path=settings.TUTOR_SYSTEM_MANIFEST_PATH,
                    enabled=True,
                )
                logger.info("Tutor HybridRAGAdapter activated (approved System KB verified).")
            except Exception as rag_exc:
                logger.warning("Tutor HybridRAGAdapter kept disabled (fail-closed): %s", rag_exc)
                app.state.tutor_rag_adapter = None

        # Warmup models ở nền để server mở cổng và trả /ready ngay mà không bị
        # Docker healthcheck timeout khi tải weights lần đầu (~2.7 GB).
        warmup_task = asyncio.create_task(asyncio.to_thread(_warmup_models, retrieval_config))

    except Exception as exc:
        logger.error(f"Failed to initialize RetrievalEngine at startup: {exc}")
        app.state.retrieval_engine = None

    stopping = asyncio.Event()
    sweeper = (asyncio.create_task(_sweep_sessions(app, stopping))
               if app.state.retrieval_engine is not None else None)
    try:
        yield
    finally:
        stopping.set()
        if warmup_task is not None and not warmup_task.done():
            warmup_task.cancel()
        if sweeper is not None:
            await sweeper
        if app.state.retrieval_engine is not None:
            app.state.retrieval_engine.client.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with (
        auth_lifespan(app),
        practice_lifespan(app, settings.PRACTICE_API_DATABASE_URL),
        execution_lifespan(app, settings.PRACTICE_EXECUTION_API_DATABASE_URL,
                           enabled=settings.PRACTICE_EXECUTION_ENABLED,
                           worker_role=settings.PRACTICE_EXECUTION_WORKER_ROLE),
        study_lifespan(app),
    ):
        auth_service = getattr(app.state, "auth_service", None)
        auth_sessions = getattr(auth_service, "sessions", None)
        db_engine = getattr(auth_sessions, "kw", {}).get("bind")
        if db_engine is not None:
            try:
                from app.learning.schema import learning_schema_status
                # C67: Runtime role performs read-only readiness check only (never executes DDL at startup).
                status = await asyncio.to_thread(learning_schema_status, db_engine)
                app.state.learning_schema_status = status
                if status["ready"]:
                    logger.info("Learning schema verified ready (version=%s).", status["current_version"])
                else:
                    logger.warning(
                        "Learning schema not ready (current=%s, expected=%s, missing=%s). "
                        "Run `python -m app.learning.schema upgrade` under the migration role.",
                        status["current_version"],
                        status["expected_version"],
                        status["missing_tables"],
                    )
            except Exception as exc:
                app.state.learning_schema_status = {"ready": False, "error": type(exc).__name__}
                logger.warning("Learning schema readiness check notice: %s", type(exc).__name__)
        yield



app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API Server cho Trợ lý Học tập môn DSA (Track C)",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.study_sessions = SessionRegistry(settings.SESSION_RUNTIME_DIR, settings.SESSION_TTL_SECONDS)

install_auth(app, AuthSettings())
executions.install_access_filter()

# Tích hợp Observability Middleware
app.add_middleware(ObservabilityMiddleware)

# Đăng ký các Routers
app.include_router(health.router)
app.include_router(chat.router)
app.include_router(quiz.router)
app.include_router(revision.router)
app.include_router(study_topics.router)
app.include_router(upload.router)
app.include_router(documents.router)
app.include_router(sessions.router)
app.include_router(practice.router)
app.include_router(executions.router)
app.include_router(tutor.router)
app.include_router(learning.router)

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API Server",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=True)
