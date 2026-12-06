"""Unit tests for State 3 S3.5 Offline RAGChecker Diagnostic Adapter."""
from __future__ import annotations

from evaluation.diagnostics.ragchecker_adapter import (
    DiagnosticRecord,
    compute_custom_project_diagnostics,
    compute_ragchecker_metrics,
    lexical_entailment_proxy,
)


def test_s35_ragchecker_exact_formulas_and_backend_labeling() -> None:
    gt_claims = ["AVL tree height is O(log n)", "AVL tree uses rotations to rebalance"]
    chunks = [
        "AVL tree height is O(log n). AVL tree uses rotations to rebalance. Red-black trees also exist.",
        "Hash tables use buckets for O(1) lookup.",
    ]
    response_claims = [
        "AVL tree height is O(log n)",        # in gt & in r-chunk -> TP, Faithful
        "Red-black trees also exist",         # not in gt, in r-chunk -> NS(I), Faithful
        "Hash tables use buckets for O(1) lookup",  # not in gt, in irr-chunk -> NS(II), Faithful
        "AVL trees were invented in 2020",    # not in gt, not in chunks -> Hallucination
    ]

    def exact_entails(claim: str, ref: str) -> bool:
        return claim.casefold() in ref.casefold()

    res = compute_ragchecker_metrics(
        response_claims=response_claims,
        gt_claims=gt_claims,
        chunks=chunks,
        entails=exact_entails,
        entailment_backend="ragchecker_llm_entailment",
    )
    assert res["metric_family"] == "ragchecker_original_formulas"
    assert res["entailment_backend"] == "ragchecker_llm_entailment"
    assert res["overall"]["precision"] == 0.25
    assert res["overall"]["recall"] == 0.5
    assert res["retriever"]["claim_recall"] == 1.0
    assert res["retriever"]["context_precision"] == 0.5
    assert res["generator"]["faithfulness"] == 0.75
    assert res["generator"]["context_utilization"] == 0.5
    assert res["generator"]["relevant_noise_sensitivity"] == 0.25
    assert res["generator"]["irrelevant_noise_sensitivity"] == 0.25
    assert res["generator"]["hallucination"] == 0.25
    assert res["generator"]["self_knowledge"] == 0.0


def test_s35_custom_project_diagnostics_separated_from_ragchecker() -> None:
    recs = [
        DiagnosticRecord(
            query_id="Q1",
            query="AVL là gì?",
            gt_answer="AVL tree balances height to O(log n) using rotations.",
            raw_retrieval_hits=[{"text": "AVL tree balances height to O(log n) using rotations."}],
            accepted_evidence=[],  # Simulates lexical filter rejecting true evidence!
            retrieval_trace={"rewrite_triggered": False},
            generation_trace={"generation_mode": "abstained", "elapsed_ms": 1200.0},
        ),
        DiagnosticRecord(
            query_id="Q2",
            query="Còn độ phức tạp của nó?",
            gt_answer="Search takes O(log n).",
            accepted_evidence=[{"text": "Search takes O(log n)."}],
            retrieval_trace={"rewrite_triggered": True},
            generation_trace={"generation_mode": "llm", "total_tokens": 1200, "elapsed_ms": 2400.0},
        ),
        DiagnosticRecord(
            query_id="QZ_01",
            query="Stack & Queue",
            gt_answer="",
            generation_trace={
                "task": "quiz",
                "generation_mode": "llm",
                "total_tokens": 4500,
                "verified_questions": 5,
                "provider_calls": 3,
                "refill_passes": 1,
                "elapsed_ms": 18000.0,
            },
        ),
    ]
    diag = compute_custom_project_diagnostics(recs)
    assert diag["metric_family"] == "custom_project_diagnostics"
    assert diag["filter_rejected_true_evidence_count"] == 1
    assert diag["tokens_per_verified_question"] == 900.0
    assert diag["provider_calls_per_quiz"] == 3.0
    assert diag["rewrite_trigger_rate"] == round(1 / 3, 4)
    assert lexical_entailment_proxy("AVL tree balances height", "AVL tree balances height to O(log n)") is True
