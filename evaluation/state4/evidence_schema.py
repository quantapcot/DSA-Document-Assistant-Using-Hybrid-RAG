"""Mandatory full-evidence persistence schemas for State 4 re-evaluation.

Enforces complete saving of every required evidence field (never preview-only or sample-only),
explicit execution statuses (never substituting zeros for missing measurements), and
automatic sanitization of API keys / bearer tokens.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

_SECRET_PATTERNS = [
    (re.compile(r"gsk_[A-Za-z0-9_\-]{16,}"), "[REDACTED_GROQ_KEY]"),
    (re.compile(r"hf_[A-Za-z0-9_\-]{16,}"), "[REDACTED_HF_TOKEN]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}", re.I), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[REDACTED_API_KEY]"),
]


def sanitize_secrets(value: Any) -> Any:
    """Recursively scrub accidental API keys or bearer tokens from persisted artifacts."""
    if isinstance(value, str):
        out = value
        for rx, repl in _SECRET_PATTERNS:
            out = rx.sub(repl, out)
        return out
    if isinstance(value, list):
        return [sanitize_secrets(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_secrets(v) for k, v in value.items()}
    return value


class RecordStatus(str, Enum):
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"
    BLOCKED = "blocked"
    FAILED = "failed"
    PENDING = "pending"


class RetrievedChunkEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str = Field(min_length=1)
    rank: int = Field(ge=1)
    retrieval_score: float
    reranker_score: float | None = None
    filename: str = Field(min_length=1)
    page: int = Field(ge=1)
    token_count: int | None = Field(default=None, ge=0)
    packed: bool = False
    excerpt: str = ""


class ChatEvaluationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    status: RecordStatus
    system_arm: str = Field(min_length=1)  # e.g. "state2_minilm_frozen" or "state3_e5_frozen"
    code_sha: str = Field(min_length=7)
    config_hash: str = Field(min_length=8)

    original_query: str = Field(min_length=1)
    conversation_history: list[dict[str, str]] = Field(default_factory=list)
    rewritten_query: str | None = None
    expected_answer: str | None = None
    mandatory_knowledge_units: list[str] = Field(default_factory=list)

    retrieval_config: dict[str, Any]
    retrieved_chunks: list[RetrievedChunkEvidence] = Field(default_factory=list)
    packed_passage_ids: list[str] = Field(default_factory=list)
    packed_token_count: int | None = Field(default=None, ge=0)

    full_response: str | None = None
    generation_mode: str | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    citation_to_passage_map: dict[int, str] = Field(default_factory=dict)
    evidence_excerpts: list[dict[str, Any]] = Field(default_factory=list)
    citation_validation: dict[str, Any] | None = None

    http_status: int | None = None
    error: str | None = None
    provider_token_usage: dict[str, int] | None = None
    latency_ms: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _enforce_completed_evidence(self) -> "ChatEvaluationRecord":
        if self.status == RecordStatus.COMPLETED:
            if self.full_response is None:
                raise ValueError("COMPLETED ChatEvaluationRecord must persist full_response.")
            if self.generation_mode is None:
                raise ValueError("COMPLETED ChatEvaluationRecord must persist generation_mode.")
            if self.http_status is None:
                raise ValueError("COMPLETED ChatEvaluationRecord must persist http_status.")
            if self.provider_token_usage is None:
                raise ValueError("COMPLETED ChatEvaluationRecord must persist provider_token_usage.")
            if self.latency_ms is None:
                raise ValueError("COMPLETED ChatEvaluationRecord must persist latency_ms.")
            if self.generation_mode != "abstained" and not self.citations:
                # Allowed to persist so citation_validator catches missing_citations,
                # but citation_validation must be recorded.
                if self.citation_validation is None:
                    raise ValueError("COMPLETED ChatEvaluationRecord must persist citation_validation.")
        return self


class QuizQuestionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_index: int = Field(ge=1)
    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1)
    supporting_evidence: list[dict[str, Any]] = Field(min_length=1)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    generation_origin: str = Field(pattern="^(deterministic|llm)$")
    deterministic_problem_spec: dict[str, Any] | None = None
    deterministic_solver_type: str | None = None
    deterministic_live_verified: bool | None = None
    llm_verification_result: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _validate_distinct_options_and_det(self) -> "QuizQuestionRecord":
        norm_opts = [o.strip().lower() for o in self.options]
        if len(set(norm_opts)) != 4:
            raise ValueError("QuizQuestionRecord must contain 4 distinct non-empty options.")
        if self.generation_origin == "deterministic":
            if not self.deterministic_solver_type or self.deterministic_live_verified is None:
                raise ValueError(
                    "Deterministic QuizQuestionRecord must persist deterministic_solver_type and deterministic_live_verified."
                )
        return self


class QuizEvaluationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    status: RecordStatus
    system_arm: str = Field(min_length=1)
    code_sha: str = Field(min_length=7)
    config_hash: str = Field(min_length=8)

    requested_topic: str = Field(min_length=1)
    requested_difficulty: str = "standard"
    requested_question_count: int = Field(ge=1)

    questions: list[QuizQuestionRecord] = Field(default_factory=list)
    rejected_questions: list[dict[str, Any]] = Field(default_factory=list)
    refill_attempts: int = Field(default=0, ge=0)
    final_accepted_count: int = Field(default=0, ge=0)
    deterministic_generated_count: int = Field(default=0, ge=0)
    deterministic_verified_count: int = Field(default=0, ge=0)
    llm_generated_count: int = Field(default=0, ge=0)
    llm_verified_count: int = Field(default=0, ge=0)

    http_status: int | None = None
    generation_error: str | None = None
    provider_calls: int | None = Field(default=None, ge=0)
    provider_token_usage: dict[str, int] | None = None
    tokens_per_verified_question: float | None = None  # None (undefined) when 0 accepted!
    latency_ms: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _enforce_quiz_completeness_and_cost(self) -> "QuizEvaluationRecord":
        if self.final_accepted_count != len(self.questions):
            raise ValueError("final_accepted_count must equal len(questions) — never store summary without full questions.")
        if self.final_accepted_count == 0 and self.tokens_per_verified_question is not None:
            raise ValueError("tokens_per_verified_question must be None (undefined), never 0, when 0 questions accepted.")
        if self.status == RecordStatus.COMPLETED and self.provider_token_usage is None:
            raise ValueError("COMPLETED QuizEvaluationRecord must persist actual provider_token_usage.")
        return self


class StudyTopicEvaluationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    status: RecordStatus
    canonical_id: str = Field(min_length=1)
    concept_name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    classification_status: str = Field(pattern="^(supported|mentioned_only|uncertain|missing|false_positive)$")
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    classification_evidence: list[dict[str, Any]] = Field(default_factory=list)
    source_documents_pages: list[dict[str, Any]] = Field(default_factory=list)
    rationale: str = Field(min_length=1)


class RoadmapEvaluationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    status: RecordStatus
    system_arm: str = Field(min_length=1)
    code_sha: str = Field(min_length=7)
    config_hash: str = Field(min_length=8)
    goal: str = Field(min_length=1)
    items: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    uncovered_topics: list[str] = Field(default_factory=list)
    http_status: int | None = None
    generation_mode: str | None = None
    generation_error: str | None = None
    provider_calls: int | None = Field(default=None, ge=0)
    provider_token_usage: dict[str, int] | None = None
    latency_ms: float | None = Field(default=None, ge=0.0)


class RAGCheckerClaimRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(min_length=1)
    claim_text: str = Field(min_length=1)
    relevant_context_chunk_ids: list[str] = Field(default_factory=list)
    entailment_verdict: str = Field(pattern="^(entailed|neutral|contradicted|unverified)$")
    ground_truth_covered: bool | None = None
    judge_rationale: str = ""


class RAGCheckerEvaluationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    status: RecordStatus
    system_arm: str = Field(min_length=1)
    judge_model: str = Field(min_length=1)
    judge_config: dict[str, Any]
    entailment_backend: str = Field(pattern="^(ragchecker_llm_entailment|human_gold)$")
    claims: list[RAGCheckerClaimRecord] = Field(default_factory=list)
    faithfulness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    ground_truth_recall_score: float | None = Field(default=None, ge=0.0, le=1.0)
    provider_token_usage: dict[str, int] | None = None

    @model_validator(mode="after")
    def _enforce_claims_on_completed(self) -> "RAGCheckerEvaluationRecord":
        if self.status == RecordStatus.COMPLETED and not self.claims:
            raise ValueError("COMPLETED RAGCheckerEvaluationRecord must persist individual claims, never score-only.")
        return self
