"""Task 3 Core RAG Re-evaluation + Task 2.4 Balanced Candidate Pooling (STRICTLY 0 GROQ TOKENS).

Evaluates:
1. Index integrity & compatibility verification (MiniLM 19,756 pts filtered to 6,366 recursive vs E5 6,366 pts).
2. Recursive 512-100 chunking audit using actual MiniLM (128) & E5 (512) tokenizers.
3. 8 controlled retrieval/reranking/packing configurations on:
   - Benchmark 40Q (preliminary_legacy_judgments from Stage 03/04 annotations + source_evidence spans).
   - Independent Held-out 20Q (exact supporting_chunk_ids recall, MRR, and packed complete evidence).
4. Paired bootstrap 95% CIs, cold-start vs warm-run latency breakdown (CPU).
5. Balanced candidate pool across all 60 questions for Task 2.4 Human Relevance Validation.
"""
from __future__ import annotations

import json
import math
import platform
import random
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "backend"))

from qdrant_client import QdrantClient
from sentence_transformers import CrossEncoder, SentenceTransformer

from app.generation.provider_budget import _count_text_tokens
from app.orchestration.chat_retrieval import _pack
from app.retrieval.hybrid_search import rrf_fuse
from app.retrieval.keyword_search import BM25Retriever
from app.retrieval.vector_store import _LOCAL_CLIENTS, scope_filter
from evaluation.stage03.dataset_schema import chunk_matches_evidence
from evaluation.stage04.evidence_metrics import evaluate_query_evidence
from evaluation.state4.run_manifest import (
    RunManifest,
    compute_config_hash,
    compute_file_sha256,
    validate_index_compatibility,
)

MINILM_QDRANT_DIR = REPO / ".local-qa" / "round3" / "qdrant_eval_reconstructed"
E5_QDRANT_DIR = REPO / ".local-qa" / "state3" / "qdrant_e5_small_recursive_512"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
Q40_PATH = REPO / "evaluation" / "state4" / "datasets" / "benchmark_40_v2.jsonl"
HO20_PATH = REPO / "evaluation" / "state4" / "datasets" / "heldout_20_v1.jsonl"
EVIDENCE_PATH = REPO / "evaluation" / "datasets" / "source_evidence.jsonl"
ANNOTATIONS_PATH = REPO / "evaluation" / "artifacts" / "stage03" / "ai_annotations_final.jsonl"
OUT_DIR = REPO / ".local-qa" / "state4"

MINILM_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
E5_MODEL = "intfloat/multilingual-e5-small"
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
MINILM_COLLECTION = "eval_dsa_chunks_v1"
MINILM_WORKSPACE_ID = "evaluation"
MINILM_CORPUS_ID = "eval-recursive-512-v1"
E5_COLLECTION = "eval_e5_small_recursive_512"
E5_WORKSPACE_ID = "eval_state3"
E5_CORPUS_ID = "e5_small_recursive_512"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(math.ceil((p / 100.0) * len(s))) - 1))
    return float(s[idx])


def _paired_bootstrap_ci(a: list[float], b: list[float], n_boot: int = 2000, seed: int = 42) -> dict[str, float]:
    """Return mean(b - a) and 95% percentile bootstrap CI."""
    diffs = [y - x for x, y in zip(a, b)]
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return {
        "mean_diff": round(mean(diffs), 4),
        "ci95_low": round(means[int(0.025 * n_boot)], 4),
        "ci95_high": round(means[int(0.975 * n_boot)], 4),
        "wins_b": sum(1 for d in diffs if d > 1e-9),
        "losses_b": sum(1 for d in diffs if d < -1e-9),
        "ties": sum(1 for d in diffs if abs(d) <= 1e-9),
    }


def _graded_ndcg_at_k(retrieved: list[dict[str, Any]], grade_map: dict[str, int], k: int = 5) -> float:
    top = retrieved[:k]
    dcg = 0.0
    for rank, ch in enumerate(top, start=1):
        g = int(grade_map.get(ch.get("chunk_id", ""), 0))
        if g > 0:
            dcg += ((2 ** g) - 1.0) / math.log2(rank + 1)
    ideal = sorted((int(g) for g in grade_map.values() if int(g) > 0), reverse=True)[:k]
    idcg = sum(((2 ** g) - 1.0) / math.log2(rank + 1) for rank, g in enumerate(ideal, start=1))
    return (dcg / idcg) if idcg > 0 else 0.0


