# dsa_ai_agent/backend/app/main.py
from contextlib import asynccontextmanager
from dataclasses import replace
import asyncio
import os
import logging
from pathlib import Path
from fastapi import FastAPI
from app.core.config import settings
from app.api.routes import health, chat, executions, practice, quiz, revision, study_topics, upload, documents, sessions
from app.api.middleware.observability import ObservabilityMiddleware
from app.auth.application import auth_lifespan, install_auth
from app.auth.config import AuthSettings
from app.practice.database import practice_lifespan
from app.practice.execution_api_database import execution_lifespan
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid_search import RetrievalEngine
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
    explicit = os.getenv("RETRIEVAL_CONFIG_PATH", "").strip()
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"RETRIEVAL_CONFIG_PATH does not exist: {path}")
    else:
        config_dir = Path(__file__).resolve().parents[2] / "configs"
        path = next((candidate for candidate in
                     (config_dir / "retrieval.mvp.yaml", config_dir / "retrieval.example.yaml")
                     if candidate.is_file()), None)
    if path is None:
        logger.warning("Retrieval YAML not found; using environment/defaults")
        config = RetrievalConfig.from_env()
    else:
        logger.info("Loading retrieval config from: %s", path)
        config = RetrievalConfig.from_yaml(path)
    overrides = {}
    if os.getenv("QDRANT_MODE"):
        overrides["qdrant_mode"] = os.environ["QDRANT_MODE"]
    if os.getenv("QDRANT_URL"):
        overrides["qdrant_url"] = os.environ["QDRANT_URL"]
    if overrides:
        config = replace(config, **overrides)
    if config.qdrant_mode == "server" and not config.qdrant_url:
        raise ValueError("QDRANT_URL must be set when QDRANT_MODE=server")
    return config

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
    warmup_task = None
    try:
        app.state.retrieval_engine = RetrievalEngine(config=retrieval_config)
        logger.info("Retrieval Engine singleton initialized successfully.")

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

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API Server",
        "docs_url": "/docs"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=True)
