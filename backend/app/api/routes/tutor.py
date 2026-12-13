"""FastAPI router for State 6.6.1 AI Code Tutor Foundation."""
from __future__ import annotations

import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.routes.practice import Catalog
from app.auth.dependencies import require_role
from app.auth.errors import auth_error
from app.auth.models import Role
from app.auth.schemas import ErrorResponse
from app.auth.service import Principal
from app.core.config import settings
from app.tutor.context_builder import JudgeResultProvider
from app.tutor.judge_adapter import ExecutionStoreJudgeAdapter
from app.tutor.llm_gateway import GroqTutorGateway, TutorLLMProvider
from app.tutor.quota import PostgresTutorRateLimiter, TutorRateLimiterProtocol
from app.tutor.rag_adapter import HybridRAGAdapter
from app.tutor.schemas import (
    MAX_HTTP_BODY_BYTES,
    TutorAssistRequest,
    TutorAssistResponse,
    TutorModesResponse,
    get_mode_registry,
)
from app.tutor.service import TutorService

logger = logging.getLogger("app.tutor.api")


def _error_response(error: HTTPException) -> JSONResponse:
    return JSONResponse(
        {"detail": error.detail},
        status_code=error.status_code,
        headers=error.headers,
    )


def _is_source_code_too_large(exc: RequestValidationError) -> bool:
    for err in exc.errors():
        msg = str(err.get("msg", ""))
        if "source_code_too_large" in msg:
            return True
    return False


class TutorRoute(APIRoute):
    """Route handler enforcing pre-parse HTTP body limit, ErrorResponse, and no-store cache."""

    def get_route_handler(self):
        route = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                if request.method in {"POST", "PUT", "PATCH"}:
                    content_length = request.headers.get("content-length")
                    if content_length is not None:
                        try:
                            if int(content_length) > MAX_HTTP_BODY_BYTES:
                                raise auth_error(
                                    413,
                                    "payload_too_large",
                                    "Kích thước HTTP request vượt quá giới hạn 64 KiB cho phép.",
                                )
                        except ValueError:
                            raise auth_error(400, "invalid_content_length", "Invalid Content-Length header.") from None

                    chunks: list[bytes] = []
                    total_bytes = 0
                    async for chunk in request.stream():
                        total_bytes += len(chunk)
                        if total_bytes > MAX_HTTP_BODY_BYTES:
                            raise auth_error(
                                413,
                                "payload_too_large",
                                "Kích thước HTTP request vượt quá giới hạn 64 KiB cho phép.",
                            )
                        chunks.append(chunk)
                    request._body = b"".join(chunks)

                response = await route(request)
            except RequestValidationError as exc:
                if _is_source_code_too_large(exc):
                    response = _error_response(
                        auth_error(
                            413,
                            "payload_too_large",
                            "Mã nguồn vượt quá giới hạn 32 KiB (UTF-8) cho phép.",
                        )
                    )
                else:
                    response = _error_response(
                        auth_error(422, "invalid_input", "Tutor request is invalid.")
                    )
            except HTTPException as error:
                response = _error_response(error)
            except (SQLAlchemyError, ResponseValidationError, ValidationError) as error:
                logger.warning("tutor_route_error type=%s", type(error).__name__)
                response = _error_response(
                    auth_error(503, "tutor_unavailable", "AI Code Tutor is temporarily unavailable.")
                )
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return handle


def get_tutor_rate_limiter(request: Request) -> TutorRateLimiterProtocol:
    """Resolve the PostgreSQL-backed per-user Tutor rate limiter (fail-closed if unavailable)."""
    auth_service = getattr(request.app.state, "auth_service", None)
    if auth_service is None or getattr(auth_service, "sessions", None) is None:
        raise auth_error(
            503,
            "tutor_rate_limit_unavailable",
            "Tutor rate limiting service is temporarily unavailable.",
        )
    return PostgresTutorRateLimiter(
        auth_service.sessions,
        auth_service.access.key,
        requests_per_minute=settings.TUTOR_RATE_LIMIT_PER_MINUTE,
        requests_per_day=settings.TUTOR_RATE_LIMIT_PER_DAY,
    )


def get_tutor_llm_provider() -> TutorLLMProvider:
    return GroqTutorGateway()