def _span_ndcg_mrr_at_k(retrieved: list[dict[str, Any]], evidences: list[dict[str, Any]], k: int = 5) -> tuple[float, float]:
    top = retrieved[:k]
    rels = [1.0 if any(chunk_matches_evidence(ch, ev) for ev in evidences) else 0.0 for ch in top]
    mrr = next((1.0 / i for i, r in enumerate(rels, start=1) if r > 0), 0.0)
    dcg = sum(r / math.log2(i + 1) for i, r in enumerate(rels, start=1))
    ideal_cnt = min(k, max(int(sum(rels)), len({ev["evidence_id"] for ev in evidences})))
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_cnt + 1))
    return ((dcg / idcg) if idcg > 0 else 0.0), mrr


def _chunking_audit(chunks: list[dict[str, Any]], minilm_tok, e5_tok) -> dict[str, Any]:
    minilm_lens: list[int] = []
    e5_lens: list[int] = []
    dup_texts = len(chunks) - len({c["text"].strip() for c in chunks})
    short_chunks_e5 = 0
    overlaps: list[int] = []
    doc_boundaries = 0
    page_boundaries = 0

    for i, c in enumerate(chunks):
        txt = c["text"]
        ml = len(minilm_tok.encode(txt, add_special_tokens=True))
        el = len(e5_tok.encode("passage: " + txt, add_special_tokens=True))
        minilm_lens.append(ml)
        e5_lens.append(el)
        if el < 50:
            short_chunks_e5 += 1
        if i > 0:
            prev = chunks[i - 1]
            if prev["filename"] != c["filename"]:
                doc_boundaries += 1
            else:
                if int(prev["page"]) != int(c["page"]):
                    page_boundaries += 1
                # Measure suffix-prefix word overlap between adjacent chunks of same document
                pw = prev["text"].split()
                cw = txt.split()
                max_ov = min(len(pw), len(cw), 120)
                ov = 0
                for k in range(max_ov, 0, -1):
                    if pw[-k:] == cw[:k]:
                        ov = k
                        break
                overlaps.append(ov)

    minilm_trunc = sum(1 for x in minilm_lens if x > 128)
    e5_trunc = sum(1 for x in e5_lens if x > 512)
    return {
        "total_chunks": len(chunks),
        "unique_documents": len({c["filename"] for c in chunks}),
        "chunks_jsonl_sha256": compute_file_sha256(CHUNKS_PATH),
        "exact_duplicate_chunks": dup_texts,
        "short_chunks_under_50_e5_tokens": short_chunks_e5,
        "document_boundaries": doc_boundaries,
        "intra_doc_page_boundaries": page_boundaries,
        "adjacent_word_overlap": {
            "pairs_measured": len(overlaps),
            "nonzero_overlap_pairs": sum(1 for x in overlaps if x > 0),
            "median_words": round(median(overlaps), 1) if overlaps else 0.0,
            "p95_words": round(_percentile([float(x) for x in overlaps], 95), 1) if overlaps else 0.0,
            "max_words": max(overlaps) if overlaps else 0,
        },
        "minilm_tokenizer_128": {
            "max_seq_length": 128,
            "min": min(minilm_lens),
            "p50": round(median(minilm_lens), 1),
            "p95": round(_percentile([float(x) for x in minilm_lens], 95), 1),
            "max": max(minilm_lens),
            "truncated_count": minilm_trunc,
            "truncation_rate_pct": round(100.0 * minilm_trunc / len(chunks), 2),
        },
        "e5_tokenizer_512": {
            "max_seq_length": 512,
            "min": min(e5_lens),
            "p50": round(median(e5_lens), 1),
            "p95": round(_percentile([float(x) for x in e5_lens], 95), 1),
            "max": max(e5_lens),
            "truncated_count": e5_trunc,
            "truncation_rate_pct": round(100.0 * e5_trunc / len(chunks), 2),
        },
    }


