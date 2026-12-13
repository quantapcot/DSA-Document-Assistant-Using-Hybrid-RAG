"""Account-authenticated admission, polling, and per-problem submission history."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
import logging
import re
from struct import pack, unpack
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from starlette.exceptions import HTTPException

from app.auth.dependencies import require_role
from app.auth.errors import auth_error
from app.auth.models import Role
from app.auth.schemas import ErrorResponse
from app.auth.service import Principal
from app.practice.execution_api_database import ExecutionAPI, ExecutionUnavailable
from app.practice.execution_http_schemas import (
    MAX_REQUEST_BYTES, ExecutionAccepted, ExecutionCapabilities, ExecutionInput, ExecutionKind,
    ExecutionResult, ExecutionSummary, HistoryQuery, PublicCaseResult, SubmissionHistory,
)
from app.practice.schemas import SupportedLanguage

log = logging.getLogger(__name__)
_BASE_PATH = "/api/practice"
_OWNER = Annotated[Principal, Depends(require_role(Role.USER, Role.ADMIN))]
_IDEMPOTENCY = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=256)]
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

_VERDICTS = {
    "AC": "accepted", "WA": "wrong_answer", "CE": "compilation_error", "RE": "runtime_error",
    "TLE": "time_limit_exceeded", "MLE": "memory_limit_exceeded", "OLE": "output_limit_exceeded",
    "RESOURCE_LIMIT": "resource_limit_exceeded", "INTERNAL_ERROR": "internal_error",
}
_QUEUE_ERRORS = {
    "invalid_request": (422, "invalid_input", "Execution request is invalid."),
    "version_unavailable": (409, "version_unavailable", "This problem version or language is no longer offered."),
    "account_busy": (409, "account_busy", "This account already has an active execution."),
    "idempotency_conflict": (409, "idempotency_conflict", "This idempotency key was used for a different request."),
    "queue_full": (429, "queue_full", "The execution queue is full."),
    "rate_limited": (429, "rate_limited", "Too many new execution requests."),
}


def _invalid_input():
    return auth_error(422, "invalid_input", "Execution request is invalid.")


def _body_too_large():
    return auth_error(413, "request_too_large", "Execution request is too large.")


def _unavailable():
    return auth_error(503, "execution_unavailable", "Execution is unavailable.")


def _database_error(error: SQLAlchemyError):
    if isinstance(error, DBAPIError) and getattr(error.orig, "sqlstate", None) == "P0001":
        reason = getattr(getattr(error.orig, "diag", None), "message_primary", None)
        if reason in _QUEUE_ERRORS:
            return auth_error(*_QUEUE_ERRORS[reason])
    log.warning("Execution API database operation failed type=%s", type(error).__name__)
    return _unavailable()


class ExecutionRoute(APIRoute):
    def get_route_handler(self):
        route = super().get_route_handler()

        async def handle(request: Request) -> Response:
            size = 0

            async def receive():
                nonlocal size
                message = await request.receive()
                size += len(message.get("body", b""))
                if size > MAX_REQUEST_BYTES:
                    raise _body_too_large()
                return message

            error = None
            try:
                if request.method == "POST":
                    if request.query_params:
                        raise _invalid_input()
                    lengths = request.headers.getlist("Content-Length")
                    if lengths:
                        if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0]):
                            raise _invalid_input()
                        if int(lengths[0]) > MAX_REQUEST_BYTES:
                            raise _body_too_large()
                    response = await route(Request(request.scope, receive=receive))
                else:
                    response = await route(request)
            except RequestValidationError:
                error = _invalid_input()
            except HTTPException as exc:
                error = exc if isinstance(exc.detail, dict) else _invalid_input()
            except SQLAlchemyError as exc:
                error = _database_error(exc)
            except (ExecutionUnavailable, ResponseValidationError, ValidationError, KeyError):
                error = _unavailable()
            if error is not None:
                response = JSONResponse({"detail": error.detail}, status_code=error.status_code,
                                        headers=error.headers)
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return handle


def _api(request: Request) -> ExecutionAPI:
    return getattr(request.app.state, "execution_api", None) or ExecutionAPI(False, None)


def _store(request: Request):
    store = _api(request).store
    if store is None:
        raise _unavailable()
    return store


def _summary(row):
    return dict(id=row["id"], status=row["state"], language=row["language"], acceptedAt=row["accepted_at"],
                verdict=_VERDICTS[row["verdict"]] if row["verdict"] else None,
                runtimeMs=row["runtime_ms"], memoryKiB=row["memory_kib"])


def _encode_cursor(row):
    delta = row["accepted_at"] - _EPOCH
    micros = (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
    return urlsafe_b64encode(pack(">q", micros) + row["id"].bytes).decode("ascii")


def _decode_cursor(cursor):
    if cursor is None:
        return None
    try:
        raw = urlsafe_b64decode(cursor)
        micros, job_id = unpack(">q16s", raw)
        return _EPOCH + timedelta(microseconds=micros), UUID(bytes=job_id)
    except (ValueError, OverflowError):
        raise _invalid_input() from None


def _create(
    kind: ExecutionKind, request: Request, response: Response, body: ExecutionInput, owner: Principal, key: str,
):
    # Prevent duplicate/coalesced headers and preserve the accepted key byte-for-byte.
    if len(request.headers.getlist("Idempotency-Key")) != 1 or "," in key or not re.fullmatch(r"[!-~]{1,256}", key):
        raise _invalid_input()
    api = _api(request)
    if not api.enabled or api.store is None:
        raise _unavailable()
    row = api.store.create(owner.identity.user_id, body.problemId, body.problemVersionId,
                           body.language, kind, body.sourceCode.get_secret_value(), key)
    if row is None:
        raise _unavailable()
    response.headers["Location"] = f"{_BASE_PATH}/executions/{row['id']}"
    return ExecutionAccepted(id=row["id"], status=row["state"])


def _errors(*codes):
    return {code: {"model": ErrorResponse} for code in codes}


class ExecutionAccessFilter(logging.Filter):
    """Keep execution IDs and untrusted query strings out of Uvicorn access logs."""

    def filter(self, record):
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2].partition("?")[0].rstrip("/")
            if path.startswith(f"{_BASE_PATH}/executions/"):
                path = f"{_BASE_PATH}/executions/{{id}}"
                record.args = (*args[:2], path, *args[3:])
            elif path in {f"{_BASE_PATH}/{name}" for name in ("run", "submit", "submissions", "execution-capabilities")}:
                record.args = (*args[:2], path, *args[3:])
        return True


def install_access_filter():
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, ExecutionAccessFilter) for item in access.filters):
        access.addFilter(ExecutionAccessFilter())


router = APIRouter(prefix=_BASE_PATH, tags=["Coding Practice Execution"], route_class=ExecutionRoute,
                   responses=_errors(401, 403, 422, 503))


@router.get("/execution-capabilities", response_model=ExecutionCapabilities)
def capabilities(request: Request, owner: _OWNER):
    api = _api(request)
    ready = False
    if api.enabled and api.store is not None:
        try:
            ready = api.store.ready()
        except (ExecutionUnavailable, SQLAlchemyError):
            log.warning("Execution readiness unavailable")
    return ExecutionCapabilities(ready=ready, languages=tuple(SupportedLanguage))


@router.post("/run", response_model=ExecutionAccepted, status_code=202, responses=_errors(409, 413, 429))
def run(request: Request, response: Response, body: ExecutionInput, owner: _OWNER, key: _IDEMPOTENCY):
    return _create("run", request, response, body, owner, key)


@router.post("/submit", response_model=ExecutionAccepted, status_code=202, responses=_errors(409, 413, 429))
def submit(request: Request, response: Response, body: ExecutionInput, owner: _OWNER, key: _IDEMPOTENCY):
    return _create("submit", request, response, body, owner, key)


@router.get("/executions/{execution_id}", response_model=ExecutionResult, responses=_errors(404))
def execution(request: Request, execution_id: UUID, owner: _OWNER):
    row = _store(request).read(owner.identity.user_id, execution_id)
    if row is None:
        raise auth_error(404, "execution_not_found", "Execution was not found.")
    public_cases = [PublicCaseResult(
        position=case["position"], verdict=_VERDICTS[case["verdict"]], stdout=case["output"],
        runtimeMs=case["runtime_ms"], memoryKiB=case["memory_kib"],
    ) for case in row["examples"]]
    return ExecutionResult(**_summary(row), kind=row["kind"], problemId=row["problem_id"],
                           problemVersionId=row["version_id"], publicTestcases=public_cases)


@router.get("/submissions", response_model=SubmissionHistory)
def history(request: Request, query: Annotated[HistoryQuery, Query()], owner: _OWNER):
    rows = _store(request).history(owner.identity.user_id, query.problemId, _decode_cursor(query.cursor),
                                   query.pageSize + 1)
    page = rows[:query.pageSize]
    return SubmissionHistory(
        items=[ExecutionSummary(**_summary(row)) for row in page],
        nextCursor=_encode_cursor(page[-1]) if len(rows) > len(page) else None,
    )
