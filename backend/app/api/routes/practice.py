import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.auth.dependencies import require_role
from app.auth.errors import auth_error
from app.auth.models import Role
from app.auth.schemas import ErrorResponse
from app.practice.catalog import CatalogService
from app.practice.database import is_practice_reader
from app.practice.schemas import ProblemDetail, ProblemListQuery, ProblemPage, TopicSummary


logger = logging.getLogger("app.practice.api")


def _unavailable() -> HTTPException:
    return auth_error(503, "practice_unavailable", "Practice catalog is unavailable.")


def _error_response(error: HTTPException) -> JSONResponse:
    return JSONResponse({"detail": error.detail}, status_code=error.status_code, headers=error.headers)


class PracticeRoute(APIRoute):
    def get_route_handler(self):
        route = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                response = await route(request)
            except RequestValidationError:
                response = _error_response(auth_error(422, "invalid_input", "Practice request is invalid."))
            except HTTPException as error:
                response = _error_response(error)
            except (SQLAlchemyError, ResponseValidationError, ValidationError) as error:
                logger.warning("practice_catalog_error type=%s", type(error).__name__)
                response = _error_response(_unavailable())
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return handle


def get_catalog(request: Request) -> Iterator[CatalogService]:
    engine = getattr(request.app.state, "practice_engine", None)
    if engine is None:
        raise _unavailable()
    with Session(engine) as session:
        if not is_practice_reader(session):
            logger.warning("practice_database_role_rejected")
            raise _unavailable()
        yield CatalogService(session)


Catalog = Annotated[CatalogService, Depends(get_catalog)]
router = APIRouter(
    prefix="/api/practice",
    tags=["Coding Practice"],
    dependencies=[Depends(require_role(Role.USER, Role.ADMIN))],
    route_class=PracticeRoute,
    responses={
        401: {"model": ErrorResponse, "description": "Missing or invalid account access JWT"},
        403: {"model": ErrorResponse, "description": "Account role lacks permission"},
        503: {"model": ErrorResponse, "description": "Practice database or account authentication unavailable"},
    },
)


@router.get(
    "/problems", response_model=ProblemPage,
    responses={422: {"model": ErrorResponse, "description": "Invalid query parameters"}},
)
def list_problems(query: Annotated[ProblemListQuery, Query()], catalog: Catalog) -> ProblemPage:
    """Browse published problems using combined filters and one-based pages."""
    return catalog.list_problems(query)


@router.get(
    "/problems/{slug}", response_model=ProblemDetail,
    responses={404: {"model": ErrorResponse, "description": "Problem is missing or unavailable"}},
)
def get_problem(slug: str, catalog: Catalog) -> ProblemDetail:
    """Read a published statement, starter code, and public examples."""
    detail = catalog.get_problem_by_slug(slug)
    if detail is None:
        raise auth_error(404, "problem_not_found", "Practice problem was not found.")
    return detail


@router.get("/topics", response_model=list[TopicSummary])
def list_topics(catalog: Catalog) -> list[TopicSummary]:
    """List topics in slug order with counts of available problems."""
    return catalog.list_topics()
