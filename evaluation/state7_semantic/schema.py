"""Strict structured verdict schema and reproducible metric aggregator for State 7 Autonomous Semantic Evaluation."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

ALLOWED_VERDICT_LABELS: frozenset[str] = frozenset({
    "MACHINE_VERIFIED",
    "AI_JUDGED",
    "AI_ASSISTED_AUTHORIZED",
    "HUMAN_VERIFIED",
    "INCONCLUSIVE",
    "INSUFFICIENT_EVIDENCE",
    "FAIL",
    "BLOCKED",
    "NOT RUN",
    "PASS",
})

ALLOWED_EVALUATION_METHODS: frozenset[str] = frozenset({
    "MACHINE_VERIFIED",
    "AI_JUDGED",
    "AI_ASSISTED_AUTHORIZED",
    "HUMAN_VERIFIED",
    "HYBRID_DETERMINISTIC_AND_AI_JUDGED",
})


def compute_input_sha256(payload: Any) -> str:
    """Deterministic SHA-256 over canonical JSON input representation."""
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


@dataclass
class SemanticVerdict:
    item_id: str
    run_id: str
    input_sha256: str
    rubric_version: str
    evaluation_method: str  # Must NEVER falsely claim HUMAN_VERIFIED
    evaluator_model_or_agent: str
    criterion_scores: dict[str, Any]
    overall_verdict: str  # PASS | FAIL | INCONCLUSIVE | INSUFFICIENT_EVIDENCE | BLOCKED | NOT RUN
    evidence_references: list[str]
    unsupported_claims: list[str]
    contradictions: list[str]
    missing_required_concepts: list[str]
    reasoning_summary: str
    confidence: float  # 0.0..1.0
    cross_check_verdict: str  # AGREE_PASS | AGREE_FAIL | DISAGREE_RESOLVED | UNRESOLVED | NOT_REQUIRED
    human_verified: bool = False  # MUST ALWAYS BE False for AI/machine verdicts
    limitations: list[str] = field(default_factory=list)
    wave: str = ""
    case_id: str = ""
    deterministic_checks: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if self.human_verified is not False:
            raise ValueError(f"Automated evaluator cannot set human_verified=True for {self.item_id}")
        if self.evaluation_method == "HUMAN_VERIFIED":
            raise ValueError(f"Automated evaluator cannot set evaluation_method=HUMAN_VERIFIED for {self.item_id}")
        if self.evaluation_method not in ALLOWED_EVALUATION_METHODS:
            raise ValueError(f"Invalid evaluation_method={self.evaluation_method} for {self.item_id}")
        if self.overall_verdict not in ALLOWED_VERDICT_LABELS:
            raise ValueError(f"Invalid overall_verdict={self.overall_verdict} for {self.item_id}")
        if not (0.0 <= float(self.confidence) <= 1.0):
            raise ValueError(f"Confidence out of [0,1] for {self.item_id}: {self.confidence}")
        if not self.input_sha256 or len(self.input_sha256) != 64:
            raise ValueError(f"Invalid input_sha256 for {self.item_id}")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return asdict(self)


def aggregate_metrics_from_verdicts(
    *,
    chat_verdicts: list[dict[str, Any]],
    quiz_verdicts: list[dict[str, Any]],
    roadmap_verdicts: list[dict[str, Any]],
    tutor_verdicts: list[dict[str, Any]],
    evidence_report: dict[str, Any],
) -> dict[str, Any]:
    """Reproducibly compute all State 7 aggregate metrics strictly from persisted verdicts (0 LLM calls)."""
    # 1. Chat HO20 (denominator ALWAYS 20)
    chat_total = len(chat_verdicts)
    chat_abstained = [v for v in chat_verdicts if v.get("deterministic_checks", {}).get("generation_mode") == "abstained"]
    chat_answered = [v for v in chat_verdicts if v.get("deterministic_checks", {}).get("generation_mode") != "abstained"]
    chat_pass = [v for v in chat_verdicts if v.get("overall_verdict") == "PASS"]
    chat_false_abstention = [
        v for v in chat_abstained
        if v.get("criterion_scores", {}).get("false_abstention") is True
    ]
    cit_valid_non_abstained = [
        v for v in chat_answered
        if v.get("deterministic_checks", {}).get("six_layer_citation", {}).get("overall_label_valid") is True
    ]
    faith_scores = [
        float(v["criterion_scores"]["faithfulness_score"])
        for v in chat_verdicts
        if isinstance(v.get("criterion_scores", {}).get("faithfulness_score"), (int, float))
    ]
    faith_answered_scores = [
        float(v["criterion_scores"]["faithfulness_score"])
        for v in chat_answered
        if isinstance(v.get("criterion_scores", {}).get("faithfulness_score"), (int, float))
    ]

    # 2. Quiz Wave 2 (denominator ALWAYS 40 requested Core slots; 8 Core topics)
    core_quiz = [v for v in quiz_verdicts if not str(v.get("case_id", "")).startswith("PROBE_")]
    probe_quiz = [v for v in quiz_verdicts if str(v.get("case_id", "")).startswith("PROBE_")]
    core_joint_pass = [v for v in core_quiz if v.get("overall_verdict") == "PASS"]
    core_correct_pass = [v for v in core_quiz if v.get("criterion_scores", {}).get("correctness_pass") is True]
    core_grounding_pass = [v for v in core_quiz if v.get("criterion_scores", {}).get("grounding_pass") is True]
    core_structural_pass = [v for v in core_quiz if v.get("criterion_scores", {}).get("structural_pass") is True]

    # Group by core topic (QZ_01..QZ_08) to compute clean complete 5/5 sets
    by_topic: dict[str, list[dict[str, Any]]] = {f"QZ_{i:02d}": [] for i in range(1, 9)}
    for v in core_quiz:
        cid = str(v.get("case_id", ""))
        if cid in by_topic:
            by_topic[cid].append(v)
    clean_complete_sets = [
        tid for tid, items in by_topic.items()
        if len(items) == 5 and all(it.get("overall_verdict") == "PASS" for it in items)
    ]

    # 3. Roadmap (RM_02, RM_03)
    rm_dag_valid = [v for v in roadmap_verdicts if v.get("deterministic_checks", {}).get("dag_acyclic") is True]
    rm_semantic_pass = [v for v in roadmap_verdicts if v.get("overall_verdict") == "PASS"]

    # 4. Tutor Non-Judge (12 total = 9 valid + 3 truncated_json failures)
    tutor_valid_responses = [v for v in tutor_verdicts if v.get("deterministic_checks", {}).get("status") != "truncated_json"]
    tutor_truncated = [v for v in tutor_verdicts if v.get("deterministic_checks", {}).get("status") == "truncated_json"]
    tutor_pass = [v for v in tutor_verdicts if v.get("overall_verdict") == "PASS"]

    return {
        "schema_version": "state7_autonomous_metrics_v1",
        "human_verified": False,
        "evaluation_classification": "HYBRID_DETERMINISTIC_AND_AI_JUDGED",
        "chat_ho20": {
            "denominator_total": chat_total,
            "answered_count": len(chat_answered),
            "abstained_count": len(chat_abstained),
            "g4_07_pass_count": len(chat_pass),
            "g4_07_pass_rate_pct": round(100.0 * len(chat_pass) / max(chat_total, 1), 2),
            "g4_07_target_pct": 80.0,
            "g4_07_ai_judged_meets_target": (100.0 * len(chat_pass) / max(chat_total, 1)) >= 80.0 if chat_total == 20 else False,
            "g4_08_false_abstention_count": len(chat_false_abstention),
            "g4_08_false_abstention_rate_pct": round(100.0 * len(chat_false_abstention) / max(chat_total, 1), 2),
            "g4_08_target_max_pct": 10.0,
            "g4_08_meets_target": (100.0 * len(chat_false_abstention) / max(chat_total, 1)) <= 10.0 if chat_total == 20 else False,
            "g4_09_six_layer_valid_count": len(cit_valid_non_abstained),
            "g4_09_non_abstained_denominator": len(chat_answered),
            "g4_09_six_layer_valid_pct": round(100.0 * len(cit_valid_non_abstained) / max(len(chat_answered), 1), 2),
            "g4_09_meets_target": len(cit_valid_non_abstained) == len(chat_answered) and len(chat_answered) > 0,
            "g4_10_ho20_all20_mean_faithfulness_pct": round(100.0 * sum(faith_scores) / max(len(faith_scores), 1), 2),
            "g4_10_ho20_answered18_mean_faithfulness_pct": round(100.0 * sum(faith_answered_scores) / max(len(faith_answered_scores), 1), 2),
            "g4_10_scope_note": "HO20-only AI-judged claim entailment; does NOT claim State 4 Q40+HO20 benchmark-wide closure.",
        },
        "quiz_wave2_historical": {
            "core_topics_expected": 8,
            "core_slots_requested": 40,
            "core_slots_generated": len(core_quiz),
            "probe_slots_generated": len(probe_quiz),
            "total_generated_evaluated": len(quiz_verdicts),
            "core_structural_pass": len(core_structural_pass),
            "core_correctness_pass": len(core_correct_pass),
            "core_grounding_pass": len(core_grounding_pass),
            "g4_12_clean_complete_sets": len(clean_complete_sets),
            "g4_12_clean_set_ids": clean_complete_sets,
            "g4_12_target": 6,
            "g4_12_status": "FAIL",
            "g4_13_joint_semantic_pass": len(core_joint_pass),
            "g4_13_denominator": 40,
            "g4_13_target": 32,
            "g4_13_historical_structural_ceiling": len(core_quiz),
            "g4_13_status": "FAIL",
            "per_topic_summary": {
                tid: {
                    "generated": len(items),
                    "joint_pass": sum(1 for x in items if x.get("overall_verdict") == "PASS"),
                    "clean_complete_5_of_5": len(items) == 5 and all(x.get("overall_verdict") == "PASS" for x in items),
                }
                for tid, items in by_topic.items()
            },
        },
        "roadmap_wave3": {
            "total_cases": len(roadmap_verdicts),
            "dag_acyclic_count": len(rm_dag_valid),
            "semantic_pass_count": len(rm_semantic_pass),
            "cases": {
                v["case_id"]: {
                    "overall_verdict": v["overall_verdict"],
                    "dag_acyclic": v.get("deterministic_checks", {}).get("dag_acyclic"),
                    "prerequisite_edges": v.get("deterministic_checks", {}).get("prerequisite_edge_count"),
                    "uncovered_topics": v.get("deterministic_checks", {}).get("uncovered_topics", []),
                }
                for v in roadmap_verdicts
            },
        },
        "tutor_wave4_non_judge": {
            "total_scenarios": len(tutor_verdicts),
            "valid_responses_evaluated": len(tutor_valid_responses),
            "historical_truncated_json_failures": len(tutor_truncated),
            "historical_truncated_ids": [v["case_id"] for v in tutor_truncated],
            "ai_judged_pass_count": len(tutor_pass),
            "ai_judged_pass_rate_over_12_pct": round(100.0 * len(tutor_pass) / max(len(tutor_verdicts), 1), 2),
            "ai_judged_pass_rate_over_9_valid_pct": round(100.0 * len(tutor_pass) / max(len(tutor_valid_responses), 1), 2),
        },
        "evidence_integrity_ok": bool(evidence_report.get("overall_integrity_ok")),
    }
