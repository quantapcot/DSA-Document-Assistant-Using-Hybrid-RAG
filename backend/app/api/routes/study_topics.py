"""Scoped Study Topics API (replaces Learning Roadmap as primary Final UI experience; 0 LLM calls default)."""
from fastapi import APIRouter, Request

from app.orchestration.concept_inventory import build_study_topics
from app.orchestration.request_flow import _study_scope, run_in_threadpool, study_request_budget
from app.schemas.contracts import StudyTopicsRequest, StudyTopicsResponse

router = APIRouter()


@router.post("/api/study-topics", response_model=StudyTopicsResponse)
async def study_topics_endpoint(body: StudyTopicsRequest, request: Request):
    async with study_request_budget("revision"):
        engine, workspace, corpus = _study_scope(body, request)
        return await run_in_threadpool(
            build_study_topics,
            engine,
            workspace,
            corpus,
            topic_filter=body.topic_filter,
            include_mentioned_only=body.include_mentioned_only,
        )
