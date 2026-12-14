"""Generate and verify grounded learning steps for a requested topic."""
from dataclasses import asdict
import json
import logging
import re
from time import monotonic

from pydantic import BaseModel, ConfigDict, Field

from app.core.telemetry import record_verification_trace, study_metrics
from app.document_processing.source_quality import assess_passages_source_quality
from app.orchestration.study_evidence import normalized_text
from app.schemas.contracts import RoadmapContent, RoadmapItem, RoadmapResponse

from .abstention import EMPTY_WORKSPACE_RESPONSE
from .llm_client import ERROR_MESSAGES, LLMError
from .rag_engine import generate_study_json, grounded_fields
from .study_output import normalize_row, reject, rows, supports_quote, validate_row
from .study_planner import (
    _canonical_topic_key,
    build_curriculum,
    curriculum_dependencies,
    explicit_goal_subtopics,
    filter_meaningful_uncovered_topics,
    order_topics,
    roadmap_batches,
)

logger = logging.getLogger(__name__)
_RECOVERABLE = {"truncated_json", "invalid_json"}
_SOURCE_LABEL = re.compile(r"\[\d+\]")


class RoadmapDraft(RoadmapContent):
    model_config = ConfigDict(extra="forbid")
    topic_id: str = Field(min_length=1)


class RoadmapReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic_id: str = Field(min_length=1)
    on_topic: bool = Field(strict=True)
    supported: bool = Field(strict=True)


def _request_rows(batch, request, stage, identify):
    def unpack(payload):
        # The shared JSON reader may recover an intact row from a damaged array.
        if isinstance(payload, dict) and "topic_id" in payload:
            payload = [payload]
        entries = rows(payload, stage)
        if not entries and payload not in ([], {"items": []}):
            raise LLMError("invalid_json")
        return entries

    result, pending = [], batch
    try:
        payload = request(batch, 0.0)
        result = unpack(payload)
        if not isinstance(payload, dict) or "topic_id" not in payload:
            return result, None
        pending = [item for item in batch if identify(item) != payload["topic_id"]]
    except LLMError as error:
        if error.code not in _RECOVERABLE:
            return [], error.code
        reject(stage, error.code)

    error_code = None
    for item in pending:
        if metrics := study_metrics.get():
            metrics.content_retries += 1
        try:
            result.extend(unpack(request([item], 0.2)))
        except LLMError as error:
            error_code = error.code
            reject(stage, error_code)
            if error_code not in _RECOVERABLE:
                break
    return result, error_code


def _draft_batch(topic, batch, passages):
    def request(group, temperature):
        evidence = {label: passages[label - 1] for entry in group for label in entry.sources}
        instructions = (
            "Write one short Vietnamese learning objective and 1–5 concise key_knowledge bullets per "
            "assigned subtopic, retaining English DSA terms. Include only facts the cited passages support. "
            "Stay directly relevant to the requested topic. Skip a subtopic if its assigned evidence does "
            "not teach it. Use the assigned id as topic_id. Copy a short supporting quote in the original "
            "source language. Keep source labels out of objective and key_knowledge. "
            f"Assigned topics: {json.dumps([asdict(entry) for entry in group], ensure_ascii=False)}."
        )
        return generate_study_json(
            topic, evidence, instructions, task="revision", stage="roadmap.draft",
            max_tokens=min(2600, 700 + 280 * len(group)), row_model=RoadmapDraft, temperature=temperature,
        )

    return _request_rows(batch, request, "roadmap.draft", lambda entry: entry.id)


_QUOTE_WATERMARK_RE = re.compile(
    r"(?:lOMoARcPSD\|\d+|Scan to open on Studeersnel|Downloaded by\s+\S+|TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN|BAN HỌC TẬP CÔNG NGHỆ PHẦN MỀM)",
    re.I,
)
_QUOTE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n{1,}")
_QUOTE_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "can", "will",
    "của", "và", "các", "một", "trong", "cho", "với", "được", "trên", "từ", "khi", "như", "này", "đó", "là", "có",
})


def _content_tokens(text: str) -> set[str]:
    return {
        tok for tok in normalized_text(text).split()
        if len(tok) >= 3 and tok not in _QUOTE_STOPWORDS
    }


