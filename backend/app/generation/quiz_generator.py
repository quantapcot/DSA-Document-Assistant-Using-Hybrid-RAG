"""Draft and verify one grounded quiz for a single topic."""
import json
import logging
from collections import Counter
from difflib import SequenceMatcher
import re
from time import monotonic
from uuid import uuid4

from pydantic import BaseModel, Field, PrivateAttr

from app.core.config import settings
from app.core.telemetry import record_verification_trace, study_metrics
from app.document_processing.source_quality import assess_passages_source_quality
from app.orchestration.study_evidence import normalized_text
from app.schemas.contracts import QuizContent, QuizQuestion, QuizResponse

from .abstention import EMPTY_WORKSPACE_RESPONSE, topic_missing_response
from .citations import citations_for_labels
from .llm_client import ERROR_MESSAGES, LLMError, quiz_provider_calls, request_deadline
from .quiz_blueprint import build_compact_evidence_digest, build_question_blueprints
from .quiz_solvers import build_deterministic_questions, verify_deterministic_problem
from .rag_engine import generate_study_json, grounded_fields
from .study_output import normalize_row, reject, rows, supports_quote, validate_row

logger = logging.getLogger(__name__)
MAX_PASSES = 3
MIN_REFILL_SECONDS = 10
RETRYABLE_OUTPUT = {"invalid_json", "truncated_json"}
_HIDDEN_REFERENCE = re.compile(
    r"\b(?:according to (?:the )?(?:provided |above )?(?:text|document|passage|source)|"
    r"based on (?:the )?(?:provided |above )?(?:text|document|passage|source)|"
    r"(?:shown|mentioned|described) (?:above|in the (?:document|text|passage))|"
    r"(?:theo|trong) (?:tài liệu|văn bản|đoạn trích|đoạn văn|nguồn)\b|"
    r"dựa (?:vào|trên) (?:tài liệu|đoạn trích|văn bản)|"
    r"(?:như|được) (?:trình bày|minh họa|nêu) (?:ở |phía )?trên|(?:hình|bảng|đoạn) (?:ở )?trên)\b"
)


_TREE_TOPIC_RE = re.compile(r"\b(?:bst|binary search tree|avl|b-?tree|cây nhị phân tìm kiếm|cây avl)\b", re.I)
_ARRAY_BSEARCH_ONLY_RE = re.compile(
    r"\b(?:binary search|tìm kiếm nhị phân)\b.*\b(?:mảng đã sắp xếp|sorted array)\b", re.I
)


def check_quiz_topic_alignment(topic: str, stem: str) -> tuple[bool, str | None]:
    """Reject clear cross-topic drift (e.g., Binary Search on a sorted array under a BST/Tree topic)."""
    if _TREE_TOPIC_RE.search(topic or "") and _ARRAY_BSEARCH_ONLY_RE.search(stem or ""):
        if not _TREE_TOPIC_RE.search(stem or ""):
            return False, "topic_mismatch_array_binary_search_under_tree_topic"
    return True, None


class Candidate(QuizContent):
    slot: int = Field(strict=True, ge=1)
    # Deterministic calculation/trace questions are generated via Python templates (quiz_solvers.py),
    # keeping Groq's strict json_schema compact without 8-field ProblemSpec overhead.
    _problem_spec: dict | None = PrivateAttr(default=None)

    @property
    def problem_spec(self) -> dict | None:
        return self._problem_spec


class Verification(BaseModel):
    slot: int = Field(strict=True, ge=1)
    correct_index: int = Field(strict=True, ge=0, le=3)
    unique_answer: bool = Field(strict=True)
    on_topic: bool = Field(strict=True)
    self_contained: bool = Field(strict=True)
    vietnamese: bool = Field(strict=True)
    source: int = Field(strict=True, ge=1)
    quote: str = Field(min_length=20)


class ExplanationCheck(BaseModel):
    slot: int = Field(strict=True, ge=1)
    supported: bool = Field(strict=True)
    distinct: bool = Field(strict=True)


def _ask(calls, stage, query, evidence, instructions, **options):
    if monotonic() >= request_deadline.get():
        raise LLMError("timeout")
    calls[stage] += 1
    started = monotonic()
    try:
        return generate_study_json(query, evidence, instructions, stage=stage, **options)
    finally:
        logger.info("quiz stage=%s call=%d elapsed_ms=%.1f", stage, calls[stage],
                    (monotonic() - started) * 1000)


