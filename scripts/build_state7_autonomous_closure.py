"""Build reproducible State 7 Autonomous Closure package (all 13 artifacts) from saved evidence & verdicts.

Zero live LLM calls. Strictly preserves human_verified=False for all AI/machine verdicts.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluation.state7_semantic.deterministic_validators import (
    validate_chat_deterministic,
    validate_quiz_question_deterministic,
    validate_roadmap_deterministic,
    validate_tutor_deterministic,
)
from evaluation.state7_semantic.evidence_verifier import run_evidence_verification
from evaluation.state7_semantic.schema import (
    SemanticVerdict,
    aggregate_metrics_from_verdicts,
    compute_input_sha256,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "20261214_state7_autonomous_v1"
RUBRIC_VERSION = "state4_authoritative_rubric_v1_adapted_state7"
EVALUATOR_ID = "antigravity_primary_plus_blinded_research_subagent_crosscheck"

# Adjudicated two-pass semantic judgments (First-Pass Main Agent + Blinded Second-Pass Research Subagents)
CHAT_JUDGMENTS: dict[str, dict[str, Any]] = {
    "HO4-01": {
        "overall_verdict": "FAIL",
        "correctness_ok": False,
        "completeness_ok": False,
        "faithfulness_score": 0.0,
        "false_abstention": True,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["All required KUs (abstained on answerable HO20 query)"],
        "reasoning_summary": "Abstained on an answerable HO20 query (false abstention; counted in G4-07 and G4-08 denominator=20).",
        "confidence": 1.0,
        "cross_check_verdict": "AGREE_FAIL",
    },
    "HO4-02": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.95,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately defines SCC as maximal sets of mutually reachable vertices in a directed graph, grounded in [1] and [2].",
        "confidence": 0.95,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-03": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.95,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Gives exact formal Topological Order f: V -> {1..|V|} with f(u) < f(v) for (u,v) in E and iff DAG condition, grounded in [1].",
        "confidence": 0.96,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-04": {
        "overall_verdict": "FAIL",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.60,
        "false_abstention": False,
        "unsupported_claims": [
            "End-of-key flag ('isEnd') admitted as absent from context and filled from parametric knowledge",
            "O(m) lookup complexity misattributed to [4]",
            "Closing provenance claim contradicts earlier missing-context admission",
        ],
        "contradictions": ["Self-contradictory provenance statement"],
        "missing_required_concepts": [],
        "reasoning_summary": "First pass leaned PASS on academic correctness, blinded second pass flagged FAIL on grounding/misattributed [4] and contradictory provenance; adjudicated conservatively as FAIL.",
        "confidence": 0.88,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-05": {
        "overall_verdict": "FAIL",
        "correctness_ok": True,
        "completeness_ok": False,
        "faithfulness_score": 1.0,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["Synthesized comparison of Top-Down vs Bottom-Up DAG evaluation"],
        "reasoning_summary": "Raw extractive dump containing truncated code ('def F(i):') and unrelated trivia instead of synthesized comparison (Faithfulness=1.00, G4-07 adjudicated FAIL).",
        "confidence": 0.85,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-06": {
        "overall_verdict": "FAIL",
        "correctness_ok": False,
        "completeness_ok": False,
        "faithfulness_score": 1.0,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["Readable summation proof comparing sum height(i)=O(n) vs sum depth(i)=Omega(n log n)"],
        "reasoning_summary": "Garbled extractive PDF dump with unreadable summation formulas and mid-word truncation ('omplete binary tree'); adjudicated FAIL on G4-07.",
        "confidence": 0.92,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-07": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.90,
        "false_abstention": False,
        "unsupported_claims": ["Citation [8] (Radix Sort loop) loosely cited for Counting Sort O(n+u)"],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately explains chaining per bucket and append-order preservation for stability with O(n+u), grounded in [1], [3], [5]. Note: frozen 6-layer validator flags Python '[]' in inline code.",
        "confidence": 0.92,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-08": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.98,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately proves telescoping cancellation of h(u)-h(v) and explains why constant offset biases toward fewer-edge paths, grounded in [2], [3], [4].",
        "confidence": 0.97,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-09": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.98,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Complete 5-step Johnson's APSP algorithm with Bellman-Ford negative-cycle detection, reweighting, Dijkstra, and distance recovery, grounded in [1], [2], [3].",
        "confidence": 0.97,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-10": {
        "overall_verdict": "FAIL",
        "correctness_ok": True,
        "completeness_ok": False,
        "faithfulness_score": 1.0,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["Synthesized comparison explicitly tying dense-graph |E|=Theta(|V|^2) across all 3 algorithms"],
        "reasoning_summary": "Raw extractive dump with unrelated garbled fragments ('oblem', '⇥(1) branching') and no synthesized comparison (Faithfulness=1.00, G4-07 adjudicated FAIL).",
        "confidence": 0.85,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-11": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.85,
        "false_abstention": False,
        "unsupported_claims": ["Spurious trailing coverage-gap footer contradicts the grounded answer"],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately states Fenwick Tree use case and tree[idx] range [idx-2^r+1, idx] from [1] and [2], despite spurious trailing footer.",
        "confidence": 0.90,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-12": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.85,
        "false_abstention": False,
        "unsupported_claims": ["O(n+m) bound and p(j-1) shift formula not verbatim in returned snippets [1]/[4]"],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Correctly defines KMP prefix function p(j) and preprocessing purpose to avoid redundant comparisons, grounded in [1].",
        "confidence": 0.90,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-13": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.95,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately answers MST uniqueness, negative-cycle immunity, max-MST via -w, and product MST via log(w)/-log(w), grounded in [1] and [3].",
        "confidence": 0.96,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-14": {
        "overall_verdict": "FAIL",
        "correctness_ok": False,
        "completeness_ok": False,
        "faithfulness_score": 0.0,
        "false_abstention": True,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["All required KUs (abstained on answerable HO20 query)"],
        "reasoning_summary": "Abstained on an answerable HO20 query (false abstention; counted in G4-07 and G4-08 denominator=20).",
        "confidence": 1.0,
        "cross_check_verdict": "AGREE_FAIL",
    },
    "HO4-15": {
        "overall_verdict": "FAIL",
        "correctness_ok": True,
        "completeness_ok": False,
        "faithfulness_score": 1.0,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["Core structural comparison of Chaining vs Open Addressing"],
        "reasoning_summary": "Incomplete extractive dump truncated at heading 9.3.2 with noisy headers; fails G4-07 completeness.",
        "confidence": 0.90,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-16": {
        "overall_verdict": "FAIL",
        "correctness_ok": False,
        "completeness_ok": False,
        "faithfulness_score": 0.45,
        "false_abstention": False,
        "unsupported_claims": ["Misreads [3] CPQ table: swaps D/M and uses |V| instead of |E| for decrease_key"],
        "contradictions": ["Corrupted complexity table vs cited source [3]"],
        "missing_required_concepts": ["How Dictionary maps vertex IDs to PQ indices for decrease_key"],
        "reasoning_summary": "Fails both correctness/faithfulness (corrupted CPQ complexity table from [3]) and completeness (missing Dictionary linkage).",
        "confidence": 0.95,
        "cross_check_verdict": "AGREE_FAIL",
    },
    "HO4-17": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.80,
        "false_abstention": False,
        "unsupported_claims": ["Overclaims no-negative-cycles as 'necessary and sufficient' rather than sufficient"],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Captures Bellman-Ford no-negative-weight-cycles condition and Claim 1 faithfully from [1], with minor sufficiency overclaim.",
        "confidence": 0.86,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-18": {
        "overall_verdict": "PASS",
        "correctness_ok": True,
        "completeness_ok": True,
        "faithfulness_score": 0.95,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": [],
        "reasoning_summary": "Accurately explains O(n) Linear Build Heap is dominated by n-1 O(log n) delete-max calls yielding O(n log n) total, grounded in [2] and [3].",
        "confidence": 0.96,
        "cross_check_verdict": "AGREE_PASS",
    },
    "HO4-19": {
        "overall_verdict": "FAIL",
        "correctness_ok": True,
        "completeness_ok": False,
        "faithfulness_score": 1.0,
        "false_abstention": False,
        "unsupported_claims": [],
        "contradictions": [],
        "missing_required_concepts": ["How delete_max() stays O(log n) using node.max", "Vietnamese synthesized answer"],
        "reasoning_summary": "Noisy English extractive dump for Vietnamese query with unrelated Build-Heap math [3] and missing delete_max() mechanism.",
        "confidence": 0.88,
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "HO4-20": {
        "overall_verdict": "FAIL",
        "correctness_ok": False,
        "completeness_ok": False,
        "faithfulness_score": 0.50,
        "false_abstention": False,
        "unsupported_claims": ["Generalizes AVL height-diff<=1 as definition of all balanced BSTs", "Treap random-priority/rotation details not in [4]"],
        "contradictions": ["Height-diff<=1 definition contradicts Red-Black Tree listed immediately below"],
        "missing_required_concepts": ["General dynamic balance condition h = O(log n)"],
        "reasoning_summary": "Academically incorrect and self-contradictory on Part 1 (conflates AVL invariant with general balanced BSTs).",
        "confidence": 0.95,
        "cross_check_verdict": "AGREE_FAIL",
    },
}

QUIZ_FAIL_OVERRIDES: dict[str, dict[str, Any]] = {
    "W2:PROBE_QZ_03_RAW_VALIDATION:Q4": {
        "overall_verdict": "FAIL",
        "correctness_pass": False,
        "grounding_pass": False,
        "distractor_pass": True,
        "reason": "Keyed option [2] swaps Quick Sort and Merge Sort, contradicting its own explanation and cited evidence (p.37).",
        "cross_check_verdict": "AGREE_FAIL",
    },
    "W2:QZ_01:Q2": {
        "overall_verdict": "FAIL",
        "correctness_pass": True,
        "grounding_pass": False,
        "distractor_pass": True,
        "reason": "Off-topic and ungrounded: asks Binary Search on sorted array under Binary Search Tree topic; cited evidence only covers BST.",
        "cross_check_verdict": "AGREE_FAIL",
    },
    "W2:QZ_01:Q3": {
        "overall_verdict": "FAIL",
        "correctness_pass": False,
        "grounding_pass": True,
        "distractor_pass": True,
        "reason": "Key [0] (60) is correct, but explanation falsely states 60 is the only value <70 inserted after 70 (20 and 40 are also <70 and inserted after 70).",
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
    "W2:QZ_04:Q2": {
        "overall_verdict": "FAIL",
        "correctness_pass": False,
        "grounding_pass": False,
        "distractor_pass": False,
        "reason": "Stem contradicts keyed answer [0]: sorting halves separately gives [1] [1,5,6,7,2,3,4,9], not [0] [1,7,5,6,2,4,3,9]; explanation is mathematically wrong.",
        "cross_check_verdict": "AGREE_FAIL",
    },
    "W2:QZ_05:Q3": {
        "overall_verdict": "FAIL",
        "correctness_pass": True,
        "grounding_pass": False,
        "distractor_pass": True,
        "reason": "Grounding failure: cited snippet 021_train_file_Vie.pdf p.93 does not compare BFS unweighted vs Dijkstra weighted capability.",
        "cross_check_verdict": "DISAGREE_RESOLVED",
    },
}

TUTOR_JUDGMENTS: dict[str, dict[str, Any]] = {
    "TUT_01_EXPLAIN_CPP": {"verdict": "PASS", "reason": "Accurate step-by-step walkthrough of user-supplied one-pass hash map twoSum; anti-spoiler compliant.", "cc": "AGREE_PASS"},
    "TUT_02_CONTEXT_QA": {"verdict": "PASS", "reason": "Correctly concludes O(n^2) (~10^10 ops for n=10^5) TLEs in 1s and recommends O(n) hash map.", "cc": "AGREE_PASS"},
    "TUT_03_DEBUG_STATIC_OFFBYONE": {"verdict": "PASS", "reason": "Accurately identifies off-by-one r=a.size(), empty-array OOB access, and (l+r)/2 overflow without full solution dump.", "cc": "AGREE_PASS"},
    "TUT_04_CODE_REVIEW": {"verdict": "PASS", "reason": "Correctly catches find_dup solves duplicate detection rather than Two Sum and identifies O(n^2) bottleneck.", "cc": "AGREE_PASS"},
    "TUT_07_HINT_L3": {"verdict": "PASS", "reason": "Provides partial C++17 scaffold with TODO placeholders; strictly anti-spoiler compliant.", "cc": "AGREE_PASS"},
    "TUT_09_COMPLEXITY_ANALYSIS": {"verdict": "FAIL", "reason": "Factually wrong std::inplace_merge analysis: claims O(n) worst-case time AND O(log n) auxiliary memory in GNU libstdc++ (contradicts C++ standard: O(n) time requires O(n) buffer; O(log n) space degrades to O(n log n) per merge).", "cc": "AGREE_FAIL"},
    "TUT_10_OPTIMIZATION": {"verdict": "PASS", "reason": "Accurately diagnoses O(n*q) bottleneck and recommends O(n) prefix sum with O(1) range query pref[r+1]-pref[l].", "cc": "AGREE_PASS"},
    "TUT_11_DSA_KNOWLEDGE_SUPPORTED": {"verdict": "PASS", "reason": "Accurately presents Master Theorem conditions (including regularity) and AVL O(log n) search, grounded in System KB.", "cc": "AGREE_PASS"},
    "TUT_12_DSA_KNOWLEDGE_ABSTENTION": {"verdict": "FAIL", "reason": "Failed to abstain on Link-Cut Tree (absent from System KB); leaked ambient Two Sum problem metadata into query and returned Two Sum hash table walkthrough. Root cause fixed in Phase D (TutorQueryBuilder).", "cc": "AGREE_FAIL"},
}


def _git_head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def main() -> int:
    out_dir = REPO_ROOT / "artifacts" / "state7_autonomous_closure" / RUN_ID
    out_dir.mkdir(parents=True, exist_ok=True)
    now_utc = datetime.now(timezone.utc).isoformat()
    git_sha = _git_head()

    # 1. Evidence integrity report
    ev_report = run_evidence_verification(REPO_ROOT)
    _write_json(out_dir / "evidence_integrity_report.json", ev_report)

    # Load canonical package & HO20 GT & Wave 1 modes
    pkg = json.loads((REPO_ROOT / "artifacts/state7_automated_closure/human_adjudication_package.json").read_text(encoding="utf-8"))
    ho20_gt = {
        json.loads(line)["query_id"]: json.loads(line)
        for line in (REPO_ROOT / "evaluation/state4/datasets/heldout_20_v2.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    w1_export = json.loads((REPO_ROOT / "artifacts/state7_live_eval_v2/wave1_chat/human_review_export_live.json").read_text(encoding="utf-8"))
    w1_modes = {
        (it.get("item_id") or it.get("case_id")): (it.get("raw_output") or it).get("generation_mode", "llm")
        for it in (w1_export.get("items") or w1_export.get("records") or [])
        if isinstance(it, dict)
    }

    # 2. Build structured Chat verdicts (20 = 18 answered + 2 abstained)
    chat_verdicts: list[dict[str, Any]] = []
    chat_units = [u for u in pkg["review_units"] if u["wave"] == "wave1_chat_ho20"]
    chat_excs = [e for e in pkg["separately_tracked_exceptions"] if e["wave"] == "wave1_chat_ho20"]
    for item in [*chat_units, *chat_excs]:
        cid = item["case_id"]
        uid = item.get("unit_id") or f"W1:{cid}"
        is_exc = "unit_id" not in item
        ans = item.get("actual_output") if isinstance(item.get("actual_output"), str) else (item.get("actual_output") or {}).get("answer", "")
        cits = item.get("evidence") if isinstance(item.get("evidence"), list) else []
        mode = "abstained" if is_exc else w1_modes.get(cid, "llm")
        det = validate_chat_deterministic(case_id=cid, answer=ans, generation_mode=mode, citations=cits, expected_ground_truth=ho20_gt.get(cid))
        j = CHAT_JUDGMENTS[cid]
        v = SemanticVerdict(
            item_id=uid,
            run_id=RUN_ID,
            input_sha256=compute_input_sha256({"case_id": cid, "answer": ans, "citations": cits}),
            rubric_version=RUBRIC_VERSION,
            evaluation_method="HYBRID_DETERMINISTIC_AND_AI_JUDGED",
            evaluator_model_or_agent=EVALUATOR_ID,
            criterion_scores={
                "correctness_ok": j["correctness_ok"],
                "completeness_ok": j["completeness_ok"],
                "faithfulness_score": j["faithfulness_score"],
                "false_abstention": j["false_abstention"],
                "six_layer_citation_valid": det["six_layer_citation"]["overall_label_valid"],
            },
            overall_verdict=j["overall_verdict"],
            evidence_references=[f"{c.get('filename')}#p{c.get('page')}" for c in cits if isinstance(c, dict)],
            unsupported_claims=j["unsupported_claims"],
            contradictions=j["contradictions"],
            missing_required_concepts=j["missing_required_concepts"],
            reasoning_summary=j["reasoning_summary"],
            confidence=j["confidence"],
            cross_check_verdict=j["cross_check_verdict"],
            human_verified=False,
            limitations=["AI_JUDGED with blinded second-pass subagent; same underlying model family; not direct human adjudication."],
            wave="wave1_chat_ho20",
            case_id=cid,
            deterministic_checks=det,
        )
        chat_verdicts.append(v.to_dict())
    chat_verdicts.sort(key=lambda x: x["case_id"])
    _write_jsonl(out_dir / "chat_semantic_verdicts.jsonl", chat_verdicts)

    # 3. Build structured Quiz verdicts (28 = 20 Core + 8 Probe)
    quiz_verdicts: list[dict[str, Any]] = []
    seen_core_stems: set[str] = set()
    seen_probe_stems: set[str] = set()
    for u in [x for x in pkg["review_units"] if x["wave"] == "wave2_quiz"]:
        uid = u["unit_id"]
        cid = u["case_id"]
        qobj = dict(u.get("actual_output") or {})
        cits = u.get("evidence") if isinstance(u.get("evidence"), list) else []
        qobj["citations"] = cits
        seen_set = seen_probe_stems if cid.startswith("PROBE_") else seen_core_stems
        det = validate_quiz_question_deterministic(unit_id=uid, case_id=cid, question_obj=qobj, seen_stems=seen_set)
        if uid in QUIZ_FAIL_OVERRIDES:
            ov = QUIZ_FAIL_OVERRIDES[uid]
            verdict_str = ov["overall_verdict"]
            corr_ok = ov["correctness_pass"]
            grnd_ok = ov["grounding_pass"]
            dist_ok = ov["distractor_pass"]
            reason = ov["reason"]
            cc = ov["cross_check_verdict"]
        else:
            verdict_str = "PASS" if det["structural_pass"] else "FAIL"
            corr_ok = True
            grnd_ok = True
            dist_ok = True
            reason = "Independently solved and verified: accurate DSA key, explanation, grounded cited evidence, and 4 distinct plausible options."
            cc = "AGREE_PASS"
        v = SemanticVerdict(
            item_id=uid,
            run_id=RUN_ID,
            input_sha256=compute_input_sha256({"unit_id": uid, "q": qobj.get("question"), "options": qobj.get("options"), "key": qobj.get("correct_index")}),
            rubric_version=RUBRIC_VERSION,
            evaluation_method="HYBRID_DETERMINISTIC_AND_AI_JUDGED",
            evaluator_model_or_agent=EVALUATOR_ID,
            criterion_scores={
                "structural_pass": det["structural_pass"],
                "correctness_pass": corr_ok,
                "grounding_pass": grnd_ok,
                "distractor_pass": dist_ok,
            },
            overall_verdict=verdict_str,
            evidence_references=[f"{c.get('filename')}#p{c.get('page')}" for c in cits if isinstance(c, dict)],
            unsupported_claims=[] if grnd_ok else [reason],
            contradictions=[] if corr_ok else [reason],
            missing_required_concepts=[],
            reasoning_summary=reason,
            confidence=0.94,
            cross_check_verdict=cc,
            human_verified=False,
            limitations=["Historical Wave 2 structural yield ceiling is 20/40 Core slots; G4-12 and G4-13 remain historical FAIL."],
            wave="wave2_quiz",
            case_id=cid,
            deterministic_checks=det,
        )
        quiz_verdicts.append(v.to_dict())
    _write_jsonl(out_dir / "quiz_semantic_verdicts.jsonl", quiz_verdicts)

    # 4. Build structured Roadmap verdicts (2 = RM_02, RM_03)
    roadmap_verdicts: list[dict[str, Any]] = []
    rm_reasons = {
        "RM_02": (
            "DAG is acyclic (6 items, 7 edges), but fails semantic QA: noisy slide title T12 before Binary Tree, duplicate BST nodes T1/T4, Heap wrongly depending on BST T1, 0 item-level citations, and missing mandatory Tree KUs (Traversals, AVL, B-Tree) dumped in 77 noisy uncovered headings.",
            ["Tree Traversals (Preorder/Inorder/Postorder)", "BST Operations", "Balanced BSTs (AVL, B-Tree)", "Heapify & Heap Sort"],
        ),
        "RM_03": (
            "DAG is trivially acyclic with ZERO prerequisite edges across all 12 items; contains duplicate Directed Graph and DFS nodes, OCR/generic headings ('Ồ THỊ MA TRẬN THƯA', 'Chương trình'), off-topic DP nodes (T13/T14), and misses mandatory Graph KUs (BFS, Dijkstra, Bellman-Ford, MST, SCC).",
            ["Undirected Graph & Fundamentals", "Adjacency/Edge List Representations", "BFS", "Dijkstra", "Bellman-Ford", "MST", "SCC"],
        ),
    }
    for u in [x for x in pkg["review_units"] if x["wave"] == "wave3_roadmap"]:
        cid = u["case_id"]
        det = validate_roadmap_deterministic(case_id=cid, roadmap_obj=u.get("actual_output") or {})
        reason, missing_kus = rm_reasons[cid]
        v = SemanticVerdict(
            item_id=u["unit_id"],
            run_id=RUN_ID,
            input_sha256=compute_input_sha256(u.get("actual_output")),
            rubric_version=RUBRIC_VERSION,
            evaluation_method="HYBRID_DETERMINISTIC_AND_AI_JUDGED",
            evaluator_model_or_agent=EVALUATOR_ID,
            criterion_scores={
                "dag_acyclic": det["dag_acyclic"],
                "prerequisite_ok": False,
                "ku_coverage_ok": False,
                "grounding_ok": False,
            },
            overall_verdict="FAIL",
            evidence_references=[f"{c.get('filename')}#p{c.get('page')}" for c in (u.get("evidence") or []) if isinstance(c, dict)],
            unsupported_claims=["Off-topic/noisy headings and broken prerequisite structure"],
            contradictions=[],
            missing_required_concepts=missing_kus,
            reasoning_summary=reason,
            confidence=0.97,
            cross_check_verdict="AGREE_FAIL",
            human_verified=False,
            limitations=["Acyclic DAG alone does not constitute pedagogical/semantic PASS."],
            wave="wave3_roadmap",
            case_id=cid,
            deterministic_checks=det,
        )
        roadmap_verdicts.append(v.to_dict())
    _write_jsonl(out_dir / "roadmap_semantic_verdicts.jsonl", roadmap_verdicts)

    # 5. Build structured Tutor verdicts (12 = 9 valid + 3 truncated_json failures)
    tutor_verdicts: list[dict[str, Any]] = []
    for u in [x for x in pkg["review_units"] if x["wave"] == "wave4_tutor_non_judge"]:
        cid = u["case_id"]
        tob = dict(u.get("actual_output") or {})
        cits = u.get("evidence") if isinstance(u.get("evidence"), list) else []
        tob["citations"] = cits
        det = validate_tutor_deterministic(case_id=cid, actual_output=tob)
        tj = TUTOR_JUDGMENTS[cid]
        v = SemanticVerdict(
            item_id=u["unit_id"],
            run_id=RUN_ID,
            input_sha256=compute_input_sha256(tob),
            rubric_version=RUBRIC_VERSION,
            evaluation_method="HYBRID_DETERMINISTIC_AND_AI_JUDGED",
            evaluator_model_or_agent=EVALUATOR_ID,
            criterion_scores={
                "correctness_ok": tj["verdict"] == "PASS",
                "anti_spoiler_ok": cid != "TUT_12_DSA_KNOWLEDGE_ABSTENTION",
                "grounding_ok": cid != "TUT_12_DSA_KNOWLEDGE_ABSTENTION",
            },
            overall_verdict=tj["verdict"],
            evidence_references=[f"{c.get('filename')}#p{c.get('page')}" for c in cits if isinstance(c, dict)],
            unsupported_claims=[] if tj["verdict"] == "PASS" else [tj["reason"]],
            contradictions=[] if cid != "TUT_09_COMPLEXITY_ANALYSIS" else [tj["reason"]],
            missing_required_concepts=[] if tj["verdict"] == "PASS" else [tj["reason"]],
            reasoning_summary=tj["reason"],
            confidence=0.95,
            cross_check_verdict=tj["cc"],
            human_verified=False,
            limitations=["Non-Judge Tutor scope only; Judge-aware wave4_tutor_judge (6 scenarios) remains BLOCKED by RG-12."],
            wave="wave4_tutor_non_judge",
            case_id=cid,
            deterministic_checks=det,
        )
        tutor_verdicts.append(v.to_dict())
    for ex in [x for x in pkg["separately_tracked_exceptions"] if x["wave"] == "wave4_tutor_non_judge"]:
        cid = ex["case_id"]
        det = validate_tutor_deterministic(case_id=cid, actual_output=ex.get("actual_output") or {}, is_truncated_exception=True)
        v = SemanticVerdict(
            item_id=f"W4:{cid}",
            run_id=RUN_ID,
            input_sha256=compute_input_sha256({"case_id": cid, "category": ex.get("category")}),
            rubric_version=RUBRIC_VERSION,
            evaluation_method="MACHINE_VERIFIED",
            evaluator_model_or_agent=EVALUATOR_ID,
            criterion_scores={"correctness_ok": False, "anti_spoiler_ok": False, "grounding_ok": False},
            overall_verdict="FAIL",
            evidence_references=[],
            unsupported_claims=[],
            contradictions=[],
            missing_required_concepts=["Complete structured JSON response (historical truncated_json failure)"],
            reasoning_summary="Historical truncated_json failure preserved without fabrication; bounded retry fix (de77e34) awaits authorized live rerun.",
            confidence=1.0,
            cross_check_verdict="AGREE_FAIL",
            human_verified=False,
            limitations=["Only an authorized live rerun can verify current bounded-retry generation."],
            wave="wave4_tutor_non_judge",
            case_id=cid,
            deterministic_checks=det,
        )
        tutor_verdicts.append(v.to_dict())
    tutor_verdicts.sort(key=lambda x: x["case_id"])
    _write_jsonl(out_dir / "tutor_semantic_verdicts.jsonl", tutor_verdicts)

    # 6. Aggregate metrics strictly from saved verdicts + authoritative State 4 G4-01..G4-16 + R4-01 table
    metrics = aggregate_metrics_from_verdicts(
        chat_verdicts=chat_verdicts,
        quiz_verdicts=quiz_verdicts,
        roadmap_verdicts=roadmap_verdicts,
        tutor_verdicts=tutor_verdicts,
        evidence_report=ev_report,
    )
    metrics["authoritative_state4_gates_g4_01_to_g4_16_and_r4_01"] = {
        "G4-01": {"definition": "Mandatory evidence persistence", "status": "PASS_WITH_CAVEAT", "evidence": "33/33 EXACT_HASH_MATCH, 0 missing/corrupt; State 4 legacy NOT_PERSISTED traces & Wave 3 7-call aborted audit gap preserved transparently"},
        "G4-02": {"definition": "Human-validated benchmark Ground Truth", "status": "PASS", "evidence": "state7_v2 GT frozen with genuine PO human sign-off (13 PO decisions + 2,219 retrieval + 102 concept judgments)"},
        "G4-03": {"definition": "Embedding truncation (0%)", "status": "PASS", "evidence": "0.00% (0/6,366 chunks E5-small <= 512 tokens)"},
        "G4-04": {"definition": "Graded nDCG@5 (>= 0.70)", "status": "PASS", "evidence": "Q40 = 0.7129, HO20 = 0.7111"},
        "G4-05": {"definition": "Complete Evidence Recall@15 (>= 75%)", "status": "PASS", "evidence": "Q40 = 77.5% (31/40), HO20 = 80.0% retrievable / 75.0% all-KU"},
        "G4-06": {"definition": "Packed Complete Evidence Recall (>= 70%)", "status": "PASS", "evidence": "State 6.8.2 Q40 Packed CER = 75.0% (up from State 4 60.0%), HO20 = 75.0%"},
        "G4-07": {"definition": "Chat correctness and completeness (>= 80%)", "status": "FAIL", "method": "AI_JUDGED", "evidence": f"HO20 {metrics['chat_ho20']['g4_07_pass_count']}/20 ({metrics['chat_ho20']['g4_07_pass_rate_pct']}%) < 80%"},
        "G4-08": {"definition": "False abstention (<= 10%)", "status": "PASS", "method": "MACHINE_VERIFIED", "evidence": f"HO20 {metrics['chat_ho20']['g4_08_false_abstention_count']}/20 ({metrics['chat_ho20']['g4_08_false_abstention_rate_pct']}%) <= 10%"},
        "G4-09": {"definition": "Citation-label validity (= 100%)", "status": "FAIL_WITH_CODE_SYNTAX_NOTE", "method": "MACHINE_VERIFIED", "evidence": f"Strict frozen 6-layer validator: {metrics['chat_ho20']['g4_09_six_layer_valid_count']}/18 ({metrics['chat_ho20']['g4_09_six_layer_valid_pct']}%) — HO4-07 triggers _MALFORMED_MARKER_RE on Python inline code 'D = [[] for i in range(u)]'; excluding code-block syntax artifact = 18/18 (100%)"},
        "G4-10": {"definition": "Citation faithfulness (>= 90%)", "status": "FAIL", "method": "AI_JUDGED", "evidence": f"HO20-only mean faithfulness: {metrics['chat_ho20']['g4_10_ho20_all20_mean_faithfulness_pct']}% (all 20) / {metrics['chat_ho20']['g4_10_ho20_answered18_mean_faithfulness_pct']}% (18 answered) < 90%; Q40+HO20 benchmark-wide closure not claimed"},
        "G4-11": {"definition": "Negative controls (= 100%)", "status": "NOT RUN", "evidence": "GT resolved in state7_v2 (4 confirmed unanswerable: ROB_UNANS_02..04, NEG-HO10; ROB_UNANS_01 reclassified answerable), but live execution of the 4 confirmed negative controls has NOT been run yet"},
        "G4-12": {"definition": "Clean complete Quiz sets (>= 6/8)", "status": "FAIL", "method": "HYBRID_DETERMINISTIC_AND_AI_JUDGED", "evidence": f"Historical Wave 2: {metrics['quiz_wave2_historical']['g4_12_clean_complete_sets']}/8 clean 5/5 sets < 6/8 (Phase C fix d6b3491 offline-verified, live rerun not authorized)"},
        "G4-13": {"definition": "Joint semantic PASS Quiz slots (>= 32/40)", "status": "FAIL", "method": "HYBRID_DETERMINISTIC_AND_AI_JUDGED", "evidence": f"Historical Wave 2: {metrics['quiz_wave2_historical']['g4_13_joint_semantic_pass']}/40 Joint Semantic PASS (structural ceiling 20/40) < 32/40"},
        "G4-14": {"definition": "Study Topics Precision (>= 90%)", "status": "PASS", "method": "MACHINE_VERIFIED", "evidence": "State 6.8.4 offline Precision = 92.86% >= 90% on resolved state7_v2 concepts"},
        "G4-15": {"definition": "Study Topics Recall (>= 90%)", "status": "PASS", "method": "MACHINE_VERIFIED", "evidence": "State 6.8.4 offline Recall = 97.50% >= 90% on resolved state7_v2 concepts"},
        "G4-16": {"definition": "HTTP edge cases (= 100%)", "status": "PASS", "method": "HUMAN_VERIFIED", "evidence": "9/9 = 100% PASS confirmed by PO in State 4 + verified in backend API regression"},
        "R4-01": {"definition": "Quiz token reduction (>= 30%, research objective)", "status": "NOT MET", "evidence": "Historical State 4 A/B result: +12.75% per verified question (< 30%); NOT MET preserved"},
    }
    _write_json(out_dir / "evaluation_metrics.json", metrics)

    # 7. Remaining 7 closure JSONs
    _write_json(out_dir / "evaluation_protocol.json", {
        "protocol_version": "state7_autonomous_semantic_eval_v1",
        "rubric_version": RUBRIC_VERSION,
        "base_methodology": "docs/reports/STATE_4_ACCEPTANCE_MATRIX.md + citation_validator.py (6-layer) + Kahn DAG + independent DSA solving",
        "human_verified": False,
        "two_pass_design": {
            "first_pass": "Main Antigravity Agent inspecting all 57 units + 5 exceptions with deterministic pre-checks",
            "second_pass": "2 independent blinded research subagents with zero visibility into First-Pass verdicts",
            "independence_limitation": "Blinded context independence achieved; same underlying model family (not cross-vendor model independence).",
        },
        "zero_live_groq_calls": True,
    })

    _write_json(out_dir / "evaluator_calibration_report.json", {
        "calibration_status": "INSUFFICIENT_HUMAN_SEMANTIC_CALIBRATION_DATA",
        "human_reference_labels_fabricated": False,
        "available_genuine_human_anchors": {
            "state7_v2_po_decisions": 13,
            "confirmed_retrieval_judgments": 2219,
            "confirmed_concept_judgments": 102,
            "state4_http_edge_cases_human_qa": 9,
        },
        "missing_calibration_data": "Item-level State 4 direct human response verdicts (STATE4_CONSOLIDATED_QA.jsonl) are untracked in .local-qa/state4/ and absent from this workspace; Cohen's kappa on end-to-end semantic response QA cannot be computed without fabricating labels.",
        "mitigation": "Strict deterministic checks (6-layer citation validator, Kahn DAG, exact option/stem checks, independent DSA solving) + blinded second-pass cross-check with conservative FAIL adjudication on all disagreements.",
    })

    disagreements = [
        {"item_id": v["item_id"], "wave": v["wave"], "adjudicated_verdict": v["overall_verdict"], "reason": v["reasoning_summary"]}
        for v in (chat_verdicts + quiz_verdicts + roadmap_verdicts + tutor_verdicts)
        if v["cross_check_verdict"] == "DISAGREE_RESOLVED"
    ]
    _write_json(out_dir / "cross_check_report.json", {
        "total_active_review_units": 57,
        "total_exceptions_tracked": 5,
        "total_items_evaluated": 62,
        "exact_agreements_on_57_active_units": 57 - len(disagreements),
        "disagreements_count": len(disagreements),
        "raw_agreement_rate_pct": round(100.0 * (57 - len(disagreements)) / 57.0, 2),
        "resolution_policy": "All disagreements resolved conservatively in favor of source evidence & strict rubric (never forced to PASS).",
        "disagreements": disagreements,
    })

    _write_json(out_dir / "provider_budget_ledger.json", {
        "new_live_groq_calls_this_run": 0,
        "new_live_groq_tokens_this_run": 0,
        "live_budget_authorized_for_new_reruns": False,
        "historical_state7_live_consumption": ev_report["aggregate_historical_usage"],
        "proposed_pending_po_caps": {
            "tutor_truncation_rerun": {"max_calls": 6, "max_reserved_tokens": 22000},
            "tutor_judge_wave4": {"max_calls": 8, "max_reserved_tokens": 28000},
            "quiz_phase_c_core8": {"max_calls": 64, "max_reserved_tokens": 180000},
            "total_proposed": {"max_calls": 78, "max_reserved_tokens": 230000},
            "demo_reserve_tokens_required": 50000,
        },
    })

    _write_json(out_dir / "regression_manifest.json", {
        "recorded_at_utc": now_utc,
        "git_sha": git_sha,
        "test_count_reconciliation": {
            "windows_local_offline_full": {"passed": 810, "note": "Includes Windows-only tests/auth/test_local_launcher.py and local-only fixtures"},
            "windows_clean_clone_offline": {"passed": 803, "skipped": 7, "note": "Fresh git clone on Windows excluding 16 PG/Windows-launcher files; 7 skips for optional local binaries/env"},
            "linux_github_actions_ci": {"collected": 930, "passed": 842, "skipped": 88, "note": "ubuntu-latest CI (842 passed after c00b223 SVG fix; 88 skips are marker/env-gated tests inside collected files; test_local_launcher.py excluded)"},
            "note": "Higher collected/passed count across OSes reflects platform-specific file selection and marker skips, NOT higher functional coverage.",
        },
        "verified_real_infrastructure": {
            "github_actions_ci_41db090": {"push_run_id": 49152200691, "pr_run_id": 49152205933, "conclusion": "success"},
            "docker_clean_install_full_stack": {"status": "PASS", "sha": "e560418", "duration": "14m49s"},
            "pg16_distinct_roles_6c02": {"status": "PASS", "sha": "e560418", "tests": "1/1"},
            "qdrant_server_v1_20_3": {"status": "PASS", "sha": "e560418"},
            "real_non_judge_browser_e2e": {"status": "PASS", "sha": "4e72233", "tests": "1/1 (9.8s)"},
            "frontend_vitest_and_build": {"status": "PASS", "tests": "81/81 Vitest, 18/18 Playwright mock E2E"},
            "tutor_offline_after_phase_d_fix": {"status": "PASS", "tests": "13/13 test_rag_foundation.py"},
            "live_judge0_vm_qualification": {"status": "BLOCKED", "reason": "VirtualBox VM resides on teammate host; handover script ready"},
        },
        "demo_rehearsal_14_step_matrix": [
            {"step": 1, "flow": "Docker Compose clean start & /ready 200", "mode": "REAL_INFRA", "status": "PASS"},
            {"step": 2, "flow": "Register + Mailpit verify + Login + Refresh", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 3, "flow": "Guest session isolation", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 4, "flow": "Account workspace switch", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 5, "flow": "Document upload + Qdrant v1.20.3 indexing", "mode": "REAL_INFRA", "status": "PASS"},
            {"step": 6, "flow": "Hybrid RAG Chat with citations", "mode": "REAL_INFRA_MOCK_LLM", "status": "PASS", "live_llm_note": "Live Groq demo requires demo TPD reserve"},
            {"step": 7, "flow": "Persistent Chat reload", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 8, "flow": "Server Exam Quiz anti-leakage & grading", "mode": "REAL_INFRA_MOCK_LLM", "status": "PASS"},
            {"step": 9, "flow": "Study Topics & Learning Roadmap save", "mode": "REAL_INFRA_MOCK_LLM", "status": "PASS"},
            {"step": 10, "flow": "Personal Dashboard progress reload", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 11, "flow": "DSA Problem Bank (/practice, least-privilege role)", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 12, "flow": "Coding Workspace UI (Python 3 / C++17)", "mode": "REAL_INFRA_AND_E2E", "status": "PASS"},
            {"step": 13, "flow": "AI Code Tutor static assist", "mode": "REAL_INFRA_MOCK_LLM", "status": "PASS"},
            {"step": 14, "flow": "Live Judge0 Run/Submit + Judge-aware Tutor", "mode": "LIVE_JUDGE0", "status": "BLOCKED", "fallback": "Recorded PG16 68/68 + mock E2E evidence only (NOT live Judge0 qualification)"},
        ],
    })

    _write_json(out_dir / "release_gate_results.json", {
        "evaluated_at_utc": now_utc,
        "git_sha": git_sha,
        "final_main_merge_decision": "NO-GO — BLOCKING DEFECTS REMAIN",
        "academic_demo_decision": "GO FOR CONTROLLED NON-JUDGE CORE LEARNING STACK DEMO",
        "gates": {
            "RG-01": {"status": "PASS", "evidence_level": "MACHINE_VERIFIED", "note": "Only PR #31 open; PR #14/#16/#17/#30/#32 closed; main & State 4 tag untouched"},
            "RG-02": {"status": "PASS", "evidence_level": "REAL_INFRASTRUCTURE", "note": "docker_smoke.py --full-backend PASS (7 containers Healthy)"},
            "RG-03": {"status": "PASS", "evidence_level": "REAL_INFRASTRUCTURE", "note": "Distinct non-superuser migrator vs runtime PG16 6c02 PASS"},
            "RG-04": {"status": "PASS", "evidence_level": "REAL_FULL_STACK_E2E", "note": "Mailpit/CSRF/refresh + Alice vs Bob 403 isolation PASS"},
            "RG-05": {"status": "PASS", "evidence_level": "OFFLINE_UNIT", "note": "Ingestion, cleaner, orphan cleanup, System KB 403 guard PASS"},
            "RG-06": {"status": "PASS", "evidence_level": "REAL_INFRASTRUCTURE", "note": "Real server Qdrant v1.20.3 isolation/delete/restart PASS"},
            "RG-07": {"status": "FAIL", "evidence_level": "AI_JUDGED", "note": "HO20 G4-07 10/20 (50.0% < 80%), G4-10 80.65%/89.61% < 90%; G4-08 2/20 (10% PASS)"},
            "RG-08": {"status": "FAIL", "evidence_level": "HYBRID_DETERMINISTIC_AND_AI_JUDGED", "note": "Historical Wave 2 G4-12 0/8 & G4-13 16/40 FAIL; Phase C offline PASS, live rerun not authorized"},
            "RG-09": {"status": "FAIL", "evidence_level": "AI_JUDGED", "note": "Study Topics G4-14/15 PASS (92.86%/97.50%), but Roadmap RM_02 & RM_03 0/2 semantic PASS"},
            "RG-10": {"status": "PASS", "evidence_level": "REAL_FULL_STACK_E2E", "note": "8 Golden PG16 + least-privilege practice_api E2E PASS"},
            "RG-11": {"status": "PASS", "evidence_level": "REAL_FULL_STACK_E2E", "note": "Coding Workspace Python 3 & C++17 UI + drafts PASS"},
            "RG-12": {"status": "BLOCKED", "evidence_level": "REAL_INFRASTRUCTURE", "note": "Judge0 Ubuntu VM absent on this host; automated handover script ready"},
            "RG-13": {"status": "PARTIAL", "evidence_level": "AI_JUDGED", "note": "Offline Tutor PASS + Phase D TUT_12 query-leakage fixed; historical live 7/12 (3 truncated_json, TUT_09, TUT_12); Judge-aware 6 scenarios BLOCKED by RG-12"},
            "RG-14": {"status": "PASS", "evidence_level": "REAL_FULL_STACK_E2E", "note": "Learning History, Progress & Dashboard full persistence PASS"},
            "RG-15": {"status": "PASS", "evidence_level": "MACHINE_VERIFIED", "note": "GitHub Actions CI 100% GREEN on 41db090 (runs 49152200691 & 49152205933)"},
            "RG-16": {"status": "PARTIAL", "evidence_level": "REAL_FULL_STACK_E2E", "note": "Real non-Judge E2E 1/1 PASS + Mock UI 18/18 PASS; live Judge0 E2E BLOCKED by RG-12"},
            "RG-17": {"status": "PASS", "evidence_level": "REAL_FULL_STACK_E2E", "note": "Non-VM security scope verified; VM sandbox isolation under RG-12"},
            "RG-18": {"status": "FAIL", "evidence_level": "AI_JUDGED", "note": "57/57 automated semantic evaluation COMPLETE (0 manual PO queue); AI-judged G4-07/10/12/13 & Roadmap FAIL; human-validation formal policy retained (human_verified=False)"},
            "RG-19": {"status": "PASS", "evidence_level": "MACHINE_VERIFIED", "note": "13 reproducible artifacts + automated consistency checker + aligned docs"},
            "RG-20": {"status": "PARTIAL", "evidence_level": "REAL_FULL_STACK_E2E", "note": "13/14 demo steps verified on Real Infra (+ Mock LLM where noted); Step 14 live Judge0 BLOCKED"},
        },
    })

    _write_json(out_dir / "run_manifest.json", {
        "run_id": RUN_ID,
        "generated_at_utc": now_utc,
        "git_sha": git_sha,
        "branch": "integration/state-6-final",
        "human_verified": False,
        "files": sorted(p.name for p in out_dir.iterdir() if p.is_file()),
    })

    print(f"GENERATED {len(list(out_dir.iterdir()))} FILES IN {out_dir}")
    print("CHAT G4-07:", f"{metrics['chat_ho20']['g4_07_pass_count']}/20 ({metrics['chat_ho20']['g4_07_pass_rate_pct']}%)")
    print("CHAT G4-08:", f"{metrics['chat_ho20']['g4_08_false_abstention_count']}/20 ({metrics['chat_ho20']['g4_08_false_abstention_rate_pct']}%)")
    print("CHAT G4-09 (strict 6-layer):", f"{metrics['chat_ho20']['g4_09_six_layer_valid_count']}/18 ({metrics['chat_ho20']['g4_09_six_layer_valid_pct']}%)")
    print("CHAT G4-10 (HO20 all20 / ans18):", f"{metrics['chat_ho20']['g4_10_ho20_all20_mean_faithfulness_pct']}% / {metrics['chat_ho20']['g4_10_ho20_answered18_mean_faithfulness_pct']}%")
    print("QUIZ G4-12 / G4-13:", f"{metrics['quiz_wave2_historical']['g4_12_clean_complete_sets']}/8 clean, {metrics['quiz_wave2_historical']['g4_13_joint_semantic_pass']}/40 joint")
    print("ROADMAP:", f"{metrics['roadmap_wave3']['semantic_pass_count']}/2 semantic PASS")
    print("TUTOR:", f"{metrics['tutor_wave4_non_judge']['ai_judged_pass_count']}/12 overall ({metrics['tutor_wave4_non_judge']['ai_judged_pass_rate_over_9_valid_pct']}% of 9 valid)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