def _repair_support_quote(draft: RoadmapDraft, passages: list[dict], sources: set[int]) -> str | None:
    """Deterministically find a verbatim supporting span in cited passages when LLM quote has minor layout drift."""
    quote_tokens = _content_tokens(draft.support_quote)
    claim_tokens = _content_tokens(" ".join((draft.objective, *draft.key_knowledge)))
    if not quote_tokens and not claim_tokens:
        return None
    best_span: str | None = None
    best_score = 0.0
    for label in sorted(sources):
        passage_text = str(passages[label - 1].get("text") or "")
        for raw_seg in _QUOTE_SPLIT_RE.split(passage_text):
            seg = raw_seg.strip()
            if len(seg) < 24 or _QUOTE_WATERMARK_RE.search(seg):
                continue
            if len(seg) > 280:
                seg = seg[:280].rsplit(" ", 1)[0].strip()
            if not supports_quote(seg, passage_text):
                continue
            seg_tokens = _content_tokens(seg)
            if not seg_tokens:
                continue
            q_overlap = len(quote_tokens & seg_tokens)
            c_overlap = len(claim_tokens & seg_tokens)
            q_recall = (q_overlap / len(quote_tokens)) if quote_tokens else 0.0
            if q_recall >= 0.35 or (q_overlap >= 2 and c_overlap >= 3) or c_overlap >= 4:
                score = q_recall * 4.0 + q_overlap * 0.6 + c_overlap * 0.5
                if score > best_score:
                    best_score = score
                    best_span = seg
    return best_span


def _valid_drafts(raw_rows, batch, passages):
    allowed = {entry.id: set(entry.sources) for entry in batch}
    accepted, seen = {}, set()
    for raw in raw_rows:
        draft = validate_row(RoadmapDraft, normalize_row(raw), "roadmap.content")
        if draft is None:
            continue
        if draft.topic_id in seen:
            reject("roadmap.content", "duplicate_topic")
            accepted.pop(draft.topic_id, None)
            continue
        seen.add(draft.topic_id)
        sources = set(draft.sources)
        text = (draft.objective, *draft.key_knowledge)
        if len(sources) != len(draft.sources) or not sources <= allowed.get(draft.topic_id, set()):
            reject("roadmap.citation", "invalid_topic_sources")
            record_verification_trace("roadmap.draft", topic_id=draft.topic_id, status="rejected", reason="invalid_topic_sources")
            continue
        if not any(supports_quote(draft.support_quote, passages[label - 1]["text"]) for label in sources):
            repaired = _repair_support_quote(draft, passages, sources)
            if repaired is not None:
                draft = draft.model_copy(update={"support_quote": repaired})
            else:
                reject("roadmap.quote", "unsupported_excerpt")
                record_verification_trace("roadmap.draft", topic_id=draft.topic_id, status="rejected", reason="unsupported_excerpt")
                continue
        if not all(normalized_text(line) and not _SOURCE_LABEL.search(line) for line in text):
            reject("roadmap.content", "invalid_learning_text")
            record_verification_trace("roadmap.draft", topic_id=draft.topic_id, status="rejected", reason="invalid_learning_text")
        else:
            accepted[draft.topic_id] = draft
            record_verification_trace("roadmap.draft", topic_id=draft.topic_id, status="accepted")
    return accepted


def _review_drafts(topic, drafts, batch, passages):
    titles = {entry.id: entry.title for entry in batch}

    def request(group, temperature):
        evidence = {label: passages[label - 1] for draft in group for label in draft.sources}
        claims = [{"title": titles[draft.topic_id], **draft.model_dump(exclude={"support_quote"})}
                  for draft in group]
        instructions = (
            "Audit each roadmap step against the requested topic. Its title must be a concise concept name. "
            "Set on_topic to true only when the title, objective and every bullet directly teach the requested "
            "topic or a supported subtopic. Set supported to "
            "true only when the objective and every bullet are warranted by that step's cited passages "
            "and written in Vietnamese (English DSA terms are allowed). A merely related quote is not enough. "
            "Use only the supplied passages. Return topic_id, on_topic and supported for each audited step. "
            f"Steps to audit: {json.dumps(claims, ensure_ascii=False)}."
        )
        return generate_study_json(
            topic, evidence, instructions, task="revision", stage="roadmap.review",
            max_tokens=min(1100, 350 + 120 * len(group)), row_model=RoadmapReview, temperature=temperature,
        )

    raw_reviews, error_code = _request_rows(list(drafts.values()), request, "roadmap.review", lambda draft: draft.topic_id)
    approved, seen = set(), set()
    for raw in raw_reviews:
        review = validate_row(RoadmapReview, normalize_row(raw, booleans=("on_topic", "supported")), "roadmap.review")
        if review is None or review.topic_id not in drafts:
            continue
        if review.topic_id not in seen and review.on_topic and review.supported:
            approved.add(review.topic_id)
            record_verification_trace(
                "roadmap.review",
                topic_id=review.topic_id,
                status="approved",
                verdict={"on_topic": review.on_topic, "supported": review.supported},
            )
        else:
            approved.discard(review.topic_id)
            reason = "duplicate_review" if review.topic_id in seen else "off_topic_or_unsupported"
            reject("roadmap.review", reason)
            record_verification_trace(
                "roadmap.review",
                topic_id=review.topic_id,
                status="rejected",
                reason=reason,
                verdict={"on_topic": review.on_topic, "supported": review.supported},
            )
        seen.add(review.topic_id)
    return {identifier: drafts[identifier] for identifier in approved}, error_code


