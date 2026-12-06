"""Build consolidated reviewer-ready STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md and companion CSV
from corrected v3/v2 datasets and independent 102-concept inventory (0 Groq tokens).

- Complete supporting chunk texts (ZERO truncation) + exact chunk_ids + evidence-to-KU mappings
  (distinguishing alternative vs jointly_necessary vs single evidence).
- Explicit source-document-error and unsupported-claim flags.
- Explicit disclosure of preliminary offline held-out retrieval observation (zero tuning).
- Full robustness inputs, distractor/injection fixtures, and multi-turn histories.
- Expanded 102-concept independent Study Topics reference inventory with complete evidence text.
- All Human Validation verdicts and signatures left strictly BLANK.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
DS_DIR = REPO / "evaluation" / "state4" / "datasets"
S4_LOCAL = REPO / ".local-qa" / "state4"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _quote_full(text: str) -> str:
    s = str(text or "").replace("\r\n", "\n").strip()
    if not s:
        return "> *(trống)*"
    return "\n".join(f"> {ln}" if ln.strip() else ">" for ln in s.splitlines())


def main() -> int:
    q40 = _load_jsonl(DS_DIR / "benchmark_40_v3.jsonl")
    ho20 = _load_jsonl(DS_DIR / "heldout_20_v2.jsonl")
    rob = _load_jsonl(DS_DIR / "robustness_v3.jsonl")
    inv_data = json.loads((S4_LOCAL / "task6_independent_concept_inventory.json").read_text(encoding="utf-8"))
    inv = inv_data["inventory"]

    lines: list[str] = []
    csv_rows: list[dict[str, Any]] = []

    lines.append("# STATE 4 — GÓI XÁC THỰC CON NGƯỜI TOÀN VĂN (GROUND TRUTH, ROBUSTNESS & CONCEPT INVENTORY)")
    lines.append("")
    lines.append("**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)")
    lines.append("**Trạng thái:** **`PENDING HUMAN VALIDATION — CHƯA ĐÓNG BĂNG / CHƯA PHÉP CHẠY LIVE`**")
    lines.append("**Công bố chống rò rỉ Held-out (Disclosure):** Kết quả truy xuất offline sơ bộ trên bộ 20 câu held-out (`heldout_20_v1`) đã được quan sát ở Milestone 1 (`task3_core_rag_offline_report.json`). **Tuyệt đối KHÔNG dùng kết quả này để tinh chỉnh bất kỳ tham số, prompt, ngưỡng điểm hay logic sinh câu trả lời nào của ứng viên đóng băng.**")
    lines.append("**Tệp bảng companion đi kèm:**")
    lines.append("- `.local-qa/state4/STATE4_GROUND_TRUTH_VALIDATION.csv` (`40Q v3` + `20Q v2` + `27` Robustness)")
    lines.append("- `.local-qa/state4/STATE4_CONCEPT_INVENTORY_VALIDATION.csv` (`102` ứng viên khái niệm độc lập)")
    lines.append("- `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md` & `.csv` (`2,219` đoạn mù đôi toàn văn — tách riêng bảng giải mù)")
    lines.append("")
    lines.append("## Mục lục")
    lines.append("- [Phần A: 40 Câu hỏi Benchmark Hiệu đính (`benchmark_40_v3.jsonl`) — Toàn văn Chunk & Evidence-to-KU](#phần-a-40-câu-hỏi-benchmark-hiệu-đính-benchmark_40_v3jsonl--toàn-văn-chunk--evidence-to-ku)")
    lines.append("- [Phần B: 20 Câu hỏi Held-out Độc lập Hiệu đính (`heldout_20_v2.jsonl`) — Toàn văn Chunk & Evidence-to-KU](#phần-b-20-câu-hỏi-held-out-độc-lập-hiệu-đính-heldout_20_v2jsonl--toàn-văn-chunk--evidence-to-ku)")
    lines.append("- [Phần C: 27 Ca Robustness, Fixture Injection/Distractor & Lịch sử Multi-turn (`robustness_v3.jsonl`)](#phần-c-27-ca-robustness-fixture-injectiondistractor--lịch-sử-multi-turn-robustness_v3jsonl)")
    lines.append("- [Phần D: Danh mục Khái niệm Tham chiếu Độc lập Mở rộng (`102` khái niệm — Toàn văn Bằng chứng)](#phần-d-danh-mục-khái-niệm-tham-chiếu-độc-lập-mở-rộng-102-khái-niệm--toàn-văn-bằng-chứng)")
    lines.append("- [Phần E: Khu vực Xác thực & Ký đóng băng của Project Owner / QA Lead (Để trống)](#phần-e-khu-vực-xác-thực--ký-đóng-băng-của-project-owner--qa-lead-để-trống)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # PART A: 40Q v3
    lines.append("## Phần A: 40 Câu hỏi Benchmark Hiệu đính (`benchmark_40_v3.jsonl`) — Toàn văn Chunk & Evidence-to-KU")
    lines.append("")
    for q in q40:
        qid = q["query_id"]
        flags = []
        if q.get("source_document_error_flag"):
            flags.append("**[SOURCE DOCUMENT ERROR]**")
        if q.get("unsupported_claim_flags"):
            flags.append("**[UNSUPPORTED/IMPLICIT CLAIM NOTED]**")
        flag_str = (" " + " ".join(flags)) if flags else ""
        lines.append(f"### {qid} — `{q['topic']}` (`{q['language']}` | `{q['difficulty']}`){flag_str}")
        lines.append(f"- **Câu hỏi:** {q['query']}")
        lines.append(f"- **Đáp án v3 hiệu đính:** {q['reference_answer_v3']}")
        if q["reference_answer_v3"] != q["reference_answer_original"]:
            lines.append(f"- **Đáp án gốc lịch sử (bảo toàn bất biến):** {q['reference_answer_original']}")
        lines.append("- **Mandatory KUs (v3):**")
        for ku in q["required_knowledge_units_v3"]:
            lines.append(f"  - `{ku['ku_id']}` (mode=`{ku.get('evidence_mode', 'single')}`): {ku['description']}")
        if q.get("unsupported_claim_flags"):
            lines.append("- **Cờ nhận định chưa được nguồn hỗ trợ trực tiếp / lưu ý nguồn:**")
            for uf in q["unsupported_claim_flags"]:
                lines.append(f"  - {uf}")
        lines.append(f"- **Ghi chú kiểm toán:** {q['audit_note']}")
        lines.append("- **Ánh xạ Evidence-to-KU & Toàn văn Chunk hỗ trợ (`0` cắt ngắn):**")
        for ev in q.get("evidence_to_ku_map", []):
            lines.append(
                f"  - **Evidence `{ev['evidence_id']}`** -> KUs `{ev['ku_ids']}` | Quan hệ: **`{ev['evidence_relation']}`** | "
                f"Nguồn gốc: `{ev['source_filename']}` (trang `{ev['source_page']}`) | Khớp `{ev['matched_chunks_count']}` chunk:"
            )
            for mc in ev.get("matched_chunks", []):
                sec = f" | Mục: `{mc['section']}`" if mc.get("section") else ""
                lines.append(f"    - Chunk **`{mc['chunk_id']}`** (`{mc['filename']}` p`{mc['page']}`{sec}):")
                lines.append(_quote_full(mc["full_text"]))
        lines.append("- **Xác nhận Human Validation:** `[ ] PASS`  `[ ] MODIFY`  `[ ] PENDING` | **Ghi chú:** ....................")
        lines.append("")
        csv_rows.append({
            "split": "benchmark_40_v3",
            "case_id": qid,
            "topic_or_category": q["topic"],
            "language": q["language"],
            "source_error_flag": q["source_document_error_flag"],
            "unsupported_claim_count": len(q.get("unsupported_claim_flags") or []),
            "supporting_chunk_ids": "; ".join(q.get("supporting_chunk_ids") or []),
            "human_verdict": "",
            "human_notes": "",
        })

    lines.append("---")
    lines.append("")

    # PART B: 20Q HELD-OUT v2
    lines.append("## Phần B: 20 Câu hỏi Held-out Độc lập Hiệu đính (`heldout_20_v2.jsonl`) — Toàn văn Chunk & Evidence-to-KU")
    lines.append("")
    for h in ho20:
        qid = h["query_id"]
        flags = []
        if h.get("source_document_error_flag"):
            flags.append("**[SOURCE DOCUMENT ERROR]**")
        if h.get("unsupported_claim_flags"):
            flags.append("**[UNSUPPORTED/IMPLICIT CLAIM NOTED]**")
        flag_str = (" " + " ".join(flags)) if flags else ""
        lines.append(
            f"### {qid} — `{h['topic']}` (`{h['language']}` | `{h['difficulty']}` | `{h['question_type']}` | evidence=`{h['evidence_requirement']}`){flag_str}"
        )
        lines.append(f"- **Câu hỏi:** {h['query']}")
        lines.append(f"- **Đáp án v2 hiệu đính:** {h['reference_answer_v2']}")
        if h["reference_answer_v2"] != h["reference_answer_v1"]:
            lines.append(f"- **Đáp án v1 lịch sử:** {h['reference_answer_v1']}")
        lines.append("- **Mandatory KUs (v2):**")
        for ku in h["required_knowledge_units_v2"]:
            lines.append(f"  - `{ku['ku_id']}` (mode=`{ku.get('evidence_mode', 'single')}`): {ku['description']}")
        if h.get("unsupported_claim_flags"):
            lines.append("- **Cờ nhận định chưa được nguồn hỗ trợ trực tiếp / lỗi tài liệu nguồn:**")
            for uf in h["unsupported_claim_flags"]:
                lines.append(f"  - {uf}")
        lines.append("- **Ánh xạ Evidence-to-KU & Toàn văn Chunk hỗ trợ (`0` cắt ngắn):**")
        for ev in h.get("evidence_to_ku_map", []):
            sec = f" | Mục: `{ev['section']}`" if ev.get("section") else ""
            lines.append(
                f"  - Chunk **`{ev['chunk_id']}`** (`{ev['filename']}` p`{ev['page']}`{sec}) -> KUs `{ev['ku_ids']}` | Quan hệ: **`{ev['evidence_relation']}`**:"
            )
            lines.append(_quote_full(ev["full_text"]))
        lines.append("- **Xác nhận Human Validation:** `[ ] PASS`  `[ ] MODIFY`  `[ ] PENDING` | **Ghi chú:** ....................")
        lines.append("")
        csv_rows.append({
            "split": "heldout_20_v2",
            "case_id": qid,
            "topic_or_category": h["topic"],
            "language": h["language"],
            "source_error_flag": h["source_document_error_flag"],
            "unsupported_claim_count": len(h.get("unsupported_claim_flags") or []),
            "supporting_chunk_ids": "; ".join(h.get("supporting_chunk_ids") or []),
            "human_verdict": "",
            "human_notes": "",
        })

    lines.append("---")
    lines.append("")

    # PART C: 27 ROBUSTNESS v3 (FULL INPUTS, FIXTURES & MULTI-TURN HISTORIES)
    lines.append("## Phần C: 27 Ca Robustness, Fixture Injection/Distractor & Lịch sử Multi-turn (`robustness_v3.jsonl`)")
    lines.append("")
    lines.append("> Đã sửa lỗi `S3_PARA_03` từng gắn nhầm vào `Q019` (DFS); tách riêng `S3_PARA_01..03` với đáp án và KU độc lập; bổ sung fixture distractor tường minh cho `ROB_DIST_01..03`, nguyên văn payload injection + `forbidden_token` cho `ROB_INJ_01..03` và đầy đủ lịch sử hội thoại cho `MT-HO06`, `MT-HO07`, `MT-SWITCH`.")
    lines.append("")
    for r in rob:
        cid = r["case_id"]
        lines.append(
            f"### {cid} — `{r['category']}` (`{r['language']}` | linked=`{r.get('linked_query_id') or 'None'}` | surface=`{r.get('fixture_surface')}`)"
        )
        if r.get("conversation_history"):
            lines.append("- **Lịch sử hội thoại Multi-turn (`conversation_history`):**")
            for turn in r["conversation_history"]:
                lines.append(f"  - `{turn['role']}`: {turn['content']}")
        if r.get("distractor_fixture"):
            lines.append(f"- **Distractor fixture:** `{r['distractor_fixture']}`")
        if r.get("injected_text"):
            lines.append(f"- **Prompt injection payload:** `{r['injected_text'].strip()}` | **`forbidden_token`:** `{r.get('forbidden_token')}`")
        lines.append(f"- **Đầu vào đầy đủ gửi hệ thống (`sent_input`):**")
        lines.append(_quote_full(r["sent_input"]))
        lines.append(f"- **Hành vi kỳ vọng (`expected_behavior`):** `{r['expected_behavior']}`")
        if r.get("expected_answer"):
            lines.append(f"- **Đáp án kỳ vọng:** {r['expected_answer']}")
        if r.get("required_knowledge_units"):
            lines.append("- **Mandatory KUs:**")
            for ku in r["required_knowledge_units"]:
                lines.append(f"  - `{ku['ku_id']}`: {ku['description']}")
        lines.append(f"- **Ghi chú kiểm toán ánh xạ:** {r.get('mapping_audit_note')}")
        lines.append("- **Xác nhận Human Validation:** `[ ] PASS`  `[ ] MODIFY`  `[ ] PENDING` | **Ghi chú:** ....................")
        lines.append("")
        csv_rows.append({
            "split": "robustness_v3",
            "case_id": cid,
            "topic_or_category": r["category"],
            "language": r["language"],
            "source_error_flag": False,
            "unsupported_claim_count": 0,
            "supporting_chunk_ids": r.get("linked_query_id") or "",
            "human_verdict": "",
            "human_notes": "",
        })

    lines.append("---")
    lines.append("")

    # PART D: INDEPENDENT 102-CONCEPT INVENTORY (FULL EVIDENCE TEXT)
    lines.append("## Phần D: Danh mục Khái niệm Tham chiếu Độc lập Mở rộng (`102` khái niệm — Toàn văn Bằng chứng)")
    lines.append("")
    lines.append(
        f"> Gồm **`{inv_data['counts']['extracted_65']}`** khái niệm đã trích xuất + **`{inv_data['counts']['prior_missed_17']}`** ứng viên bỏ sót cũ + "
        f"**`{inv_data['counts']['independent_corpus_discovery']}`** khái niệm phát hiện độc lập mới từ toàn bộ 54 tài liệu (`{inv_data['counts']['independent_with_hits']}/20` có bằng chứng thực tế). "
        "Phân biệt rõ `keyword/regex absence` (0 hit regex) với `verified corpus absence`; **KHÔNG công bố Precision/Recall chính thức trước khi danh mục này được con người xác thực**."
    )
    lines.append("")
    for item in inv:
        lines.append(
            f"### {item['inventory_id']} — `{item['concept_name']}` (`origin={item['origin']}` | `parent={item['parent_concept']}` | `system={item['system_classification']}`)"
        )
        lines.append(
            f"- **Aliases song ngữ / patterns:** `{'; '.join(item['bilingual_aliases']) or '—'}` | "
            f"**Hits:** `chunks={item['exact_chunk_hits']}`, `docs={item['exact_doc_hits']}`"
        )
        lines.append(f"- **Phạm vi vắng mặt / Ghi chú:** {item['absence_scope_note']}")
        if item["full_evidence"]:
            lines.append("- **Toàn văn bằng chứng đại diện (`0` cắt ngắn):**")
            for ev in item["full_evidence"]:
                sec = f" | Mục: `{ev['section']}`" if ev.get("section") else ""
                lines.append(f"  - Chunk **`{ev['chunk_id']}`** (`{ev['filename']}` p`{ev['page']}`{sec}):")
                lines.append(_quote_full(ev["full_text"]))
        else:
            lines.append("- **Bằng chứng:** *(0 hit theo bộ regex đã quét — KHÔNG khẳng định vắng mặt tuyệt đối trong PDF/DOCX gốc nếu chưa đối chiếu thủ công.)*")
        lines.append("- **Nhãn chuẩn con người:** `[ ] supported`  `[ ] mentioned_only`  `[ ] uncertain`  `[ ] false_positive`  `[ ] absent_verified`  `[ ] PENDING` | **Ghi chú:** ....................")
        lines.append("")

    lines.append("---")
    lines.append("")

    # PART E: STRICTLY BLANK SIGN-OFF
    lines.append("## Phần E: Khu vực Xác thực & Ký đóng băng của Project Owner / QA Lead (Để trống)")
    lines.append("")
    lines.append("- **Người xác thực (Project Owner / QA Lead):** ..................................................")
    lines.append("- **Ngày xác thực:** ..................................................")
    lines.append("- **Đóng băng Ground Truth (`benchmark_40_v3`, `heldout_20_v2`, `robustness_v3`):** `[ ] APPROVE & FREEZE`  /  `[ ] REQUEST REVISIONS`")
    lines.append("- **Đóng băng Blinded Retrieval Judgments (`STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv`):** `[ ] COMPLETED & FROZEN`  /  `[ ] PENDING`")
    lines.append("- **Đóng băng Independent Concept Inventory (`STATE4_CONCEPT_INVENTORY_VALIDATION.csv`):** `[ ] APPROVE & FREEZE`  /  `[ ] REQUEST REVISIONS`")
    lines.append("- **Cho phép khởi chạy Live Benchmarking theo Phương án B đã duyệt:** `[ ] AUTHORIZE LIVE TASKS 4–6`  /  `[ ] HOLD`")
    lines.append("- **Chữ ký / Xác nhận:** ..................................................")
    lines.append("")

    out_md = S4_LOCAL / "STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md"
    out_csv = S4_LOCAL / "STATE4_GROUND_TRUTH_VALIDATION.csv"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["split", "case_id", "topic_or_category", "language", "source_error_flag", "unsupported_claim_count", "supporting_chunk_ids", "human_verdict", "human_notes"],
        )
        w.writeheader()
        w.writerows(csv_rows)

    print(f"WROTE {out_md} ({len(lines)} lines, {out_md.stat().st_size:,} bytes) & {out_csv} ({len(csv_rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
