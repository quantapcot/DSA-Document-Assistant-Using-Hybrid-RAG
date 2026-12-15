"""State 6.7.1 & 6.7.2: Account-scoped Learning Workspace & Server-Side Quiz Grading API."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.auth.dependencies import get_current_user
from app.auth.service import Principal
from app.core.config import settings
from app.generation.quiz_generator import (
    generate_quiz as _DEFAULT_GENERATE_QUIZ,
    generate_topic_quiz,
)
from app.generation.quiz_generator import generate_quiz
from app.learning.coding_progress import (
    aggregate_coding_practice_progress,
    unavailable_coding_progress,
)
from app.learning.dashboard import get_personal_dashboard
from app.learning.history import (
    HistoryForbiddenError,
    HistoryNotFoundError,
    append_chat_message,
    create_conversation,
    delete_conversation,
    delete_tutor_interaction,
    get_conversation,
    list_conversations,
    list_quiz_attempt_history,
    list_tutor_interactions,
    record_tutor_interaction,
    rename_conversation,
)
from app.learning.progress import get_learning_progress
from app.learning.quiz_grading import (
    QuizAttemptForbiddenError,
    QuizAttemptNotFoundError,
    QuizValidationError,
    create_quiz_attempt,
    get_quiz_attempt,
    list_recent_quiz_stems,
    submit_quiz_attempt,
)
from app.learning.roadmaps import (
    RoadmapForbiddenError,
    RoadmapNotFoundError,
    delete_roadmap,
    get_roadmap,
    list_roadmaps,
    save_roadmap,
    update_roadmap_item_completion,
)
from app.learning.schema import learning_schema_ready, learning_schema_status
from app.learning.workspaces import ACCOUNT_CORPUS, account_workspace_id, ensure_account_workspace
from app.orchestration.request_flow import (
    get_loaded_quiz_embedder,
    resolve_quiz_concepts,
    resolve_topic_for_quiz,
    retrieve_for_quiz,
    run_in_threadpool,
    study_request_budget,
)
from app.schemas.contracts import (
    MAX_QUIZ_QUESTIONS,
    QuizGenerationMode,
    QuizRequest,
    validate_quiz_topic_value,
)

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
    num_questions: int = Field(default=5, ge=1, le=MAX_QUIZ_QUESTIONS)
    mode: Literal["exam", "practice"] = "exam"
    quiz_generation_mode: QuizGenerationMode | None = None
    allow_out_of_scope: bool = False
    workspace_id: str | None = None
    corpus_id: str | None = None

    @field_validator("topic")
    @classmethod
    def single_topic(cls, value: str) -> str:
        return validate_quiz_topic_value(value)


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
    question_source: str | None = None
    question_type: str | None = None
    cognitive_level: str | None = None


class QuizAttemptResponse(BaseModel):
    attempt_id: str | None = None
    workspace_id: str
    topic: str
    mode: Literal["exam", "practice"]
    quiz_generation_mode: QuizGenerationMode = "topic_based"
    resolved_topic: str | None = None
    topic_scope_status: str | None = None
    warnings: list[str] = Field(default_factory=list)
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
    """Return (and lazily provision) the authenticated user's persistent study workspace (State 6.7.1, C64/C67)."""
    engine = _require_db_engine(request)
    if not learning_schema_ready(engine):
        raise HTTPException(
            503,
            "Lược đồ dữ liệu học tập chưa được khởi tạo. Vui lòng chạy migration học tập trước khi sử dụng.",
        )
    try:
        record = ensure_account_workspace(engine, principal.user.id)
    except Exception:
        raise HTTPException(503, "Không gian học tập tài khoản chưa sẵn sàng (lỗi khởi tạo cơ sở dữ liệu).") from None
    return AccountWorkspaceResponse(
        workspace_id=record.workspace_id,
        corpus_id=record.corpus_id,
        user_id=str(record.user_id),
        persistent=True,
        created_at=record.created_at,
    )


