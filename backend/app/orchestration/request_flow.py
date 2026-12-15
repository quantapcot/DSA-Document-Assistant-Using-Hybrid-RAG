"""A1: connect intent router, retrieval, and generation (C2 integrated)."""
from __future__ import annotations

import logging
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from functools import partial
from time import monotonic
from typing import Any

from anyio import to_thread
from fastapi import HTTPException

from app.core.config import settings
from app.core.telemetry import study_metrics
from app.generation.llm_client import ERROR_MESSAGES, request_deadline
from app.retrieval.hybrid_search import RetrievalEngine
from app.retrieval.vector_store import scope_filter
from app.schemas.contracts import Citation
from .chat_retrieval import ChatEvidence, merge_cached_and_fresh_evidence, retrieve_chat_evidence
from .concept_inventory import build_study_topics
from .conversation_context import (
    CachedEvidenceState,
    conversation_context_store,
    is_prompt_injection,
    select_relevant_history,
)
from .intent_router import SearchTarget, concept_targets, match_text, plan_chat_query
from .query_rewriter import RewriteResult, resolve_conversational_query
from .study_evidence import curriculum_inventory, diverse_evidence, quiz_topic_filter
from .study_sessions import resolve_scope

logger = logging.getLogger("app.orchestration.request_flow")


@asynccontextmanager
async def study_request_budget(task):
    seconds = settings.request_timeout(task)
    token = request_deadline.set(monotonic() + seconds)
    try:
        async with asyncio.timeout(seconds):
            yield
    except TimeoutError:
        raise HTTPException(504, {"code": "timeout", "message": ERROR_MESSAGES["timeout"]}) from None
    finally:
        request_deadline.reset(token)


async def run_in_threadpool(fn, *args, **kwargs):
    # The HTTP deadline can release the caller. An in-flight SDK call keeps its
    # own remaining-time limit, and later attempts see the expired deadline.
    return await to_thread.run_sync(partial(fn, *args, **kwargs), abandon_on_cancel=True)


def _scope_is_empty(engine, corpus_id, workspace_id):
    client = getattr(engine, "client", None)
    config = getattr(engine, "config", None)
    if client is None or config is None:
        return False
    if not client.collection_exists(config.collection):
        return True
    points, _ = client.scroll(
        config.collection, scroll_filter=scope_filter(corpus_id, workspace_id),
        limit=1, with_payload=False, with_vectors=False,
    )
    return not points


def _study_scope(body, request):
    workspace, corpus = resolve_scope(request, body.workspace_id, body.corpus_id)
    engine = getattr(request.app.state, "retrieval_engine", None)
    if engine is None:
        raise HTTPException(503, "Hệ thống truy xuất chưa sẵn sàng.")
    return engine, workspace, corpus


@dataclass(frozen=True)
class ConversationalContextBundle:
    """Carries resolved conversational state cleanly between retrieval and generation."""

    original_query: str
    resolved_query: str | None
    rewrite: RewriteResult
    selected_history: tuple[dict[str, str], ...]
    history_tokens: int
    workspace_id: str
    corpus_id: str
    conversation_id: str | None
    scope_fingerprint: str | None
    retrieval_action: str
    evidence_reused: bool
    active_entities: tuple[str, ...]


def _compute_scope_fingerprint(engine, corpus_id: str, workspace_id: str) -> str | None:
    client = getattr(engine, "client", None)
    config = getattr(engine, "config", None)
    fp_fn = getattr(engine, "_scope_fingerprint", None)
    if client is None or config is None or not callable(fp_fn):
        return None
    if not client.collection_exists(config.collection):
        return None
    try:
        return str(fp_fn(scope_filter(corpus_id, workspace_id), config.collection))
    except Exception:
        return None