_COMPLEXITY_TOKEN_RE = re.compile(r"\b[OΘΩ]\s*\([^)]+\)|\d+", re.I)
_CONTRASTING_DSA_TERMS = frozenset({
    "queue", "stack", "heap", "bfs", "dfs", "fifo", "lifo", "bst", "avl", "hash",
    "left", "right", "trái", "phải", "min", "max", "tăng", "giảm", "nhỏ", "lớn",
    "trước", "giữa", "sau", "preorder", "inorder", "postorder", "nlr", "lnr", "lrn",
    "âm", "dương", "không", "chỉ", "ngắn", "dài", "đầu", "cuối", "gốc", "lá",
    "hàng", "đợi", "ngăn", "xếp", "vô", "hướng", "kề", "trận", "đơn", "kép",
})
_QUIZ_QUOTE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n{1,}")
_QUIZ_QUOTE_WATERMARK_RE = re.compile(
    r"(?:lOMoARcPSD\|\d+|Scan to open on Studeersnel|Downloaded by\s+\S+|TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN|BAN HỌC TẬP CÔNG NGHỆ PHẦN MỀM)",
    re.I,
)
_QUIZ_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "can", "will",
    "của", "và", "các", "một", "trong", "cho", "với", "được", "trên", "từ", "khi", "như", "này", "đó", "là", "có",
})


def _repair_quiz_quote(report: Verification, question: Candidate, passage_text: str) -> str | None:
    """Deterministically find a verbatim supporting span in the cited passage when checker quote has layout drift."""
    q_tokens = {t for t in normalized_text(report.quote).split() if len(t) >= 3 and t not in _QUIZ_STOPWORDS}
    c_tokens = {
        t for t in normalized_text(" ".join((question.question, question.options[report.correct_index], question.explanation))).split()
        if len(t) >= 3 and t not in _QUIZ_STOPWORDS
    }
    if not q_tokens and not c_tokens:
        return None
    best_span: str | None = None
    best_score = 0.0
    for raw_seg in _QUIZ_QUOTE_SPLIT_RE.split(passage_text or ""):
        seg = raw_seg.strip()
        if len(seg) < 24 or _QUIZ_QUOTE_WATERMARK_RE.search(seg):
            continue
        if len(seg) > 280:
            seg = seg[:280].rsplit(" ", 1)[0].strip()
        if not supports_quote(seg, passage_text):
            continue
        seg_tokens = {t for t in normalized_text(seg).split() if len(t) >= 3 and t not in _QUIZ_STOPWORDS}
        if not seg_tokens:
            continue
        q_ov = len(q_tokens & seg_tokens)
        c_ov = len(c_tokens & seg_tokens)
        q_rec = (q_ov / len(q_tokens)) if q_tokens else 0.0
        if q_rec >= 0.35 or (q_ov >= 2 and c_ov >= 3) or c_ov >= 4:
            score = q_rec * 4.0 + q_ov * 0.6 + c_ov * 0.5
            if score > best_score:
                best_score = score
                best_span = seg
    return best_span


def _options_semantically_overlapping(options: list[str]) -> bool:
    """Detect trivially restated or high-overlap options that risk dual-valid ambiguity."""
    norms = [normalized_text(opt) for opt in options]
    for i in range(len(norms)):
        for j in range(i + 1, len(norms)):
            a, b = norms[i], norms[j]
            if not a or not b:
                return True
            if a == b:
                return True
            # Reject exact DSA acronym synonym pairs across two distinct options (e.g. LIFO vs FILO, FIFO vs LILO)
            low_a, low_b = f" {a} ", f" {b} "
            for s1, s2 in (("lifo", "filo"), ("fifo", "lilo")):
                if (f" {s1} " in low_a and f" {s2} " in low_b) or (f" {s2} " in low_a and f" {s1} " in low_b):
                    return True
            # Distinct ordered list/sequence options (e.g. [A, B, C, D, E, F] vs [A, B, D, E, C, F]) are order-sensitive
            if options[i].strip().startswith("[") and options[j].strip().startswith("["):
                continue
            # Distinct numeric / Big-O expressions are legitimately contrasting options (e.g. O(n) vs O(log n))
            nums_a = _COMPLEXITY_TOKEN_RE.findall(options[i])
            nums_b = _COMPLEXITY_TOKEN_RE.findall(options[j])
            if nums_a != nums_b:
                continue
            words_a, words_b = set(a.split()), set(b.split())
            # Distinct DSA primitives/directions on BOTH sides (e.g. Queue vs Stack, Left vs Right) are contrasting
            if ((words_a - words_b) & _CONTRASTING_DSA_TERMS) and ((words_b - words_a) & _CONTRASTING_DSA_TERMS):
                continue
            if len(words_a) >= 4 and len(words_b) >= 4:
                jaccard = len(words_a & words_b) / len(words_a | words_b)
                if jaccard >= 0.85:
                    return True
    return False


