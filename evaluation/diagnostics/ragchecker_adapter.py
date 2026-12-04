"""Offline RAGChecker Diagnostic Adapter & Custom Project Efficiency Metrics (S3.5).

Strictly offline — NEVER invoked in the production FastAPI request path.
Explicitly separates original RAGChecker (Ru et al., NeurIPS 2024, Appendix B)
claim-level metrics from custom DSA project diagnostics and clearly labels the
entailment backend ('ragchecker_llm_entailment' vs 'heuristic_lexical_proxy').
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any, Callable, Sequence


@dataclass
class DiagnosticRecord:
    query_id: str
    query: str
    gt_answer: str
    raw_retrieval_hits: list[dict[str, Any]] = field(default_factory=list)
    accepted_evidence: list[dict[str, Any]] = field(default_factory=list)
    generated_answer: str = ""
    citations: list[dict[str, Any]] = field(default_factory=list)
    retrieval_trace: dict[str, Any] = field(default_factory=dict)
    generation_trace: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _safe_div(num: float, den: float) -> float:
    return round(num / den, 4) if den > 0 else 0.0


def _pct(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 1)


def split_claims_heuristic(text: str) -> list[str]:
    """Lightweight offline sentence/clause splitter for heuristic proxy diagnostics (NOT LLM RefChecker)."""
    if not text or not text.strip():
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if len(p.strip().split()) >= 4]
    return parts or [text.strip()]


def lexical_entailment_proxy(claim: str, reference: str) -> bool:
    """Explicitly labeled heuristic token-overlap entailment proxy for 0-LLM offline diagnostics."""
    c_toks = {t for t in re.findall(r"\w+", claim.casefold()) if len(t) >= 3}
    r_toks = {t for t in re.findall(r"\w+", reference.casefold()) if len(t) >= 3}
    if not c_toks:
        return False
    return (len(c_toks & r_toks) / len(c_toks)) >= 0.55


def compute_ragchecker_metrics(
    *,
    response_claims: Sequence[str],
    gt_claims: Sequence[str],
    chunks: Sequence[str],
    entails: Callable[[str, str], bool],
    entailment_backend: str = "ragchecker_llm_entailment",
) -> dict[str, Any]:
    """Compute exact RAGChecker Appendix B metrics given extracted claims and an entailment checker."""
    n_m = len(response_claims)
    n_gt = len(gt_claims)
    k = len(chunks)

    # Identify relevant chunks (r-chunks): chunk_j entails at least one gt claim
    r_chunks: list[str] = []
    irr_chunks: list[str] = []
    for ch in chunks:
        if any(entails(c_gt, ch) for c_gt in gt_claims):
            r_chunks.append(ch)
        else:
            irr_chunks.append(ch)

    gt_full = "\n".join(gt_claims)
    m_full = "\n".join(response_claims)

    def _in_any(claim: str, pool: Sequence[str]) -> bool:
        return any(entails(claim, ref) for ref in pool)

    # Overall (User Persona)
    m_in_gt = sum(1 for c in response_claims if entails(c, gt_full))
    gt_in_m = sum(1 for c in gt_claims if entails(c, m_full))
    precision = _safe_div(m_in_gt, n_m)
    recall = _safe_div(gt_in_m, n_gt)
    f1 = _safe_div(2 * precision * recall, precision + recall)

    # Retriever Diagnostics
    gt_in_chunks = [c for c in gt_claims if _in_any(c, chunks)]
    claim_recall = _safe_div(len(gt_in_chunks), n_gt)
    context_precision = _safe_div(len(r_chunks), k)

    # Generator Diagnostics
    m_in_chunks = sum(1 for c in response_claims if _in_any(c, chunks))
    faithfulness = _safe_div(m_in_chunks, n_m)

    ns_i_count = sum(1 for c in response_claims if not entails(c, gt_full) and _in_any(c, r_chunks))
    ns_ii_count = sum(
        1 for c in response_claims
        if not entails(c, gt_full) and not _in_any(c, r_chunks) and _in_any(c, irr_chunks)
    )
    hallu_count = sum(1 for c in response_claims if not entails(c, gt_full) and not _in_any(c, chunks))
    sk_count = sum(1 for c in response_claims if entails(c, gt_full) and not _in_any(c, chunks))
    cu_num = sum(1 for c in gt_in_chunks if entails(c, m_full))

    return {
        "metric_family": "ragchecker_original_formulas",
        "entailment_backend": entailment_backend,
        "overall": {"precision": precision, "recall": recall, "f1": f1},
        "retriever": {"claim_recall": claim_recall, "context_precision": context_precision},
        "generator": {
            "faithfulness": faithfulness,
            "context_utilization": _safe_div(cu_num, len(gt_in_chunks)),
            "relevant_noise_sensitivity": _safe_div(ns_i_count, n_m),
            "irrelevant_noise_sensitivity": _safe_div(ns_ii_count, n_m),
            "hallucination": _safe_div(hallu_count, n_m),
            "self_knowledge": _safe_div(sk_count, n_m),
        },
    }


def compute_custom_project_diagnostics(records: Sequence[DiagnosticRecord]) -> dict[str, Any]:
    """Compute clearly labeled project-specific efficiency & filter diagnostics."""
    latencies = [float(r.generation_trace.get("elapsed_ms", 0.0)) for r in records if r.generation_trace.get("elapsed_ms") is not None]
    useful_answers = [r for r in records if r.generation_trace.get("generation_mode") in {"llm", "extractive"}]
    total_chat_tokens = sum(int(r.generation_trace.get("total_tokens", 0)) for r in useful_answers)
    rewrites = sum(1 for r in records if r.retrieval_trace.get("rewrite_triggered"))
    filter_rejected_true = 0
    for r in records:
        if r.gt_answer and r.raw_retrieval_hits and not r.accepted_evidence:
            raw_texts = [str(h.get("text") or "") for h in r.raw_retrieval_hits]
            gt_claims = split_claims_heuristic(r.gt_answer)
            if any(lexical_entailment_proxy(c, t) for c in gt_claims for t in raw_texts):
                filter_rejected_true += 1

    quiz_records = [r for r in records if r.generation_trace.get("task") == "quiz"]
    total_quiz_tokens = sum(int(r.generation_trace.get("total_tokens", 0)) for r in quiz_records)
    total_verified_qs = sum(int(r.generation_trace.get("verified_questions", 0)) for r in quiz_records)
    total_quiz_calls = sum(int(r.generation_trace.get("provider_calls", 0)) for r in quiz_records)
    total_refills = sum(int(r.generation_trace.get("refill_passes", 0)) for r in quiz_records)

    return {
        "metric_family": "custom_project_diagnostics",
        "total_records": len(records),
        "filter_rejected_true_evidence_count": filter_rejected_true,
        "tokens_per_useful_answer": _safe_div(total_chat_tokens, len(useful_answers)),
        "tokens_per_verified_question": _safe_div(total_quiz_tokens, total_verified_qs),
        "provider_calls_per_quiz": _safe_div(total_quiz_calls, len(quiz_records)),
        "avg_refill_passes_per_quiz": _safe_div(total_refills, len(quiz_records)),
        "rewrite_trigger_rate": _safe_div(rewrites, len(records)),
        "p50_ms": _pct(latencies, 50),
        "p95_ms": _pct(latencies, 95),
    }
