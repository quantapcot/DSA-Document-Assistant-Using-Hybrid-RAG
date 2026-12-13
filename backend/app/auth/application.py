"""Wire account routes into FastAPI and manage the PostgreSQL pool."""
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.auth import router

from .config import AuthSettings
from .database import auth_engine, check_schema
from .service import AuthService

logger = logging.getLogger("app.auth")


def install_auth(app: FastAPI, settings: AuthSettings) -> None:
    app.state.auth_settings = settings
    app.include_router(router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization", "Content-Type", "X-CSRF-Protection",
            "X-Study-Session-Token", "X-Workspace-Id", "X-Corpus-Id", "X-Workspace-Scope", "Idempotency-Key",
        ],
        expose_headers=["Retry-After", "Location"],
    )


@asynccontextmanager
async def auth_lifespan(app: FastAPI):
    settings: AuthSettings = app.state.auth_settings
    settings.validate_runtime()
    if not settings.enabled:
        yield
        return
    try:
        engine = auth_engine(settings.AUTH_DATABASE_URL.get_secret_value())
    except (SQLAlchemyError, ValueError):
        raise RuntimeError("Invalid authentication database configuration") from None
    try:
        try:
            await run_in_threadpool(check_schema, engine)
        except SQLAlchemyError:
            raise RuntimeError("Authentication database is unavailable") from None
        app.state.auth_service = await run_in_threadpool(AuthService, settings, engine)
        yield
    finally:
        app.state.auth_service = None
        engine.dispose()


def create_auth_app(settings: AuthSettings | None = None) -> FastAPI:
    """Run the same Auth service without starting retrieval, for tests and local development."""
    app = FastAPI(title="DSA Account API", lifespan=auth_lifespan)
    install_auth(app, settings or AuthSettings())
    return app