def get_tutor_rag_adapter(request: Request) -> HybridRAGAdapter | None:
    """Return lifecycle HybridRAGAdapter only when TUTOR_RAG_ENABLED is active."""
    if not settings.TUTOR_RAG_ENABLED:
        return None
    adapter = getattr(request.app.state, "tutor_rag_adapter", None)
    if adapter is None or not getattr(adapter, "feature_enabled", False):
        return None
    return adapter


def get_tutor_judge_provider(request: Request) -> JudgeResultProvider | None:
    """Return least-privilege JudgeResultAdapter bound to State 6.5 ExecutionAPIStore when active (6.6.2B)."""
    execution_api = getattr(request.app.state, "execution_api", None)
    if execution_api is None or not getattr(execution_api, "enabled", False):
        return None
    store = getattr(execution_api, "store", None)
    if store is None:
        return None
    return ExecutionStoreJudgeAdapter(store)


TutorRateLimiterDep = Annotated[TutorRateLimiterProtocol, Depends(get_tutor_rate_limiter)]
TutorLLMProviderDep = Annotated[TutorLLMProvider, Depends(get_tutor_llm_provider)]
TutorRAGAdapterDep = Annotated[HybridRAGAdapter | None, Depends(get_tutor_rag_adapter)]
TutorJudgeProviderDep = Annotated[JudgeResultProvider | None, Depends(get_tutor_judge_provider)]
AuthorizedUser = Annotated[Principal, Depends(require_role(Role.USER, Role.ADMIN))]

router = APIRouter(
    prefix="/api/practice/tutor",
    tags=["AI Code Tutor"],
    route_class=TutorRoute,
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid account access JWT"},
        403: {"model": ErrorResponse, "description": "Account role lacks permission"},
        503: {"model": ErrorResponse, "description": "Tutor, Practice database, or Auth unavailable"},
    },
)


@router.get(
    "/modes",
    response_model=TutorModesResponse,
)
def list_tutor_modes(
    _principal: AuthorizedUser,
    rag_adapter: TutorRAGAdapterDep,
    judge_provider: TutorJudgeProviderDep,
) -> TutorModesResponse:
    """Return the AI Code Tutor mode registry, input limits, and integration status."""
    rag_active = rag_adapter is not None and rag_adapter.feature_enabled
    judge_active = judge_provider is not None
    return get_mode_registry(rag_active=rag_active, judge_active=judge_active)


@router.post(
    "/assist",
    response_model=TutorAssistResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Missing required input for selected Tutor mode"},
        404: {"model": ErrorResponse, "description": "Published problem, version, or execution not found"},
        409: {"model": ErrorResponse, "description": "Referenced execution has not completed yet"},
        413: {"model": ErrorResponse, "description": "Payload, source code, or token budget exceeded"},
        422: {"model": ErrorResponse, "description": "Invalid input or unavailable mode/dependency"},
        429: {"model": ErrorResponse, "description": "Per-user rate limit or provider quota exceeded"},
        504: {"model": ErrorResponse, "description": "Tutor request timed out"},
    },
)
async def assist_with_tutor(
    request: Request,
    payload: TutorAssistRequest,
    principal: AuthorizedUser,
    catalog: Catalog,
    rate_limiter: TutorRateLimiterDep,
    llm_provider: TutorLLMProviderDep,
    rag_adapter: TutorRAGAdapterDep,
    judge_provider: TutorJudgeProviderDep,
) -> TutorAssistResponse:
    """Run an on-demand AI Code Tutor turn (9/9 modes + State 6.6.2B verified Judge context)."""
    request_id = request.headers.get("X-Request-Id") or f"tutor_{uuid4().hex[:16]}"
    service = TutorService(
        catalog=catalog,
        rate_limiter=rate_limiter,
        llm_provider=llm_provider,
        judge_provider=judge_provider,
        rag_adapter=rag_adapter,
        request_timeout_seconds=settings.TUTOR_REQUEST_TIMEOUT,
        max_admission_tokens=settings.TUTOR_MAX_ADMISSION_TOKENS,
        max_completion_tokens=settings.TUTOR_MAX_COMPLETION_TOKENS,
    )
    return await run_in_threadpool(
        service.assist,
        user_id=principal.user.id,
        request=payload,
        request_id=request_id,
    )