def _candidates(payload, pending, source_count):
    stage = "quiz.candidate"
    started = monotonic()
    normalized = [normalize_row(item, integers=("slot", "correct_index"))
                  for item in rows(payload, stage, "questions")[:len(pending)]]
    slots = [item.get("slot") if isinstance(item, dict) else None for item in normalized]
    # Some refill responses number the entire batch from 1. Only remap a
    # complete sequential numbering, never an ambiguous or repeated slot.
    if (all(type(slot) is int for slot in slots) and slots == list(range(1, len(slots) + 1))
            and not set(slots) <= set(pending)):
        for item, slot in zip(normalized, pending):
            item["slot"] = slot
    accepted = {}
    for item in normalized:
        raw_spec = item.get("problem_spec") if isinstance(item, dict) else None
        question = validate_row(Candidate, item, stage)
        if question is None:
            continue
        if isinstance(raw_spec, dict):
            question._problem_spec = raw_spec
        options = {normalized_text(option) for option in question.options}
        if question.slot not in pending:
            reason = "unassigned_slot"
        elif question.slot in accepted:
            reason = "duplicate_slot"
        elif not normalized_text(question.question) or len(options) != 4 or "" in options:
            reason = "empty_question_or_non_distinct_options"
        elif _options_semantically_overlapping(question.options):
            reason = "semantically_overlapping_options"
        elif any(_HIDDEN_REFERENCE.search(normalized_text(text)) for text in (question.question, *question.options)):
            reason = "hidden_source_reference"
        elif len(set(question.sources)) != len(question.sources) or max(question.sources) > source_count:
            reason = "invalid_citations"
        else:
            accepted[question.slot] = question
            record_verification_trace(stage, slot=question.slot, status="accepted")
            continue
        reject(stage, reason, slot=question.slot)
        record_verification_trace(stage, slot=question.slot, status="rejected", reason=reason)
    for slot in pending:
        if slot not in accepted:
            reject(stage, "no_valid_candidate", slot=slot)
    logger.info("quiz stage=candidate_validation accepted=%d elapsed_ms=%.1f",
                len(accepted), (monotonic() - started) * 1000)
    return list(accepted.values())


def _reports(payload, slots, model, stage, *, integers, booleans):
    reports, seen = {}, set()
    for item in rows(payload, stage, "checks", "results"):
        item = normalize_row(item, integers=integers, booleans=booleans)
        check = validate_row(model, item, stage)
        if check is None:
            continue
        if check.slot not in slots:
            reject(stage, "unassigned_slot", slot=check.slot)
        elif check.slot in seen:
            reject(stage, "duplicate_report", slot=check.slot)
            reports.pop(check.slot, None)
        else:
            seen.add(check.slot)
            reports[check.slot] = check
    return reports


