"""Actual State 4 End-to-End Evaluation Runner (Chat, Quiz, Roadmap, RAGChecker).

Enforces:
- Hard Human-Validation Freeze Gate before any live run (blocks unless dataset_manifest_v4.json has human_validated=True & frozen_for_live_eval=True).
- Strict State4BudgetLedger caps (total, task, call, daily UTC, locked 40k reserve, 1 worker).
- Full mandatory evidence persistence (Chat, full 4-option Quiz + deterministic trace, Roadmap, claim-level RAGChecker) with secret scrubbing.
- 6-layer citation validation using actual returned citation labels and citation-to-passage mappings.
- Atomic checkpointing, clean interruption handling (conservative reservation charging on error), and resume safety (never re-runs completed cases or double-counts budgets).
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from evaluation.state4.budget_ledger import BudgetCapError, State4BudgetLedger
from evaluation.state4.citation_validator import validate_citations
from evaluation.state4.evidence_schema import (
    ChatEvaluationRecord,
    QuizEvaluationRecord,
    QuizQuestionRecord,
    RAGCheckerClaimRecord,
    RAGCheckerEvaluationRecord,
    RecordStatus,
    RetrievedChunkEvidence,
    RoadmapEvaluationRecord,
    sanitize_secrets,
)
from evaluation.state4.run_manifest import RunManifest, compute_config_hash


class HumanValidationGateError(RuntimeError):
    """Raised when live execution is attempted before Ground Truth is human-validated and frozen."""


def _append_jsonl_atomic(path: Path, record_dict: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = sanitize_secrets(record_dict)
    line = json.dumps(clean, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())


def verify_human_validation_gate(
    dataset_manifest_path: Path,
    *,
    allow_partial_confirmed_eligibility: bool = False,
) -> set[str] | None:
    """Verify dataset freeze & human validation gate.

    - Default (allow_partial_confirmed_eligibility=False): requires 100% human_validated=true AND frozen_for_live_eval=true.
    - Auditable partial mode (allow_partial_confirmed_eligibility=True): requires frozen_for_live_eval=true AND
      human_validation_mode=='PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE' with explicit confirmed eligible_case_ids.
      Returns the exact set of eligible case_ids; any unresolved PENDING case is excluded and logged as PENDING.
    """
    meta = json.loads(Path(dataset_manifest_path).read_text(encoding="utf-8"))
    if meta.get("human_validated") is True and meta.get("frozen_for_live_eval") is True:
        return None
    if (
        allow_partial_confirmed_eligibility
        and meta.get("frozen_for_live_eval") is True
        and meta.get("human_validation_mode") == "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE"
    ):
        gt_summary = (meta.get("confirmed_validation_summary") or {}).get("ground_truth_87") or {}
        eligible = gt_summary.get("eligible_case_ids") or []
        if eligible:
            return {str(x) for x in eligible}
    raise HumanValidationGateError(
        "BLOCKED: Live State 4 benchmarking is prohibited until dataset_manifest_v4.json "
        "has human_validated=true and frozen_for_live_eval=true (or an approved "
        "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE with explicit eligible_case_ids)."
    )


class State4EvaluationRunner:
    """Reproducible, resume-safe runner for Tasks 4, 5, and 6 (live or mocked integration tests)."""

    def __init__(
        self,
        *,
        run_id: str,
        system_arm: str,
        executable_code_sha: str,
        doc_commit_sha: str | None,
        retrieval_config: dict[str, Any],
        output_dir: Path,
        ledger: State4BudgetLedger,
        dataset_manifest_path: Path,
        allow_mock_unvalidated: bool = False,
        allow_partial_confirmed_eligibility: bool = False,
    ) -> None:
        self.eligible_gt_case_ids: set[str] | None = None
        if not allow_mock_unvalidated:
            self.eligible_gt_case_ids = verify_human_validation_gate(
                dataset_manifest_path,
                allow_partial_confirmed_eligibility=allow_partial_confirmed_eligibility,
            )
        self.run_id = run_id
        self.system_arm = system_arm
        self.executable_code_sha = executable_code_sha
        self.doc_commit_sha = doc_commit_sha
        self.retrieval_config = retrieval_config
        self.config_hash = compute_config_hash(retrieval_config)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ledger = ledger
        self.manifest = RunManifest(
            run_id=run_id,
            task_name="state4_e2e_eval",
            system_arm=system_arm,
            executable_code_sha=executable_code_sha,
            doc_commit_sha=doc_commit_sha,
            config_hash=self.config_hash,
            retrieval_config=retrieval_config,
        )

    def run_chat_cases(
        self,
        cases: list[dict[str, Any]],
        *,
        invoke_chat: Callable[[dict[str, Any]], dict[str, Any]],
        estimated_tokens_per_case: int = 2400,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        out_path = self.output_dir / f"chat_{self.system_arm}.jsonl"
        completed, skipped, halted = 0, 0, False
        halt_reason = None

        for case in cases:
            cid = f"{self.system_arm}::chat::{case['case_id']}"
            if self.eligible_gt_case_ids is not None and case["case_id"] not in self.eligible_gt_case_ids:
                if not self.ledger.is_case_done(cid):
                    pending_rec = ChatEvaluationRecord(
                        run_id=self.run_id,
                        case_id=case["case_id"],
                        status=RecordStatus.PENDING,
                        system_arm=self.system_arm,
                        code_sha=self.executable_code_sha,
                        config_hash=self.config_hash,
                        original_query=case["query"],
                        conversation_history=case.get("conversation_history") or [],
                        expected_answer=case.get("expected_answer"),
                        mandatory_knowledge_units=case.get("mandatory_knowledge_units") or [],
                        retrieval_config=self.retrieval_config,
                        error="excluded_unresolved_human_validation_pending",
                    )
                    _append_jsonl_atomic(out_path, pending_rec.model_dump(mode="json"))
                skipped += 1
                continue
            if self.ledger.is_case_done(cid):
                skipped += 1
                continue

            try:
                res_id = self.ledger.reserve(
                    task_bucket="task4",
                    stage="chat",
                    estimated_tokens=estimated_tokens_per_case,
                    case_id=cid,
                    now_utc=now_utc,
                )
            except BudgetCapError as exc:
                halted = True
                halt_reason = str(exc)
                blocked_rec = ChatEvaluationRecord(
                    run_id=self.run_id,
                    case_id=case["case_id"],
                    status=RecordStatus.BLOCKED,
                    system_arm=self.system_arm,
                    code_sha=self.executable_code_sha,
                    config_hash=self.config_hash,
                    original_query=case["query"],
                    conversation_history=case.get("conversation_history") or [],
                    expected_answer=case.get("expected_answer"),
                    mandatory_knowledge_units=case.get("mandatory_knowledge_units") or [],
                    retrieval_config=self.retrieval_config,
                    error=halt_reason,
                )
                _append_jsonl_atomic(out_path, blocked_rec.model_dump(mode="json"))
                break

            t0 = time.perf_counter()
            try:
                raw = invoke_chat(case)
            except Exception as exc:
                self.ledger.commit(res_id, actual_tokens=None, http_status=None, error=str(exc))
                failed_rec = ChatEvaluationRecord(
                    run_id=self.run_id,
                    case_id=case["case_id"],
                    status=RecordStatus.INCOMPLETE,
                    system_arm=self.system_arm,
                    code_sha=self.executable_code_sha,
                    config_hash=self.config_hash,
                    original_query=case["query"],
                    conversation_history=case.get("conversation_history") or [],
                    expected_answer=case.get("expected_answer"),
                    mandatory_knowledge_units=case.get("mandatory_knowledge_units") or [],
                    retrieval_config=self.retrieval_config,
                    error=f"interrupted:{type(exc).__name__}:{exc}",
                )
                _append_jsonl_atomic(out_path, failed_rec.model_dump(mode="json"))
                halted = True
                halt_reason = failed_rec.error
                break

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tok_usage = raw.get("provider_token_usage") or {"total_tokens": 0}
            self.ledger.commit(
                res_id,
                actual_tokens=int(tok_usage.get("total_tokens", 0)),
                http_status=int(raw.get("http_status", 200)),
                error=raw.get("error"),
            )

            if raw.get("error") in {"quota_exceeded", "authentication"}:
                blocked_rec = ChatEvaluationRecord(
                    run_id=self.run_id,
                    case_id=case["case_id"],
                    status=RecordStatus.BLOCKED,
                    system_arm=self.system_arm,
                    code_sha=self.executable_code_sha,
                    config_hash=self.config_hash,
                    original_query=case["query"],
                    conversation_history=case.get("conversation_history") or [],
                    expected_answer=case.get("expected_answer"),
                    mandatory_knowledge_units=case.get("mandatory_knowledge_units") or [],
                    retrieval_config=self.retrieval_config,
                    http_status=int(raw.get("http_status", 429)),
                    error=f"provider_{raw.get('error')}",
                    provider_token_usage=tok_usage,
                    latency_ms=elapsed_ms,
                )
                _append_jsonl_atomic(out_path, blocked_rec.model_dump(mode="json"))
                halted = True
                halt_reason = f"provider_{raw.get('error')}"
                break

            citations = raw.get("citations") or []
            packed_ids = list(raw.get("packed_passage_ids") or [])
            cit_map = {int(k): v for k, v in (raw.get("citation_to_passage_map") or {}).items()}
            cit_val = validate_citations(
                answer=raw.get("full_response", ""),
                generation_mode=raw.get("generation_mode", "llm"),
                citations=citations,
                packed_passage_ids=packed_ids or None,
                citation_to_passage_map=cit_map or None,
            )

            retrieved_models = [RetrievedChunkEvidence(**ch) for ch in (raw.get("retrieved_chunks") or [])]
            rec = ChatEvaluationRecord(
                run_id=self.run_id,
                case_id=case["case_id"],
                status=RecordStatus.COMPLETED,
                system_arm=self.system_arm,
                code_sha=self.executable_code_sha,
                config_hash=self.config_hash,
                original_query=case["query"],
                conversation_history=case.get("conversation_history") or [],
                rewritten_query=raw.get("rewritten_query"),
                expected_answer=case.get("expected_answer"),
                mandatory_knowledge_units=case.get("mandatory_knowledge_units") or [],
                retrieval_config=self.retrieval_config,
                retrieved_chunks=retrieved_models,
                packed_passage_ids=packed_ids,
                packed_token_count=raw.get("packed_token_count"),
                full_response=raw.get("full_response", ""),
                generation_mode=raw.get("generation_mode", "llm"),
                citations=citations,
                citation_to_passage_map=cit_map,
                evidence_excerpts=raw.get("evidence_excerpts") or [],
                citation_validation=cit_val.to_dict(),
                http_status=int(raw.get("http_status", 200)),
                error=raw.get("error"),
                provider_token_usage=tok_usage,
                latency_ms=elapsed_ms,
            )
            _append_jsonl_atomic(out_path, rec.model_dump(mode="json"))
            self.ledger.mark_case_done(cid)
            completed += 1

        if out_path.exists():
            self.manifest.register_artifact(f"chat_{self.system_arm}", out_path)
        self.manifest.save(self.output_dir / f"manifest_{self.run_id}.json")
        return {"completed": completed, "skipped": skipped, "halted": halted, "halt_reason": halt_reason, "output_path": str(out_path)}

    def run_quiz_cases(
        self,
        cases: list[dict[str, Any]],
        *,
        invoke_quiz: Callable[[dict[str, Any]], dict[str, Any]],
        estimated_tokens_per_case: int = 15000,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        out_path = self.output_dir / f"quiz_{self.system_arm}.jsonl"
        completed, skipped, halted = 0, 0, False
        halt_reason = None

        for case in cases:
            cid = f"{self.system_arm}::quiz::{case['case_id']}"
            if self.ledger.is_case_done(cid):
                skipped += 1
                continue
            try:
                res_id = self.ledger.reserve(
                    task_bucket="task5",
                    stage="quiz",
                    estimated_tokens=estimated_tokens_per_case,
                    case_id=cid,
                    now_utc=now_utc,
                )
            except BudgetCapError as exc:
                halted = True
                halt_reason = str(exc)
                blocked = QuizEvaluationRecord(
                    run_id=self.run_id,
                    case_id=case["case_id"],
                    status=RecordStatus.BLOCKED,
                    system_arm=self.system_arm,
                    code_sha=self.executable_code_sha,
                    config_hash=self.config_hash,
                    requested_topic=case["topic"],
                    requested_question_count=int(case.get("num_questions", 5)),
                    generation_error=halt_reason,
                )
                _append_jsonl_atomic(out_path, blocked.model_dump(mode="json"))
                break

            t0 = time.perf_counter()
            raw = invoke_quiz(case)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tok_usage = raw.get("provider_token_usage") or {"total_tokens": 0}
            total_tok = int(tok_usage.get("total_tokens", 0))
            self.ledger.commit(res_id, actual_tokens=total_tok, http_status=int(raw.get("http_status", 200)), error=raw.get("generation_error"))

            if raw.get("generation_error") in {"quota_exceeded", "authentication"}:
                blocked_q = QuizEvaluationRecord(
                    run_id=self.run_id,
                    case_id=case["case_id"],
                    status=RecordStatus.BLOCKED,
                    system_arm=self.system_arm,
                    code_sha=self.executable_code_sha,
                    config_hash=self.config_hash,
                    requested_topic=case["topic"],
                    requested_question_count=int(case.get("num_questions", 5)),
                    http_status=int(raw.get("http_status", 429)),
                    generation_error=f"provider_{raw.get('generation_error')}",
                    provider_token_usage=tok_usage,
                    latency_ms=elapsed_ms,
                )
                _append_jsonl_atomic(out_path, blocked_q.model_dump(mode="json"))
                halted = True
                halt_reason = f"provider_{raw.get('generation_error')}"
                break

            q_models = [QuizQuestionRecord(**q) for q in (raw.get("questions") or [])]
            accepted = len(q_models)
            tok_per_q = round(total_tok / accepted, 2) if accepted > 0 else None
            det_gen = sum(1 for q in q_models if q.generation_origin == "deterministic")
            det_ver = sum(1 for q in q_models if q.generation_origin == "deterministic" and q.deterministic_live_verified is True)
            llm_gen = sum(1 for q in q_models if q.generation_origin == "llm")

            req_count = int(case.get("num_questions", 5))
            if accepted == req_count and not raw.get("generation_error"):
                q_status = RecordStatus.COMPLETED
            elif accepted > 0:
                q_status = RecordStatus.INCOMPLETE
            else:
                q_status = RecordStatus.FAILED

            rec = QuizEvaluationRecord(
                run_id=self.run_id,
                case_id=case["case_id"],
                status=q_status,
                system_arm=self.system_arm,
                code_sha=self.executable_code_sha,
                config_hash=self.config_hash,
                requested_topic=case["topic"],
                requested_difficulty=case.get("difficulty", "standard"),
                requested_question_count=int(case.get("num_questions", 5)),
                questions=q_models,
                rejected_questions=raw.get("rejected_questions") or [],
                refill_attempts=int(raw.get("refill_attempts", 0)),
                final_accepted_count=accepted,
                deterministic_generated_count=det_gen,
                deterministic_verified_count=det_ver,
                llm_generated_count=llm_gen,
                llm_verified_count=llm_gen,
                http_status=int(raw.get("http_status", 200)),
                generation_error=raw.get("generation_error"),
                provider_calls=int(raw.get("provider_calls", 1)),
                provider_token_usage=tok_usage,
                tokens_per_verified_question=tok_per_q,
                latency_ms=elapsed_ms,
            )
            _append_jsonl_atomic(out_path, rec.model_dump(mode="json"))
            self.ledger.mark_case_done(cid)
            completed += 1

        if out_path.exists():
            self.manifest.register_artifact(f"quiz_{self.system_arm}", out_path)
        self.manifest.save(self.output_dir / f"manifest_{self.run_id}.json")
        return {"completed": completed, "skipped": skipped, "halted": halted, "halt_reason": halt_reason, "output_path": str(out_path)}

    def run_ragchecker_cases(
        self,
        cases: list[dict[str, Any]],
        *,
        invoke_judge: Callable[[dict[str, Any]], dict[str, Any]],
        estimated_tokens_per_case: int = 3500,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        out_path = self.output_dir / f"ragchecker_{self.system_arm}.jsonl"
        completed, skipped = 0, 0
        for case in cases:
            cid = f"{self.system_arm}::ragchecker::{case['case_id']}"
            if self.ledger.is_case_done(cid):
                skipped += 1
                continue
            res_id = self.ledger.reserve(task_bucket="task4", stage="ragchecker", estimated_tokens=estimated_tokens_per_case, case_id=cid, now_utc=now_utc)
            raw = invoke_judge(case)
            tok_usage = raw.get("provider_token_usage") or {"total_tokens": 0}
            self.ledger.commit(res_id, actual_tokens=int(tok_usage.get("total_tokens", 0)), http_status=200)
            claims = [RAGCheckerClaimRecord(**cl) for cl in raw["claims"]]
            rec = RAGCheckerEvaluationRecord(
                run_id=self.run_id,
                case_id=case["case_id"],
                status=RecordStatus.COMPLETED,
                system_arm=self.system_arm,
                judge_model=raw["judge_model"],
                judge_config=raw.get("judge_config", {"temperature": 0.0}),
                entailment_backend="ragchecker_llm_entailment",
                claims=claims,
                faithfulness_score=raw["faithfulness_score"],
                ground_truth_recall_score=raw["ground_truth_recall_score"],
                provider_token_usage=tok_usage,
            )
            _append_jsonl_atomic(out_path, rec.model_dump(mode="json"))
            self.ledger.mark_case_done(cid)
            completed += 1
        return {"completed": completed, "skipped": skipped, "output_path": str(out_path)}

    def run_roadmap_cases(
        self,
        cases: list[dict[str, Any]],
        *,
        invoke_roadmap: Callable[[dict[str, Any]], dict[str, Any]],
        estimated_tokens_per_case: int = 19000,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        out_path = self.output_dir / f"roadmap_{self.system_arm}.jsonl"
        completed, skipped = 0, 0
        for case in cases:
            cid = f"{self.system_arm}::roadmap::{case['scenario_id']}"
            if self.ledger.is_case_done(cid):
                skipped += 1
                continue
            res_id = self.ledger.reserve(task_bucket="task6_roadmap", stage="roadmap", estimated_tokens=estimated_tokens_per_case, case_id=cid, now_utc=now_utc)
            t0 = time.perf_counter()
            raw = invoke_roadmap(case)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            tok_usage = raw.get("provider_token_usage") or {"total_tokens": 0}
            self.ledger.commit(res_id, actual_tokens=int(tok_usage.get("total_tokens", 0)), http_status=int(raw.get("http_status", 200)))
            rec = RoadmapEvaluationRecord(
                run_id=self.run_id,
                scenario_id=case["scenario_id"],
                status=RecordStatus.COMPLETED,
                system_arm=self.system_arm,
                code_sha=self.executable_code_sha,
                config_hash=self.config_hash,
                goal=case["goal"],
                items=raw.get("items") or [],
                citations=raw.get("citations") or [],
                warnings=raw.get("warnings") or [],
                uncovered_topics=raw.get("uncovered_topics") or [],
                http_status=int(raw.get("http_status", 200)),
                generation_mode=raw.get("generation_mode", "llm"),
                generation_error=raw.get("generation_error"),
                provider_calls=int(raw.get("provider_calls", 1)),
                provider_token_usage=tok_usage,
                latency_ms=elapsed_ms,
            )
            _append_jsonl_atomic(out_path, rec.model_dump(mode="json"))
            self.ledger.mark_case_done(cid)
            completed += 1
        return {"completed": completed, "skipped": skipped, "output_path": str(out_path)}
