"""A1: connect intent router, retrieval, and generation (C2 integrated)."""
from __future__ import annotations

import logging
import asyncio
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from functools import partial
from time import monotonic
from typing import Any

from anyio import to_thread
from fastapi import HTTPException

from app.core.config import settings
from app.core.telemetry import study_metrics
from app.generation.abstention import SCORE_THRESHOLDS, evidence_score
from app.generation.llm_client import ERROR_MESSAGES, request_deadline
from app.retrieval.hybrid_search import RetrievalEngine
from app.retrieval.vector_store import scope_filter
from app.schemas.contracts import Citation
from .chat_retrieval import (
    ChatEvidence,
    _anchors,
    _supports_complexity_facet,
    merge_cached_and_fresh_evidence,
    retrieve_chat_evidence,
)
from .concept_inventory import build_study_topics, study_concept_targets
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
    scope_revision: int = 0


_EXAMPLE_EVIDENCE_RE = re.compile(
    r"(?:\b(?:ví dụ|vi du|example|giả sử|gia su|e\.g\.|for instance|suppose|trace|walkthrough|"
    r"chèn dãy|chen day|duyệt từ|duyet tu|bước 1|buoc 1|step 1)\b|->|→)",
    re.IGNORECASE,
)

# Specific domain sub-aspects: if a follow-up explicitly asks for one of these,
# cached evidence may be reused ONLY when the cached passages actually address it.
_SPECIFIC_ASPECT_GROUPS: tuple[tuple[str, ...], ...] = (
    ("cai dat", "implementation", "implement", "code", "pseudocode", "ma gia"),
    ("xoay kep", "double rotation", "lr", "rl"),
    ("xoay don", "single rotation", "ll", "rr"),
    ("bo nho", "khong gian", "space", "memory", "in place", "tai cho"),
    ("thoi gian", "time complexity", "running time", "runtime"),
    ("xau nhat", "worst case", "worst"),
    ("tot nhat", "best case"),
    ("trung binh", "average case", "average"),
    ("canh am", "trong so am", "negative weight", "negative edge", "negative"),
    ("chaining", "noi ket"),
    ("open addressing", "dia chi mo", "probing"),
    ("pivot", "phan hoach", "partition"),
    ("uu diem", "nhuoc diem", "advantage", "disadvantage", "pros", "cons"),
    ("ung dung", "application", "khi nao nen dung", "when should"),
    ("false positive", "duong tinh gia", "false negative"),
    ("run", "insertion sort", "merge"),
)