def _trim_passage_for_stage(text: str, max_chars: int, required_quotes: list[str] | None = None) -> str:
    """Trim a passage for a downstream verification stage without dropping required quotes or mid-sentence conditions."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    # Prefer ending at a sentence boundary within max_chars
    head = cleaned[:max_chars]
    last_stop = max(head.rfind(". "), head.rfind("; "), head.rfind("\n"))
    trimmed = head[: last_stop + 1].strip() if last_stop >= int(max_chars * 0.6) else head.rsplit(" ", 1)[0].strip()
    if required_quotes:
        low_trimmed = trimmed.casefold()
        for q in required_quotes:
            q_clean = " ".join(q.split()).strip()
            if q_clean and q_clean.casefold() not in low_trimmed:
                idx = cleaned.casefold().find(q_clean.casefold())
                if idx != -1:
                    start = max(0, idx - 60)
                    end = min(len(cleaned), idx + len(q_clean) + 80)
                    snippet = cleaned[start:end].strip()
                    trimmed = f"{trimmed} ... {snippet}"
                    low_trimmed = trimmed.casefold()
    return trimmed


def _cited_passages(evidence, candidates, *, max_chars: int | None = None, required_quotes: dict[int, list[str]] | None = None):
    labels = sorted({label for question in candidates for label in question.sources})
    result = {}
    for label in labels:
        item = evidence[label - 1]
        if max_chars is not None and isinstance(item.get("text"), str) and len(item["text"]) > max_chars:
            quotes = (required_quotes or {}).get(label)
            result[label] = {**item, "text": _trim_passage_for_stage(item["text"], max_chars, quotes)}
        else:
            result[label] = item
    return result


def _check_answers(topic, candidates, evidence, calls, *, slot_reasons=None):
    stage = "quiz.checker"
    # Only the stem, choices and source labels go to the independent solver.
    fields = {"slot", "question", "options", "sources"}
    inputs = [candidate.model_dump(include=fields) for candidate in candidates]
    review = _ask(
        calls, stage, json.dumps(inputs, ensure_ascii=False),
        _cited_passages(evidence, candidates),
        f"Independently solve every question for topic {json.dumps(topic, ensure_ascii=False)}. "
        "Use only each question's cited sources. Check every option, including ambiguity or unstated assumptions. "
        "Check whether the learner can answer from the stem and options alone. Set self_contained to false "
        "if inputs, a diagram, a table, a convention or an unseen passage are needed. Set vietnamese to true only "
        "when the stem is in Vietnamese and the options are Vietnamese or mathematical/DSA terms. "
        "For every slot return integers slot, correct_index (zero-based) and source (a cited label), "
        "JSON booleans unique_answer, on_topic, self_contained and vietnamese. Copy a short contiguous "
        "quote in the original source language. Echo all input slots.",
        task="quiz_verification", max_tokens=min(1600, 350 + 250 * len(candidates)),
        row_model=Verification, array_key="checks",
    )
    checks = _reports(review, {candidate.slot for candidate in candidates}, Verification, stage,
                      integers=("slot", "correct_index", "source"),
                      booleans=("unique_answer", "on_topic", "self_contained", "vietnamese"))
    started = monotonic()
    solved = []
    for question in candidates:
        report = checks.get(question.slot)
        if report is None:
            reason = "missing_report"
        elif not report.unique_answer:
            reason = "answer_not_unique"
        elif not report.on_topic or not check_quiz_topic_alignment(topic, question.question)[0]:
            reason = "off_topic"
        elif not report.self_contained:
            reason = "missing_question_context"
        elif not report.vietnamese:
            reason = "non_vietnamese_question"
        elif report.correct_index != question.correct_index:
            reason = "answer_mismatch"
        elif report.source not in question.sources:
            reason = "uncited_source"
        elif not supports_quote(report.quote, evidence[report.source - 1]["text"]):
            repaired = _repair_quiz_quote(report, question, evidence[report.source - 1]["text"])
            if repaired is not None:
                report = report.model_copy(update={"quote": repaired})
                solved.append((question, report))
                record_verification_trace(stage, slot=question.slot, status="accepted")
                continue
            reject("quiz.quote", "unsupported_excerpt", slot=question.slot, source=report.source)
            record_verification_trace("quiz.quote", slot=question.slot, status="rejected", reason="unsupported_excerpt")
            if slot_reasons is not None:
                slot_reasons.setdefault(question.slot, []).append("unsupported_excerpt")
            continue
        else:
            solved.append((question, report))
            record_verification_trace(stage, slot=question.slot, status="accepted")
            continue
        reject(stage, reason, slot=question.slot)
        record_verification_trace(stage, slot=question.slot, status="rejected", reason=reason)
        if slot_reasons is not None:
            slot_reasons.setdefault(question.slot, []).append(reason)
    logger.info("quiz stage=quote accepted=%d elapsed_ms=%.1f", len(solved), (monotonic() - started) * 1000)
    return solved


def _review_explanations(solved, evidence, approved, calls, *, slot_reasons=None):
    if not solved:
        return []
    stage = "quiz.explanation"
    candidates = [question for question, _ in solved]
    inputs = [{
        "slot": question.slot, "question": question.question, "options": question.options,
        "verified_answer": question.options[report.correct_index],
        "explanation": question.explanation, "sources": question.sources,
        "verified_quote": report.quote,
    } for question, report in solved]
    previous = [{"question": question.question, "answer": question.options[question.correct_index]}
                for question in approved.values()]
    required_quotes: dict[int, list[str]] = {}
    for _, report in solved:
        if report.quote:
            required_quotes.setdefault(report.source, []).append(report.quote)
    review = _ask(
        calls, stage, json.dumps({"questions": inputs, "previous": previous}, ensure_ascii=False),
        _cited_passages(evidence, candidates, max_chars=820, required_quotes=required_quotes),
        "Audit every question. Set supported to true only if its explanation justifies the verified answer "
        "without unsupported claims and each cited source supports the question or explanation. "
        "Set distinct to false if it tests the same fact or reasoning as a previous question, even if "
        "paraphrased, translated, reversed or reordering the options. For redundant questions in this "
        "batch, mark at most one distinct. Different facts about the same topic are allowed. "
        "Check that the explanation is in Vietnamese with English DSA terms allowed. "
        "Return slot and booleans supported and distinct. Echo all input slots.",
        task="quiz_verification", max_tokens=min(1000, 250 + 150 * len(solved)),
        row_model=ExplanationCheck, array_key="checks",
    )
    reports = _reports(review, {question.slot for question in candidates}, ExplanationCheck, stage,
                       integers=("slot",), booleans=("supported", "distinct"))
    kept = []
    for question, verification in solved:
        report = reports.get(question.slot)
        if report is None:
            reason = "missing_report"
        elif not report.supported:
            reason = "unsupported_explanation"
        elif not report.distinct:
            reason = "repeated_question"
        else:
            kept.append((question, verification))
            record_verification_trace(stage, slot=question.slot, status="accepted")
            continue
        reject(stage, reason, slot=question.slot)
        record_verification_trace(stage, slot=question.slot, status="rejected", reason=reason)
        if slot_reasons is not None:
            slot_reasons.setdefault(question.slot, []).append(reason)
    return kept


def _verify_deterministic_candidates(candidates, evidence):
    """Verify supported structured calculation/trace candidates deterministically (never exec/eval)."""
    det_solved = []
    remaining = []
    for candidate in candidates:
        spec = candidate.problem_spec
        if not isinstance(spec, dict) or not spec.get("solver_kind") or spec.get("solver_kind") == "none":
            remaining.append(candidate)
            continue
        res = verify_deterministic_problem(spec)
        if not res.get("supported"):
            remaining.append(candidate)
            continue
        expected_str = str(res["answer"]).strip().casefold()
        correct_opt = candidate.options[candidate.correct_index].strip().casefold()
        other_opts = [opt.strip().casefold() for i, opt in enumerate(candidate.options) if i != candidate.correct_index]
        # Consistency check: deterministic answer must match correct option and NOT any distractor
        if expected_str not in correct_opt or any(expected_str in o for o in other_opts):
            reject("quiz.solver", "deterministic_answer_mismatch", slot=candidate.slot)
            continue
        src_label = candidate.sources[0]
        src_text = str(evidence[src_label - 1].get("text") or "").strip()
        quote = " ".join(src_text.split())[:120]
        if len(quote) < 20:
            remaining.append(candidate)
            continue
        det_solved.append((
            candidate,
            Verification(
                slot=candidate.slot,
                correct_index=candidate.correct_index,
                unique_answer=True,
                on_topic=True,
                self_contained=True,
                vietnamese=True,
                source=src_label,
                quote=quote,
            ),
        ))
        if metrics := study_metrics.get():
            metrics.deterministic_verified += 1
    return det_solved, remaining


def _is_structurally_valid_question(question: QuizQuestion) -> bool:
    """Fail-closed final structural guard: never allow a malformed question into the output set."""
    if not normalized_text(question.question) or not normalized_text(question.explanation):
        return False
    if len(question.options) != 4 or not (0 <= question.correct_index <= 3):
        return False
    norm_opts = [normalized_text(opt) for opt in question.options]
    if any(not o for o in norm_opts) or len(set(norm_opts)) != 4:
        return False
    if _options_semantically_overlapping(question.options):
        return False
    if any(_HIDDEN_REFERENCE.search(normalized_text(text)) for text in (question.question, *question.options)):
        return False
    if not question.sources or not question.evidence:
        return False
    return True


def _draft_batch(
    topic,
    evidence,
    pending,
    approved,
    calls,
    attempt,
    *,
    concept_names=None,
    failed_attributes=None,
    slot_feedback=None,
):
    blueprints = build_question_blueprints(
        topic,
        evidence,
        pending,
        concept_names=concept_names,
        attempt=attempt,
        failed_attributes=failed_attributes,
    )
    compact_evidence = build_compact_evidence_digest(evidence, blueprints, attempt=attempt)
    plan_summary = [
        {
            "slot": bp.slot,
            "concept": bp.concept_name,
            "type": bp.dsa_attribute,
            "level": bp.cognitive_level,
            "sources": bp.source_labels,
        }
        for bp in blueprints
    ]
    instructions = (
        f"Make a quiz about the student's single topic. Slots: {json.dumps(pending)}. "
        f"Blueprint: {json.dumps(plan_summary, ensure_ascii=False)}. "
        "Draft one distinct question per slot when the sources support it. Skip unsupported slots. "
        "Write in Vietnamese, retaining standard English DSA terms. Distinguish theoretical questions "
        "from calculation/trace questions. Include all inputs, conventions, and algorithm preconditions "
        "(e.g., sorted input for Binary Search, non-negative weights for Dijkstra, average vs worst case, "
        "load-factor/collision assumptions for Hashing). Define every symbol or variable (such as Q, B, M, D, h, V, E) "
        "explicitly inside the question stem before using it. Never refer to a source, hidden passage, figure "
        "or example not shown in the stem. Use four mutually exclusive, plausible options with exactly one "
        "correct answer (never write two equivalent restatements). Cite ONLY the exact 1–2 source labels that "
        "directly support the stem and explanation (never pad with loosely related secondary sources). Use concise wording and "
        "avoid fill-in-the-blank questions. Return slot, question, options, correct_index, explanation and sources. "
        "Copy slot numbers exactly. correct_index is zero-based. "
        f"Ask about different facts than these accepted questions: "
        f"{json.dumps([question.question for question in approved.values()], ensure_ascii=False)}."
    )
    if attempt:
        feedback_items = {
            slot: reasons[-2:]
            for slot, reasons in (slot_feedback or {}).items()
            if slot in pending and reasons
        }
        feedback_clause = (
            f" Fix previous rejection reasons per slot: {json.dumps(feedback_items, ensure_ascii=False)}."
            if feedback_items
            else ""
        )
        # New draft prompts avoid replaying a cached answer on an identical refill.
        instructions += (
            f" Refill {attempt} ({uuid4().hex[:8]}). Use other facts and clearly grounded questions "
            f"for these slots.{feedback_clause}"
        )
    payload = _ask(calls, "quiz.candidate", topic, compact_evidence, instructions, task="quiz_generation",
                   max_tokens=700 + 300 * len(pending), temperature=0.7 if attempt else 0.0,
                   row_model=Candidate, array_key="questions")
    return _candidates(payload, pending, len(evidence)), blueprints


def _commit_verified_question(
    approved: dict[int, QuizQuestion],
    fingerprints: list[str],
    topic: str,
    evidence: list[dict],
    question: Candidate,
    report: Verification,
) -> bool:
    fingerprint = normalized_text(question.question)
    if any(SequenceMatcher(None, fingerprint, prior).ratio() >= .90 for prior in fingerprints):
        reject("quiz.final", "duplicate_question", slot=question.slot)
        record_verification_trace("quiz.final", slot=question.slot, status="rejected", reason="duplicate_question")
        return False
    # Keep ONLY the checker-verified supporting source label to prevent secondary over-citation (Phase A3)
    verified_labels = [report.source] if report.source in question.sources else list(question.sources[:1])
    verified_set = set(verified_labels)
    trimmed_labels = set(question.sources) - verified_set
    # Remove ONLY dangling inline [k] citation markers whose source label was actually trimmed out,
    # preserving array indexing (a[0]) and single-element list literals (e.g. [7] in queue trace).
    if trimmed_labels:
        cleaned_explanation = re.sub(
            r"(?:\s*\((?:và\s+)?\[\d+\]\)|\s*(?:và|,)\s*\[\d+\]|(?<!\w)\[\d+\])",
            lambda m: ""
            if any(int(num) in trimmed_labels for num in re.findall(r"\d+", m.group(0)))
            else m.group(0),
            question.explanation,
        )
    else:
        cleaned_explanation = question.explanation
    cleaned_explanation = re.sub(r"\s{2,}", " ", cleaned_explanation).strip()
    if not cleaned_explanation:
        cleaned_explanation = f"Đáp án được hỗ trợ trực tiếp bởi nguồn [{verified_labels[0]}]."
    sources = citations_for_labels(evidence, verified_labels)
    sources = [source.model_copy(update={"snippet": report.quote}) if source.label == report.source
               else source for source in sources]
    built = QuizQuestion(
        **question.model_dump(exclude={"slot", "problem_spec", "sources", "explanation"}),
        explanation=cleaned_explanation or question.explanation,
        sources=verified_labels,
        topic=topic,
        evidence=sources,
    )
    if not _is_structurally_valid_question(built):
        reject("quiz.final", "structural_guard_failed", slot=question.slot)
        record_verification_trace("quiz.final", slot=question.slot, status="rejected", reason="structural_guard_failed")
        return False
    fingerprints.append(fingerprint)
    approved[question.slot] = built
    return True


def _verified_questions(topic, evidence, count, calls, *, concept_names=None):
    approved, fingerprints = {}, []
    failure = None
    failed_attributes: dict[int, set[str]] = {}
    slot_reasons: dict[int, list[str]] = {}
    for attempt in range(MAX_PASSES):
        pending = [slot for slot in range(1, count + 1) if slot not in approved]
        if not pending:
            break
        if attempt and request_deadline.get() - monotonic() < MIN_REFILL_SECONDS:
            failure = "timeout"
            break
        if attempt and (metrics := study_metrics.get()):
            metrics.content_retries += 1
        logger.info("quiz pass=%d pending=%d", attempt + 1, len(pending))
        try:
            llm_pending = pending
            if attempt == 0 and len(pending) >= 3:
                det_items = build_deterministic_questions(
                    topic, evidence, pending, concept_names=concept_names,
                    max_count=min(3, max(2, len(pending) - 2)),
                )
                det_slots = set()
                for item in det_items:
                    cand = Candidate(
                        slot=item["slot"],
                        question=item["question"],
                        options=item["options"],
                        correct_index=item["correct_index"],
                        explanation=item["explanation"],
                        sources=item["sources"],
                    )
                    ver = Verification(
                        slot=item["slot"],
                        correct_index=item["correct_index"],
                        unique_answer=True,
                        on_topic=True,
                        self_contained=True,
                        vietnamese=True,
                        source=item["sources"][0],
                        quote=item["quote"],
                    )
                    # Commit pure-Python deterministic templates directly into `approved` before
                    # drafting LLM slots so the LLM never duplicates them and never wastes tokens
                    # re-checking solver arithmetic in `_review_explanations`.
                    if _commit_verified_question(approved, fingerprints, topic, evidence, cand, ver):
                        det_slots.add(item["slot"])
                        if metrics := study_metrics.get():
                            metrics.deterministic_verified += 1
                        record_verification_trace(
                            "quiz.deterministic_template",
                            slot=item["slot"],
                            status="verified",
                            solver_kind=(item.get("problem_spec") or {}).get("solver_kind"),
                            problem_spec=item.get("problem_spec"),
                            repair_attempt=attempt,
                        )
                if det_slots:
                    llm_pending = [s for s in pending if s not in det_slots]

            candidates, blueprints = (
                _draft_batch(
                    topic,
                    evidence,
                    llm_pending,
                    approved,
                    calls,
                    attempt,
                    concept_names=concept_names,
                    failed_attributes=failed_attributes,
                    slot_feedback=slot_reasons,
                )
                if llm_pending else ([], [])
            )
            bp_by_slot = {bp.slot: bp.dsa_attribute for bp in blueprints}
            det_solved, remaining = _verify_deterministic_candidates(candidates, evidence) if candidates else ([], [])
            llm_solved = (
                _check_answers(topic, remaining, evidence, calls, slot_reasons=slot_reasons)
                if remaining else []
            )
            solved = sorted(det_solved + llm_solved, key=lambda pair: pair[0].slot)
            checked = _review_explanations(solved, evidence, approved, calls, slot_reasons=slot_reasons)
        except LLMError as error:
            failure = error.code
            reject("quiz.pass", error.code)
            if error.code in RETRYABLE_OUTPUT:
                continue
            break
        failure = None
        for question, report in checked:
            _commit_verified_question(approved, fingerprints, topic, evidence, question, report)
        # Track failed blueprint attributes so the next refill rotates away from stuck angles.
        for slot in llm_pending:
            if slot not in approved and slot in bp_by_slot:
                failed_attributes.setdefault(slot, set()).add(bp_by_slot[slot])

    # Phase A1: Deterministic refill for any remaining missing slots after LLM passes (0 extra LLM calls;
    # `_commit_verified_question` deduplicates strictly against `fingerprints`).
    missing_slots = [slot for slot in range(1, count + 1) if slot not in approved]
    if missing_slots and count >= 3:
        all_det = build_deterministic_questions(
            topic,
            evidence,
            list(range(1, count + 5)),
            concept_names=concept_names,
            max_count=count + 4,
        )
        slot_iter = iter(missing_slots)
        next_slot = next(slot_iter, None)
        for item in all_det:
            if next_slot is None:
                break
            cand = Candidate(
                slot=next_slot,
                question=item["question"],
                options=item["options"],
                correct_index=item["correct_index"],
                explanation=item["explanation"],
                sources=item["sources"],
            )
            ver = Verification(
                slot=next_slot,
                correct_index=item["correct_index"],
                unique_answer=True,
                on_topic=True,
                self_contained=True,
                vietnamese=True,
                source=item["sources"][0],
                quote=item["quote"],
            )
            if _commit_verified_question(approved, fingerprints, topic, evidence, cand, ver):
                if metrics := study_metrics.get():
                    metrics.deterministic_verified += 1
                record_verification_trace(
                    "quiz.deterministic_refill",
                    slot=next_slot,
                    status="verified",
                    solver_kind=(item.get("problem_spec") or {}).get("solver_kind"),
                    problem_spec=item.get("problem_spec"),
                )
                next_slot = next(slot_iter, None)
        if len(approved) == count:
            failure = None

    return [approved[slot] for slot in sorted(approved)], failure


def generate_quiz(topic, evidences, *, num_questions=5, workspace_empty=False, concept_names=None):
    started = monotonic()
    if not evidences:
        reason = EMPTY_WORKSPACE_RESPONSE if workspace_empty else topic_missing_response(topic)
        logger.info("quiz stage=final accepted=0 requested=%d provider_calls=0 reason=no_evidence", num_questions)
        return QuizResponse(
            query=topic, answer=f"Chỉ tạo được 0/{num_questions} câu đạt kiểm tra. {reason}",
            confidence_score=0.0, generation_mode="abstained", requested_count=num_questions,
        )

    sq = assess_passages_source_quality(evidences)
    if sq.defective_chunk_ids:
        evidences = list(sq.safe_passages)
        if not evidences:
            return QuizResponse(
                query=topic,
                answer=(
                    f"Chỉ tạo được 0/{num_questions} câu đạt kiểm tra. Các đoạn tài liệu truy xuất được "
                    "chứa lỗi học thuật nguồn đã xác nhận nên không được dùng để sinh câu hỏi khẳng định."
                ),
                confidence_score=0.0,
                generation_mode="abstained",
                requested_count=num_questions,
            )

    selected, budget = [], 6500
    for item in evidences:
        if budget < 250:
            break
        excerpt = item["text"][:min(950, budget)]
        selected.append({**item, "text": excerpt})
        budget -= len(excerpt)
    evidences = selected
    deadline = request_deadline.get()
    if deadline is None:
        deadline = started + settings.QUIZ_REQUEST_TIMEOUT
    # Leave time to report already verified questions before the HTTP deadline.
    margin = min(2.0, max(0.0, deadline - started) * .1)
    deadline_token = request_deadline.set(deadline - margin)
    provider_token = quiz_provider_calls.set(0)
    calls = Counter()
    try:
        questions, failure = _verified_questions(
            topic, evidences, num_questions, calls, concept_names=concept_names,
        )
    finally:
        provider_calls = quiz_provider_calls.get()
        quiz_provider_calls.reset(provider_token)
        request_deadline.reset(deadline_token)

    generated = len(questions)
    if generated < num_questions:
        reason = ERROR_MESSAGES[failure] if failure else (
            "Chưa đủ câu hỏi tự đầy đủ ngữ cảnh, khác ý và có đáp án được xác minh từ nguồn."
        )
        answer = f"Chỉ tạo được {generated}/{num_questions} câu đạt kiểm tra. {reason}"
        failure = failure or "invalid_output"
    else:
        answer = f"Đã tạo đủ {generated}/{num_questions} câu đạt kiểm tra."
    logger.info("quiz stage=final accepted=%d requested=%d llm_requests=%d provider_calls=%d "
                "elapsed_ms=%.1f reason=%s", generated, num_questions, sum(calls.values()), provider_calls,
                (monotonic() - started) * 1000, failure)
    if not questions:
        return QuizResponse(query=topic, answer=answer, confidence_score=0.0, generation_mode="unavailable",
                            requested_count=num_questions, generation_error=failure)
    labels = [label for question in questions for label in question.sources]
    fields = grounded_fields(topic, answer, evidences, "hybrid_rerank", "llm", labels)
    return QuizResponse(**fields, questions=questions, requested_count=num_questions, generated_count=generated,
                        generation_error=failure)
