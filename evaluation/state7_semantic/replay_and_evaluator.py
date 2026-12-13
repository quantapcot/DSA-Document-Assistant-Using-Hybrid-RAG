"""F18 Fix: Strict separation of Historical Adjudication Replay vs Output-Bound Semantic Evaluation.

Rules enforced:
- Every replayed verdict MUST match the exact (item_id, input_sha256, gt_version, rubric_version).
- If an item's output, citation, explanation, or request changes on the same item_id, the stale verdict
  is INVALIDATED and evaluate_item_with_replay_guard() returns INCONCLUSIVE (status='STALE_OUTPUT_CHANGED').
- ZERO default semantic PASS: any item missing an explicit verdict record returns INCONCLUSIVE
  (status='NOT_EVALUATED'), even if deterministic structural checks PASS.
"""
from __future__ import annotations

from typing import Any

from evaluation.state7_semantic.schema import SemanticVerdict, compute_input_sha256


def evaluate_item_with_replay_guard(
    *,
    item_id: str,
    wave: str,
    case_id: str,
    payload: dict[str, Any],
    deterministic_checks: dict[str, Any],
    saved_verdicts_by_id: dict[str, dict[str, Any]],
    run_id: str,
    gt_version: str,
    rubric_version: str,
) -> dict[str, Any]:
    """Resolve an item verdict strictly by exact output hash binding (never default PASS, never stale replay)."""
    actual_sha = compute_input_sha256(payload)
    record = saved_verdicts_by_id.get(item_id)

    if record is None:
        v = SemanticVerdict(
            item_id=item_id,
            run_id=run_id,
            input_sha256=actual_sha,
            rubric_version=rubric_version,
            evaluation_method="MACHINE_VERIFIED",
            evaluator_model_or_agent="replay_guard_fail_closed",
            criterion_scores={"semantic_evaluated": False, "structural_pass": bool(deterministic_checks.get("structural_pass", False))},
            overall_verdict="INCONCLUSIVE",
            evidence_references=[],
            unsupported_claims=[],
            contradictions=[],
            missing_required_concepts=[],
            reasoning_summary=f"NOT_EVALUATED: No explicit semantic judgment found for {item_id}; structural pass never implies semantic PASS.",
            confidence=0.0,
            cross_check_verdict="UNRESOLVED",
            human_verified=False,
            limitations=["NO_EXPLICIT_SEMANTIC_VERDICT"],
            wave=wave,
            case_id=case_id,
            deterministic_checks=deterministic_checks,
        )
        out = v.to_dict()
        out["replay_status"] = "NOT_EVALUATED"
        return out

    expected_sha = str(record.get("input_sha256") or "")
    if expected_sha != actual_sha:
        v = SemanticVerdict(
            item_id=item_id,
            run_id=run_id,
            input_sha256=actual_sha,
            rubric_version=rubric_version,
            evaluation_method="MACHINE_VERIFIED",
            evaluator_model_or_agent="replay_guard_fail_closed",
            criterion_scores={"semantic_evaluated": False, "stale_hash_mismatch": True},
            overall_verdict="INCONCLUSIVE",
            evidence_references=[],
            unsupported_claims=[],
            contradictions=[],
            missing_required_concepts=[],
            reasoning_summary=(
                f"STALE_OUTPUT_CHANGED: Actual input_sha256 ({actual_sha[:12]}) does not match "
                f"saved verdict hash ({expected_sha[:12]}). Historical verdict invalidated; requires fresh semantic evaluation."
            ),
            confidence=0.0,
            cross_check_verdict="UNRESOLVED",
            human_verified=False,
            limitations=["STALE_VERDICT_INVALIDATED_ON_OUTPUT_CHANGE"],
            wave=wave,
            case_id=case_id,
            deterministic_checks=deterministic_checks,
        )
        out = v.to_dict()
        out["replay_status"] = "STALE_OUTPUT_CHANGED"
        return out

    if record.get("rubric_version") != rubric_version or record.get("gt_version", gt_version) != gt_version:
        v = SemanticVerdict(
            item_id=item_id,
            run_id=run_id,
            input_sha256=actual_sha,
            rubric_version=rubric_version,
            evaluation_method="MACHINE_VERIFIED",
            evaluator_model_or_agent="replay_guard_fail_closed",
            criterion_scores={"semantic_evaluated": False, "provenance_mismatch": True},
            overall_verdict="INCONCLUSIVE",
            evidence_references=[],
            unsupported_claims=[],
            contradictions=[],
            missing_required_concepts=[],
            reasoning_summary="PROVENANCE_MISMATCH: Rubric or Ground Truth version changed since saved verdict.",
            confidence=0.0,
            cross_check_verdict="UNRESOLVED",
            human_verified=False,
            limitations=["RUBRIC_OR_GT_VERSION_CHANGED"],
            wave=wave,
            case_id=case_id,
            deterministic_checks=deterministic_checks,
        )
        out = v.to_dict()
        out["replay_status"] = "PROVENANCE_MISMATCH"
        return out

    # Exact hash + provenance match -> valid historical replay
    replayed = dict(record)
    replayed["deterministic_checks"] = deterministic_checks
    replayed["human_verified"] = False
    replayed["replay_status"] = "HISTORICAL_REPLAY_HASH_VERIFIED"
    return replayed
