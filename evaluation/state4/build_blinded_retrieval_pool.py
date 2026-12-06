"""Build blinded, full-text retrieval judgment pool covering Top-15, packed passages,
all 8 compared configurations, and known evidence chunks across all 60 queries (0 Groq tokens).

Outputs under .local-qa/state4/:
1. STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md  - Blinded reviewer-facing package (FULL chunk text, no system names/ranks/legacy grades, reproducible randomized order, 0/1/2/3/PENDING rubric).
2. STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv - Blinded machine-readable companion CSV for rapid grading.
3. retrieval_pool_unblinding_key.jsonl       - Separate unblinding key preserving system ranks, packed flags, known-evidence flag, and historical AI grades.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "backend"))

from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer

from app.orchestration.chat_retrieval import _pack
from app.retrieval.hybrid_search import rrf_fuse
from app.retrieval.keyword_search import BM25Retriever
from app.retrieval.vector_store import _LOCAL_CLIENTS, scope_filter

MINILM_QDRANT_DIR = REPO / ".local-qa" / "round3" / "qdrant_eval_reconstructed"
E5_QDRANT_DIR = REPO / ".local-qa" / "state3" / "qdrant_e5_small_recursive_512"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
Q40_V3_PATH = REPO / "evaluation" / "state4" / "datasets" / "benchmark_40_v3.jsonl"
HO20_V2_PATH = REPO / "evaluation" / "state4" / "datasets" / "heldout_20_v2.jsonl"
ANNOTATIONS_PATH = REPO / "evaluation" / "artifacts" / "stage03" / "ai_annotations_final.jsonl"
OUT_DIR = REPO / ".local-qa" / "state4"
CACHE_DIR = OUT_DIR / "task3_cache"

MINILM_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
E5_MODEL = "intfloat/multilingual-e5-small"
BLIND_SEED = 20261206


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _dense_search(
    client: QdrantClient,
    collection: str,
    ws: str,
    cid_scope: str,
    model: SentenceTransformer,
    query: str,
    prefix: str,
    limit: int,
    chunk_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    vec = model.encode(prefix + query, normalize_embeddings=True).tolist()
    flt = scope_filter(workspace_id=ws, corpus_id=cid_scope)
    res = client.query_points(collection_name=collection, query=vec, using="dense", query_filter=flt, limit=limit, with_payload=True)
    out = []
    for pt in res.points:
        p = pt.payload or {}
        cid = p.get("chunk_id") or str(pt.id)
        item = dict(chunk_by_id.get(cid, p))
        item["chunk_id"] = cid
        item["score"] = float(pt.score)
        out.append(item)
    return out


def _load_cached_rr(cache_name: str, chunk_by_id: dict[str, dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    data = json.loads((CACHE_DIR / f"{cache_name}.json").read_text(encoding="utf-8"))
    out: dict[str, list[dict[str, Any]]] = {}
    for qid, items in data["results"].items():
        out[qid] = [{**chunk_by_id[it["chunk_id"]], "reranker_score": it["reranker_score"]} for it in items]
    return out


def main() -> int:
    chunks = _load_jsonl(CHUNKS_PATH)
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    q40 = _load_jsonl(Q40_V3_PATH)
    ho20 = _load_jsonl(HO20_V2_PATH)
    all_60 = q40 + ho20

    # Historical AI grades kept STRICTLY in the unblinding key (NEVER shown in blinded package!)
    legacy_grades: dict[str, dict[str, int]] = defaultdict(dict)
    for ann in _load_jsonl(ANNOTATIONS_PATH):
        if ann.get("profile_id") == "recursive_512_100":
            legacy_grades[ann["query_id"]][ann["chunk_id"]] = int(ann.get("final_grade", 0))

    bm25 = BM25Retriever(chunks)
    minilm_model = SentenceTransformer(MINILM_MODEL, device="cpu")
    e5_model = SentenceTransformer(E5_MODEL, device="cpu")
    c_minilm = QdrantClient(path=str(MINILM_QDRANT_DIR))
    c_e5 = QdrantClient(path=str(E5_QDRANT_DIR))

    try:
        bm25_res, m_dense_res, e_dense_res, s2_rrf_res, s3_rrf_res = {}, {}, {}, {}, {}
        for q in all_60:
            qid, qtxt = q["query_id"], q["query"]
            b_hits = bm25.search(qtxt, top_k=30)
            m_hits = _dense_search(c_minilm, "eval_dsa_chunks_v1", "evaluation", "eval-recursive-512-v1", minilm_model, qtxt, "", 30, chunk_by_id)
            e_hits = _dense_search(c_e5, "eval_e5_small_recursive_512", "eval_state3", "e5_small_recursive_512", e5_model, qtxt, "query: ", 30, chunk_by_id)
            bm25_res[qid] = b_hits
            m_dense_res[qid] = m_hits
            e_dense_res[qid] = e_hits
            s2_rrf_res[qid] = rrf_fuse([m_hits, b_hits], k=60)[:30]
            s3_rrf_res[qid] = rrf_fuse([e_hits, b_hits], k=60)[:30]
    finally:
        c_minilm.close()
        c_e5.close()
        _LOCAL_CLIENTS.pop(str(MINILM_QDRANT_DIR.resolve()), None)
        _LOCAL_CLIENTS.pop(str(E5_QDRANT_DIR.resolve()), None)

    s2_rr_res = _load_cached_rr("s2_frozen_rr", chunk_by_id)
    s3_ab_res = _load_cached_rr("s3_ablation_rr", chunk_by_id)
    s3_rr_res = _load_cached_rr("s3_frozen_rr", chunk_by_id)

    systems_cfg = [
        ("BM25_ONLY", bm25_res, 1024, 5),
        ("S2_DENSE_MINILM", m_dense_res, 1024, 5),
        ("S2_RRF_MINILM", s2_rrf_res, 1024, 5),
        ("S2_FROZEN_HYBRID_RERANK", s2_rr_res, 1024, 5),
        ("S3_DENSE_E5", e_dense_res, 2048, 10),
        ("S3_RRF_E5", s3_rrf_res, 2048, 10),
        ("S3_ABLATION_E5_POOL30_ML512", s3_ab_res, 2048, 10),
        ("S3_FROZEN_CANDIDATE", s3_rr_res, 2048, 10),
    ]

    rng = random.Random(BLIND_SEED)
    unblinding_records: list[dict[str, Any]] = []
    csv_rows: list[dict[str, Any]] = []
    md_lines: list[str] = []

    md_lines.append("# STATE 4 — GÓI CHẤM ĐỘ LIÊN QUAN TRUY XUẤT MÙ ĐÔI (BLINDED RETRIEVAL JUDGMENT PACKAGE)")
    md_lines.append("")
    md_lines.append(f"**Ngày tạo:** 2026-12-06 (Asia/Saigon) | **Randomization Seed:** `{BLIND_SEED}`")
    md_lines.append("**Trạng thái:** **`PENDING HUMAN RELEVANCE JUDGING — CHƯA CHẤM / CHƯA KÝ DUYỆT`**")
    md_lines.append("")
    md_lines.append("## Thang điểm chấm (`0 / 1 / 2 / 3 / PENDING`) & Nguyên tắc Mù đôi (Blinding)")
    md_lines.append("- **`0` (Irrelevant):** Đoạn văn không liên quan hoặc chỉ trùng từ khóa rời rạc, không giúp trả lời câu hỏi.")
    md_lines.append("- **`1` (Marginally Relevant):** Có liên quan bối cảnh hoặc nhắc tới khái niệm nhưng thiếu định nghĩa/cơ chế/lập luận cần thiết.")
    md_lines.append("- **`2` (Partially Relevant):** Đáp ứng rõ ràng một phần các đơn vị kiến thức bắt buộc (KU), nhưng chưa đủ trọn vẹn một mình.")
    md_lines.append("- **`3` (Highly Relevant / Direct Evidence):** Trực tiếp cung cấp định nghĩa, chứng minh, công thức hoặc phân tích cốt lõi trả lời câu hỏi.")
    md_lines.append("- **`PENDING`:** Chưa đủ thông tin để kết luận (ví dụ cần mở toàn trang PDF/DOCX gốc).")
    md_lines.append("")
    md_lines.append("## Công bố Phương pháp luận & Giới hạn Pooling")
    md_lines.append("- **Độ phủ pool:** Hợp của **Top-15**, **toàn bộ các đoạn thực sự được đóng gói (actual packed passages)** từ cả **8 cấu hình đối chứng** (`BM25`, `MiniLM Dense/RRF/Frozen`, `E5 Dense/RRF/Ablation/Frozen`) cộng thêm **toàn bộ các đoạn bằng chứng đã biết** (`benchmark_40_v3` & `heldout_20_v2`).")
    md_lines.append("- **Mù đôi nghiêm ngặt:** Toàn bộ tên hệ thống, thứ hạng (rank) và nhãn AI lịch sử Stage 03 đã bị **ẩn hoàn toàn** khỏi tệp này và CSV chấm điểm; thứ tự ứng viên trong từng câu hỏi được xáo trộn tái lập theo seed cố định. Bảng giải mù nằm tách riêng tại `.local-qa/state4/retrieval_pool_unblinding_key.jsonl`.")
    md_lines.append("- **Công bố giới hạn:** Nhãn theo pool giúp giảm thiên lệch so với pool Stage 03 cũ (vốn thiếu E5-small), nhưng **KHÔNG triệt tiêu hoàn toàn pooling bias và KHÔNG chứng minh độ phủ tuyệt đối (exhaustive recall) trên toàn bộ 6,366 chunks**.")
    md_lines.append("- **Tệp CSV đi kèm để chấm nhanh:** `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv`.")
    md_lines.append("")
    md_lines.append("---")
    md_lines.append("")

    total_pool_rows = 0
    for q in all_60:
        qid = q["query_id"]
        split = "benchmark_40" if qid.startswith("Q") else "heldout_20"
        known_ids = set(q.get("supporting_chunk_ids") or [])

        # Collect union across Top-15 + actual packed passages of all 8 configs + known evidence chunks
        cand_meta: dict[str, dict[str, Any]] = {}
        for sname, rmap, btok, mpas in systems_cfg:
            top15 = rmap[qid][:15]
            packed = _pack({"q": top15}, max_context_tokens=btok, max_passages=mpas)
            packed_ids = {c["chunk_id"] for c in packed}
            for rk, ch in enumerate(top15, start=1):
                cid = ch["chunk_id"]
                m = cand_meta.setdefault(cid, {
                    "systems_top15_ranks": {},
                    "systems_packed": [],
                    "is_known_evidence_chunk": cid in known_ids,
                    "legacy_stage03_ai_grade": legacy_grades.get(qid, {}).get(cid),
                })
                m["systems_top15_ranks"][sname] = rk
                if cid in packed_ids and sname not in m["systems_packed"]:
                    m["systems_packed"].append(sname)

        for kcid in sorted(known_ids):
            if kcid in chunk_by_id and kcid not in cand_meta:
                cand_meta[kcid] = {
                    "systems_top15_ranks": {},
                    "systems_packed": [],
                    "is_known_evidence_chunk": True,
                    "legacy_stage03_ai_grade": legacy_grades.get(qid, {}).get(kcid),
                }

        # Deterministic blinding shuffle per query
        ordered_cids = sorted(cand_meta.keys())
        rng.shuffle(ordered_cids)
        total_pool_rows += len(ordered_cids)

        md_lines.append(f"## {qid} (`{split}` | Số đoạn cần chấm: `{len(ordered_cids)}`)")
        md_lines.append(f"**Câu hỏi:** {q['query']}")
        md_lines.append("")

        for blind_idx, cid in enumerate(ordered_cids, start=1):
            ch = chunk_by_id[cid]
            meta = cand_meta[cid]
            unblinding_records.append({
                "query_id": qid,
                "split": split,
                "blind_order": blind_idx,
                "chunk_id": cid,
                "filename": ch["filename"],
                "page": int(ch["page"]),
                "systems_top15_ranks": meta["systems_top15_ranks"],
                "systems_packed": meta["systems_packed"],
                "is_known_evidence_chunk": meta["is_known_evidence_chunk"],
                "legacy_stage03_ai_grade": meta["legacy_stage03_ai_grade"],
            })
            csv_rows.append({
                "query_id": qid,
                "split": split,
                "blind_order": blind_idx,
                "chunk_id": cid,
                "filename": ch["filename"],
                "page": int(ch["page"]),
                "human_grade_0_1_2_3_or_PENDING": "",
                "human_notes": "",
            })
            # Full verbatim chunk text (ZERO truncation!)
            full_txt = ch["text"].replace("\r\n", "\n").strip()
            quoted = "\n".join(f"> {ln}" if ln.strip() else ">" for ln in full_txt.splitlines())
            sec_str = f" | Mục: `{ch.get('section')}`" if ch.get("section") else ""
            md_lines.append(f"### {qid}.C{blind_idx:02d} — `{cid}` | `{ch['filename']}` (trang `{ch['page']}`{sec_str})")
            md_lines.append(quoted)
            md_lines.append("- **Điểm Human (`0/1/2/3/PENDING`):** `[ ] 0`  `[ ] 1`  `[ ] 2`  `[ ] 3`  `[ ] PENDING` | **Ghi chú:** ....................")
            md_lines.append("")

    md_lines.append("---")
    md_lines.append("## Khu vực Xác nhận Chấm điểm Truy xuất (Để trống)")
    md_lines.append("- **Người chấm:** ..................................................")
    md_lines.append("- **Ngày hoàn tất:** ..................................................")
    md_lines.append("- **Chữ ký / Xác nhận:** ..................................................")
    md_lines.append("")

    md_path = OUT_DIR / "STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md"
    csv_path = OUT_DIR / "STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv"
    key_path = OUT_DIR / "retrieval_pool_unblinding_key.jsonl"

    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["query_id", "split", "blind_order", "chunk_id", "filename", "page", "human_grade_0_1_2_3_or_PENDING", "human_notes"])
        w.writeheader()
        w.writerows(csv_rows)
    key_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in unblinding_records) + "\n", encoding="utf-8")

    print(
        f"BUILT BLINDED POOL: total_rows={total_pool_rows} across 60 queries | "
        f"MD={md_path.stat().st_size:,} bytes | CSV={len(csv_rows)} rows | KEY={key_path.name}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
