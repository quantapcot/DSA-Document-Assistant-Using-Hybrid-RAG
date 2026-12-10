"""Final offline import of authorized Roadmap semantic QA (RM_02, RM_03) and State 4 closure reconciliation.

Strict guarantees:
- Zero Groq calls, zero live reruns, zero ledger mutations.
- Verifies exact STATE4_FINAL_ROADMAP_QA_PACKAGE.md size (66035 bytes) and SHA-256.
- Respects the frozen QA import schema (`evaluation_dimension` enum allows only
  chat | quiz | negative_control | concept_inventory | retrieval_judgment | http_edge):
  preserves STATE4_CONSOLIDATED_QA.jsonl intact at 199 valid schema-compliant units
  and persists the 2 Roadmap semantic QA records in companion artifact
  STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json (combined total = 201 units:
  34 human_direct_confirmed, 150 ai_assisted_authorized, 17 pending).
- Never relabels AI-assisted QA as independent human QA.
- Verifies all final budget arithmetic (564,574/650,000 tokens, 167/320 ledger calls,
  292 inner provider requests, 45,426 unlocked remaining, 40,000 locked reserve).
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_DIR = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_DIR / "live_runs"

PKG_PATH = S4_DIR / "STATE4_FINAL_ROADMAP_QA_PACKAGE.md"
CONSOLIDATED_PATH = S4_DIR / "STATE4_CONSOLIDATED_QA.jsonl"
CTX_RETR_PATH = S4_DIR / "STATE4_CONTEXTUAL_RETRIEVAL_ADJUDICATIONS.json"
ROADMAP_RAW_PATH = LIVE_DIR / "roadmap_state3_e5_frozen.jsonl"
ROADMAP_QA_OUT = S4_DIR / "STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json"
BUDGET_RECON_PATH = S4_DIR / "STATE4_FINAL_BUDGET_RECONCILIATION.json"
LEDGER_PATH = S4_DIR / "state4_budget_ledger.json"

PAIRED_MD = S4_DIR / "STATE4_PAIRED_S2_VS_S3_COMPARISON.md"
BACKLOG_MD = S4_DIR / "STATE4_ROOT_CAUSE_BACKLOG.md"
REMAINING_MD = S4_DIR / "STATE4_REMAINING_EVIDENCE_AUDIT.md"

EXPECTED_PKG_SIZE = 66035
EXPECTED_PKG_SHA256 = "44850faeb24417fefd0072e3853c4ea3f087c5b56393eb77f1f3d7cb84129a26"
FROZEN_ALLOWED_DIMENSIONS = {
    "chat",
    "quiz",
    "negative_control",
    "concept_inventory",
    "retrieval_judgment",
    "http_edge",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    # 1. Verify Roadmap QA evidence package identity
    pkg_bytes = PKG_PATH.read_bytes()
    assert len(pkg_bytes) == EXPECTED_PKG_SIZE, f"Package size mismatch: {len(pkg_bytes)} != {EXPECTED_PKG_SIZE}"
    pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()
    assert pkg_sha == EXPECTED_PKG_SHA256, f"Package SHA-256 mismatch: {pkg_sha} != {EXPECTED_PKG_SHA256}"
    pkg_text = pkg_bytes.decode("utf-8")
    assert "state3_e5_frozen::roadmap::RM_02" in pkg_text
    assert "state3_e5_frozen::roadmap::RM_03" in pkg_text

    # Verify original raw Roadmap records preserved untouched
    rm_raw = [r for r in load_jsonl(ROADMAP_RAW_PATH) if r.get("status") != "blocked"]
    assert len(rm_raw) == 2
    rm_by_id = {r["scenario_id"]: r for r in rm_raw}
    assert set(rm_by_id.keys()) == {"RM_02", "RM_03"}

    # 2. Verify frozen-schema 199-unit consolidated QA ledger
    crows = load_jsonl(CONSOLIDATED_PATH)
    assert len(crows) == 199, f"Expected 199 rows in STATE4_CONSOLIDATED_QA.jsonl, got {len(crows)}"
    keys = {(r["system_arm"], r["case_id"], r["evaluation_dimension"]) for r in crows}
    assert len(keys) == 199, "Duplicate composite keys in STATE4_CONSOLIDATED_QA.jsonl"
    dims = {r["evaluation_dimension"] for r in crows}
    assert dims.issubset(FROZEN_ALLOWED_DIMENSIONS), f"Unexpected dimension outside frozen enum: {dims - FROZEN_ALLOWED_DIMENSIONS}"

    prov_199 = Counter(r["review_provenance"] for r in crows)
    assert prov_199["human_direct_confirmed"] == 34
    assert prov_199["ai_assisted_authorized"] == 148
    assert prov_199["pending"] == 17
    quiz_count = sum(1 for r in crows if r["evaluation_dimension"] == "quiz")
    assert quiz_count == 48, f"Expected 48 preserved quiz rows, got {quiz_count}"
    neg_pending = sum(1 for r in crows if r["evaluation_dimension"] == "negative_control" and r["review_provenance"] == "pending")
    ci_pending = sum(1 for r in crows if r["evaluation_dimension"] == "concept_inventory" and r["review_provenance"] == "pending")
    assert neg_pending == 5 and ci_pending == 12

    ctx_adj = json.loads(CTX_RETR_PATH.read_text(encoding="utf-8"))
    ctx_count = len(ctx_adj.get("adjudications", ctx_adj if isinstance(ctx_adj, list) else []))
    assert ctx_count == 4

    # 3. Verify exact final budget arithmetic (zero mutations)
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    assert ledger["committed_tokens"] == 564574
    assert ledger["max_total_tokens"] == 650000
    assert ledger["committed_calls"] == 167
    assert ledger["max_total_calls"] == 320
    assert ledger["task_committed_tokens"]["task4"] == 243965
    assert ledger["task_caps"]["task4"] == 255000
    assert ledger["task_committed_tokens"]["task5"] == 282519
    assert ledger["task_caps"]["task5"] == 315000
    assert ledger["task_committed_tokens"]["task6_roadmap"] == 38090
    assert ledger["task_caps"]["task6_roadmap"] == 40000
    assert ledger["task_committed_tokens"]["reserve"] == 0
    assert ledger["task_caps"]["reserve"] == 40000
    assert ledger["reserve_approved"] is False
    assert ledger["inflight"] == {}
    assert len(ledger["completed_case_ids"]) == 158
    unlocked_remaining = (ledger["max_total_tokens"] - ledger["task_caps"]["reserve"]) - ledger["committed_tokens"]
    total_remaining = ledger["max_total_tokens"] - ledger["committed_tokens"]
    assert unlocked_remaining == 45426
    assert total_remaining == 85426
    assert unlocked_remaining + ledger["task_caps"]["reserve"] == total_remaining
    assert (
        ledger["task_committed_tokens"]["task4"]
        + ledger["task_committed_tokens"]["task5"]
        + ledger["task_committed_tokens"]["task6_roadmap"]
        == ledger["committed_tokens"]
    )

    now_iso = datetime.now(timezone.utc).isoformat()

    # 4. Write companion artifact STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json
    roadmap_adjudications = {
        "artifact_id": "STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS_V1",
        "imported_utc": now_iso,
        "schema_compatibility_note": (
            "The frozen STATE4_CONSOLIDATED_QA.jsonl schema (export_supplementary_qa_package.py) restricts "
            "evaluation_dimension to {chat, quiz, negative_control, concept_inventory, retrieval_judgment, http_edge}. "
            "Rather than forcing an unsupported 'roadmap' enum value into STATE4_CONSOLIDATED_QA.jsonl, these two "
            "authorized Roadmap semantic adjudications are preserved in this companion artifact while keeping "
            "STATE4_CONSOLIDATED_QA.jsonl schema-valid at 199 units (combined total = 201 units)."
        ),
        "source_package": {
            "path": str(PKG_PATH),
            "size_bytes": EXPECTED_PKG_SIZE,
            "sha256": EXPECTED_PKG_SHA256,
            "checkpoint_sha": "1f272ea1ca820b7a03e38a3e93fd420cd80d6809",
        },
        "independent_structural_results_preserved": {
            "http_success": "2/2",
            "valid_prerequisite_dag": "2/2",
            "resolved_citations": "31/31",
            "verbatim_support_quotes": "24/26",
            "non_conflation_note": (
                "Structural DAG validity (valid IDs and topological order) does NOT establish pedagogical prerequisite quality; "
                "both scenarios failed pedagogical sequencing and prerequisite consistency."
            ),
        },
        "adjudications": [
            {
                "composite_id": "state3_e5_frozen::roadmap::RM_02",
                "case_id": "RM_02",
                "system_arm": "state3_e5_frozen",
                "evaluation_dimension": "roadmap",
                "direct_human_verdict": "NOT_REVIEWED",
                "ai_assisted_proposal": "FAIL",
                "semantic_correctness": "FAIL",
                "semantic_grounding": "FAIL",
                "review_provenance": "ai_assisted_authorized",
                "five_dimensional_adjudication": {
                    "adjudication_nature": "supplemental_authorized_qualitative_adjudication_not_numerical_gate",
                    "topic_coverage": "FAIL",
                    "sequencing_and_prerequisite_consistency": "FAIL",
                    "learning_objectives_and_key_knowledge": "FAIL",
                    "semantic_grounding_and_citations": "FAIL",
                    "cleanliness_and_noise_absence": "FAIL",
                },
                "mandatory_ku_coverage": {
                    "KU1": {"status": "PARTIAL", "note": "Binary tree traversals incomplete."},
                    "KU2": {"status": "PARTIAL", "note": "BST operations incomplete."},
                    "KU3": {"status": "FAIL", "note": "AVL omitted from the generated learning sequence."},
                    "KU4": {"status": "PARTIAL", "note": "Heapify, extract mechanics, and full heap-order properties missing."},
                },
                "rationale": [
                    "AVL is absent from the generated learning sequence.",
                    "Binary tree traversals and BST operations are incomplete.",
                    "Heapify, extract mechanics and full heap-order properties are missing.",
                    "T10 teaches advanced weighted-tree character access, yet is required before T2 Tree Fundamentals.",
                    "T8, T9, T10, T11 and other advanced items introduce scope drift.",
                    "T1 and T4 partially duplicate content.",
                    "T17 depends on contextual information not fully established by its cited passage.",
                    "T18 inadequately distinguishes explicit-key Treap and implicit-key Treap operations.",
                    "T10 support_quote fails the verbatim check, although its underlying algorithmic meaning is supported.",
                    "Uncovered topics contain duplicated concepts, unrelated topics and boilerplate.",
                ],
                "independent_structural_summary": {
                    "http_status": 200,
                    "items": 13,
                    "valid_prerequisite_dag": True,
                    "resolved_citations": "15/15",
                    "verbatim_support_quotes": "12/13 (T10 failed verbatim check)",
                    "internal_rejection_trace": "NOT_PERSISTED",
                },
                "reviewer_id": None,
                "reviewed_utc": now_iso,
            },
            {
                "composite_id": "state3_e5_frozen::roadmap::RM_03",
                "case_id": "RM_03",
                "system_arm": "state3_e5_frozen",
                "evaluation_dimension": "roadmap",
                "direct_human_verdict": "NOT_REVIEWED",
                "ai_assisted_proposal": "FAIL",
                "semantic_correctness": "FAIL",
                "semantic_grounding": "FAIL",
                "review_provenance": "ai_assisted_authorized",
                "five_dimensional_adjudication": {
                    "adjudication_nature": "supplemental_authorized_qualitative_adjudication_not_numerical_gate",
                    "topic_coverage": "FAIL",
                    "sequencing_and_prerequisite_consistency": "FAIL",
                    "learning_objectives_and_key_knowledge": "FAIL",
                    "semantic_grounding_and_citations": "FAIL",
                    "cleanliness_and_noise_absence": "FAIL",
                },
                "mandatory_ku_coverage": {
                    "KU1": {"status": "PARTIAL", "note": "Graph representations not comprehensively taught."},
                    "KU2": {"status": "FAIL", "note": "BFS omitted from the learning sequence."},
                    "KU3": {"status": "PASS", "note": "DFS covered."},
                    "KU4": {"status": "PARTIAL", "note": "Shortest-path algorithm preconditions missing."},
                },
                "rationale": [
                    "BFS is absent from the learning sequence.",
                    "Graph representations are not comprehensively taught.",
                    "Shortest-path algorithm preconditions are missing.",
                    "Advanced DFS and shortest-path material lacks explicit foundational prerequisites.",
                    "T5 and T9 substantially duplicate Fibonacci Heap content.",
                    "T18 relies mainly on a table of contents.",
                    "T12 and T13 introduce poorly scoped computational complexity topics.",
                    "T11 insufficiently distinguishes explicit enumeration of all paths from shortest-path tree representation.",
                    "T16 lacks complete conditions and consistent notation.",
                    "T21 fails to distinguish FIFO Queue, Stack and Priority Queue. Its cited source itself contains misleading statements; recorded explicitly as a corpus-quality issue, not solely an LLM hallucination.",
                    "T10 support_quote fails the verbatim check, although the core shortest-path definition is supported.",
                    "Uncovered topics contain boilerplate and already partially covered concepts.",
                ],
                "corpus_quality_defect_flags": [
                    "RM_03.T21: Cited corpus passage contains misleading conflation of FIFO Queue, Stack, and Priority Queue (source-quality issue, not solely LLM hallucination)."
                ],
                "independent_structural_summary": {
                    "http_status": 200,
                    "items": 13,
                    "valid_prerequisite_dag": True,
                    "resolved_citations": "16/16",
                    "verbatim_support_quotes": "12/13 (T10 failed verbatim check)",
                    "internal_rejection_trace": "NOT_PERSISTED",
                },
                "reviewer_id": None,
                "reviewed_utc": now_iso,
            },
        ],
        "reconciled_qa_counts": {
            "frozen_schema_consolidated_jsonl": {
                "path": str(CONSOLIDATED_PATH),
                "total": 199,
                "human_direct_confirmed": 34,
                "ai_assisted_authorized": 148,
                "pending": 17,
            },
            "roadmap_companion_artifact": {
                "path": str(ROADMAP_QA_OUT),
                "total": 2,
                "human_direct_confirmed": 0,
                "ai_assisted_authorized": 2,
                "pending": 0,
            },
            "combined_total": {
                "total": 201,
                "human_direct_confirmed": 34,
                "ai_assisted_authorized": 150,
                "pending": 17,
            },
            "separate_contextual_retrieval_adjudications": 4,
            "original_blind_retrieval_pending_preserved": 4,
        },
    }
    ROADMAP_QA_OUT.write_text(json.dumps(roadmap_adjudications, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 5. Update STATE4_FINAL_BUDGET_RECONCILIATION.json with final closure-readiness state
    recon = json.loads(BUDGET_RECON_PATH.read_text(encoding="utf-8"))
    assert recon["ledger_vs_inner_provider_requests"]["total_observed_inner_provider_requests"] == 292
    recon["updated_utc"] = now_iso
    recon["final_status"] = {
        "eligible_live_evaluation": "COMPLETED",
        "semantic_review": "COMPLETED WITH KNOWN EVIDENCE LIMITATIONS",
        "quality_acceptance": "NO-GO",
        "formal_state4_closure": "AWAITING PROJECT OWNER APPROVAL",
    }
    recon["eligible_live_execution_summary"] = {
        "completed_eligible_case_ids": 158,
        "planned_eligible_case_ids": 158,
        "excluded_unvalidated_negative_controls": 5,
    }
    recon["final_qa_reconciliation"] = roadmap_adjudications["reconciled_qa_counts"]
    recon["roadmap_semantic_qa_summary"] = {
        "RM_02": {"semantic_correctness": "FAIL", "semantic_grounding": "FAIL", "provenance": "ai_assisted_authorized", "ku3_avl": "FAIL (omitted)"},
        "RM_03": {"semantic_correctness": "FAIL", "semantic_grounding": "FAIL", "provenance": "ai_assisted_authorized", "ku2_bfs": "FAIL (omitted)", "corpus_quality_defect": "T21"},
        "structural_preserved": {"http_success": "2/2", "valid_dag": "2/2", "resolved_citations": "31/31", "verbatim_quotes": "24/26"},
    }
    BUDGET_RECON_PATH.write_text(json.dumps(recon, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 6. Update the 3 local markdown reports (idempotent marker guards)
    m_pair = "### Final Roadmap Semantic QA Verdicts (Imported — `ai_assisted_authorized`)"
    if PAIRED_MD.exists() and m_pair not in PAIRED_MD.read_text(encoding="utf-8"):
        PAIRED_MD.write_text(
            PAIRED_MD.read_text(encoding="utf-8")
            + f"\n\n{m_pair}\n\n"
            + "- **`state3_e5_frozen::roadmap::RM_02`:** Semantic Correctness = **`FAIL`**, Semantic Grounding = **`FAIL`**, all 5 qualitative rubric dimensions = **`FAIL`** (`KU1: PARTIAL`, `KU2: PARTIAL`, `KU3: FAIL — AVL omitted`, `KU4: PARTIAL`). Independent structural checks preserved (`HTTP 200`, `DAG valid`, `15/15` citations resolved, `12/13` verbatim quotes).\n"
            + "- **`state3_e5_frozen::roadmap::RM_03`:** Semantic Correctness = **`FAIL`**, Semantic Grounding = **`FAIL`**, all 5 qualitative rubric dimensions = **`FAIL`** (`KU1: PARTIAL`, `KU2: FAIL — BFS omitted`, `KU3: PASS`, `KU4: PARTIAL`; `T21` flagged as **corpus-quality issue** where source conflates FIFO Queue/Stack/Priority Queue). Independent structural checks preserved (`HTTP 200`, `DAG valid`, `16/16` citations resolved, `12/13` verbatim quotes).\n"
            + "- **Non-conflation note:** Structural DAG validity (`2/2`) does NOT imply pedagogical prerequisite quality (both failed sequencing/prerequisites, e.g., `RM_02 T10` weighted-tree access required before `T2` Tree Fundamentals).\n",
            encoding="utf-8",
        )

    m_back = "### Final Roadmap Semantic QA Additions (State 6/7 Handover — Confirmed Observations vs Proposed Root Causes)"
    if BACKLOG_MD.exists() and m_back not in BACKLOG_MD.read_text(encoding="utf-8"):
        BACKLOG_MD.write_text(
            BACKLOG_MD.read_text(encoding="utf-8")
            + f"\n\n{m_back}\n\n"
            + "- **Mandatory Topic Coverage:** **[CONFIRMED OBSERVATION]** `RM_02` omitted `AVL` (`KU3 FAIL`) and incomplete Binary Tree traversals/BST/Heapify; `RM_03` omitted `BFS` (`KU2 FAIL`) and graph representations/shortest-path preconditions. **[PROPOSED ROOT CAUSE / FIX]** Inventory candidate pruning drops requested goal subtopics; enforce hard goal-subtopic inclusion constraints before budget cutoff.\n"
            + "- **Pedagogical Prerequisite Ordering (vs Structural DAG):** **[CONFIRMED OBSERVATION]** Despite `2/2` structurally valid DAGs, `RM_02` places advanced weighted-tree access (`T10`) as prerequisite to `T2` Tree Fundamentals, and `RM_03` introduces advanced DFS/shortest-path without foundational prerequisites. **[PROPOSED ROOT CAUSE / FIX]** Add explicit difficulty-tier / foundational-first prerequisite validation beyond mere cycle/ID checks.\n"
            + "- **Scope Drift & Duplicate Topics:** **[CONFIRMED OBSERVATION]** `RM_02` drifts into `T8–T11` advanced topics and duplicates `T1`/`T4`; `RM_03` duplicates Fibonacci Heap (`T5`/`T9`), relies on a table of contents (`T18`), and drifts into computational complexity (`T12`/`T13`). **[PROPOSED ROOT CAUSE / FIX]** Add semantic deduplication and goal-relevance filtering before roadmap drafting.\n"
            + "- **Citation Entailment & Verbatim Quotes:** **[CONFIRMED OBSERVATION]** `RM_02 T17` relies on unestablished context, `T18` blurs explicit vs implicit Treap; `RM_03 T11`/`T16` lack distinction/conditions; `T10` in both scenarios fails verbatim quote check (`24/26`). **[PROPOSED ROOT CAUSE / FIX]** Enforce strict substring quote validation and entailment review.\n"
            + "- **Corpus Source-Quality Defect:** **[CONFIRMED OBSERVATION]** `RM_03 T21` fails to distinguish FIFO Queue, Stack, and Priority Queue because the **cited corpus source itself contains misleading statements** (not solely an LLM hallucination). **[PROPOSED ROOT CAUSE / FIX]** Curate/flag low-quality training PDFs in corpus hygiene pipeline (State 6) rather than treating source errors as purely model errors.\n"
            + "- **Boilerplate & Uncovered-Topic Filtering:** **[CONFIRMED OBSERVATION]** `uncovered_topics` contains PDF boilerplate (`Studeersnel`, author/faculty headers, `Tips`), duplicated entries, and already partially covered items. **[PROPOSED ROOT CAUSE / FIX]** Filter boilerplate headings at ingestion/inventory time and deduplicate `uncovered_topics` against covered items.\n",
            encoding="utf-8",
        )

    m_rem = "### Final Closure Readiness Snapshot (201 Combined QA Units — Awaiting Project Owner Approval)"
    if REMAINING_MD.exists() and m_rem not in REMAINING_MD.read_text(encoding="utf-8"):
        REMAINING_MD.write_text(
            REMAINING_MD.read_text(encoding="utf-8")
            + f"\n\n{m_rem}\n\n"
            + "- **Final Status:** Eligible Live Evaluation = **`COMPLETED` (`158/158`)** | Semantic Review = **`COMPLETED WITH KNOWN EVIDENCE LIMITATIONS`** | Quality Acceptance = **`NO-GO`** | Formal State 4 Closure = **`AWAITING PROJECT OWNER APPROVAL`**.\n"
            + "- **Exact Reconciled QA Counts:**\n"
            + "  - Frozen-schema consolidated ledger (`STATE4_CONSOLIDATED_QA.jsonl`): **`199` units** (`34` `human_direct_confirmed`, `148` `ai_assisted_authorized`, `17` `pending`).\n"
            + "  - Companion Roadmap semantic QA artifact (`STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`): **`2` units** (`0` `human_direct_confirmed`, `2` `ai_assisted_authorized` — `RM_02` FAIL/FAIL, `RM_03` FAIL/FAIL).\n"
            + "  - **Combined Total:** **`201` QA units** (`34` `human_direct_confirmed`, `150` `ai_assisted_authorized`, `17` `pending`), plus **`4` separate contextual retrieval adjudications**.\n"
            + "- **Unresolved Evidence Limitations Explicitly Retained (NOT Claimed Resolved):** `5` unvalidated negative controls (`ROB_UNANS_01..04`, `NEG-HO10`), `12` unresolved concept inventory units, `4` original blind retrieval `PENDING` rows, corpus-quality defect in `RM_03.T21`, and `NOT_PERSISTED` historical Quiz/Roadmap verification traces.\n",
            encoding="utf-8",
        )

    print(json.dumps({
        "status": "OK",
        "package_verified": {"size_bytes": len(pkg_bytes), "sha256": pkg_sha},
        "qa_counts": roadmap_adjudications["reconciled_qa_counts"],
        "budget_verified": {
            "committed_tokens": ledger["committed_tokens"],
            "max_total_tokens": ledger["max_total_tokens"],
            "unlocked_remaining": unlocked_remaining,
            "locked_reserve": ledger["task_caps"]["reserve"],
            "total_remaining": total_remaining,
            "committed_ledger_calls": ledger["committed_calls"],
            "observed_inner_http_requests": recon["ledger_vs_inner_provider_requests"]["total_observed_inner_provider_requests"],
            "completed_eligible_cases": len(ledger["completed_case_ids"]),
            "inflight_count": len(ledger["inflight"]),
        },
        "final_status": recon["final_status"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
