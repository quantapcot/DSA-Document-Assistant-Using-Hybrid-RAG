"""State 6.7.1 & 6.7.2: Account-scoped Learning Workspace & Server-Side Quiz Grading API."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth.dependencies import get_current_user
from app.auth.service import Principal
from app.generation.quiz_generator import generate_quiz
from app.learning.quiz_grading import (
    QuizAttemptForbiddenError,
    QuizAttemptNotFoundError,
    QuizValidationError,
    create_quiz_attempt,
    get_quiz_attempt,
    submit_quiz_attempt,
)
from app.learning.workspaces import ACCOUNT_CORPUS, account_workspace_id, ensure_account_workspace
from app.orchestration.request_flow import (
    resolve_quiz_concepts,
    retrieve_for_quiz,
    run_in_threadpool,
    study_request_budget,
)
from app.schemas.contracts import Citation, QuizRequest

router = APIRouter(tags=["Learning Integration"])


class AccountWorkspaceResponse(BaseModel):
    workspace_id: str
    corpus_id: str
    user_id: str
    persistent: bool = True
    created_at: datetime | None = None


class CreateQuizAttemptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    topic: str = Field(min_length=1, max_length=150)
    num_questions: int = Field(default=5, ge=1, le=20)
    mode: Literal["exam", "practice"] = "exam"
    workspace_id: str | None = None
    corpus_id: str | None = None


class QuizAnswerSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_index: int = Field(ge=0)
    selected_index: int | None = None


class SubmitQuizAttemptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[QuizAnswerSubmission] = Field(default_factory=list)


class QuizAttemptQuestionView(BaseModel):
    question_index: int
    topic: str
    question: str
    options: list[str]
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    correct_index: int | None = None
    explanation: str | None = None
    selected_index: int | None = None
    is_correct: bool | None = None


class QuizAttemptResponse(BaseModel):
    attempt_id: str | None = None
    workspace_id: str
    topic: str
    mode: Literal["exam", "practice"]
    status: Literal["created", "submitted", "empty"]
    generation_status: str = "answered"
    message: str | None = None
    requested_count: int
    generated_count: int
    answered_count: int = 0
    correct_count: int = 0
    score_percent: float | None = None
    created_at: datetime | None = None
    submitted_at: datetime | None = None
    idempotent_replay: bool = False
    questions: list[QuizAttemptQuestionView] = Field(default_factory=list)


def _get_db_engine(request: Request):
    service = getattr(request.app.state, "auth_service", None)
    if service is None:
        return None
    engine = getattr(service, "engine", None)
    if engine is not None:
        return engine
    sessions = getattr(service, "sessions", None)
    return getattr(sessions, "kw", {}).get("bind")


def _require_db_engine(request: Request):
    engine = _get_db_engine(request)
    if engine is None:
        raise HTTPException(503, "Cơ sở dữ liệu học tập hiện chưa sẵn sàng.")
    return engine


@router.get("/api/learning/workspace", response_model=AccountWorkspaceResponse)
def get_account_workspace(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    """Return (and lazily provision) the authenticated user's persistent study workspace (State 6.7.1)."""
    engine = _get_db_engine(request)
    if engine is not None:
        record = ensure_account_workspace(engine, principal.user.id)
        return AccountWorkspaceResponse(
            workspace_id=record.workspace_id,
            corpus_id=record.corpus_id,
            user_id=str(record.user_id),
            persistent=True,
            created_at=record.created_at,
        )
    return AccountWorkspaceResponse(
        workspace_id=account_workspace_id(principal.user.id),
        corpus_id=ACCOUNT_CORPUS,
        user_id=str(principal.user.id),
        persistent=True,
        created_at=None,
    )


@router.post("/api/quiz/attempts", response_model=QuizAttemptResponse)
async def create_quiz_attempt_endpoint(
    body: CreateQuizAttemptRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    """Generate and persist a server-graded quiz attempt in the user's account workspace (State 6.7.2)."""
    engine = _require_db_engine(request)
    actual_ws = account_workspace_id(principal.user.id)
    if body.workspace_id is not None and body.workspace_id != actual_ws:
        raise HTTPException(403, "Không được phép tạo quiz trong không gian của tài khoản khác.")
    if body.corpus_id is not None and body.corpus_id != ACCOUNT_CORPUS:
        raise HTTPException(403, "Corpus không hợp lệ cho không gian học tập tài khoản.")

    await run_in_threadpool(ensure_account_workspace, engine, principal.user.id)

    scoped_req = QuizRequest(
        topic=body.topic,
        num_questions=body.num_questions,
        workspace_id=actual_ws,
        corpus_id=ACCOUNT_CORPUS,
    )
    async with study_request_budget("quiz"):
        topic, evidence, empty = await retrieve_for_quiz(scoped_req, request)
        concept_names = await resolve_quiz_concepts(scoped_req, request) if evidence and not empty else []
        quiz = await run_in_threadpool(
            generate_quiz,
            topic,
            evidence,
            num_questions=body.num_questions,
            workspace_empty=empty,
            concept_names=concept_names or None,
        )

    if not quiz.questions:
        return QuizAttemptResponse(
            attempt_id=None,
            workspace_id=actual_ws,
            topic=topic,
            mode=body.mode,
            status="empty",
            generation_status=quiz.generation_error or quiz.generation_mode or "abstained",
            message=quiz.answer or None,
            requested_count=body.num_questions,
            generated_count=0,
            questions=[],
        )

    payload = await run_in_threadpool(
        create_quiz_attempt,
        engine,
        user_id=principal.user.id,
        workspace_id=actual_ws,
        topic=topic,
        quiz=quiz,
        mode=body.mode,
    )
    payload["generation_status"] = quiz.generation_mode or "answered"
    payload["message"] = quiz.answer or None
    return QuizAttemptResponse(**payload)


@router.get("/api/quiz/attempts/{attempt_id}", response_model=QuizAttemptResponse)
async def get_quiz_attempt_endpoint(
    attempt_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    """Retrieve a persisted quiz attempt owned by the authenticated user."""
    engine = _require_db_engine(request)
    try:
        payload = await run_in_threadpool(
            get_quiz_attempt,
            engine,
            user_id=principal.user.id,
            attempt_id=attempt_id,
        )
    except QuizAttemptNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except QuizAttemptForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    return QuizAttemptResponse(**payload)


@router.post("/api/quiz/attempts/{attempt_id}/submit", response_model=QuizAttemptResponse)
async def submit_quiz_attempt_endpoint(
    attempt_id: UUID,
    body: SubmitQuizAttemptRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    """Deterministically grade a quiz attempt on the server (0 LLM calls, idempotent)."""
    engine = _require_db_engine(request)
    submitted = [a.model_dump() for a in body.answers]
    try:
        payload = await run_in_threadpool(
            submit_quiz_attempt,
            engine,
            user_id=principal.user.id,
            attempt_id=attempt_id,
            submitted_answers=submitted,
        )
    except QuizAttemptNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except QuizAttemptForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    except QuizValidationError as exc:
        raise HTTPException(422, str(exc)) from None
    return QuizAttemptResponse(**payload)