def _cached_covers_followup_aspects(query: str, cached_text_norm: str) -> bool:
    """Verify any explicit technical sub-aspect requested in a follow-up is supported in cached passages."""
    q_norm = f" {match_text(query)} "
    c_norm = f" {cached_text_norm} "
    for group in _SPECIFIC_ASPECT_GROUPS:
        if any(f" {term} " in q_norm for term in group):
            if not any(f" {term} " in c_norm for term in group):
                return False
    return True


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
    current_revision: int = 0,
    workspace: str,
    corpus: str,
) -> bool:
    """Strict P0 evidence-reuse gate verifying scope revision, full entity coverage, relevance, and follow-up facets."""
    if not settings.CONVERSATIONAL_EVIDENCE_REUSE_ENABLED:
        return False
    if rewrite.retrieval_action != "reuse" or cached is None or not cached.passages:
        return False
    # 1. Scope freshness: require BOTH monotonic in-process scope_revision AND Qdrant scope_fingerprint
    if cached.scope_revision != current_revision:
        return False
    if not current_fingerprint or cached.scope_fingerprint != current_fingerprint:
        return False
    if cached.missing:
        return False

    # 2. Scope ownership & minimum relevance threshold per cached passage
    for p in cached.passages:
        if p.get("workspace_id", workspace) != workspace or p.get("corpus_id", corpus) != corpus:
            return False
        score = evidence_score(p)
        method = str(p.get("retrieval_method") or "hybrid_rerank")
        min_thresh = SCORE_THRESHOLDS.get(method, SCORE_THRESHOLDS["hybrid_rerank"])
        if score is not None and score < min_thresh:
            return False

    # 3. Full required-entity subset check (ALL required entities must be covered, not just intersection!)
    required_entities = {
        e.casefold()
        for e in (*rewrite.resolved_entities, *(t.name for t in plan.targets if t.name != "Complexity"))
        if e
    }
    covered_entities = {
        e.casefold()
        for e in (*cached.primary_entities, *cached.covered.keys())
        if e
    }
    if required_entities and not required_entities.issubset(covered_entities):
        return False

    # 4. Anchor verification for every target in the current query plan
    for target in plan.targets:
        if target.name == "Complexity":
            continue
        if not any(_anchors(p, target, plan) for p in cached.passages):
            return False

    # 5. Follow-up specific requirement checks (complexity facet, example evidence, explicit sub-aspects)
    if plan.complexity:
        requested_facets = ("time", "space") if plan.complexity_facet == "both" else (plan.complexity_facet,)
        for target in plan.targets:
            if target.name == "Complexity":
                continue
            for facet in requested_facets:
                if not any(_supports_complexity_facet(str(p.get("text") or ""), target, facet) for p in cached.passages):
                    return False

    combined_raw = "\n".join(str(p.get("text") or "") for p in cached.passages)
    if rewrite.intent_hint == "example" and not _EXAMPLE_EVIDENCE_RE.search(combined_raw):
        return False

    if not _cached_covers_followup_aspects(rewrite.original_query, match_text(combined_raw)):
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
            scope_revision=ctx.scope_revision,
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

        # Live scope revision + fingerprint verification before any evidence reuse or hybrid merge
        captured_rev = conversation_context_store.scope_revision(workspace, corpus)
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
            current_revision=captured_rev,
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
                scope_revision=captured_rev,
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
            and cached_ev.scope_revision == captured_rev
            and conversation_context_store.scope_revision(workspace, corpus) == captured_rev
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
            scope_revision=captured_rev,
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


@dataclass(frozen=True)
class TopicResolutionResult:
    canonical_topic: str
    concept_names: list[str]
    scope_status: str  # "supported" | "category_match" | "mentioned_only" | "out_of_scope" | "confirmed_out_of_scope" | "off_domain" | "empty_workspace"
    available_topics: list[str]
    warnings: list[str]


_DSA_STUDY_FILLER_TOKENS = frozenset({
    "and", "or", "va", "hoac", "of", "in", "on", "for", "with", "using", "the", "a", "an", "to", "vs", "versus",
    "cua", "ve", "trong", "tren", "voi", "bang", "cho", "co", "ban", "nang", "cao", "ung", "dung", "so", "sanh",
    "duyet", "tim", "kiem", "sap", "xep", "do", "phuc", "tap", "thoi", "gian", "khong", "bai", "toan", "ly",
    "thuyet", "cai", "dat", "trien", "khai", "on", "luyen", "ky", "thuat", "phan", "tich", "cau", "truc", "du",
    "lieu", "giai", "dsa", "algorithm", "algorithms", "data", "structure", "structures", "basics", "basic",
    "advanced", "operations", "operation", "traversal", "traversals", "analysis", "comparison", "applications",
    "application", "implementation", "problems", "problem", "techniques", "technique", "complexity", "time",
    "space", "linear", "trees", "heaps", "graphs", "strings", "hashing", "design", "searching", "sorting",
    "shortest", "path", "duong", "di", "ngan", "nhat", "cay", "thi", "mang", "ngan", "xep", "hang", "doi",
    "danh", "sach", "niem", "nguyen", "tac", "phuong", "phap", "tong", "hop", "cac", "mon", "hoc", "phan",
    "biet", "kieu",
})

