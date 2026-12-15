"""Scoped quiz API (Topic-based default + preserved Document-grounded mode)."""
import logging
from time import monotonic

from fastapi import APIRouter, Request

from app.core.config import settings
from app.generation.quiz_generator import generate_quiz, generate_topic_quiz
from app.orchestration.request_flow import (
    get_loaded_quiz_embedder,
    resolve_quiz_concepts,
    resolve_topic_for_quiz,
    retrieve_for_quiz,
    run_in_threadpool,
    study_request_budget,
)
from app.schemas.contracts import QuizRequest, QuizResponse

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/api/quiz", response_model=QuizResponse)
async def quiz_endpoint(body: QuizRequest, request: Request):
    effective_mode = body.quiz_generation_mode or settings.QUIZ_DEFAULT_GENERATION_MODE
    async with study_request_budget("quiz"):
        if effective_mode == "document_grounded":
            started = monotonic()
            try:
                topic, evidence, empty = await retrieve_for_quiz(body, request)
            finally:
                logger.info("quiz mode=document_grounded stage=retrieval elapsed_ms=%.1f", (monotonic() - started) * 1000)
            concept_names = await resolve_quiz_concepts(body, request) if evidence and not empty else []
            return await run_in_threadpool(
                generate_quiz,
                topic,
                evidence,
                num_questions=body.num_questions,
                workspace_empty=empty,
                concept_names=concept_names or None,
            )

        started = monotonic()
        try:
            resolved = await resolve_topic_for_quiz(body, request)
        finally:
            logger.info("quiz mode=topic_based stage=topic_resolution elapsed_ms=%.1f", (monotonic() - started) * 1000)
        embedder = get_loaded_quiz_embedder(request)
        return await run_in_threadpool(
            generate_topic_quiz,
            resolved.canonical_topic,
            num_questions=body.num_questions,
            concept_names=resolved.concept_names or None,
            scope_status=resolved.scope_status,
            scope_warnings=resolved.warnings,
            available_topics=resolved.available_topics,
            recent_stems=body.recent_stems or None,
            embedder=embedder,
        )
