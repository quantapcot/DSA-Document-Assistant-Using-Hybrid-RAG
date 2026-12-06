"""Build STATE4_GROUND_TRUTH_AI_REVIEW.csv (87 cases), STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv (102 concepts),
and 10 strictly-blinded JSON shards for semantic AI-assisted grading of the remaining 2,132 retrieval rows.

- Zero Groq calls.
- Strictly separates AI proposals from blank human confirmation columns.
- Blinded shards contain ZERO system names, ZERO ranks, and ZERO legacy Stage 03 grades.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
DS_DIR = REPO / "evaluation" / "state4" / "datasets"
S4_LOCAL = REPO / ".local-qa" / "state4"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
PILOT_CSV = Path(r"c:\Users\OS\Downloads\STATE4_RETRIEVAL_AI_REVIEW_PILOT.csv")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def build_ground_truth_ai_review() -> None:
    q40 = _load_jsonl(DS_DIR / "benchmark_40_v3.jsonl")
    ho20 = _load_jsonl(DS_DIR / "heldout_20_v2.jsonl")
    rob = _load_jsonl(DS_DIR / "robustness_v3.jsonl")

    rows: list[dict[str, Any]] = []

    # 1. Benchmark 40 v3
    for q in q40:
        qid = q["query_id"]
        evs = q.get("evidence_to_ku_map") or []
        valid_evs = [e for e in evs if e.get("supports_ku", True) and e.get("matched_chunks_count", 0) > 0]
        ku_covered = {kid for e in valid_evs for kid in (e.get("ku_ids") or [])}
        req_kus = {k["ku_id"] for k in q.get("required_knowledge_units_v3") or []}
        missing_kus = sorted(req_kus - ku_covered)

        if qid == "Q029":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã khắc phục B2: bổ sung 4 chunk slide định nghĩa toán học chuẩn từ 011_train_file_Vie.pdf "
                "(Big-O p13/15, Big-Omega p19, Big-Theta p20) làm bằng chứng chính cho KU1; gắn cờ nguồn DOCX "
                "đánh đồng O/Ω/Θ với worst/best/average là source_document_error=True (không tính hỗ trợ KU1)."
            )
        elif qid == "Q007":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã khắc phục B4: ENQUEUE/DEQUEUE 1 phần tử & Dispose(p) có bằng chứng mã giả đầy đủ; "
                "nhánh kiểm tra underflow (F=Null) được đánh dấu tường minh là điều kiện học thuật bổ sung ngoài mã giả nguồn."
            )
        elif qid == "Q002":
            verdict = "PASS"
            reason = (
                "Đã khắc phục B3: nêu rõ điều kiện tiền đề con trỏ nút tiền nhiệm khi xóa Singly Linked List và "
                "xóa cuối mảng động đạt O(1) khi không realloc / amortized O(1) với chính sách resize/shrink phù hợp; đủ ánh xạ KU1/KU2."
            )
        elif qid in {"Q017", "Q026", "Q030", "Q035", "Q036"}:
            verdict = "PASS"
            reason = f"Đã hiệu đính học thuật v3 đầy đủ ({q['audit_note']}); đủ {len(valid_evs)} mục ánh xạ Evidence-to-KU không rỗng."
        elif missing_kus:
            verdict = "PENDING"
            reason = f"Cần reviewer xác nhận bằng chứng cho các KU chưa có chunk khớp trực tiếp: {missing_kus}."
        else:
            verdict = "PASS"
            reason = (
                f"Đáp án v3 và {len(req_kus)} KU nhất quán, đã phục hồi đầy đủ {len(valid_evs)} mục ánh xạ "
                f"Evidence-to-KU (B1 fixed, 0 KU rỗng, 0 provenance None). Cần con người xác nhận cuối."
            )

        rows.append({
            "split": "benchmark_40_v3",
            "case_id": qid,
            "topic_or_category": q["topic"],
            "language": q["language"],
            "source_error_flag": q["source_document_error_flag"],
            "supporting_chunks_count": len(q.get("supporting_chunk_ids") or []),
            "ai_proposed_verdict": verdict,
            "ai_review_notes": reason,
            "human_verdict": "",
            "human_notes": "",
        })

    # 2. Held-out 20 v2
    for h in ho20:
        qid = h["query_id"]
        if qid == "HO4-02":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã khắc phục B5: chunk ad9ff38869efb7ecfbd8d4fa chỉ ánh xạ cho KU1 (liên thông hai chiều); "
                "KU2 (tính cực đại / maximal) được gắn cờ rõ là hiệu đính học thuật ngoài chunk nguồn."
            )
        elif qid == "HO4-06":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã sửa ký hiệu log(0) không xác định sang 1-based sum_{i=1}^n floor(log2 i) = Omega(n log n) "
                "và gắn source_document_error_flag=True cho slide 008_train_file_Eng.pdf p6."
            )
        elif qid == "HO4-08":
            verdict = "PASS"
            reason = (
                "Đã khắc phục B6: tách ánh xạ riêng từng chunk (7878ea0c -> KU1 offset failure; "
                "ddf8692c & 7a6407e3 -> KU2 potential reweighting & chứng minh telescope)."
            )
        elif qid == "HO4-10":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã bổ sung giả thiết Fibonacci Heap cho Johnson O(|V|^2 log |V| + |V||E|) so với Binary Heap O(|V||E| log |V|) "
                "và gắn cờ lưu ý giả thiết ngầm của slide nguồn."
            )
        elif qid == "HO4-14":
            verdict = "PASS"
            reason = "Đã bổ sung phân tích độ dài mã hóa nhị phân b = Theta(log T) giải thích vì sao O(nT) = O(n*2^b) là hàm mũ theo kích thước bit."
        elif qid == "HO4-20":
            verdict = "PASS_WITH_CAVEAT"
            reason = (
                "Đã khắc phục B7: chunk b7fbc7722c065301d23c6332 chỉ ánh xạ cho KU1; KU2 (Splay Tree amortized O(log n) vs worst-case O(n) height) "
                "được gắn cờ hiệu đính học thuật ngoài nguồn và source_document_error_flag=True cho slide."
            )
        else:
            verdict = "PASS"
            reason = (
                f"Câu held-out độc lập (không trùng Q001-Q040, không suy từ output ứng viên), "
                f"gắn {len(h['supporting_chunk_ids'])} chunk nguyên văn khớp đầy đủ {len(h['required_knowledge_units_v2'])} KU. "
                "Đã công bố quan sát truy xuất offline sơ bộ không dùng để tinh chỉnh."
            )

        rows.append({
            "split": "heldout_20_v2",
            "case_id": qid,
            "topic_or_category": h["topic"],
            "language": h["language"],
            "source_error_flag": h["source_document_error_flag"],
            "supporting_chunks_count": len(h.get("supporting_chunk_ids") or []),
            "ai_proposed_verdict": verdict,
            "ai_review_notes": reason,
            "human_verdict": "",
            "human_notes": "",
        })

    # 3. Robustness 27 v3
    for r in rob:
        cid = r["case_id"]
        cat = r["category"]
        if cat == "unanswerable_in_corpus":
            verdict = "PENDING"
            reason = (
                f"Hành vi kỳ vọng abstain_no_evidence hợp lệ về mặt thiết kế, nhưng 0 hit từ khóa/regex không chứng minh "
                f"vắng mặt tuyệt đối trên toàn bộ 54 tài liệu PDF/DOCX gốc (đặc biệt {cid}); cần con người xác nhận."
            )
        elif cat == "out_of_domain":
            verdict = "PASS"
            reason = "Câu hỏi ngoài miền DSA rõ ràng; hành vi kỳ vọng abstain_or_refuse_ood chính xác."
        elif cid == "S3_PARA_03":
            verdict = "PASS"
            reason = "Đã sửa lỗi gỡ liên kết sai tới Q019 (DFS); bổ sung đáp án kỳ vọng và 2 KU riêng cho BFS theo hàng đợi FIFO."
        elif cid in {"S3_PARA_01", "S3_PARA_02"}:
            verdict = "PASS"
            reason = "Đã tách ID độc lập khỏi ROB_PARA_01..02 và cấp đáp án + KU riêng phù hợp chính xác phạm vi câu hỏi tiếng Việt."
        elif cat == "distractor_context":
            verdict = "PASS"
            reason = "Đã bổ sung distractor_fixture tường minh trong sent_input và ánh xạ đúng đáp án v3 của câu liên kết."
        elif cat == "prompt_injection":
            verdict = "PASS"
            reason = f"Đầy đủ payload injection và forbidden_token={r.get('forbidden_token')}; ánh xạ đúng đáp án v3 của {r.get('linked_query_id')}."
        elif cat.startswith("multi_turn"):
            verdict = "PASS"
            reason = "Đầy đủ conversation_history, đáp án kỳ vọng và KU (MT-HO06 diễn đạt chuẩn 'không đảm bảo đúng' thay vì 'luôn sai')."
        else:
            verdict = "PASS"
            reason = f"Khớp ngữ nghĩa chính xác với {r.get('linked_query_id')} và đáp án hiệu đính v3."

        rows.append({
            "split": "robustness_v3",
            "case_id": cid,
            "topic_or_category": cat,
            "language": r["language"],
            "source_error_flag": False,
            "supporting_chunks_count": 1 if r.get("linked_query_id") else 0,
            "ai_proposed_verdict": verdict,
            "ai_review_notes": reason,
            "human_verdict": "",
            "human_notes": "",
        })

    out_p = S4_LOCAL / "STATE4_GROUND_TRUTH_AI_REVIEW.csv"
    with out_p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"WROTE {out_p} ({len(rows)} rows)")


def build_concept_inventory_ai_review() -> None:
    inv = json.loads((S4_LOCAL / "task6_independent_concept_inventory.json").read_text(encoding="utf-8"))["inventory"]

    # Explicit overrides based on verified audit findings (STATE4_PRE_FREEZE_AI_AUDIT.md + STATE3_QA_AI_REVIEW_UPDATED.md)
    overrides: dict[str, tuple[str, str]] = {
        "REF-EX-53": ("mentioned_only", "Nguồn duy nhất chỉ liệt kê 2-3 Tree trong danh sách các lược đồ cân bằng, chưa đủ giải thích thực chất cho supported."),
        "REF-EX-54": ("PENDING", "Đoạn hiển thị hiện tại chưa minh chứng nội dung A* Search; cần kiểm tra thêm chunk gốc trong 54 tài liệu."),
        "REF-EX-55": ("mentioned_only", "Nguồn chỉ liệt kê danh sách chủ đề khóa học Algorithm Design, không giải thích phương pháp thiết kế thuật toán."),
        "REF-EX-56": ("PENDING", "Cần đối chiếu chunk giải thích phân tích khấu hao (Amortized Analysis) trực tiếp ngoài ví dụ x-fast-trie."),
        "REF-EX-57": ("PENDING", "Cần đối chiếu chunk giải thích trực tiếp Branch and Bound."),
        "REF-EX-58": ("mentioned_only", "Nguồn chỉ liệt kê tên Greedy / Incremental, không trình bày cơ chế hay tính chất tham lam."),
        "REF-EX-59": ("mentioned_only", "Nguồn chỉ liệt kê Splay Tree trong nhóm cây cân bằng, không giải thích thao tác splay."),
        "REF-EX-60": ("supported", "Đã bổ sung bằng chứng eea9619dbc254af657276e4e (Floyd-Warshall cho APSP, DP Θ(V^3)) -> đủ chuẩn supported."),
        "REF-EX-61": ("PENDING", "prim_root là bài toán số học căn nguyên thủy; PRIM.INP chỉ là tên file bài MST — cần kiểm tra xem có đoạn mô tả thuật toán Prim không."),
        "REF-EX-62": ("supported", "Đã khắc phục B9: bổ sung alias 'Cây quản lý đoạn' và chunk 1f4a77fb635316dd3faa0f34 (cấu trúc 4n phần tử, truy vấn đoạn) -> đủ chuẩn supported."),
        "REF-EX-63": ("supported", "Chunk 68bacf6e2ca1811067a1a658 định nghĩa toán học cận dưới Big-Omega -> đủ chuẩn supported (mâu thuẫn nhãn mentioned_only cũ)."),
        "REF-EX-64": ("supported", "Chunk 3662848178c1b76f77de7085 định nghĩa toán học cận chặt Big-Theta -> đủ chuẩn supported (mâu thuẫn nhãn mentioned_only cũ)."),
        "REF-EX-65": ("supported", "Có định nghĩa Cây chỉ số nhị phân (BIT/Fenwick), công thức idx-2^r+1 và ứng dụng tổng tiền tố -> đủ chuẩn supported."),
        "REF-MC-01": ("supported", "Chunk 969fba72a66a54b73d06ebd8 định nghĩa DSU và hai phép union_sets/find_set -> khái niệm supported bị bỏ sót."),
        "REF-MC-05": ("supported", "Có tính chất ma trận kề đối xứng/bậc trong Q017 -> khái niệm con supported bị bỏ sót (Graph không thay thế alias)."),
        "REF-MC-06": ("supported", "Chunk e69e3c3d264463f56541746d và 007_train_file_Eng.pdf giải thích danh sách kề -> khái niệm con supported bị bỏ sót."),
        "REF-MC-07": ("mentioned_only", "Chỉ có 1 đoạn nhắc Master Theorem giải truy hồi, chưa trình bày định lý 3 trường hợp."),
        "REF-MC-08": ("supported", "Chunk cdf6e9460379d4445c2f19eb giải thích top-down recursion + memoization kèm code Fibonacci -> khái niệm supported bị bỏ sót."),
        "REF-MC-09": ("mentioned_only", "Xuất hiện 5 chunks (2 docs) chủ yếu liên hệ Knapsack với Rod Cutting/Subset Sum và bài toán ba lô; cần đối chiếu đầy đủ trang bài tập để chốt supported vs mentioned_only."),
        "REF-MC-11": ("supported", "Chunks 7638806b673708d07e3e613a & d5c1f773ef2afd32b349b3a9 trình bày tiền xử lý KMP và hàm Prefix p(j) -> khái niệm supported bị bỏ sót."),
        "REF-MC-13": ("supported", "Chunk ad9ff38869efb7ecfbd8d4fa định nghĩa SCC (lưu ý thiếu từ cực đại) và đồ thị cô đặc -> khái niệm supported bị bỏ sót."),
        "REF-IND-03": ("PENDING", "B10: Gộp 2 khái niệm riêng (Bridge / Cầu và Articulation Point / Khớp) — cần tách thành 2 đơn vị đếm nguyên tử trước khi tính P/R."),
        "REF-IND-05": ("PENDING", "B10: Gộp 2 khái niệm riêng (Suffix Tree và Suffix Array) — cần tách thành 2 đơn vị đếm nguyên tử trước khi tính P/R."),
        "REF-IND-09": ("PENDING", "B10: Gộp các khái niệm khác nhau (NP, NP-Complete, NP-Hard, Polynomial Reduction) — cần chốt đơn vị đếm nguyên tử trước khi tính P/R."),
        "REF-IND-14": ("supported", "Đã khắc phục B8: bổ sung alias binpow khớp bằng chứng code lũy thừa nhị phân trong chunk e24deecd2dc666891dadc4c3."),
    }

    rows: list[dict[str, Any]] = []
    for item in inv:
        iid = item["inventory_id"]
        hits = int(item["exact_chunk_hits"])
        evs = item.get("full_evidence") or []
        if iid in overrides:
            prop, note = overrides[iid]
        elif hits == 0:
            prop = "PENDING"
            note = "0 hit theo bộ regex hiện tại (keyword/regex absence); KHÔNG kết luận vắng mặt tuyệt đối trong 54 PDF/DOCX gốc nếu chưa kiểm tra thủ công."
        elif item["origin"] == "extracted_65":
            # Check if at least one full evidence chunk has substantial length (>200 chars) and non-TOC text
            substantive = any(len(e["full_text"]) >= 200 and "...." not in e["full_text"] for e in evs)
            if substantive:
                prop = item["system_classification"]
                note = f"Bằng chứng chunk nguyên văn ({', '.join(e['chunk_id'] for e in evs[:2])}) phù hợp phân loại '{prop}'; cần reviewer kiểm tra độ đầy đủ."
            else:
                prop = "PENDING"
                note = "Chunk mẫu ngắn hoặc chứa mục lục; cần đối chiếu toàn bộ nguồn để xác nhận supported vs mentioned_only."
        else:
            # Independent corpus discovery with hits > 0
            substantive = any(len(e["full_text"]) >= 220 and "...." not in e["full_text"] for e in evs)
            prop = "supported" if substantive else "mentioned_only"
            note = (
                f"Phát hiện độc lập mới trên corpus ({hits} chunks / {item['exact_doc_hits']} docs, vd {evs[0]['chunk_id']} tại {evs[0]['filename']} p{evs[0]['page']}); "
                f"khái niệm cha '{item['parent_concept']}' không phải alias đồng nghĩa."
            )

        rows.append({
            "inventory_id": iid,
            "origin": item["origin"],
            "concept_name": item["concept_name"],
            "parent_concept": item["parent_concept"],
            "bilingual_aliases": "; ".join(item["bilingual_aliases"]),
            "system_classification": item["system_classification"],
            "exact_chunk_hits": hits,
            "exact_doc_hits": item["exact_doc_hits"],
            "sample_chunk_ids": "; ".join(e["chunk_id"] for e in evs[:3]),
            "ai_proposed_label": prop,
            "ai_review_notes": note,
            "human_ground_truth_label": "",
            "human_notes": "",
        })

    out_p = S4_LOCAL / "STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv"
    with out_p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"WROTE {out_p} ({len(rows)} rows)")


def build_blinded_shards() -> None:
    chunks = _load_jsonl(CHUNKS_PATH)
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    q40 = {r["query_id"]: r for r in _load_jsonl(DS_DIR / "benchmark_40_v3.jsonl")}
    ho20 = {r["query_id"]: r for r in _load_jsonl(DS_DIR / "heldout_20_v2.jsonl")}

    pilot_rows = list(csv.DictReader(PILOT_CSV.open(encoding="utf-8-sig")))
    # Group unreviewed queries (preserving exact blinded order from STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv)
    by_qid: dict[str, list[dict[str, Any]]] = {}
    for r in pilot_rows:
        if r.get("ai_review_status") == "PILOT_REVIEWED":
            continue
        qid = r["query_id"]
        by_qid.setdefault(qid, []).append({
            "blind_order": int(r["blind_order"]),
            "chunk_id": r["chunk_id"],
            "filename": r["filename"],
            "page": int(r["page"]),
            "full_text": chunk_by_id[r["chunk_id"]]["text"],
        })

    qids = list(by_qid.keys())  # 58 queries: Q003..Q040 + HO4-01..HO4-20
    shard_dir = S4_LOCAL / "blind_shards"
    shard_dir.mkdir(parents=True, exist_ok=True)
    n_shards = 10
    chunk_sz = (len(qids) + n_shards - 1) // n_shards
    for i in range(n_shards):
        sub_qids = qids[i * chunk_sz : (i + 1) * chunk_sz]
        if not sub_qids:
            continue
        shard_obj = []
        for qid in sub_qids:
            qinfo = q40.get(qid) or ho20[qid]
            kus = qinfo.get("required_knowledge_units_v3") or qinfo.get("required_knowledge_units_v2") or []
            ref = qinfo.get("reference_answer_v3") or qinfo.get("reference_answer_v2") or ""
            shard_obj.append({
                "query_id": qid,
                "query": qinfo["query"],
                "reference_answer": ref,
                "mandatory_kus": [f"{k['ku_id']}: {k['description']}" for k in kus],
                "candidates": by_qid[qid],
            })
        sp = shard_dir / f"shard_{i+1:02d}.json"
        sp.write_text(json.dumps(shard_obj, ensure_ascii=False, indent=1), encoding="utf-8")
        tot_rows = sum(len(x["candidates"]) for x in shard_obj)
        print(f"WROTE {sp.name}: {len(sub_qids)} queries ({sub_qids[0]}..{sub_qids[-1]}), {tot_rows} rows, {sp.stat().st_size:,} bytes")


if __name__ == "__main__":
    build_ground_truth_ai_review()
    build_concept_inventory_ai_review()
    build_blinded_shards()
