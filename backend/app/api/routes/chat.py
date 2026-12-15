"""Scoped conversational RAG chat API (State 8.2)."""
from fastapi import APIRouter, Request

from app.generation.rag_engine import build_chat_response
from app.orchestration.request_flow import (
    record_chat_turn_state,
    retrieve_for_study,
    run_in_threadpool,
    study_request_budget,
)
from app.schemas.contracts import ChatRequest, RAGResponse

router = APIRouter()


@router.post("/api/chat", response_model=RAGResponse)
async def chat_endpoint(body: ChatRequest, request: Request):
    async with study_request_budget("chat"):
        plan, coverage = await retrieve_for_study(body, request)
        ctx = getattr(coverage, "conversational_context", None)
        response = await run_in_threadpool(
            build_chat_response,
            ctx.original_query if ctx is not None else plan.query,
            coverage.passages,
            plan.intent,
            coverage=coverage,
            resolved_query=ctx.resolved_query if ctx is not None else None,
            conversation_history=ctx.selected_history if ctx is not None else None,
            query_type=ctx.rewrite.query_type if ctx is not None else "standalone",
            intent_hint=ctx.rewrite.intent_hint if ctx is not None else None,
            retrieval_action=ctx.retrieval_action if ctx is not None else "retrieve",
            evidence_reused=ctx.evidence_reused if ctx is not None else False,
            clarification_message=ctx.rewrite.clarification_message if ctx is not None else None,
        )
        record_chat_turn_state(ctx, coverage, response)
        return response