def _refine_unregistered_plan_targets(plan, rewrite: RewriteResult):
    """Avoid full-sentence target anchors for unseen DSA concepts outside `_ALIASES`."""
    entities = rewrite.resolved_entities or rewrite.active_entities
    if not entities:
        return plan
    if len(plan.targets) == 1:
        t0 = plan.targets[0]
        t0_known = tuple(c for c in concept_targets(t0.name) if c.name != "Complexity")
        if not t0_known and len(match_text(t0.name).split()) > len(match_text(entities[0]).split()):
            refined = tuple(
                SearchTarget(ent, plan.query, (match_text(ent),))
                for ent in entities
                if match_text(ent)
            )
            if refined:
                return replace(plan, targets=refined)
    return plan


def _can_reuse_cached_evidence(
    cached: CachedEvidenceState | None,
    rewrite: RewriteResult,
    plan,
    *,
    current_fingerprint: str | None,
    workspace: str,
    corpus: str,
) -> bool:
    if not settings.CONVERSATIONAL_EVIDENCE_REUSE_ENABLED:
        return False
    if rewrite.retrieval_action != "reuse" or cached is None or not cached.passages:
        return False
    if not current_fingerprint or cached.scope_fingerprint != current_fingerprint:
        return False
    if cached.missing:
        return False
    if plan.complexity and cached.missing_facets:
        return False
    for p in cached.passages:
        if p.get("workspace_id", workspace) != workspace or p.get("corpus_id", corpus) != corpus:
            return False
    if rewrite.resolved_entities and cached.primary_entities:
        req = {e.casefold() for e in rewrite.resolved_entities}
        have = {e.casefold() for e in cached.primary_entities}
        if not (req & have):
            return False
    return True


def record_chat_turn_state(ctx: ConversationalContextBundle | None, coverage: ChatEvidence, response) -> None:
    """Persist updated per-conversation context & verified evidence after generation."""
    if ctx is None or not ctx.conversation_id:
        return
    gen_mode = getattr(response, "generation_mode", None)
    answer = getattr(response, "answer", "") or ""
    if gen_mode == "conversational":
        conversation_context_store.record_turn(
            ctx.workspace_id,
            ctx.corpus_id,
            ctx.conversation_id,
            user_query=ctx.original_query,
            assistant_answer=answer,
            resolved_query=ctx.original_query,
            active_entities=(),
            query_type=ctx.rewrite.query_type,
            evidence_state=None,
            scope_fingerprint=ctx.scope_fingerprint,
            update_active_entities=False,
        )
        return
    if gen_mode in {"llm", "extractive"} and coverage.passages:
        doc_ids = frozenset(
            str(p.get("document_id") or p.get("filename") or "")
            for p in coverage.passages
            if p.get("document_id") or p.get("filename")
        )
        ev_state = CachedEvidenceState(
            passages=tuple(dict(p) for p in coverage.passages),
            covered={k: tuple(v) for k, v in coverage.covered.items()},
            missing=tuple(coverage.missing),
            unsearched=tuple(coverage.unsearched),
            missing_facets=tuple(coverage.missing_facets),
            scope_fingerprint=ctx.scope_fingerprint,
            document_ids=doc_ids,
            primary_entities=ctx.active_entities or tuple(coverage.covered.keys()),
        )
        conversation_context_store.record_turn(
            ctx.workspace_id,
            ctx.corpus_id,
            ctx.conversation_id,
            user_query=ctx.original_query,
            assistant_answer=answer,
            resolved_query=ctx.resolved_query or ctx.original_query,
            active_entities=ctx.active_entities or tuple(coverage.covered.keys()),
            query_type=ctx.rewrite.query_type,
            evidence_state=ev_state,
            scope_fingerprint=ctx.scope_fingerprint,
            update_active_entities=True,
        )