_EXPLICIT_CATEGORY_ALIASES: dict[str, str] = {
    "linear structures": "Linear Structures",
    "cau truc tuyen tinh": "Linear Structures",
    "trees heaps": "Trees & Heaps",
    "trees and heaps": "Trees & Heaps",
    "tree": "Trees & Heaps",
    "trees": "Trees & Heaps",
    "cay": "Trees & Heaps",
    "graphs": "Graphs",
    "graph": "Graphs",
    "graph algorithms": "Graphs",
    "do thi": "Graphs",
    "thuat toan do thi": "Graphs",
    "sorting": "Sorting & Searching",
    "searching": "Sorting & Searching",
    "sorting searching": "Sorting & Searching",
    "sorting and searching": "Sorting & Searching",
    "searching sorting": "Sorting & Searching",
    "searching and sorting": "Sorting & Searching",
    "sap xep": "Sorting & Searching",
    "tim kiem": "Sorting & Searching",
    "sap xep va tim kiem": "Sorting & Searching",
    "strings": "Strings",
    "string": "Strings",
    "chuoi": "Strings",
    "hashing": "Hashing",
    "bam": "Hashing",
    "algorithm design": "Algorithm Design & Complexity",
    "algorithm design complexity": "Algorithm Design & Complexity",
    "algorithm design techniques": "Algorithm Design & Complexity",
    "complexity": "Algorithm Design & Complexity",
    "time space complexity": "Algorithm Design & Complexity",
    "time and space complexity": "Algorithm Design & Complexity",
    "do phuc tap": "Algorithm Design & Complexity",
    "thiet ke giai thuat": "Algorithm Design & Complexity",
}

_UMBRELLA_CONCEPT_TO_CATEGORY: dict[str, str] = {
    "Tree": "Trees & Heaps",
    "Graph": "Graphs",
    "Graph traversal": "Graphs",
    "Shortest Path": "Graphs",
    "Sorting": "Sorting & Searching",
    "Searching": "Sorting & Searching",
    "Complexity": "Algorithm Design & Complexity",
    "Algorithm Design": "Algorithm Design & Complexity",
}


def _is_domain_pure_dsa_topic(query: str, targets: Sequence[SearchTarget], explicit_category: str | None) -> bool:
    """Reject off-domain queries that merely contain a DSA alias (e.g., 'Nấu phở bò kiểu Stack', 'Bitcoin Queue')."""
    norm_q = match_text(query)
    if not norm_q:
        return False
    if explicit_category and norm_q in _EXPLICIT_CATEGORY_ALIASES:
        return True
    if not targets and not explicit_category:
        return False
    residual = f" {norm_q} "
    # Strip longest matched DSA aliases first so multi-word aliases are removed cleanly
    all_aliases = sorted(
        {a for t in targets for a in t.aliases if a},
        key=lambda a: (-len(a), a),
    )
    for alias in all_aliases:
        residual = re.sub(rf"(?<!\w){re.escape(alias)}(?!\w)", " ", residual)
    leftover = [tok for tok in residual.split() if tok and tok not in _DSA_STUDY_FILLER_TOKENS]
    return len(leftover) == 0


def get_loaded_quiz_embedder(request) -> Any:
    """Return an already-loaded local E5 embedder if initialized on app state (never triggers cold model load)."""
    engine = getattr(request.app.state, "retrieval_engine", None)
    if engine is None:
        return None
    embedder = getattr(engine, "_embedder", None) or getattr(engine, "embedder", None)
    if embedder is None:
        return None
    if hasattr(embedder, "_model") and getattr(embedder, "_model") is None:
        return None
    return embedder


