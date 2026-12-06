"""Step 2: Recalculate Task 3 Core RAG & Task 6 Study Topics metrics using confirmed Human Judgments
and corrected Evidence-to-KU mappings (benchmark_40_v3.jsonl & heldout_20_v2.jsonl).

Strictly 0 Groq tokens. Does NOT tune the frozen candidate.
Reports Q40 and HO20 separately, with:
- Graded nDCG@5 (confirmed, sensitivity bounds for the 4 PENDING pairs: pending=0 vs pending=3, plus 38/40 fully-resolved Q40)
- MRR@15 & Recall@5 / Recall@15 (grade >= 2 primary relevant; grade >= 1 lenient)
- Complete Evidence Recall@15 & Packed Complete Evidence (corrected Evidence-to-KU mappings, excluding source_document_error & beyond-source KUs from retrievable KU denominator)
- Paired bootstrap 95% CIs (2,000 resamples, seed=42)
- Pooling limitations disclosure
- Provisional Study Topics Precision/Recall & uncertainty bounds (never treating 16 PENDING concepts as absent)
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"

CONFIGS = [
    "BM25_ONLY",
    "S2_DENSE_MINILM",
    "S3_DENSE_E5",
    "S2_RRF_MINILM",
    "S3_RRF_E5",
    "S2_FROZEN_HYBRID_RERANK",
    "S3_ABLATION_E5_POOL30_ML512",
    "S3_FROZEN_CANDIDATE",
]

PAIRS = [
    ("S2_FROZEN_HYBRID_RERANK", "S3_FROZEN_CANDIDATE"),
    ("S2_RRF_MINILM", "S3_RRF_E5"),
    ("S3_RRF_E5", "S3_FROZEN_CANDIDATE"),
    ("S3_ABLATION_E5_POOL30_ML512", "S3_FROZEN_CANDIDATE"),
]


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _paired_bootstrap_ci(a: list[float], b: list[float], n_boot: int = 2000, seed: int = 42) -> dict[str, Any]:
    diffs = [y - x for x, y in zip(a, b)]
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return {
        "n": n,
        "mean_a": round(mean(a), 4),
        "mean_b": round(mean(b), 4),
        "mean_diff_b_minus_a": round(mean(diffs), 4),
        "ci95_low": round(means[int(0.025 * n_boot)], 4),
        "ci95_high": round(means[int(0.975 * n_boot)], 4),
        "wins_b": sum(1 for d in diffs if d > 1e-9),
        "losses_b": sum(1 for d in diffs if d < -1e-9),
        "ties": sum(1 for d in diffs if abs(d) <= 1e-9),
    }


def _graded_ndcg_at_k(ranked_cids: list[str], grade_map: dict[str, int], k: int = 5) -> float:
    dcg = 0.0
    for rank, cid in enumerate(ranked_cids[:k], start=1):
        g = int(grade_map.get(cid, 0))
        if g > 0:
            dcg += ((2 ** g) - 1.0) / math.log2(rank + 1)
    ideal = sorted((int(g) for g in grade_map.values() if int(g) > 0), reverse=True)[:k]
    idcg = sum(((2 ** g) - 1.0) / math.log2(rank + 1) for rank, g in enumerate(ideal, start=1))
    return (dcg / idcg) if idcg > 0 else 0.0


def _mrr_and_recall(ranked_cids: list[str], grade_map: dict[str, int], rel_threshold: int = 2) -> dict[str, float]:
    rel_set = {cid for cid, g in grade_map.items() if g >= rel_threshold}
    if not rel_set:
        return {"mrr@15": 0.0, "recall@5": 0.0, "recall@15": 0.0, "has_relevant": 0.0}
    mrr = next((1.0 / r for r, cid in enumerate(ranked_cids[:15], start=1) if cid in rel_set), 0.0)
    r5 = len(set(ranked_cids[:5]) & rel_set) / len(rel_set)
    r15 = len(set(ranked_cids[:15]) & rel_set) / len(rel_set)
    return {"mrr@15": mrr, "recall@5": r5, "recall@15": r15, "has_relevant": 1.0}


def _extract_retrievable_ku_requirements(q_obj: dict[str, Any]) -> tuple[dict[str, list[set[str]]], bool]:
    """Return (ku_requirements, has_beyond_source_ku).

    ku_requirements maps each retrievable ku_id -> list of REQUIRED chunk-sets (AND across list items,
    OR within each set):
    - `single`: adds one required set containing all matched_chunks (or chunk_id) of that evidence item.
    - `jointly_necessary`: adds ONE separate required set per jointly_necessary evidence item (so EVERY
      jointly_necessary item for that KU must be satisfied -> strict AND!).
    - `alternative`: unions all alternative items in the same (ku_id, alternative_group_id) into a SINGLE
      required set (so ANY alternative satisfies that group -> OR!).
    - Excludes items with supports_ku=False or source_document_error=True from retrievable requirements,
      and sets has_beyond_source_ku=True whenever an `academic_correction_beyond_source` KU exists.
    """
    ku_reqs: dict[str, list[set[str]]] = defaultdict(list)
    alt_groups: dict[tuple[str, str], set[str]] = defaultdict(set)
    has_beyond_source = False

    for ev in q_obj.get("evidence_to_ku_map") or []:
        rel = str(ev.get("evidence_relation") or "single")
        if rel == "academic_correction_beyond_source":
            has_beyond_source = True
        if ev.get("supports_ku") is False or ev.get("source_document_error") is True:
            continue
        kus = [str(ku) for ku in (ev.get("ku_ids") or []) if ku]
        if not kus:
            continue
        cids: set[str] = set()
        if ev.get("chunk_id"):
            cids.add(str(ev["chunk_id"]))
        for mc in ev.get("matched_chunks") or []:
            if mc.get("chunk_id"):
                cids.add(str(mc["chunk_id"]))
        if not cids:
            continue
        for ku in kus:
            if rel == "alternative":
                gid = str(ev.get("alternative_group_id") or f"{ku}__alt")
                alt_groups[(ku, gid)].update(cids)
            else:
                # Both `single` and `jointly_necessary` require this evidence item's chunk set (AND!)
                ku_reqs[ku].append(set(cids))

    for (ku, _gid), cids in alt_groups.items():
        if cids:
            ku_reqs[ku].append(cids)

    return dict(ku_reqs), has_beyond_source


def _complete_evidence(cids: list[str], ku_reqs: dict[str, list[set[str]]]) -> float:
    if not ku_reqs:
        return 0.0
    cid_set = set(cids)
    for req_sets in ku_reqs.values():
        if not all(bool(cid_set & s) for s in req_sets):
            return 0.0
    return 1.0


def _ku_coverage(cids: list[str], ku_reqs: dict[str, list[set[str]]]) -> float:
    if not ku_reqs:
        return 0.0
    cid_set = set(cids)
    covered = sum(1 for req_sets in ku_reqs.values() if all(bool(cid_set & s) for s in req_sets))
    return covered / len(ku_reqs)


def main() -> int:
    q40 = _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")
    ho20 = _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")
    unblind = _load_jsonl(S4_LOCAL / "retrieval_pool_unblinding_key.jsonl")
    confirmed_ret = _load_jsonl(S4_LOCAL / "confirmed_retrieval_judgments.jsonl")

    # Map confirmed grades by (query_id, chunk_id)
    grade_confirmed: dict[str, dict[str, str]] = defaultdict(dict)
    pending_by_q: dict[str, list[str]] = defaultdict(list)
    for r in confirmed_ret:
        qid = r["query_id"]
        cid = r["chunk_id"]
        hg = r["human_confirmed"]["human_grade"]
        grade_confirmed[qid][cid] = hg
        if hg == "PENDING":
            pending_by_q[qid].append(cid)

    # Reconstruct ranked top-15 & packed lists per (config, query_id) from unblinding key
    ranked_by_cfg: dict[str, dict[str, list[tuple[int, str]]]] = {c: defaultdict(list) for c in CONFIGS}
    packed_by_cfg: dict[str, dict[str, list[str]]] = {c: defaultdict(list) for c in CONFIGS}
    for u in unblind:
        qid = u["query_id"]
        cid = u["chunk_id"]
        for cfg, rk in (u.get("systems_top15_ranks") or {}).items():
            if cfg in ranked_by_cfg:
                ranked_by_cfg[cfg][qid].append((int(rk), cid))
        for cfg in (u.get("systems_packed") or []):
            if cfg in packed_by_cfg:
                packed_by_cfg[cfg][qid].append(cid)

    ranked_cids_by_cfg: dict[str, dict[str, list[str]]] = {
        cfg: {qid: [cid for _, cid in sorted(pairs)] for qid, pairs in qmap.items()}
        for cfg, qmap in ranked_by_cfg.items()
    }

    def eval_split(split_name: str, queries: list[dict[str, Any]]) -> dict[str, Any]:
        qids = [q["query_id"] for q in queries]
        ku_parsed = {q["query_id"]: _extract_retrievable_ku_requirements(q) for q in queries}
        ku_map = {qid: ku_parsed[qid][0] for qid in qids}
        beyond_qids = [qid for qid in qids if ku_parsed[qid][1]]
        resolved_qids = [qid for qid in qids if not pending_by_q.get(qid)]

        per_cfg_summary: dict[str, Any] = {}
        per_cfg_vectors: dict[str, dict[str, list[float]]] = {}

        for cfg in CONFIGS:
            ndcg_low, ndcg_high, ndcg_resolved = [], [], []
            mrr15_g2, rec5_g2, rec15_g2 = [], [], []
            mrr15_g1, rec15_g1 = [], []
            cer15, ku_cov15, packed_cer, packed_ku_cov = [], [], [], []
            cer15_all_ku, packed_cer_all_ku = [], []
            g2_valid_queries = 0

            for qid in qids:
                rcids = ranked_cids_by_cfg[cfg].get(qid, [])
                pcids = packed_by_cfg[cfg].get(qid, [])
                raw_g = grade_confirmed[qid]

                g_low = {cid: (0 if g == "PENDING" else int(g)) for cid, g in raw_g.items()}
                g_high = {cid: (3 if g == "PENDING" else int(g)) for cid, g in raw_g.items()}

                nl = _graded_ndcg_at_k(rcids, g_low, k=5)
                nh = _graded_ndcg_at_k(rcids, g_high, k=5)
                ndcg_low.append(nl)
                ndcg_high.append(nh)
                if qid in resolved_qids:
                    ndcg_resolved.append(nl)

                mr2 = _mrr_and_recall(rcids, g_low, rel_threshold=2)
                mrr15_g2.append(mr2["mrr@15"])
                rec5_g2.append(mr2["recall@5"])
                rec15_g2.append(mr2["recall@15"])
                if mr2["has_relevant"] > 0:
                    g2_valid_queries += 1

                mr1 = _mrr_and_recall(rcids, g_low, rel_threshold=1)
                mrr15_g1.append(mr1["mrr@15"])
                rec15_g1.append(mr1["recall@15"])

                c15 = _complete_evidence(rcids[:15], ku_map[qid])
                pcer = _complete_evidence(pcids, ku_map[qid])
                cer15.append(c15)
                ku_cov15.append(_ku_coverage(rcids[:15], ku_map[qid]))
                packed_cer.append(pcer)
                packed_ku_cov.append(_ku_coverage(pcids, ku_map[qid]))
                # Strict all-KU coverage (queries with academic_correction_beyond_source cannot be 100% corpus-covered)
                cer15_all_ku.append(0.0 if qid in beyond_qids else c15)
                packed_cer_all_ku.append(0.0 if qid in beyond_qids else pcer)

            per_cfg_vectors[cfg] = {
                "ndcg5_low": ndcg_low,
                "ndcg5_high": ndcg_high,
                "ndcg5_resolved": ndcg_resolved,
                "mrr15_g2": mrr15_g2,
                "recall15_g2": rec15_g2,
                "cer15": cer15,
                "packed_cer": packed_cer,
            }
            per_cfg_summary[cfg] = {
                "graded_ndcg@5_pending_as_0": round(mean(ndcg_low), 4),
                "graded_ndcg@5_pending_as_3": round(mean(ndcg_high), 4),
                "graded_ndcg@5_resolved_only": round(mean(ndcg_resolved), 4),
                "sensitivity_delta_ndcg@5": round(abs(mean(ndcg_high) - mean(ndcg_low)), 4),
                "mrr@15_grade>=2": round(mean(mrr15_g2), 4),
                "recall@5_grade>=2": round(mean(rec5_g2), 4),
                "recall@15_grade>=2": round(mean(rec15_g2), 4),
                "queries_with_grade>=2": g2_valid_queries,
                "mrr@15_grade>=1": round(mean(mrr15_g1), 4),
                "recall@15_grade>=1": round(mean(rec15_g1), 4),
                "complete_evidence_recall@15": round(mean(cer15), 4),
                "complete_evidence_recall@15_all_ku_incl_beyond_source": round(mean(cer15_all_ku), 4),
                "ku_coverage@15": round(mean(ku_cov15), 4),
                "packed_complete_evidence": round(mean(packed_cer), 4),
                "packed_complete_evidence_all_ku_incl_beyond_source": round(mean(packed_cer_all_ku), 4),
                "packed_ku_coverage": round(mean(packed_ku_cov), 4),
            }

        paired = {}
        for cfg_a, cfg_b in PAIRS:
            key = f"{cfg_b}_vs_{cfg_a}"
            paired[key] = {
                "graded_ndcg@5_pending_as_0": _paired_bootstrap_ci(per_cfg_vectors[cfg_a]["ndcg5_low"], per_cfg_vectors[cfg_b]["ndcg5_low"]),
                "graded_ndcg@5_pending_as_3": _paired_bootstrap_ci(per_cfg_vectors[cfg_a]["ndcg5_high"], per_cfg_vectors[cfg_b]["ndcg5_high"]),
                "mrr@15_grade>=2": _paired_bootstrap_ci(per_cfg_vectors[cfg_a]["mrr15_g2"], per_cfg_vectors[cfg_b]["mrr15_g2"]),
                "complete_evidence_recall@15": _paired_bootstrap_ci(per_cfg_vectors[cfg_a]["cer15"], per_cfg_vectors[cfg_b]["cer15"]),
                "packed_complete_evidence": _paired_bootstrap_ci(per_cfg_vectors[cfg_a]["packed_cer"], per_cfg_vectors[cfg_b]["packed_cer"]),
            }

        return {
            "split": split_name,
            "total_queries": len(qids),
            "fully_resolved_queries": len(resolved_qids),
            "queries_with_beyond_source_ku": beyond_qids,
            "queries_with_pending_judgments": {qid: pending_by_q[qid] for qid in qids if pending_by_q.get(qid)},
            "configurations": per_cfg_summary,
            "paired_bootstrap_95ci": paired,
        }

    q40_res = eval_split("benchmark_40_v3", q40)
    ho20_res = eval_split("heldout_20_v2", ho20)

    # Task 6 Study Topics provisional recalculation (102 concepts: 80 supported, 6 mentioned_only, 16 PENDING)
    ci_conf = json.loads((S4_LOCAL / "confirmed_concept_inventory_judgments.json").read_text(encoding="utf-8"))
    recs = ci_conf["records"]

    # Partition by system extraction vs human confirmed label
    extracted_recs = [r for r in recs if r["origin"] == "extracted_65"]
    non_extracted_recs = [r for r in recs if r["origin"] != "extracted_65"]

    ext_supported = sum(1 for r in extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "supported")
    ext_mentioned = sum(1 for r in extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "mentioned_only")
    ext_pending = sum(1 for r in extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "PENDING")

    miss_supported = sum(1 for r in non_extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "supported")
    miss_mentioned = sum(1 for r in non_extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "mentioned_only")
    miss_pending = sum(1 for r in non_extracted_recs if r["human_confirmed"]["human_ground_truth_label"] == "PENDING")

    # Classification exact agreement on resolved extracted concepts (system_classification vs human_ground_truth_label)
    resolved_ext = [r for r in extracted_recs if r["human_confirmed"]["human_ground_truth_label"] != "PENDING"]
    exact_cls_match = sum(
        1 for r in resolved_ext
        if r["system_classification"] == r["human_confirmed"]["human_ground_truth_label"]
    )

    # Recall bounds for `supported` concepts (never treating 16 PENDING as absent!):
    # - Confirmed-only denominator (excluding all PENDING): ext_supported / (ext_supported + miss_supported)
    # - Worst-case recall bound (if all miss_pending are truly supported, and ext_pending are NOT):
    # - Best-case recall bound (if all ext_pending are truly supported, and miss_pending are NOT):
    recall_resolved_only = ext_supported / max(1, ext_supported + miss_supported)
    recall_lower_bound = ext_supported / max(1, ext_supported + miss_supported + miss_pending)
    recall_upper_bound = (ext_supported + ext_pending) / max(1, ext_supported + ext_pending + miss_supported)

    # Precision bounds on extracted 65 (supported+mentioned_only vs supported-only):
    prec_any_resolved = (ext_supported + ext_mentioned) / max(1, len(resolved_ext))
    prec_sup_resolved = ext_supported / max(1, len(resolved_ext))
    prec_sup_lower = ext_supported / len(extracted_recs)
    prec_sup_upper = (ext_supported + ext_pending) / len(extracted_recs)

    study_topics_res = {
        "status": "PROVISIONAL_WITH_UNCERTAINTY_BOUNDS",
        "reason": (
            "16/102 reference concepts remain PENDING (including 3 composite concepts REF-IND-03, REF-IND-05, REF-IND-09 "
            "requiring atomic splitting before definitive Precision/Recall). Unresolved concepts are NOT treated as absent."
        ),
        "inventory_counts": ci_conf["counts"],
        "extracted_65_breakdown": {
            "total": len(extracted_recs),
            "human_supported": ext_supported,
            "human_mentioned_only": ext_mentioned,
            "human_pending": ext_pending,
            "system_vs_human_exact_status_match_on_resolved": f"{exact_cls_match}/{len(resolved_ext)} ({round(exact_cls_match / max(1, len(resolved_ext)), 4)})",
        },
        "not_extracted_37_breakdown": {
            "total": len(non_extracted_recs),
            "human_supported_missed": miss_supported,
            "human_mentioned_only_missed": miss_mentioned,
            "human_pending": miss_pending,
        },
        "provisional_metrics": {
            "supported_recall_resolved_only": round(recall_resolved_only, 4),
            "supported_recall_uncertainty_interval": [round(recall_lower_bound, 4), round(recall_upper_bound, 4)],
            "extracted_precision_supported_or_mentioned_resolved_only": round(prec_any_resolved, 4),
            "extracted_precision_supported_only_resolved": round(prec_sup_resolved, 4),
            "extracted_precision_supported_uncertainty_interval": [round(prec_sup_lower, 4), round(prec_sup_upper, 4)],
        },
    }

    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "provider_tokens_used": 0,
        "candidate_tuned": False,
        "confirmed_judgments_summary": {
            "total_query_chunk_pairs": 2219,
            "grade_0": 1552,
            "grade_1": 395,
            "grade_2": 221,
            "grade_3": 47,
            "PENDING": 4,
            "pending_pairs_detail": {k: v for k, v in pending_by_q.items() if v},
        },
        "pooling_limitations_disclosure": (
            "Relevance judgments cover the complete union of Top-15 retrieved chunks across all 8 configurations "
            "plus packed passages and known evidence chunks (2,219 unique query-chunk pairs across 60 queries). "
            "Chunks ranked beyond rank 15 in all 8 configurations remain unjudged; therefore Recall@15 is pool-relative "
            "and may overestimate true corpus-wide recall."
        ),
        "benchmark_40_v3": q40_res,
        "heldout_20_v2": ho20_res,
        "study_topics_provisional": study_topics_res,
    }

    out_path = S4_LOCAL / "task3_and_task6_confirmed_metrics.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"STEP 2 COMPLETE: Wrote {out_path}")
    for sname, sdata in [("Q40_v3", q40_res), ("HO20_v2", ho20_res)]:
        print(f"\n=== {sname} (resolved={sdata['fully_resolved_queries']}/{sdata['total_queries']}) ===")
        for cfg in CONFIGS:
            m = sdata["configurations"][cfg]
            print(
                f"  {cfg:28s} | nDCG@5={m['graded_ndcg@5_pending_as_0']:.4f}..{m['graded_ndcg@5_pending_as_3']:.4f} "
                f"| MRR@15={m['mrr@15_grade>=2']:.4f} | R@15={m['recall@15_grade>=2']:.4f} "
                f"| CER@15={m['complete_evidence_recall@15']:.4f} | PackCER={m['packed_complete_evidence']:.4f}"
            )
        p = sdata["paired_bootstrap_95ci"]["S3_FROZEN_CANDIDATE_vs_S2_FROZEN_HYBRID_RERANK"]
        print("  S3_FROZEN vs S2_FROZEN:")
        for k in ("graded_ndcg@5_pending_as_0", "mrr@15_grade>=2", "complete_evidence_recall@15", "packed_complete_evidence"):
            v = p[k]
            print(f"    {k:30s}: diff={v['mean_diff_b_minus_a']:+.4f} 95%CI=[{v['ci95_low']:+.4f}, {v['ci95_high']:+.4f}] W/L/T={v['wins_b']}/{v['losses_b']}/{v['ties']}")

    print("\n=== Study Topics (Provisional) ===")
    print(" ", json.dumps(study_topics_res["provisional_metrics"], ensure_ascii=False))
    print("  extracted_65:", study_topics_res["extracted_65_breakdown"])
    print("  not_extracted_37:", study_topics_res["not_extracted_37_breakdown"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