@router.get("/api/learning/schema-status")
def get_learning_schema_status(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    """Return learning schema readiness and version metadata (C64)."""
    engine = _require_db_engine(request)
    return learning_schema_status(engine)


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

    effective_gen_mode: QuizGenerationMode = (
        body.quiz_generation_mode
        or ("document_grounded" if generate_quiz is not _DEFAULT_GENERATE_QUIZ else settings.QUIZ_DEFAULT_GENERATION_MODE)  # type: ignore[assignment]
    )
    scoped_req = QuizRequest(
        topic=body.topic,
        num_questions=body.num_questions,
        workspace_id=actual_ws,
        corpus_id=ACCOUNT_CORPUS,
        quiz_generation_mode=effective_gen_mode,
        allow_out_of_scope=body.allow_out_of_scope,
    )
    async with study_request_budget("quiz"):
        if effective_gen_mode == "document_grounded":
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
        else:
            resolved = await resolve_topic_for_quiz(scoped_req, request)
            topic = resolved.canonical_topic
            recent_stems = await run_in_threadpool(
                list_recent_quiz_stems,
                engine,
                user_id=principal.user.id,
                workspace_id=actual_ws,
                topic=topic,
                limit=15,
            )
            embedder = get_loaded_quiz_embedder(request)
            quiz = await run_in_threadpool(
                generate_topic_quiz,
                topic,
                num_questions=body.num_questions,
                concept_names=resolved.concept_names or None,
                scope_status=resolved.scope_status,
                scope_warnings=resolved.warnings,
                available_topics=resolved.available_topics,
                recent_stems=recent_stems or None,
                embedder=embedder,
            )

    if not quiz.questions:
        return QuizAttemptResponse(
            attempt_id=None,
            workspace_id=actual_ws,
            topic=topic,
            mode=body.mode,
            quiz_generation_mode=effective_gen_mode,
            resolved_topic=quiz.resolved_topic or topic,
            topic_scope_status=quiz.topic_scope_status,
            warnings=list(quiz.warnings or ()),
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
    payload["quiz_generation_mode"] = effective_gen_mode
    payload["resolved_topic"] = quiz.resolved_topic or topic
    payload["topic_scope_status"] = quiz.topic_scope_status
    payload["warnings"] = list(quiz.warnings or ())
    # C62: In exam mode, never forward free-form LLM text in message before submission.
    if body.mode == "exam":
        payload["message"] = (
            f"Đã tạo {len(quiz.questions)}/{body.num_questions} câu hỏi."
            if len(quiz.questions) < body.num_questions
            else None
        )
    else:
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


# ==========================================
# STATE 6.7.3 — PERSISTENT LEARNING HISTORY
# ==========================================

class CreateConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)


class RenameConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)


class AppendChatMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=20000)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    generation_mode: str | None = Field(default=None, max_length=32)
    generation_error: str | None = Field(default=None, max_length=64)
    provenance: str | None = Field(default=None, max_length=64)
    topic_hint: str | None = Field(default=None, max_length=200)


class RecordTutorInteractionRequest(BaseModel):
    """Explicitly forbids raw source_code persistence (extra='forbid')."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    mode: str = Field(min_length=1, max_length=64)
    problem_slug: str | None = Field(default=None, max_length=120)
    question_summary: str | None = Field(default=None, max_length=300)
    response_summary: str | None = Field(default=None, max_length=1000)
    provenance: str = Field(default="ai_analysis", max_length=64)
    generation_status: str = Field(default="ok", max_length=32)
    topic_hint: str | None = Field(default=None, max_length=200)


class SaveRoadmapItemInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str | None = None
    item_key: str | None = None
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(default="")
    prerequisites: list[str] = Field(default_factory=list)
    key_knowledge: list[str] = Field(default_factory=list)


class SaveRoadmapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    topic: str = Field(min_length=1, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    items: list[SaveRoadmapItemInput] = Field(min_length=1, max_length=50)
    snapshot: dict[str, Any] = Field(default_factory=dict)


class ToggleRoadmapItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    completed: bool


def _active_account_filenames(request: Request, workspace_id: str) -> set[str] | None:
    """Resolve currently indexed filenames in the user's account workspace (best-effort)."""
    engine = getattr(request.app.state, "retrieval_engine", None)
    if engine is None:
        return None
    try:
        from app.retrieval.indexing import scope_filter

        client = engine.client
        collection = engine.config.collection
        if not client.collection_exists(collection):
            return set()
        filenames: set[str] = set()
        offset = None
        while True:
            pts, offset = client.scroll(
                collection_name=collection,
                scroll_filter=scope_filter(ACCOUNT_CORPUS, workspace_id),
                with_payload=["filename"],
                limit=256,
                offset=offset,
            )
            for pt in pts:
                fn = (pt.payload or {}).get("filename")
                if fn:
                    filenames.add(str(fn))
            if offset is None:
                break
        return filenames
    except Exception:
        return None