def _dense_search(
    client: QdrantClient,
    collection: str,
    workspace_id: str,
    corpus_id: str,
    emb_model: SentenceTransformer,
    query: str,
    prefix: str,
    limit: int,
    chunk_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    vec = emb_model.encode(prefix + query, normalize_embeddings=True).tolist()
    flt = scope_filter(workspace_id=workspace_id, corpus_id=corpus_id)
    res = client.query_points(collection_name=collection, query=vec, using="dense", query_filter=flt, limit=limit, with_payload=True)
    out = []
    for pt in res.points:
        p = pt.payload or {}
        cid = p.get("chunk_id") or str(pt.id)
        base = chunk_by_id.get(cid, p)
        item = dict(base)
        item["chunk_id"] = cid
        item["score"] = float(pt.score)
        out.append(item)
    return out


def _score_pack(
    ranked: list[dict[str, Any]],
    *,
    budget_tokens: int,
    max_passages: int,
) -> tuple[list[dict[str, Any]], int]:
    packed_dicts = _pack({"q": ranked[:15]}, max_context_tokens=budget_tokens, max_passages=max_passages)
    total_toks = sum(_count_text_tokens(d.get("text", "")) + 24 for d in packed_dicts)
    return packed_dicts, total_toks


def _eval_q40_predictions(
    q40_by_qid: dict[str, dict[str, Any]],
    preds_by_qid: dict[str, list[dict[str, Any]]],
    packed_by_qid: dict[str, tuple[list[dict[str, Any]], int]],
    ev_by_qid: dict[str, list[dict[str, Any]]],
    grades_by_qid: dict[str, dict[str, int]],
    budget_tokens: int,
) -> dict[str, Any]:
    g_ndcgs, s_ndcgs, mrrs, rec5, rec15, comp15, pack_comp, utils = [], [], [], [], [], [], [], []
    per_q: dict[str, dict[str, float]] = {}
    for qid in sorted(preds_by_qid.keys()):
        q_obj = q40_by_qid[qid]
        ranked = preds_by_qid[qid]
        evs = ev_by_qid.get(qid, [])
        gmap = grades_by_qid.get(qid, {})
        gn = _graded_ndcg_at_k(ranked, gmap, k=5)
        sn, mrr = _span_ndcg_mrr_at_k(ranked, evs, k=5)
        per_k, _ = evaluate_query_evidence(question=q_obj, evidences=evs, retrieved_chunks=ranked[:15], ks=(5, 15))
        ev5, ev15 = per_k[0], per_k[1]
        packed, ptoks = packed_by_qid[qid]
        per_p, _ = evaluate_query_evidence(question=q_obj, evidences=evs, retrieved_chunks=packed, ks=(max(1, len(packed)),))
        evp = per_p[0]
        util = min(1.0, ptoks / float(budget_tokens)) if budget_tokens > 0 else 0.0
        g_ndcgs.append(gn)
        s_ndcgs.append(sn)
        mrrs.append(mrr)
        rec5.append(float(ev5["evidence_recall_at_k"]))
        rec15.append(float(ev15["evidence_recall_at_k"]))
        comp15.append(float(ev15["complete_evidence_rate_at_k"]))
        pack_comp.append(float(evp["complete_evidence_rate_at_k"]))
        utils.append(util)
        per_q[qid] = {
            "graded_ndcg_at_5": gn,
            "span_ndcg_at_5": sn,
            "mrr_at_5": mrr,
            "evidence_recall_at_15": float(ev15["evidence_recall_at_k"]),
            "complete_evidence_at_15": float(ev15["complete_evidence_rate_at_k"]),
            "packed_complete_evidence": float(evp["complete_evidence_rate_at_k"]),
        }
    return {
        "n_queries": len(preds_by_qid),
        "graded_ndcg_at_5": round(mean(g_ndcgs), 4),
        "span_ndcg_at_5": round(mean(s_ndcgs), 4),
        "mrr_at_5": round(mean(mrrs), 4),
        "evidence_recall_at_5": round(mean(rec5), 4),
        "evidence_recall_at_15": round(mean(rec15), 4),
        "complete_evidence_at_15_pct": round(100.0 * mean(comp15), 2),
        "packed_complete_evidence_pct": round(100.0 * mean(pack_comp), 2),
        "context_utilization_mean": round(mean(utils), 4),
        "per_query": per_q,
    }


def _eval_ho20_predictions(
    preds_by_qid: dict[str, list[dict[str, Any]]],
    packed_by_qid: dict[str, tuple[list[dict[str, Any]], int]],
    ho20_by_qid: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    r5, r15, mrrs, comp15, pack_comp = [], [], [], [], []
    per_q: dict[str, dict[str, float]] = {}
    for qid in sorted(preds_by_qid.keys()):
        req = set(ho20_by_qid[qid]["supporting_chunk_ids"])
        top5 = {c["chunk_id"] for c in preds_by_qid[qid][:5]}
        top15 = {c["chunk_id"] for c in preds_by_qid[qid][:15]}
        packed_ids = {c["chunk_id"] for c in packed_by_qid[qid][0]}
        rec5 = len(req & top5) / len(req)
        rec15 = len(req & top15) / len(req)
        mrr = next((1.0 / i for i, c in enumerate(preds_by_qid[qid][:5], start=1) if c["chunk_id"] in req), 0.0)
        c15 = 1.0 if req.issubset(top15) else 0.0
        cp = 1.0 if req.issubset(packed_ids) else 0.0
        r5.append(rec5)
        r15.append(rec15)
        mrrs.append(mrr)
        comp15.append(c15)
        pack_comp.append(cp)
        per_q[qid] = {"recall_at_5": rec5, "recall_at_15": rec15, "mrr_at_5": mrr, "complete_at_15": c15, "packed_complete": cp}
    return {
        "n_queries": len(preds_by_qid),
        "chunk_recall_at_5": round(mean(r5), 4),
        "chunk_recall_at_15": round(mean(r15), 4),
        "mrr_at_5": round(mean(mrrs), 4),
        "complete_evidence_at_15_pct": round(100.0 * mean(comp15), 2),
        "packed_complete_evidence_pct": round(100.0 * mean(pack_comp), 2),
        "per_query": per_q,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chunks = _load_jsonl(CHUNKS_PATH)
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    q40 = _load_jsonl(Q40_PATH)
    ho20 = _load_jsonl(HO20_PATH)
    ho20_by_qid = {r["query_id"]: r for r in ho20}
    all_60 = q40 + ho20

    ev_by_qid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in _load_jsonl(EVIDENCE_PATH):
        ev_by_qid[ev["query_id"]].append(ev)

    grades_by_qid: dict[str, dict[str, int]] = defaultdict(dict)
    for ann in _load_jsonl(ANNOTATIONS_PATH):
        if ann.get("profile_id") == "recursive_512_100":
            grades_by_qid[ann["query_id"]][ann["chunk_id"]] = int(ann.get("final_grade", 0))

    # 1. Index verification (strictly isolated MiniLM vs E5)
    c_minilm = QdrantClient(path=str(MINILM_QDRANT_DIR))
    c_e5 = QdrantClient(path=str(E5_QDRANT_DIR))
    try:
        minilm_total_pts = c_minilm.count(MINILM_COLLECTION).count
        minilm_rec_pts = c_minilm.count(
            MINILM_COLLECTION, count_filter=scope_filter(workspace_id=MINILM_WORKSPACE_ID, corpus_id=MINILM_CORPUS_ID)
        ).count
        e5_total_pts = c_e5.count(E5_COLLECTION).count
        e5_rec_pts = c_e5.count(
            E5_COLLECTION, count_filter=scope_filter(workspace_id=E5_WORKSPACE_ID, corpus_id=E5_CORPUS_ID)
        ).count

        minilm_meta = {
            "embedding_model": MINILM_MODEL,
            "embedding_dim": 384,
            "chunking_scopes": [MINILM_CORPUS_ID, "eval-adaptive-v1"],
            "requires_e5_prefix": False,
        }
        e5_meta = {
            "embedding_model": E5_MODEL,
            "embedding_dim": 384,
            "chunking_scopes": [E5_CORPUS_ID],
            "requires_e5_prefix": True,
        }
        validate_index_compatibility(
            requested_embedding_model=MINILM_MODEL,
            requested_embedding_dim=384,
            requested_chunking_scope=MINILM_CORPUS_ID,
            index_metadata=minilm_meta,
        )
        validate_index_compatibility(
            requested_embedding_model=E5_MODEL,
            requested_embedding_dim=384,
            requested_chunking_scope=E5_CORPUS_ID,
            index_metadata=e5_meta,
        )
        assert minilm_rec_pts == 6366 and e5_rec_pts == 6366, (
            f"Recursive chunk parity failed: MiniLM={minilm_rec_pts}, E5={e5_rec_pts}"
        )
        index_verification = {
            "minilm_index": {
                "path": str(MINILM_QDRANT_DIR),
                "total_points_all_scopes": minilm_total_pts,
                "recursive_scope_points": minilm_rec_pts,
                "adaptive_scope_points": minilm_total_pts - minilm_rec_pts,
                "collection": MINILM_COLLECTION,
                "embedding_dim": 384,
            },
            "e5_index": {
                "path": str(E5_QDRANT_DIR),
                "total_points_all_scopes": e5_total_pts,
                "recursive_scope_points": e5_rec_pts,
                "collection": E5_COLLECTION,
                "embedding_dim": 384,
                "requires_e5_prefix": True,
            },
            "corpus_documents": len({c["filename"] for c in chunks}),
            "recursive_chunk_parity_ok": (minilm_rec_pts == 6366 and e5_rec_pts == 6366),
        }
        print("[IDX] Verified:", json.dumps(index_verification), flush=True)

        # 2. Load models (measure cold-start load times)
        t0 = time.perf_counter()
        minilm_model = SentenceTransformer(MINILM_MODEL, device="cpu")
        t_minilm_load = round((time.perf_counter() - t0) * 1000, 1)

        t0 = time.perf_counter()
        e5_model = SentenceTransformer(E5_MODEL, device="cpu")
        t_e5_load = round((time.perf_counter() - t0) * 1000, 1)

        # Chunking verification using actual tokenizers
        chunk_audit = _chunking_audit(chunks, minilm_model.tokenizer, e5_model.tokenizer)
        print("[CHUNK] Audit done: MiniLM trunc=", chunk_audit["minilm_tokenizer_128"]["truncation_rate_pct"], "% | E5 trunc=", chunk_audit["e5_tokenizer_512"]["truncation_rate_pct"], "%", flush=True)

        # Build BM25 retriever once on recursive_512_100
        t0 = time.perf_counter()
        bm25 = BM25Retriever(chunks)
        t_bm25_build = round((time.perf_counter() - t0) * 1000, 1)

        # Precompute BM25, MiniLM Dense, E5 Dense, RRF for all 60 queries (separating cold query 1 vs warm 2..60)
        bm25_res: dict[str, list[dict[str, Any]]] = {}
        minilm_dense_res: dict[str, list[dict[str, Any]]] = {}
        e5_dense_res: dict[str, list[dict[str, Any]]] = {}
        s2_rrf_res: dict[str, list[dict[str, Any]]] = {}
        s3_rrf_res: dict[str, list[dict[str, Any]]] = {}

        lat_bm25, lat_m_dense, lat_e_dense = [], [], []
        for q in all_60:
            qid = q["query_id"]
            qtxt = q["query"]

            t0 = time.perf_counter()
            b_hits = bm25.search(qtxt, top_k=60)
            lat_bm25.append((time.perf_counter() - t0) * 1000)
            bm25_res[qid] = b_hits

            t0 = time.perf_counter()
            m_hits = _dense_search(c_minilm, MINILM_COLLECTION, MINILM_WORKSPACE_ID, MINILM_CORPUS_ID, minilm_model, qtxt, "", 60, chunk_by_id)
            lat_m_dense.append((time.perf_counter() - t0) * 1000)
            minilm_dense_res[qid] = m_hits

            t0 = time.perf_counter()
            e_hits = _dense_search(c_e5, E5_COLLECTION, E5_WORKSPACE_ID, E5_CORPUS_ID, e5_model, qtxt, "query: ", 60, chunk_by_id)
            lat_e_dense.append((time.perf_counter() - t0) * 1000)
            e5_dense_res[qid] = e_hits

            s2_rrf_res[qid] = rrf_fuse([m_hits, b_hits], k=60)[:30]
            s3_rrf_res[qid] = rrf_fuse([e_hits, b_hits], k=60)[:30]

        print("[RET] BM25 / Dense / RRF completed for all 60 queries.", flush=True)

        # Load BGE Reranker and run 3 controlled reranking configurations
        t0 = time.perf_counter()
        rr_512 = CrossEncoder(RERANKER_MODEL, device="cpu", max_length=512)
        t_rr_load = round((time.perf_counter() - t0) * 1000, 1)

        cache_dir = OUT_DIR / "task3_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)

        def _rerank_all(cache_name: str, rr_model: CrossEncoder, rrf_map: dict[str, list[dict[str, Any]]], pool: int) -> tuple[dict[str, list[dict[str, Any]]], list[float]]:
            cp = cache_dir / f"{cache_name}.json"
            if cp.exists():
                cached = json.loads(cp.read_text(encoding="utf-8"))
                out_map = {}
                for qid, items in cached["results"].items():
                    out_map[qid] = [{**chunk_by_id[it["chunk_id"]], "reranker_score": it["reranker_score"]} for it in items]
                print(f"[RR] Loaded cached {cache_name} from {cp}", flush=True)
                return out_map, cached["latencies_ms"]
            out_map: dict[str, list[dict[str, Any]]] = {}
            compact_save: dict[str, list[dict[str, Any]]] = {}
            lats: list[float] = []
            for q in all_60:
                qid = q["query_id"]
                cands = rrf_map[qid][:pool]
                pairs = [(q["query"], c.get("text", "")) for c in cands]
                t0 = time.perf_counter()
                scores = rr_model.predict(pairs, batch_size=4, show_progress_bar=False)
                lats.append((time.perf_counter() - t0) * 1000)
                scored = []
                for c, sc in zip(cands, scores):
                    nc = dict(c)
                    nc["reranker_score"] = float(sc)
                    scored.append(nc)
                scored.sort(key=lambda x: x["reranker_score"], reverse=True)
                out_map[qid] = scored
                compact_save[qid] = [{"chunk_id": x["chunk_id"], "reranker_score": x["reranker_score"]} for x in scored]
            cp.write_text(json.dumps({"results": compact_save, "latencies_ms": lats}), encoding="utf-8")
            return out_map, lats

        print("[RR] Running S2_FROZEN_RERANK (MiniLM + pool=30, ml=512)...", flush=True)
        s2_rr_res, lat_s2_rr = _rerank_all("s2_frozen_rr", rr_512, s2_rrf_res, pool=30)

        print("[RR] Running S3_ABLATION_E5_POOL30_ML512 (E5 + pool=30, ml=512)...", flush=True)
        s3_ab_res, lat_s3_ab_rr = _rerank_all("s3_ablation_rr", rr_512, s3_rrf_res, pool=30)

        rr_256 = CrossEncoder(RERANKER_MODEL, device="cpu", max_length=256)
        print("[RR] Running S3_FROZEN_CANDIDATE (E5 + pool=20, ml=256)...", flush=True)
        s3_rr_res, lat_s3_rr = _rerank_all("s3_frozen_rr", rr_256, s3_rrf_res, pool=20)

        # Evaluate all 8 configurations on Q40 (legacy judgments) & HO20 (exact chunk_ids)
        configs = [
            ("BM25_ONLY", bm25_res, 1024, 5, lat_bm25, None),
            ("S2_DENSE_MINILM", minilm_dense_res, 1024, 5, lat_m_dense, None),
            ("S2_RRF_MINILM", s2_rrf_res, 1024, 5, [a + b for a, b in zip(lat_bm25, lat_m_dense)], None),
            ("S2_FROZEN_HYBRID_RERANK", s2_rr_res, 1024, 5, [a + b for a, b in zip(lat_bm25, lat_m_dense)], lat_s2_rr),
            ("S3_DENSE_E5", e5_dense_res, 2048, 10, lat_e_dense, None),
            ("S3_RRF_E5", s3_rrf_res, 2048, 10, [a + b for a, b in zip(lat_bm25, lat_e_dense)], None),
            ("S3_ABLATION_E5_POOL30_ML512", s3_ab_res, 2048, 10, [a + b for a, b in zip(lat_bm25, lat_e_dense)], lat_s3_ab_rr),
            ("S3_FROZEN_CANDIDATE", s3_rr_res, 2048, 10, [a + b for a, b in zip(lat_bm25, lat_e_dense)], lat_s3_rr),
        ]

        results_by_cfg: dict[str, Any] = {}
        q40_ids = [q["query_id"] for q in q40]
        ho20_ids = [q["query_id"] for q in ho20]

        q40_by_qid = {q["query_id"]: q for q in q40}
        for name, res_map, b_tok, m_pas, ret_lats, rr_lats in configs:
            packed_q40 = {qid: _score_pack(res_map[qid], budget_tokens=b_tok, max_passages=m_pas) for qid in q40_ids}
            packed_ho20 = {qid: _score_pack(res_map[qid], budget_tokens=b_tok, max_passages=m_pas) for qid in ho20_ids}
            q40_m = _eval_q40_predictions(q40_by_qid, {qid: res_map[qid] for qid in q40_ids}, packed_q40, ev_by_qid, grades_by_qid, b_tok)
            ho20_m = _eval_ho20_predictions({qid: res_map[qid] for qid in ho20_ids}, packed_ho20, ho20_by_qid)
            tot_lats = [r + (rr_lats[i] if rr_lats else 0.0) for i, r in enumerate(ret_lats)]
            warm_tot = tot_lats[1:]  # Separate cold query #1 from warm queries #2..60
            warm_rr = rr_lats[1:] if rr_lats else []
            results_by_cfg[name] = {
                "context_budget_tokens": b_tok,
                "max_passages": m_pas,
                "benchmark_40_preliminary_legacy_judgments": {k: v for k, v in q40_m.items() if k != "per_query"},
                "heldout_20_exact_chunks": {k: v for k, v in ho20_m.items() if k != "per_query"},
                "latency_ms": {
                    "cold_query1_total_ms": round(tot_lats[0], 1),
                    "warm_retrieval_p50_ms": round(median(ret_lats[1:]), 1),
                    "warm_rerank_p50_ms": round(median(warm_rr), 1) if warm_rr else 0.0,
                    "warm_rerank_p95_ms": round(_percentile(warm_rr, 95), 1) if warm_rr else 0.0,
                    "warm_e2e_p50_ms": round(median(warm_tot), 1),
                    "warm_e2e_p95_ms": round(_percentile(warm_tot, 95), 1),
                },
                "_q40_per_query": q40_m["per_query"],
                "_ho20_per_query": ho20_m["per_query"],
            }
            print(
                f"[EVAL] {name:28s} | Q40 nDCG@5={q40_m['graded_ndcg_at_5']:.4f} Comp15={q40_m['complete_evidence_at_15_pct']:.1f}% "
                f"Pack={q40_m['packed_complete_evidence_pct']:.1f}% | HO20 R@5={ho20_m['chunk_recall_at_5']:.4f} "
                f"Comp15={ho20_m['complete_evidence_at_15_pct']:.1f}% Pack={ho20_m['packed_complete_evidence_pct']:.1f}% | "
                f"warm_p50={results_by_cfg[name]['latency_ms']['warm_e2e_p50_ms']}ms",
                flush=True,
            )

        # Paired statistical comparisons (State 3 Frozen vs State 2 Frozen; E5 single-variable ablation vs State 2 Frozen)
        def _extract(cfg_name: str, key: str, split: str) -> list[float]:
            pq = results_by_cfg[cfg_name][split]
            return [pq[qid][key] for qid in sorted(pq.keys())]

        paired_stats = {
            "S3_FROZEN_vs_S2_FROZEN_Q40": {
                "graded_ndcg_at_5": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "graded_ndcg_at_5", "_q40_per_query"), _extract("S3_FROZEN_CANDIDATE", "graded_ndcg_at_5", "_q40_per_query")),
                "span_ndcg_at_5": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "span_ndcg_at_5", "_q40_per_query"), _extract("S3_FROZEN_CANDIDATE", "span_ndcg_at_5", "_q40_per_query")),
                "packed_complete_evidence": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "packed_complete_evidence", "_q40_per_query"), _extract("S3_FROZEN_CANDIDATE", "packed_complete_evidence", "_q40_per_query")),
            },
            "S3_ABLATION_E5_POOL30_ML512_vs_S2_FROZEN_Q40": {
                "graded_ndcg_at_5": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "graded_ndcg_at_5", "_q40_per_query"), _extract("S3_ABLATION_E5_POOL30_ML512", "graded_ndcg_at_5", "_q40_per_query")),
                "span_ndcg_at_5": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "span_ndcg_at_5", "_q40_per_query"), _extract("S3_ABLATION_E5_POOL30_ML512", "span_ndcg_at_5", "_q40_per_query")),
            },
            "S3_FROZEN_vs_S2_FROZEN_HO20": {
                "chunk_recall_at_5": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "recall_at_5", "_ho20_per_query"), _extract("S3_FROZEN_CANDIDATE", "recall_at_5", "_ho20_per_query")),
                "packed_complete_evidence": _paired_bootstrap_ci(_extract("S2_FROZEN_HYBRID_RERANK", "packed_complete", "_ho20_per_query"), _extract("S3_FROZEN_CANDIDATE", "packed_complete", "_ho20_per_query")),
            },
        }

        # 5. Build Balanced Candidate Pool across all 60 queries (for Task 2.4 Human Relevance Judging)
        pool_path = OUT_DIR / "task2_balanced_retrieval_pool_60q.jsonl"
        unjudged_q40_s3_top5 = 0
        unjudged_q40_s2_top5 = 0
        pool_lines: list[str] = []
        for q in all_60:
            qid = q["query_id"]
            gmap = grades_by_qid.get(qid, {})
            if qid.startswith("Q"):
                unjudged_q40_s2_top5 += sum(1 for c in s2_rr_res[qid][:5] if c["chunk_id"] not in gmap)
                unjudged_q40_s3_top5 += sum(1 for c in s3_rr_res[qid][:5] if c["chunk_id"] not in gmap)

            # Balanced union of top-5 from 5 distinct rankers
            rankers = {
                "bm25": bm25_res[qid][:5],
                "minilm_dense": minilm_dense_res[qid][:5],
                "e5_dense": e5_dense_res[qid][:5],
                "s2_frozen": s2_rr_res[qid][:5],
                "s3_frozen": s3_rr_res[qid][:5],
            }
            seen_cids: dict[str, dict[str, Any]] = {}
            for rname, rlist in rankers.items():
                for rk, ch in enumerate(rlist, start=1):
                    cid = ch["chunk_id"]
                    if cid not in seen_cids:
                        seen_cids[cid] = {
                            "chunk_id": cid,
                            "filename": ch["filename"],
                            "page": int(ch["page"]),
                            "legacy_grade": gmap.get(cid),
                            "sources_rank": {rname: rk},
                            "excerpt": " ".join(ch["text"].split())[:380],
                        }
                    else:
                        seen_cids[cid]["sources_rank"][rname] = rk
            pool_lines.append(json.dumps({
                "query_id": qid,
                "split": "benchmark_40" if qid.startswith("Q") else "heldout_20",
                "query": q["query"],
                "pool_size": len(seen_cids),
                "candidates": list(seen_cids.values()),
            }, ensure_ascii=False))
        pool_path.write_text("\n".join(pool_lines) + "\n", encoding="utf-8")

        # Strip internal per_query dicts from public summary JSON (keep clean)
        clean_results = {
            k: {sk: sv for sk, sv in v.items() if not sk.startswith("_")}
            for k, v in results_by_cfg.items()
        }
        report = {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "provider_tokens_used": 0,
            "hardware_runtime": {
                "platform": platform.platform(),
                "processor": platform.processor(),
                "device": "cpu",
                "model_cold_load_ms": {
                    "minilm": t_minilm_load,
                    "e5_small": t_e5_load,
                    "bm25_build": t_bm25_build,
                    "bge_reranker": t_rr_load,
                },
            },
            "index_verification": index_verification,
            "chunking_audit": chunk_audit,
            "pooling_bias_disclosure": {
                "q40_s2_frozen_top5_unjudged_in_legacy_gt": unjudged_q40_s2_top5,
                "q40_s3_frozen_top5_unjudged_in_legacy_gt": unjudged_q40_s3_top5,
                "q40_top5_total_slots": 200,
                "note": "Legacy Stage 03 relevance judgments were pooled without E5-small; unjudged passages retrieved by E5 are treated as grade 0 in legacy nDCG@5, introducing pooling bias against E5 until Task 2.4 human relevance judging completes.",
            },
            "configurations": clean_results,
            "paired_bootstrap_comparisons": paired_stats,
        }
        rep_path = OUT_DIR / "task3_core_rag_offline_report.json"
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest = RunManifest(
            run_id="s4_task3_core_rag_offline",
            task_name="task3_core_rag_offline",
            system_arm="state2_minilm_vs_state3_e5_controlled",
            executable_code_sha="2f32ff8bdf2d5d51c3d7e8cb9126a0161845e9de",
            doc_commit_sha=None,
            config_hash=compute_config_hash({"minilm": MINILM_MODEL, "e5": E5_MODEL, "reranker": RERANKER_MODEL}),
            retrieval_config={"minilm": MINILM_MODEL, "e5": E5_MODEL, "reranker": RERANKER_MODEL},
            status="completed",
            counts={"benchmark_40": 40, "heldout_20": 20, "configurations": len(configs)},
        )
        manifest.register_artifact("task3_report", rep_path)
        manifest.register_artifact("balanced_pool_60q", pool_path)
        manifest.save(OUT_DIR / "task3_run_manifest.json")
        print("[DONE] Wrote", rep_path, "and", pool_path, flush=True)
    finally:
        c_minilm.close()
        c_e5.close()
        _LOCAL_CLIENTS.pop(str(MINILM_QDRANT_DIR.resolve()), None)
        _LOCAL_CLIENTS.pop(str(E5_QDRANT_DIR.resolve()), None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