async def retrieve_for_study(body, request):
    query = " ".join(body.query.split())
    if not query:
        raise HTTPException(400, "Câu hỏi hoặc chủ đề không được để trống.")
    engine, workspace, corpus = _study_scope(body, request)
    history = getattr(body, "history", None) or []
    raw_conv_id = getattr(body, "conversation_id", None)
    conv_id = raw_conv_id.strip() if isinstance(raw_conv_id, str) and raw_conv_id.strip() else None

    # Fetch scoped conversation state (isolated strictly by workspace + corpus + conversation_id)
    conversation_context_store.ttl_seconds = settings.CONVERSATIONAL_STATE_TTL_SECONDS
    state = conversation_context_store.get(workspace, corpus, conv_id)

    # Prompt injection guard: never rewrite, reuse cached evidence, or leak history
    if is_prompt_injection(query):
        rewrite = resolve_conversational_query(query, [])
        plan = plan_chat_query(query)
        bundle = ConversationalContextBundle(
            original_query=query,
            resolved_query=None,
            rewrite=rewrite,
            selected_history=(),
            history_tokens=0,
            workspace_id=workspace,
            corpus_id=corpus,
            conversation_id=conv_id,
            scope_fingerprint=None,
            retrieval_action="none",
            evidence_reused=False,
            active_entities=(),
        )
        if metrics := study_metrics.get():
            metrics.retrieval_action = "none"
        return plan, ChatEvidence([], {}, (), (), "off_topic", 0, conversational_context=bundle)

    rewrite = await run_in_threadpool(
        resolve_conversational_query,
        query,
        history,
        state=state,
        allow_llm_fallback=bool(settings.CONVERSATIONAL_LLM_REWRITE_ENABLED),
    )

    # Select bounded, injection-free dialogue history for generation
    selected_hist, hist_tokens = select_relevant_history(
        query,
        history,
        state,
        active_entities=rewrite.active_entities,
        max_tokens=settings.CHAT_HISTORY_MAX_TOKENS,
        enabled=settings.CONVERSATIONAL_CONTEXT_SELECTION_ENABLED,
    )
    if metrics := study_metrics.get():
        metrics.history_tokens = hist_tokens
        metrics.query_type = rewrite.query_type

    # Fast path: pure greeting or ambiguous clarification -> 0 retrieval calls, 0 LLM calls
    if rewrite.retrieval_action == "none":
        plan = plan_chat_query(query)
        bundle = ConversationalContextBundle(
            original_query=query,
            resolved_query=None,
            rewrite=rewrite,
            selected_history=tuple(selected_hist),
            history_tokens=hist_tokens,
            workspace_id=workspace,
            corpus_id=corpus,
            conversation_id=conv_id,
            scope_fingerprint=None,
            retrieval_action="none",
            evidence_reused=False,
            active_entities=rewrite.active_entities,
        )
        if metrics := study_metrics.get():
            metrics.retrieval_action = "none"
        return plan, ChatEvidence([], {}, (), (), None, 0, conversational_context=bundle)

    plan = plan_chat_query(rewrite.retrieval_query)
    plan = _refine_unregistered_plan_targets(plan, rewrite)
    # Keep student's original question on plan.query while targets retain resolved retrieval queries
    plan = replace(plan, query=query)

    async def retrieve(search):
        return await execute_retrieval(engine, search, workspace_id=workspace, corpus_id=corpus)

    try:
        if await run_in_threadpool(_scope_is_empty, engine, corpus, workspace):
            if conv_id:
                conversation_context_store.invalidate_scope(workspace, corpus)
            bundle = ConversationalContextBundle(
                original_query=query,
                resolved_query=rewrite.retrieval_query if rewrite.triggered else None,
                rewrite=rewrite,
                selected_history=tuple(selected_hist),
                history_tokens=hist_tokens,
                workspace_id=workspace,
                corpus_id=corpus,
                conversation_id=conv_id,
                scope_fingerprint=None,
                retrieval_action="retrieve",
                evidence_reused=False,
                active_entities=rewrite.active_entities,
            )
            return plan, ChatEvidence(
                [], {}, tuple(target.name for target in plan.targets),
                plan.unsearched, "no_results", 0, workspace_empty=True,
                conversational_context=bundle,
            )

        # Live scope fingerprint verification before any evidence reuse or hybrid merge
        current_fp = await run_in_threadpool(_compute_scope_fingerprint, engine, corpus, workspace)
        if conv_id:
            conversation_context_store.validate_scope_fingerprint(workspace, corpus, conv_id, current_fp)
            state = conversation_context_store.get(workspace, corpus, conv_id)

        cached_ev = state.last_evidence if state is not None else None

        # Adaptive Retrieval — Branch A: Verified Evidence Reuse (0 retrieval calls)
        if _can_reuse_cached_evidence(
            cached_ev,
            rewrite,
            plan,
            current_fingerprint=current_fp,
            workspace=workspace,
            corpus=corpus,
        ):
            assert cached_ev is not None
            bundle = ConversationalContextBundle(
                original_query=query,
                resolved_query=rewrite.retrieval_query if rewrite.triggered else None,
                rewrite=rewrite,
                selected_history=tuple(selected_hist),
                history_tokens=hist_tokens,
                workspace_id=workspace,
                corpus_id=corpus,
                conversation_id=conv_id,
                scope_fingerprint=current_fp,
                retrieval_action="reuse",
                evidence_reused=True,
                active_entities=rewrite.active_entities or cached_ev.primary_entities,
            )
            if metrics := study_metrics.get():
                metrics.retrieval_action = "reuse"
                metrics.evidence_reused = True
            return plan, ChatEvidence(
                passages=[dict(p) for p in cached_ev.passages],
                covered={k: tuple(v) for k, v in cached_ev.covered.items()},
                missing=tuple(cached_ev.missing),
                unsearched=tuple(cached_ev.unsearched),
                reason=None,
                calls=0,
                workspace_empty=False,
                missing_facets=tuple(cached_ev.missing_facets),
                conversational_context=bundle,
            )

        # Adaptive Retrieval — Branch B: Fresh Retrieval (with optional Hybrid Merge)
        coverage = await retrieve_chat_evidence(plan, retrieve, workspace, corpus)
        effective_action = "retrieve"
        if (
            rewrite.retrieval_action == "hybrid_merge"
            and settings.CONVERSATIONAL_EVIDENCE_REUSE_ENABLED
            and cached_ev is not None
            and current_fp is not None
            and cached_ev.scope_fingerprint == current_fp
            and coverage.passages
        ):
            before_count = len(coverage.passages)
            coverage = merge_cached_and_fresh_evidence(
                coverage,
                cached_ev.passages,
                workspace=workspace,
                corpus=corpus,
            )
            if len(coverage.passages) > before_count:
                effective_action = "hybrid_merge"

        if coverage.reason == "no_results" and await run_in_threadpool(_scope_is_empty, engine, corpus, workspace):
            coverage = replace(coverage, workspace_empty=True)

        bundle = ConversationalContextBundle(
            original_query=query,
            resolved_query=rewrite.retrieval_query if rewrite.triggered else None,
            rewrite=rewrite,
            selected_history=tuple(selected_hist),
            history_tokens=hist_tokens,
            workspace_id=workspace,
            corpus_id=corpus,
            conversation_id=conv_id,
            scope_fingerprint=current_fp,
            retrieval_action=effective_action,
            evidence_reused=False,
            active_entities=rewrite.active_entities or tuple(coverage.covered.keys()),
        )
        if metrics := study_metrics.get():
            metrics.retrieval_action = effective_action
            metrics.evidence_reused = False
        coverage = replace(coverage, conversational_context=bundle)
    except Exception:
        logger.error("Study retrieval failed")
        raise HTTPException(500, "Lỗi truy xuất tài liệu.") from None
    return plan, coverage


