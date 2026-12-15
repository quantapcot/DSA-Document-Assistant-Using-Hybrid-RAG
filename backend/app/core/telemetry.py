"""Request metrics and opt-in verification audit observability (P1-03).

Audit traces are strictly OPT-IN (`audit_enabled=True`) so production requests
never persist personal user content or inflate memory by default.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StudyMetrics:
    retrieval_calls: int = 0
    inventory_reads: int = 0
    retrieval_ms: float = 0
    provider_calls: int = 0
    provider_retries: int = 0
    content_retries: int = 0
    rewrite_triggered: bool = False
    rewrite_mode: str = "none"
    query_type: str = "standalone"
    retrieval_action: str = "retrieve"
    evidence_reused: bool = False
    logical_llm_calls: int = 0
    history_tokens: int = 0
    deterministic_verified: int = 0
    study_topics_llm_calls: int = 0
    study_topics_cache_hit: bool = False
    llm_ms: dict[str, float] = field(default_factory=dict)
    token_usage: dict[str, dict[str, int]] = field(default_factory=dict)
    # Opt-in audit observability (P1-03 & State 7 evaluation usage accounting)
    audit_enabled: bool = False
    request_id: str | None = None
    verification_traces: list[dict[str, Any]] = field(default_factory=list)
    provider_call_records: list[dict[str, Any]] = field(default_factory=list)


study_metrics: ContextVar[StudyMetrics | None] = ContextVar("study_metrics", default=None)


def record_verification_trace(
    stage: str,
    *,
    slot: int | None = None,
    topic_id: str | None = None,
    status: str = "ok",
    reason: str | None = None,
    solver_kind: str | None = None,
    solver_result: Any = None,
    problem_spec: dict[str, Any] | None = None,
    verdict: dict[str, Any] | None = None,
    repair_attempt: int | None = None,
) -> None:
    """Append a structured verification trace record ONLY when opt-in audit is enabled."""
    metrics = study_metrics.get()
    if metrics is None or not metrics.audit_enabled:
        return
    entry: dict[str, Any] = {
        "request_id": metrics.request_id,
        "stage": stage,
        "status": status,
    }
    if slot is not None:
        entry["slot"] = slot
    if topic_id is not None:
        entry["topic_id"] = topic_id
    if reason is not None:
        entry["reason"] = reason
    if solver_kind is not None:
        entry["solver_kind"] = solver_kind
    if solver_result is not None:
        entry["solver_result"] = solver_result
    if problem_spec is not None:
        entry["problem_spec"] = dict(problem_spec)
    if verdict is not None:
        entry["verdict"] = dict(verdict)
    if repair_attempt is not None:
        entry["repair_attempt"] = repair_attempt
    metrics.verification_traces.append(entry)


def export_audit_bundle(metrics: StudyMetrics) -> dict[str, Any]:
    """Export a JSON-serializable audit bundle linking traces with token usage and stage timing."""
    return {
        "request_id": metrics.request_id,
        "audit_enabled": metrics.audit_enabled,
        "deterministic_verified": metrics.deterministic_verified,
        "provider_calls": metrics.provider_calls,
        "provider_retries": metrics.provider_retries,
        "content_retries": metrics.content_retries,
        "llm_ms": dict(metrics.llm_ms),
        "token_usage": {k: dict(v) for k, v in metrics.token_usage.items()},
        "verification_traces": list(metrics.verification_traces),
        "provider_call_records": [dict(rec) for rec in metrics.provider_call_records],
    }