async def resolve_topic_for_quiz(body, request) -> TopicResolutionResult:
    """Resolve quiz topic against the workspace's Scoped Concept Inventory (0 LLM calls, no Hybrid Retrieval).

    Enforces bilingual VI/EN alias resolution, domain purity, exact/unambiguous matching, and full
    required-concept coverage:
      - Empty workspace -> `empty_workspace`
      - Off-domain / fake topic (including off-domain text containing a DSA alias) -> `off_domain` (always abstains)
      - Valid DSA topic with any required concept missing from workspace -> `out_of_scope`
        (abstains unless `allow_out_of_scope=True`, which becomes `confirmed_out_of_scope`)
      - Mentioned-only topic -> `mentioned_only` (allowed with transparent warning)
      - Fully covered concept(s) / explicit category -> `supported` / `category_match`
    """
    query = body.topic
    engine, workspace, corpus = _study_scope(body, request)
    started = monotonic()
    try:
        if await run_in_threadpool(_scope_is_empty, engine, corpus, workspace):
            return TopicResolutionResult(
                canonical_topic=query,
                concept_names=[],
                scope_status="empty_workspace",
                available_topics=[],
                warnings=[],
            )
        inventory = await run_in_threadpool(
            build_study_topics, engine, workspace, corpus, include_mentioned_only=True,
        )
    except Exception:
        logger.exception("Concept inventory resolution failed for topic=%r", query)
        raise HTTPException(500, "Lỗi đọc phạm vi chủ đề từ tài liệu trong phiên.") from None
    finally:
        if metrics := study_metrics.get():
            metrics.inventory_reads += 1
            metrics.retrieval_ms += (monotonic() - started) * 1000

    all_topics = list(inventory.topics or ())
    supported_all = [r.name for r in all_topics if r.evidence_status == "supported"]
    available_topics = supported_all or [r.name for r in all_topics[:8]]

    norm_q = match_text(query)
    targets = list(study_concept_targets(query))
    if not targets:
        targets = list(concept_targets(query))
    # Guard Binary Search vs Binary Search Tree cleanly when query says BST / Binary Search Tree
    if any(t.name == "Binary Search Tree" for t in targets) and "binary search" not in norm_q.replace("binary search tree", ""):
        targets = [t for t in targets if t.name != "Binary Search"]

    explicit_category = _EXPLICIT_CATEGORY_ALIASES.get(norm_q)
    recognized_names = list(dict.fromkeys(t.name for t in targets))

    # 1. Strict Domain Purity Gate: reject off-domain topics even if they embed a DSA alias
    if not _is_domain_pure_dsa_topic(query, targets, explicit_category):
        return TopicResolutionResult(
            canonical_topic=query,
            concept_names=[],
            scope_status="off_domain",
            available_topics=available_topics[:8],
            warnings=[],
        )

    # 2. Build unambiguous lookup from workspace inventory (NO loose substring matching!)
    by_canonical = {r.name: r for r in all_topics}
    by_exact_alias: dict[str, list[Any]] = {}
    for rec in all_topics:
        by_exact_alias.setdefault(match_text(rec.name), []).append(rec)
        for al in rec.aliases:
            if al:
                by_exact_alias.setdefault(match_text(al), []).append(rec)

    # 3. Explicit Category Query (e.g. "Sorting", "Graphs", "Trees & Heaps", "Hashing")
    if explicit_category:
        cat_matches = [r for r in all_topics if r.category == explicit_category]
        if cat_matches:
            sup = [r for r in cat_matches if r.evidence_status == "supported"]
            if sup:
                return TopicResolutionResult(
                    canonical_topic=query,
                    concept_names=[r.name for r in sup[:6]],
                    scope_status="category_match",
                    available_topics=available_topics[:8],
                    warnings=[],
                )
            return TopicResolutionResult(
                canonical_topic=query,
                concept_names=[r.name for r in cat_matches[:6]],
                scope_status="mentioned_only",
                available_topics=available_topics[:8],
                warnings=[
                    f'Nhóm chủ đề "{query}" chỉ xuất hiện sơ lược trong tài liệu phiên học; '
                    "câu hỏi được tạo theo chuẩn kiến thức DSA cho nhóm chủ đề này (không kèm trích dẫn tài liệu)."
                ],
            )

    # 4. Strict Required-Concepts Coverage Check (checks EVERY requested concept, e.g., both BST and AVL in "BST & AVL")
    if recognized_names:
        matched_records: list[Any] = []
        missing_required: list[str] = []
        for req_name in recognized_names:
            rec = by_canonical.get(req_name)
            if rec is not None:
                matched_records.append(rec)
                continue
            # Umbrella single-concept (e.g., "Tree" / "Graph" / "Sorting") may be satisfied by category children
            umbrella_cat = _UMBRELLA_CONCEPT_TO_CATEGORY.get(req_name)
            if umbrella_cat:
                cat_kids = [r for r in all_topics if r.category == umbrella_cat]
                if cat_kids:
                    matched_records.extend(cat_kids)
                    continue
            missing_required.append(req_name)

        # Deduplicate matched_records preserving order
        seen_ids: set[str] = set()
        dedup_matched = []
        for rec in matched_records:
            if rec.canonical_id not in seen_ids:
                seen_ids.add(rec.canonical_id)
                dedup_matched.append(rec)

        if missing_required:
            canonical = recognized_names[0] if len(recognized_names) == 1 else query
            missing_str = ", ".join(missing_required)
            if getattr(body, "allow_out_of_scope", False):
                covered_names = [r.name for r in dedup_matched if r.evidence_status == "supported"]
                all_req_names = list(dict.fromkeys([*covered_names, *recognized_names]))
                return TopicResolutionResult(
                    canonical_topic=canonical,
                    concept_names=all_req_names[:6],
                    scope_status="confirmed_out_of_scope",
                    available_topics=available_topics[:8],
                    warnings=[
                        f'Chủ đề "{missing_str}" chưa có trong tài liệu phiên học hiện tại; '
                        "bạn đã xác nhận tạo câu hỏi theo kiến thức DSA chuẩn ngoài tài liệu tải lên."
                    ],
                )
            return TopicResolutionResult(
                canonical_topic=canonical,
                concept_names=[],
                scope_status="out_of_scope",
                available_topics=available_topics[:8],
                warnings=[
                    f'Chủ đề yêu cầu "{missing_str}" chưa có trong tài liệu phiên học hiện tại.'
                ],
            )

        sup = [r for r in dedup_matched if r.evidence_status == "supported"]
        if sup:
            canonical = sup[0].name if (len(recognized_names) == 1 and len(sup) == 1) else query
            return TopicResolutionResult(
                canonical_topic=canonical,
                concept_names=[r.name for r in sup[:6]],
                scope_status="supported",
                available_topics=available_topics[:8],
                warnings=[],
            )
        canonical = dedup_matched[0].name if (len(recognized_names) == 1 and len(dedup_matched) == 1) else query
        return TopicResolutionResult(
            canonical_topic=canonical,
            concept_names=[r.name for r in dedup_matched[:6]],
            scope_status="mentioned_only",
            available_topics=available_topics[:8],
            warnings=[
                f'Chủ đề "{canonical}" chỉ xuất hiện sơ lược trong tài liệu phiên học; '
                "câu hỏi được tạo theo chuẩn kiến thức DSA cho chủ đề này (không kèm trích dẫn tài liệu)."
            ],
        )

    # 5. Exact alias match fallback (only for exact normalized matches in inventory)
    exact_recs = by_exact_alias.get(norm_q) or []
    if exact_recs:
        sup = [r for r in exact_recs if r.evidence_status == "supported"]
        chosen = sup or exact_recs
        return TopicResolutionResult(
            canonical_topic=chosen[0].name,
            concept_names=[r.name for r in chosen[:6]],
            scope_status="supported" if sup else "mentioned_only",
            available_topics=available_topics[:8],
            warnings=[] if sup else [
                f'Chủ đề "{chosen[0].name}" chỉ xuất hiện sơ lược trong tài liệu phiên học.'
            ],
        )

    return TopicResolutionResult(
        canonical_topic=query,
        concept_names=[],
        scope_status="off_domain",
        available_topics=available_topics[:8],
        warnings=[],
    )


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