async def retrieve_for_quiz(body, request):
    """Use the plain topic first and one additional search only when evidence is thin."""
    query = body.topic
    engine, workspace, corpus = _study_scope(body, request)
    try:
        if await run_in_threadpool(_scope_is_empty, engine, corpus, workspace):
            return query, [], True
        search_topic, matches = quiz_topic_filter(query)

        async def matching(search):
            evidence, method = await execute_retrieval(
                engine, search, workspace_id=workspace, corpus_id=corpus, top_k=8,
            )
            return [{**item, "retrieval_method": method} for item in evidence if matches(item)]

        primary = await matching(search_topic)
        scope = {"workspace": workspace, "corpus": corpus, "apply_threshold": False}
        diverse = diverse_evidence([primary], **scope)
        if len(diverse) < min(body.num_questions, 3):
            extra = await matching(f"{search_topic} — nguyên lý và ví dụ / principles and examples")
            diverse = diverse_evidence([primary, extra], **scope)
        return query, diverse, False
    except Exception:
        logger.exception("Study evidence gathering failed")
        raise HTTPException(500, "Lỗi truy xuất tài liệu.") from None


async def resolve_quiz_concepts(body, request) -> list[str]:
    """Read supported concept names from the shared Concept Inventory for quiz blueprinting."""
    try:
        engine, workspace, corpus = _study_scope(body, request)
        resp = await run_in_threadpool(
            build_study_topics, engine, workspace, corpus, topic_filter=body.topic,
        )
        return [r.name for r in resp.topics if r.evidence_status == "supported"]
    except Exception:
        logger.debug("Shared concept inventory unavailable for quiz topic=%r; falling back to evidence extraction", body.topic)
        return []