def generate_roadmap(topic, evidence, *, has_documents=False):
    no_match = f"Không tìm thấy đoạn tài liệu phù hợp để lập lộ trình cho chủ đề “{topic}” trong phiên này."
    if not evidence:
        answer = no_match if has_documents else EMPTY_WORKSPACE_RESPONSE
        return RoadmapResponse(query=topic, answer=answer, confidence_score=0.0, generation_mode="abstained")
    sq = assess_passages_source_quality(evidence)
    source_conflict_filtered = bool(sq.defective_chunk_ids)
    if source_conflict_filtered:
        evidence = list(sq.safe_passages)
        if not evidence:
            return RoadmapResponse(
                query=topic,
                answer=(
                    f"Không thể lập lộ trình khẳng định cho chủ đề “{topic}” vì các đoạn tài liệu "
                    "phù hợp chứa lỗi học thuật nguồn đã xác nhận."
                ),
                confidence_score=0.0,
                generation_mode="abstained",
                warnings=["Phát hiện lỗi học thuật trong tài liệu nguồn; không sử dụng để sinh lộ trình khẳng định."],
            )
    started = monotonic()
    catalog, passages = build_curriculum(evidence, topic)
    if not catalog:
        return RoadmapResponse(query=topic, answer=no_match,
                               confidence_score=0.0, generation_mode="abstained")
    graph = curriculum_dependencies(catalog, passages)
    ordered = order_topics(catalog, graph)
    contents, batches, error_code = {}, 0, None
    for batch in roadmap_batches(ordered, passages, graph=graph, topic=topic):
        batches += 1
        raw, draft_error = _draft_batch(topic, batch, passages)
        drafts = _valid_drafts(raw, batch, passages)
        review_error = None
        if drafts:
            approved, review_error = _review_drafts(topic, drafts, batch, passages)
            contents.update(approved)
        failure = review_error or draft_error
        if failure:
            error_code = failure
            if failure not in _RECOVERABLE:
                break

    completed, fingerprints, items, skipped = set(), set(), [], []
    missing_prerequisites = False
    for entry in ordered:
        draft = contents.get(entry.id)
        if draft is None:
            skipped.append(entry.title)
            continue
        fingerprint = normalized_text(" ".join((draft.objective, *draft.key_knowledge)))
        if fingerprint in fingerprints:
            reject("roadmap.assembly", "repeated_learning_content")
            skipped.append(entry.title)
            continue
        fingerprints.add(fingerprint)
        prerequisites = [parent for parent in graph[entry.id] if parent in completed]
        missing_prerequisites |= len(prerequisites) != len(graph[entry.id])
        items.append(RoadmapItem(id=entry.id, title=entry.title, prerequisites=prerequisites,
                                 **draft.model_dump(exclude={"topic_id"})))
        completed.add(entry.id)

    covered_keys = {_canonical_topic_key(item.title) for item in items}
    dedup_skipped: list[str] = [
        t for t in filter_meaningful_uncovered_topics(skipped)
        if _canonical_topic_key(t) not in covered_keys
    ]
    seen_skipped_keys: set[str] = {_canonical_topic_key(t) for t in dedup_skipped}

    missing_goal_subtopics: list[str] = []
    for req in explicit_goal_subtopics(topic):
        k = _canonical_topic_key(req)
        if k not in covered_keys:
            missing_goal_subtopics.append(req)
            if k not in seen_skipped_keys:
                seen_skipped_keys.add(k)
                dedup_skipped.append(req)

    logger.info("roadmap stage=final batches=%d accepted=%d topics=%d elapsed_ms=%.1f", batches, len(items),
                len(catalog), (monotonic() - started) * 1000)
    if not items:
        code = error_code or "invalid_output"
        return RoadmapResponse(query=topic, answer=ERROR_MESSAGES[code], confidence_score=0.0,
                               generation_mode="unavailable", generation_error=code, uncovered_topics=dedup_skipped)
    warnings = []
    if source_conflict_filtered:
        warnings.append("Một số đoạn tài liệu nguồn chứa lỗi học thuật đã biết đã bị loại khỏi lộ trình.")
    if missing_goal_subtopics:
        warnings.append(
            f"Thiếu bằng chứng xác minh cho một số chủ đề cốt lõi trong mục tiêu: {', '.join(missing_goal_subtopics)}."
        )
    if missing_prerequisites:
        warnings.append("Một số kiến thức tiên quyết chưa được xác minh; xem các mục chưa được bao phủ.")
    if dedup_skipped:
        warnings.append("Một số mục chưa có nội dung được xác minh hoặc vượt giới hạn nguồn.")
    if error_code:
        warnings.append(ERROR_MESSAGES[error_code])
    labels = [label for item in items for label in item.sources]
    fields = grounded_fields(topic, f"Lộ trình ôn tập: {topic}", passages, "hybrid_rerank", "llm", labels)
    return RoadmapResponse(**fields, items=items, uncovered_topics=dedup_skipped, warnings=warnings,
                           generation_error=error_code)
