"""Generate reviewer-friendly Human Validation packages for Task 2.4 & Task 6.2.

Outputs (under gitignored .local-qa/state4/):
1. STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md
   - Audited 40Q benchmark (benchmark_40_v2.jsonl)
   - Brand-new 20Q held-out benchmark (heldout_20_v1.jsonl) with exact chunk_ids & verbatim excerpts
   - Fixed Paraphrase / Robustness mappings (robustness_v2.jsonl)
   - Task 6.1 & 6.2 Study Topics Exact Chunk-ID & Independent Concept Reference Validation Sheet
   - Blank Owner/Reviewer Sign-off & Freeze Block (NEVER pre-approved!)
2. STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md (when task2_balanced_retrieval_pool_60q.jsonl exists)
   - Balanced candidate pool across 60 questions highlighting unjudged passages for relevance judging (0/1/2/3).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
DS_DIR = REPO / "evaluation" / "state4" / "datasets"
S4_LOCAL = REPO / ".local-qa" / "state4"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _inline(text: Any) -> str:
    return " ".join(str(text or "").replace("\r\n", "\n").split())


def build_ground_truth_package() -> Path:
    q40 = _load_jsonl(DS_DIR / "benchmark_40_v2.jsonl")
    ho20 = _load_jsonl(DS_DIR / "heldout_20_v1.jsonl")
    rob = _load_jsonl(DS_DIR / "robustness_v2.jsonl")
    st_audit = json.loads((S4_LOCAL / "task6_study_topics_exact_audit.json").read_text(encoding="utf-8"))

    lines: list[str] = []
    lines.append("# STATE 4 — GÓI XÁC THỰC CON NGƯỜI BẮT BUỘC (GROUND TRUTH & CONCEPT INVENTORY)")
    lines.append("")
    lines.append("**Ngày lập:** 2026-12-06 (Asia/Saigon)")
    lines.append("**Trạng thái:** **`PENDING HUMAN VALIDATION — CHƯA ĐÓNG BĂNG CHO ĐÁNH GIÁ LIVE`**")
    lines.append("**Nguyên tắc:** Agent chỉ chuẩn bị đề xuất và bằng chứng nguyên văn từ kho 54 tài liệu (`0` Groq tokens); tuyệt đối **không tự phê duyệt, không ký thay và chưa chạy live Tasks 4–6** cho tới khi Project Owner xác nhận đóng băng.")
    lines.append("")
    lines.append("## Mục lục")
    lines.append("- [Phần A: Kiểm toán Bộ 40 Câu hỏi Benchmark (`benchmark_40_v2.jsonl`)](#phần-a-kiểm-toán-bộ-40-câu-hỏi-benchmark-benchmark_40_v2jsonl)")
    lines.append("- [Phần B: Bộ 20 Câu hỏi Held-out Độc lập Mới (`heldout_20_v1.jsonl`)](#phần-b-bộ-20-câu-hỏi-held-out-độc-lập-mới-heldout_20_v1jsonl)")
    lines.append("- [Phần C: Sửa Trùng Case ID Paraphrase & Bộ Robustness (`robustness_v2.jsonl`)](#phần-c-sửa-trùng-case-id-paraphrase--bộ-robustness-robustness_v2jsonl)")
    lines.append("- [Phần D: Kiểm toán Exact `chunk_id` Study Topics (65 khái niệm + 17 ứng viên bỏ sót — Task 6.1/6.2)](#phần-d-kiểm-toán-exact-chunk_id-study-topics-65-khái-niệm--17-ứng-viên-bỏ-sót--task-6162)")
    lines.append("- [Phần E: Khu vực Xác nhận, Đóng băng Ground Truth & Chốt Phạm vi Ngân sách Live](#phần-e-khu-vực-xác-nhận-đóng-băng-ground-truth--chốt-phạm-vi-ngân-sách-live)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # PART A: 40Q
    lines.append("## Phần A: Kiểm toán Bộ 40 Câu hỏi Benchmark (`benchmark_40_v2.jsonl`)")
    lines.append("")
    lines.append("> Toàn bộ 40 câu gốc trong `evaluation/datasets/questions_40.jsonl` được giữ nguyên bất biến. Bảng dưới liệt kê đủ 40 câu cùng các hiệu đính trọng điểm (`Q001`, `Q005`, `Q016`, `Q026`, **`Q029` có `source_document_error_flag=True`**, `Q030`, `Q036`).")
    lines.append("")
    for q in q40:
        flag = " **[SOURCE DOCUMENT ERROR FLAGGED]**" if q.get("source_document_error_flag") else ""
        lines.append(f"### {q['query_id']} — `{q['topic']}` (`{q['language']}` | `{q['difficulty']}`){flag}")
        lines.append(f"- **Câu hỏi:** {_inline(q['query'])}")
        lines.append(f"- **Đáp án v2 đề xuất:** {_inline(q['reference_answer_v2'])}")
        if q["reference_answer_v2"] != q["reference_answer_original"]:
            lines.append(f"- **Đáp án gốc lịch sử (bảo toàn để đối chiếu):** {_inline(q['reference_answer_original'])}")
        kus = "; ".join(f"{k['ku_id']}: {_inline(k['description'])}" for k in q.get("required_knowledge_units_v2", []))
        lines.append(f"- **Mandatory KUs (v2):** {kus}")
        lines.append(f"- **Ghi chú kiểm toán:** {_inline(q.get('audit_note'))}")
        lines.append("- **Xác nhận của người chấm:** `[ ] PASS`  `[ ] MODIFY`  `[ ] PENDING` | **Chỉnh sửa/Ghi chú:** ....................")
        lines.append("")

    lines.append("---")
    lines.append("")

    # PART B: 20Q HELD-OUT
    lines.append("## Phần B: Bộ 20 Câu hỏi Held-out Độc lập Mới (`heldout_20_v1.jsonl`)")
    lines.append("")
    lines.append("> Gồm 12 câu tiếng Việt + 8 câu tiếng Anh; bao phủ câu hỏi khái niệm, so sánh, phân tích, ứng dụng; đơn bằng chứng & đa bằng chứng; trích hoàn toàn từ kho 54 tài liệu gốc, **không trùng lặp với Q001–Q040 và không suy từ câu trả lời của ứng viên**.")
    lines.append("")
    for h in ho20:
        lines.append(
            f"### {h['query_id']} — `{h['topic']}` (`{h['language']}` | `{h['difficulty']}` | `{h['question_type']}` | evidence=`{h['evidence_requirement']}`)"
        )
        lines.append(f"- **Câu hỏi:** {_inline(h['query'])}")
        lines.append(f"- **Đáp án kỳ vọng đề xuất:** {_inline(h['reference_answer'])}")
        kus = "; ".join(f"{k['ku_id']}: {_inline(k['description'])}" for k in h.get("required_knowledge_units", []))
        lines.append(f"- **Mandatory KUs:** {kus}")
        lines.append("- **Bằng chứng nguồn gốc (exact `chunk_id` từ `chunks.jsonl`):**")
        for ref in h.get("supporting_evidence_refs", []):
            lines.append(f"  - **`{ref['chunk_id']}`** — `{ref['filename']}` (trang `{ref['page']}`): \"{_inline(ref['excerpt'])}\"")
        lines.append("- **Xác nhận của người chấm:** `[ ] PASS`  `[ ] MODIFY`  `[ ] PENDING` | **Chỉnh sửa/Ghi chú:** ....................")
        lines.append("")

    lines.append("---")
    lines.append("")

    # PART C: ROBUSTNESS & PARAPHRASE FIX
    lines.append("## Phần C: Sửa Trùng Case ID Paraphrase & Bộ Robustness (`robustness_v2.jsonl`)")
    lines.append("")
    lines.append("> **Nguyên nhân gốc đã khắc phục (Task 2.2):** Runner State 3 tái sử dụng ID `ROB_PARA_01..03` cho 3 câu tiếng Việt (AVL, Quick Sort, BFS), gây trùng với 3 câu tiếng Anh gốc của State 2 (`Q005`, `Q016`, `Q028`). Bản `robustness_v2.jsonl` tách riêng `ROB_PARA_01..03` (EN) và `S3_PARA_01..03` (VI), bổ sung `MT-HO06/07/SWITCH` và `NEG-HO10` (tổng `27` ca, `0` trùng ID).")
    lines.append("")
    lines.append("| Case ID | Nhóm | Ngôn ngữ | Linked Q | Truy vấn | Hành vi / Đáp án kỳ vọng | Xác nhận |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in rob:
        exp = _inline(r.get("expected_answer") or r.get("expected_behavior"))[:160]
        lines.append(
            f"| `{r['case_id']}` | `{r.get('category')}` | `{r.get('language')}` | `{r.get('linked_query_id') or '—'}` | "
            f"{_inline(r.get('query'))[:120]} | {exp} | `[ ] PASS / [ ] MODIFY / [ ] PENDING` |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # PART D: STUDY TOPICS EXACT CHUNK-ID AUDIT (TASK 6.1 & 6.2)
    lines.append("## Phần D: Kiểm toán Exact `chunk_id` Study Topics (65 khái niệm + 17 ứng viên bỏ sót — Task 6.1/6.2)")
    lines.append("")
    lines.append("> Khắc phục hoàn toàn lỗi lấy mẫu theo trang của State 3 bằng trích xuất **exact `chunk_id`** và giải quyết dứt điểm mâu thuẫn số hit (`MC-08 Memoization: 3/1`, `MC-09 Knapsack: 5/2`, `MC-13 SCC: 10/2`, `MC-14 Eulerian: 0/0`, `MC-15 Hamiltonian: 0/0`).")
    lines.append("")
    lines.append("### D.1. 65 Khái niệm Đã trích xuất (Exact `chunk_id`)")
    lines.append("")
    for idx, c in enumerate(st_audit["extracted_concepts"], start=1):
        cids = ", ".join(f"`{x}`" for x in c["supporting_chunk_ids"][:4])
        lines.append(
            f"- **ST-{idx:02d} `{c['concept_name']}`** (`{c['canonical_id']}` | `{c['classification_status']}` | chunks={cids}):"
        )
        for ev in c["classification_evidence"][:2]:
            lines.append(
                f"  - `{ev['chunk_id']}` (`{ev['filename']}` p`{ev['page']}` | match=`{ev['term_match_in_chunk']}`): \"{_inline(ev['excerpt'])[:260]}\""
            )
        lines.append("  - **Nhãn chuẩn con người:** `[ ] supported` `[ ] mentioned_only` `[ ] uncertain` `[ ] false_positive` `[ ] PENDING`")
    lines.append("")
    lines.append("### D.2. 17 Ứng viên Khái niệm Bỏ sót (Đã đối soát exact `chunk_id` & số hit thống nhất)")
    lines.append("")
    for idx, m in enumerate(st_audit["missed_candidates"], start=1):
        lines.append(
            f"- **MC-{idx:02d} `{m['candidate_concept']}`** — `exact_chunk_hits={m['exact_chunk_hits']}` | `exact_doc_hits={m['exact_doc_hits']}` | docs=`{m['hit_docs']}`"
        )
        for ev in m["sample_evidence"][:2]:
            lines.append(f"  - `{ev['chunk_id']}` (`{ev['filename']}` p`{ev['page']}`): \"{_inline(ev['excerpt'])[:260]}\"")
        lines.append("  - **Nhãn chuẩn con người:** `[ ] missing_supported` `[ ] missing_mentioned_only` `[ ] absent_in_corpus` `[ ] alias_of_existing` `[ ] PENDING`")
    lines.append("")
    lines.append("---")
    lines.append("")

    # PART E: SIGN-OFF (STRICTLY BLANK!)
    lines.append("## Phần E: Khu vực Xác nhận, Đóng băng Ground Truth & Chốt Phạm vi Ngân sách Live")
    lines.append("")
    lines.append("> *(Để trống hoàn toàn cho Project Owner / QA Lead điền trực tiếp.)*")
    lines.append("")
    lines.append("- **Người xác thực (Project Owner / QA Lead):** ..................................................")
    lines.append("- **Ngày xác thực:** ..................................................")
    lines.append("- **Đóng băng bộ Ground Truth (`benchmark_40_v2`, `heldout_20_v1`, `robustness_v2`):** `[ ] APPROVE & FREEZE` / `[ ] REQUEST REVISIONS`")
    lines.append("- **Đóng băng Reference Concept Inventory (Task 6.2):** `[ ] APPROVE & FREEZE` / `[ ] REQUEST REVISIONS`")
    lines.append("- **Quyết định Phạm vi Ngân sách Live (xem `STATE_4_EVALUATION_PLAN.md` Mục 3.2):**")
    lines.append("  - `[ ] Chọn Phương án B (Bounded Plan: ~298/320 calls, ~522.4k/610k tok, S3 FULL + S2 paired subset + 16 Quiz A/B + 2 S3 Roadmap RM_02/RM_03, giữ khóa Reserve 40k)`")
    lines.append("  - `[ ] Mở rộng ngân sách / mở khóa Reserve 40k (ghi rõ giới hạn mới):` ..................................................")
    lines.append("- **Chữ ký / Xác nhận:** ..................................................")
    lines.append("")

    out_p = S4_LOCAL / "STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md"
    out_p.write_text("\n".join(lines), encoding="utf-8")
    print(f"WROTE {out_p} ({len(lines)} lines, {out_p.stat().st_size:,} bytes)")
    return out_p


def build_retrieval_judgments_package() -> Path | None:
    pool_p = S4_LOCAL / "task2_balanced_retrieval_pool_60q.jsonl"
    if not pool_p.exists():
        print("Pool file not ready yet; skipping retrieval judgments sheet.")
        return None
    pool = _load_jsonl(pool_p)
    lines: list[str] = []
    lines.append("# STATE 4 — BẢNG CHẤM ĐỘ LIÊN QUAN TRUY XUẤT (BALANCED CANDIDATE POOL — 60 CÂU)")
    lines.append("")
    lines.append("**Trạng thái:** **`PENDING HUMAN RELEVANCE JUDGING`** *(Thang điểm 0 = Không liên quan, 1 = Liên quan gián tiếp, 2 = Đáp ứng một phần, 3 = Đáp ứng trực tiếp & đầy đủ)*")
    lines.append("> Gồm hợp cân bằng Top-5 từ 5 bộ xếp hạng (`bm25`, `minilm_dense`, `e5_dense`, `s2_frozen`, `s3_frozen`) để triệt tiêu pooling bias chống lại E5-small. Các đoạn chưa có nhãn trong Stage 03 cũ được đánh dấu `legacy_grade=UNJUDGED`.")
    lines.append("")
    for row in pool:
        lines.append(f"## {row['query_id']} (`{row['split']}` | pool=`{row['pool_size']}` đoạn)")
        lines.append(f"**Query:** {_inline(row['query'])}")
        lines.append("")
        lines.append("| # | `chunk_id` | Nguồn | Rank các hệ thống | Nhãn cũ (Stage 03) | Trích đoạn | Điểm Human (`0/1/2/3`) |")
        lines.append("|---:|---|---|---|---|---|---|")
        for idx, c in enumerate(row["candidates"], start=1):
            lg = "UNJUDGED" if c["legacy_grade"] is None else str(c["legacy_grade"])
            rk_str = ", ".join(f"{k}:{v}" for k, v in c["sources_rank"].items())
            lines.append(
                f"| {idx} | `{c['chunk_id']}` | `{c['filename']}` p`{c['page']}` | `{rk_str}` | `{lg}` | "
                f"{_inline(c['excerpt'])[:220]} | `[ ] 0 / 1 / 2 / 3` |"
            )
        lines.append("")
    out_p = S4_LOCAL / "STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md"
    out_p.write_text("\n".join(lines), encoding="utf-8")
    print(f"WROTE {out_p} ({len(lines)} lines, {out_p.stat().st_size:,} bytes)")
    return out_p


if __name__ == "__main__":
    build_ground_truth_package()
    build_retrieval_judgments_package()