async def inventory_for_roadmap(body, request):
    engine, workspace, corpus = _study_scope(body, request)
    started = monotonic()
    try:
        return await run_in_threadpool(curriculum_inventory, engine, workspace, corpus, body.topic)
    except Exception:
        logger.error("Roadmap inventory failed")
        raise HTTPException(500, "Lỗi đọc tài liệu trong phiên.") from None
    finally:
        if metrics := study_metrics.get():
            metrics.inventory_reads += 1
            metrics.retrieval_ms += (monotonic() - started) * 1000


async def execute_retrieval(
    engine: RetrievalEngine,
    query: str,
    *,
    workspace_id: str,
    corpus_id: str,
    top_k: int = 5,
) -> tuple[list[dict[str, Any]], str]:
    """Truy xuất bằng chứng bất đồng bộ (không block event loop).

    Thứ tự ưu tiên:
    1. ``hybrid_rerank`` — BM25 + Dense + RRF + BGE Cross-Encoder.
    2. Fallback ``hybrid_rrf`` khi gặp lỗi CUDA / OOM từ reranker.
    3. Ném ngoại lệ trực tiếp nếu lỗi database / cấu hình scope.
    """
    method_used = "hybrid_rerank"

    async def measured(fn):
        started = monotonic()
        try:
            return await run_in_threadpool(fn)
        finally:
            if metrics := study_metrics.get():
                metrics.retrieval_calls += 1
                metrics.retrieval_ms += (monotonic() - started) * 1000

    def _retrieve_sync() -> list[dict[str, Any]]:
        return engine.retrieve(
            query=query,
            method="hybrid_rerank",
            top_k=top_k,
            corpus_id=corpus_id,
            workspace_id=workspace_id,
        )

    def _retrieve_fallback() -> list[dict[str, Any]]:
        return engine.retrieve(
            query=query,
            method="hybrid_rrf",
            top_k=top_k,
            corpus_id=corpus_id,
            workspace_id=workspace_id,
        )

    try:
        evidences = await measured(_retrieve_sync)
    except Exception as exc:
        err_str = str(exc).lower()
        if any(term in err_str for term in ["cuda", "out of memory", "oom", "rerank", "torch", "device"]):
            logger.warning("Reranking failed. Trying RRF in the same scope.")
            method_used = "hybrid_rrf"
            evidences = await measured(_retrieve_fallback)
        else:
            raise

    return evidences, method_used


def build_citations(evidences: list[dict[str, Any]]) -> list[Citation]:
    """Chuyển đổi danh sách evidence chunks thành đối tượng Citation."""
    from app.generation.citations import evidences_to_citations
    return evidences_to_citations(evidences)