@router.get("/api/learning/conversations")
async def list_conversations_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    limit: int = 20,
    offset: int = 0,
):
    engine = _require_db_engine(request)
    return await run_in_threadpool(
        list_conversations, engine, user_id=principal.user.id, limit=limit, offset=offset
    )


@router.post("/api/learning/conversations")
async def create_conversation_endpoint(
    body: CreateConversationRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    ws_id = account_workspace_id(principal.user.id)
    await run_in_threadpool(ensure_account_workspace, engine, principal.user.id)
    return await run_in_threadpool(
        create_conversation, engine, user_id=principal.user.id, workspace_id=ws_id, title=body.title
    )


@router.get("/api/learning/conversations/{conversation_id}")
async def get_conversation_endpoint(
    conversation_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    ws_id = account_workspace_id(principal.user.id)
    active_files = await run_in_threadpool(_active_account_filenames, request, ws_id)
    try:
        return await run_in_threadpool(
            get_conversation,
            engine,
            user_id=principal.user.id,
            conversation_id=conversation_id,
            active_filenames=active_files,
        )
    except HistoryNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except HistoryForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None


@router.post("/api/learning/conversations/{conversation_id}/messages")
async def append_chat_message_endpoint(
    conversation_id: UUID,
    body: AppendChatMessageRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        return await run_in_threadpool(
            append_chat_message,
            engine,
            user_id=principal.user.id,
            conversation_id=conversation_id,
            role=body.role,
            content=body.content,
            citations=body.citations,
            generation_mode=body.generation_mode,
            generation_error=body.generation_error,
            provenance=body.provenance,
            topic_hint=body.topic_hint,
        )
    except HistoryNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except HistoryForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.patch("/api/learning/conversations/{conversation_id}")
async def rename_conversation_endpoint(
    conversation_id: UUID,
    body: RenameConversationRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        return await run_in_threadpool(
            rename_conversation,
            engine,
            user_id=principal.user.id,
            conversation_id=conversation_id,
            title=body.title,
        )
    except HistoryNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except HistoryForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.delete("/api/learning/conversations/{conversation_id}")
async def delete_conversation_endpoint(
    conversation_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        await run_in_threadpool(
            delete_conversation, engine, user_id=principal.user.id, conversation_id=conversation_id
        )
    except HistoryNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except HistoryForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    return {"deleted": True, "conversation_id": str(conversation_id)}


@router.get("/api/learning/quiz-history")
async def list_quiz_history_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    limit: int = 20,
    offset: int = 0,
):
    engine = _require_db_engine(request)
    return await run_in_threadpool(
        list_quiz_attempt_history, engine, user_id=principal.user.id, limit=limit, offset=offset
    )


@router.get("/api/learning/tutor-history")
async def list_tutor_history_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    limit: int = 20,
    offset: int = 0,
):
    engine = _require_db_engine(request)
    return await run_in_threadpool(
        list_tutor_interactions, engine, user_id=principal.user.id, limit=limit, offset=offset
    )


@router.post("/api/learning/tutor-history")
async def record_tutor_history_endpoint(
    body: RecordTutorInteractionRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    ws_id = account_workspace_id(principal.user.id)
    await run_in_threadpool(ensure_account_workspace, engine, principal.user.id)
    return await run_in_threadpool(
        record_tutor_interaction,
        engine,
        user_id=principal.user.id,
        workspace_id=ws_id,
        mode=body.mode,
        problem_slug=body.problem_slug,
        question_summary=body.question_summary,
        response_summary=body.response_summary,
        provenance=body.provenance,
        generation_status=body.generation_status,
        topic_hint=body.topic_hint,
    )


@router.delete("/api/learning/tutor-history/{interaction_id}")
async def delete_tutor_history_endpoint(
    interaction_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        await run_in_threadpool(
            delete_tutor_interaction, engine, user_id=principal.user.id, interaction_id=interaction_id
        )
    except HistoryNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except HistoryForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    return {"deleted": True, "interaction_id": str(interaction_id)}


# ==========================================
# STATE 6.7.4 — LEARNING PROGRESS
# ==========================================

def _collect_coding_progress(request: Request, user_id: UUID, *, recent_limit: int = 10) -> dict[str, Any]:
    """Read-only State 6.7.6 aggregation using least-privilege Practice Catalog + ExecutionAPIStore."""
    execution_api = getattr(request.app.state, "execution_api", None)
    if execution_api is None or not getattr(execution_api, "enabled", False) or getattr(execution_api, "store", None) is None:
        return unavailable_coding_progress()
    practice_engine = getattr(request.app.state, "practice_engine", None)
    if practice_engine is None:
        return unavailable_coding_progress(
            reason="catalog_unavailable",
            message="Danh mục bài tập công khai chưa được cấu hình cho tổng hợp tiến độ Coding Practice.",
        )
    from sqlalchemy.orm import Session
    from app.practice.catalog import CatalogService

    with Session(practice_engine) as session:
        catalog = CatalogService(session)
        return aggregate_coding_practice_progress(
            user_id=user_id,
            catalog=catalog,
            execution_store=execution_api.store,
            recent_limit=recent_limit,
        )


@router.get("/api/learning/progress")
async def get_learning_progress_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    recent_limit: int = 15,
):
    engine = _require_db_engine(request)
    progress = await run_in_threadpool(
        get_learning_progress, engine, user_id=principal.user.id, recent_limit=recent_limit
    )
    progress["coding_practice_progress"] = await run_in_threadpool(
        _collect_coding_progress, request, principal.user.id, recent_limit=recent_limit
    )
    return progress


@router.get("/api/learning/coding-progress")
async def get_coding_practice_progress_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    recent_limit: int = 10,
):
    """State 6.7.6: Account-scoped accepted/attempted coding submissions (read-only, zero duplicate schema)."""
    return await run_in_threadpool(
        _collect_coding_progress, request, principal.user.id, recent_limit=recent_limit
    )


# ==========================================
# STATE 6.7.5 — SAVED ROADMAPS & DASHBOARD
# ==========================================

@router.get("/api/learning/roadmaps")
async def list_roadmaps_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
    limit: int = 20,
    offset: int = 0,
):
    engine = _require_db_engine(request)
    return await run_in_threadpool(
        list_roadmaps, engine, user_id=principal.user.id, limit=limit, offset=offset
    )


@router.post("/api/learning/roadmaps")
async def save_roadmap_endpoint(
    body: SaveRoadmapRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    ws_id = account_workspace_id(principal.user.id)
    await run_in_threadpool(ensure_account_workspace, engine, principal.user.id)
    try:
        return await run_in_threadpool(
            save_roadmap,
            engine,
            user_id=principal.user.id,
            workspace_id=ws_id,
            topic=body.topic,
            title=body.title,
            items=[i.model_dump() for i in body.items],
            snapshot=body.snapshot,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/api/learning/roadmaps/{roadmap_id}")
async def get_roadmap_endpoint(
    roadmap_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        return await run_in_threadpool(
            get_roadmap, engine, user_id=principal.user.id, roadmap_id=roadmap_id
        )
    except RoadmapNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except RoadmapForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None


@router.patch("/api/learning/roadmaps/{roadmap_id}/items/{item_key}")
async def toggle_roadmap_item_endpoint(
    roadmap_id: UUID,
    item_key: str,
    body: ToggleRoadmapItemRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        return await run_in_threadpool(
            update_roadmap_item_completion,
            engine,
            user_id=principal.user.id,
            roadmap_id=roadmap_id,
            item_key=item_key,
            completed=body.completed,
        )
    except RoadmapNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except RoadmapForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None


@router.delete("/api/learning/roadmaps/{roadmap_id}")
async def delete_roadmap_endpoint(
    roadmap_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    try:
        await run_in_threadpool(
            delete_roadmap, engine, user_id=principal.user.id, roadmap_id=roadmap_id
        )
    except RoadmapNotFoundError as exc:
        raise HTTPException(404, str(exc)) from None
    except RoadmapForbiddenError as exc:
        raise HTTPException(403, str(exc)) from None
    return {"deleted": True, "roadmap_id": str(roadmap_id)}


@router.get("/api/learning/dashboard")
async def get_personal_dashboard_endpoint(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_user)],
):
    engine = _require_db_engine(request)
    coding = await run_in_threadpool(_collect_coding_progress, request, principal.user.id, recent_limit=10)
    return await run_in_threadpool(
        get_personal_dashboard, engine, user_id=principal.user.id, coding_progress=coding
    )
