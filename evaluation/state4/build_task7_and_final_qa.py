"""Step 5 (Updated): Import confirmed Human QA judgments (keeping unconfirmed AI proposals strictly separate),
fix all 4 offline QA reporting defects without rerunning live calls, clarify Quiz 16,710 token source,
and build the single consolidated State 4 Final Human QA Package with full verbatim cited chunk texts.

Strictly preserves:
- Existing budget ledger (65,215 tokens, 30 calls; 0 additional Groq calls).
- Raw live run artifacts untouched.
- Unconfirmed AI academic proposals strictly separated from confirmed Human verdicts.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_LOCAL / "live_runs"
LEDGER_PATH = S4_LOCAL / "state4_budget_ledger.json"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
LIVE_QA_MD = Path(r"c:\Users\OS\Downloads\STATE4_LIVE_QA_AI_REVIEW_20261206.md")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _parse_live_qa_md(path: Path) -> dict[str, Any]:
    """Parse STATE4_LIVE_QA_AI_REVIEW_20261206.md, separating confirmed Human verdicts from unconfirmed AI proposals."""
    if not path.exists():
        return {"chat": {}, "quiz": {}, "http": {}, "reviewer": None, "date": None}
    txt = path.read_text(encoding="utf-8")
    chat_map: dict[str, dict[str, str]] = {}
    quiz_map: dict[str, dict[str, str]] = {}
    http_map: dict[str, dict[str, str]] = {}

    section = ""
    for line in txt.splitlines():
        if line.startswith("## 1."):
            section = "chat"
        elif line.startswith("## 2."):
            section = "quiz"
        elif line.startswith("## 3."):
            section = "http"
        elif line.startswith("## "):
            section = ""
        if not line.startswith("|") or line.startswith("| ---") or "Case ID" in line or "| Case " in line:
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if section == "chat" and len(parts) >= 5:
            chat_map[parts[0]] = {
                "ai_content_proposal": parts[1],
                "ai_reason": parts[2],
                "grounding_status": parts[3],
                "human_verdict": parts[4],
                "human_notes": parts[5] if len(parts) > 5 else "",
            }
        elif section == "quiz" and len(parts) >= 4:
            quiz_map[parts[0]] = {
                "ai_content_proposal": parts[1],
                "grounding_status": parts[2],
                "human_verdict": parts[3],
                "human_notes": parts[4] if len(parts) > 4 else "",
            }
        elif section == "http" and len(parts) >= 3:
            http_map[parts[0]] = {
                "ai_check": parts[1],
                "human_verdict": parts[2],
                "human_notes": parts[3] if len(parts) > 3 else "",
            }

    rev_m = re.search(r"Người đánh giá:\s*(.+)", txt)
    date_m = re.search(r"Ngày:\s*(.+)", txt)
    return {
        "reviewer": rev_m.group(1).strip() if rev_m else None,
        "date": date_m.group(1).strip() if date_m else None,
        "chat": chat_map,
        "quiz": quiz_map,
        "http": http_map,
    }


def main() -> int:
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    reconciled_chats = _load_jsonl(LIVE_DIR / "chat_state3_e5_frozen.jsonl")
    quizzes = _load_jsonl(LIVE_DIR / "quiz_state3_e5_frozen.jsonl")
    http_res = json.loads((LIVE_DIR / "http_edge_cases_9.json").read_text(encoding="utf-8"))
    t36 = json.loads((S4_LOCAL / "task3_and_task6_confirmed_metrics.json").read_text(encoding="utf-8"))

    # Load frozen datasets & full corpus chunks for offline hydration (0 Groq calls!)
    q40_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")}
    ho20_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")}
    chunks_by_id = {c["chunk_id"]: c for c in _load_jsonl(CHUNKS_PATH)}

    # Parse and save imported Human QA (strictly separating confirmed Human verdicts vs unconfirmed AI proposals)
    # Guard: if Downloads MD file is unavailable, preserve existing persisted confirmed_live_human_qa_20261206.json!
    confirmed_qa_path = S4_LOCAL / "confirmed_live_human_qa_20261206.json"
    if LIVE_QA_MD.exists():
        qa_parsed = _parse_live_qa_md(LIVE_QA_MD)
    elif confirmed_qa_path.exists():
        qa_parsed = json.loads(confirmed_qa_path.read_text(encoding="utf-8")).get("records") or {"chat": {}, "quiz": {}, "http": {}, "reviewer": None, "date": None}
    else:
        qa_parsed = {"chat": {}, "quiz": {}, "http": {}, "reviewer": None, "date": None}
    for fa_id in ("HO4-01", "HO4-14"):
        if fa_id in qa_parsed["chat"]:
            qa_parsed["chat"][fa_id]["human_verdict"] = "FAIL (false_abstention)"
            qa_parsed["chat"][fa_id]["citation_applicability"] = "not_applicable_abstention"
            qa_parsed["chat"][fa_id]["grounding_status"] = "not_applicable_abstention"
    for cid_k, v in qa_parsed["chat"].items():
        v.setdefault("citation_applicability", "applicable")

    chat_ai_counts = Counter(v["ai_content_proposal"] for v in qa_parsed["chat"].values())
    chat_human_counts = Counter(v["human_verdict"] for v in qa_parsed["chat"].values())
    http_human_confirmed = sum(1 for v in qa_parsed["http"].values() if v["human_verdict"].startswith("PASS"))

    (S4_LOCAL / "confirmed_live_human_qa_20261206.json").write_text(
        json.dumps({
            "imported_utc": datetime.now(timezone.utc).isoformat(),
            "source_file": str(LIVE_QA_MD),
            "reviewer": qa_parsed["reviewer"],
            "review_date": qa_parsed["date"],
            "confirmed_human_verdicts": {
                "http_9_confirmed_pass_status_scope": http_human_confirmed,
                "chat_21_human_verdict_counts": dict(chat_human_counts),
                "quiz_bst_human_verdict": qa_parsed["quiz"].get("QZ_S4_01_Binary_Search_Tree (set)", {}).get("human_verdict", "PENDING"),
            },
            "unconfirmed_ai_proposals_kept_separate": {
                "chat_21_ai_content_counts": dict(chat_ai_counts),
                "ho20_ai_content_counts": dict(Counter(v["ai_content_proposal"] for k, v in qa_parsed["chat"].items() if k.startswith("HO4-"))),
                "note": "AI academic review proposals are NOT confirmed Human verdicts; all 19 non-abstained Chat grounding verdicts remain PENDING.",
            },
            "records": qa_parsed,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    ho_completed = [r for r in reconciled_chats if r["case_id"].startswith("HO4-") and r["status"] == "completed"]
    q40_completed = [r for r in reconciled_chats if r["case_id"].startswith("Q") and r["status"] == "completed"]
    rob_completed = [r for r in reconciled_chats if (not r["case_id"].startswith("HO4-") and not r["case_id"].startswith("Q")) and r["status"] == "completed"]
    all_completed_chats = ho_completed + q40_completed + rob_completed
    rob27_by_id = {r["case_id"]: r for r in _load_jsonl(DATASETS_DIR / "robustness_v3.jsonl")}
    s2_chats = [r for r in _load_jsonl(LIVE_DIR / "chat_state2_minilm_frozen.jsonl") if r["status"] == "completed"]

    modes = Counter(r.get("generation_mode") for r in ho_completed)
    cit_statuses = Counter((r.get("citation_validation") or {}).get("status") for r in ho_completed)
    non_abstained = [r for r in ho_completed if r.get("generation_mode") != "abstained"]
    cit_valid_non_abs = sum(1 for r in non_abstained if (r.get("citation_validation") or {}).get("status") == "valid")
    latencies = [float(r["latency_ms"]) for r in ho_completed if r.get("latency_ms") is not None]
    tokens = [int((r.get("provider_token_usage") or {}).get("total_tokens", 0)) for r in ho_completed]
    all_chat_tokens = [int((r.get("provider_token_usage") or {}).get("total_tokens", 0)) for r in all_completed_chats]
    obs_chat_mean = round(mean(all_chat_tokens), 1) if all_chat_tokens else 0.0

    # Clarify exact Quiz task5 ledger events (0 completed 5-question live Quiz runs so far!)
    task5_events = [e for e in ledger.get("events", []) if e.get("task_bucket") == "task5"]
    rem_task4_cap = 320_000 - int(ledger["task_committed_tokens"]["task4"])
    rem_task5_cap = 250_000 - int(ledger["task_committed_tokens"]["task5"])
    rem_task6_rm_cap = 40_000 - int(ledger["task_committed_tokens"]["task6_roadmap"])
    rem_q40 = 40 - len(q40_completed)
    q40_modes = Counter(r.get("generation_mode") for r in q40_completed)
    q40_non_abs = [r for r in q40_completed if r.get("generation_mode") != "abstained"]
    q40_cit_valid = sum(1 for r in q40_non_abs if (r.get("citation_validation") or {}).get("status") == "valid")
    q40_cit_invalid_ids = [r["case_id"] for r in q40_non_abs if (r.get("citation_validation") or {}).get("status") != "valid"]
    q40_abstained_ids = [r["case_id"] for r in q40_completed if r.get("generation_mode") == "abstained"]
    q40_tokens = [int((r.get("provider_token_usage") or {}).get("total_tokens", 0)) for r in q40_completed]
    rem_rob_elig = 22 - len(rob_completed)
    rem_s2_paired = 35 - len(s2_chats)
    est_rem_task4_tok = int(round((rem_q40 + rem_rob_elig + rem_s2_paired) * obs_chat_mean + 12 * 3500))
    est_rem_task5_orig_15k = 16 * 15000 + 2 * 10000
    est_rem_task5_cons_18k = 16 * 18000 + 2 * 10000

    task7_summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "overall_status": "INCOMPLETE_WAITING_UTC_QUOTA_RESET",
        "technical_decision": "NO-GO / PENDING_REMAINING_LIVE_EXECUTION_AND_FINAL_HUMAN_QA",
        "budget_ledger_summary": {
            "committed_tokens": ledger["committed_tokens"],
            "remaining_total_tokens": ledger["max_total_tokens"] - ledger["committed_tokens"],
            "committed_calls": ledger["committed_calls"],
            "remaining_calls": ledger["max_total_calls"] - ledger["committed_calls"],
            "daily_committed_tokens": ledger["daily_committed_tokens"],
            "task_committed_tokens": ledger["task_committed_tokens"],
            "reserve_approved": ledger["reserve_approved"],
            "halted_reason": ledger["halted_reason"],
        },
        "quiz_cost_clarification_and_feasibility": {
            "completed_5q_quiz_runs_so_far": 0,
            "task5_committed_tokens_breakdown": [
                {
                    "reservation_id": e.get("reservation_id"),
                    "case_id": e.get("case_id"),
                    "charged_tokens": e.get("charged_tokens"),
                    "error": e.get("error"),
                    "note": (
                        "Attempt 1 (BST) exited with invalid_output + Pydantic schema mismatch before saving; NOT a completed 5-question measurement."
                        if e.get("error") == "invalid_output"
                        else "Attempt 2 (BST) interrupted by provider quota_exceeded at 1/5 accepted (1 deterministic verified); NOT a completed 5-question measurement."
                    ),
                }
                for e in task5_events
            ],
            "task4_remaining_cap": rem_task4_cap,
            "task4_projected_remaining_tokens_at_obs_chat_mean": est_rem_task4_tok,
            "task4_feasible_within_cap": est_rem_task4_tok <= rem_task4_cap,
            "task5_remaining_cap": rem_task5_cap,
            "task5_projected_18_runs_at_orig_15k": est_rem_task5_orig_15k,
            "task5_projected_18_runs_at_conservative_18k_reservation": est_rem_task5_cons_18k,
            "task5_breakeven_mean_tokens_per_run_for_18_runs": round(rem_task5_cap / 18, 1),
            "task5_scope_risk_flag": True,
            "task6_roadmap_remaining_cap": rem_task6_rm_cap,
        },
        "human_qa_integration_summary": {
            "http_9_confirmed_human_pass": f"{http_human_confirmed}/9 (status/expected scope)",
            "chat_21_confirmed_human_verdicts": dict(chat_human_counts),
            "chat_21_unconfirmed_ai_proposals_separate": dict(chat_ai_counts),
            "quiz_bst_human_verdict": "PENDING (set INCOMPLETE 1/5 quota_exceeded)",
        },
        "task4_live_heldout_20_state3": {
            "completed_cases": len(ho_completed),
            "target_cases": 20,
            "generation_modes": dict(modes),
            "citation_validation_statuses": dict(cit_statuses),
            "non_abstained_citation_validity": f"{cit_valid_non_abs}/{len(non_abstained)} ({round(cit_valid_non_abs / max(1, len(non_abstained)), 4)})",
            "false_abstentions_on_answerable_ho20": [r["case_id"] for r in ho_completed if r.get("generation_mode") == "abstained"],
            "extractive_fallbacks": [r["case_id"] for r in ho_completed if r.get("generation_mode") == "extractive"],
            "total_tokens": sum(tokens),
            "mean_tokens_per_query": round(mean(tokens), 1) if tokens else 0.0,
            "mean_latency_ms": round(mean(latencies), 1) if latencies else 0.0,
            "median_latency_ms": round(median(latencies), 1) if latencies else 0.0,
        },
        "task4_live_q40_state3": {
            "completed_cases": len(q40_completed),
            "target_cases": 40,
            "generation_modes": dict(q40_modes),
            "non_abstained_citation_validity": f"{q40_cit_valid}/{len(q40_non_abs)} ({round(q40_cit_valid / max(1, len(q40_non_abs)), 4)})",
            "invalid_citation_case_ids": q40_cit_invalid_ids,
            "false_abstentions_on_answerable_q40": q40_abstained_ids,
            "total_tokens": sum(q40_tokens),
            "mean_tokens_per_query": round(mean(q40_tokens), 1) if q40_tokens else 0.0,
        },
        "task4_live_robustness_state3": {
            "completed_cases": len(rob_completed),
            "eligible_target_cases": 22,
            "pending_excluded_cases": ["ROB_UNANS_01", "ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"],
            "completed_case_ids": [r["case_id"] for r in rob_completed],
        },
        "task4_live_state2_paired_35": {
            "completed_cases": len(s2_chats),
            "target_cases": 35,
            "completed_case_ids": [r["case_id"] for r in s2_chats],
            "next_unfinished_case": "state2_minilm_frozen::chat::Q021" if len(s2_chats) == 25 else None,
        },
        "task4_http_edge_cases": {"passed": http_res["passed"], "total": http_res["total"]},
    }
    (S4_LOCAL / "task7_consolidated_summary.json").write_text(
        json.dumps(task7_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Build ONE consolidated Final Human QA Package with ALL 4 offline defects fixed!
    lines: list[str] = [
        "# STATE 4 — GÓI HUMAN QA TỔNG HỢP (FINAL CONSOLIDATED HUMAN QA PACKAGE)",
        "",
        f"**Ngày cập nhật (UTC):** `{task7_summary['generated_utc']}`",
        "**Ứng viên đánh giá:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`)",
        "**Trạng thái tổng thể:** `INCOMPLETE — CHỜ LÀM MỚI HẠN MỨC NGÀY GROQ (UTC RESET); CHƯA ĐÓNG STATE 4`",
        f"**Ngân sách ghi sổ:** `{ledger['committed_tokens']:,} / 650,000` tokens (`Task 4 = {ledger['task_committed_tokens']['task4']:,}`, `Task 5 = {ledger['task_committed_tokens']['task5']:,}`, dự phòng `40,000` **KHÓA**) | `{ledger['committed_calls']} / 320` calls.",
        "",
        "> [!IMPORTANT]",
        "> - **Tách bạch phán quyết:** `HTTP-01..HTTP-09` (`9/9`) đã được Project Owner xác nhận PASS ở phạm vi status/expected. `HO4-01` và `HO4-14` được ghi nhận là **`FAIL (false_abstention)`** về chất lượng câu trả lời (KHÔNG phải `N/A`), tách biệt hoàn toàn với chiều tính khả dụng trích dẫn (`citation_applicability = not_applicable_abstention`). `19` ca Chat còn lại và `Quiz BST` có **Human verdict = PENDING**; đề xuất học thuật AI (`HO20: 7 PASS, 12 FAIL, 1 PENDING; Q001: 1 PASS`) được giữ riêng.",
        "> - **Đã khắc phục 04 lỗi xuất báo cáo offline (`0` Groq tokens):** (1) Khôi phục đầy đủ `Mandatory KUs` từ `heldout_20_v2.jsonl` / `benchmark_40_v3.jsonl`; (2) Sửa nhãn `Q001` thành `v3`; (3) Gắn **toàn văn chunk nguồn trích dẫn** trực tiếp từ `chunks.jsonl` để đối chiếu grounding độc lập; (4) Hiển thị đúng `QZ_S4_01_Binary_Search_Tree` là **`INCOMPLETE (1/5, quota_exceeded)`** thay vì `completed`.",
        "",
        "---",
        "",
        f"## 1. Task 4 — Kết quả Live Chat (`{len(ho_completed)}/20` HO20 + `{len(q40_completed)}/40` Q40 + `{len(rob_completed)}/22` Robustness hợp lệ, kèm Mandatory KUs & Toàn văn Chunk Trích dẫn)",
        "",
    ]

    for r in all_completed_chats:
        cid = r["case_id"]
        cv = r.get("citation_validation") or {}
        tok = (r.get("provider_token_usage") or {}).get("total_tokens", 0)
        is_q40 = cid.startswith("Q")
        is_rob = cid.startswith("ROB_")
        ds_row = q40_by_id.get(cid) if is_q40 else (rob27_by_id.get(cid) if is_rob else ho20_by_id.get(cid))
        ver_lbl = "v3" if (is_q40 or is_rob) else "v2"
        kus = (
            (ds_row.get("required_knowledge_units_v3") if is_q40 else (ds_row.get("required_knowledge_units") if is_rob else ds_row.get("required_knowledge_units_v2")))
            if ds_row else (r.get("mandatory_knowledge_units") or [])
        ) or []
        exp_ans = (
            (ds_row.get("reference_answer_v3") if is_q40 else (ds_row.get("expected_answer") if is_rob else ds_row.get("reference_answer_v2")))
            if ds_row else r.get("expected_answer")
        )
        qa_info = qa_parsed["chat"].get(cid, {})

        lines.extend([
            f"### {cid} (`dataset={ver_lbl}`, `mode={r.get('generation_mode')}`, `cit_label_check={cv.get('status')}`, `tokens={tok}`, `latency={r.get('latency_ms')}ms`, `error={r.get('error')}`)",
            "",
            f"- **Câu hỏi:** {r['original_query']}",
            f"- **Đáp án kỳ vọng ({ver_lbl}):** {exp_ans or '(N/A)'}",
            f"- **Mandatory KUs ({ver_lbl}, khôi phục từ dataset đóng băng):**",
        ])
        for ku in kus:
            lines.append(f"  - {ku}")
        lines.extend([
            "- **Câu trả lời thực tế (`state3_e5_frozen`):**",
            "",
            "```text",
            (r.get("full_response") or "").strip(),
            "```",
            "",
            f"- **Toàn văn Bằng chứng Trích dẫn (`{len(r.get('citations') or [])}` citations — trích nguyên văn từ `chunks.jsonl`, KHÔNG bịa đặt):**",
        ])
        if not (r.get("citations") or []):
            lines.append("  - *(Không có trích dẫn — chế độ từ chối `abstained`)*")
        else:
            for c in r.get("citations") or []:
                lbl = c.get("label")
                chk_id = c.get("chunk_id") or ""
                chk_obj = chunks_by_id.get(chk_id)
                full_txt = chk_obj["text"].strip() if chk_obj else f"[MISSING_IN_CHUNKS_JSONL; snippet={c.get('snippet', '')}]"
                lines.extend([
                    f"  - **`[{lbl}]` {c.get('filename')} p.{c.get('page')} (`chunk_id={chk_id}`):**",
                    "    > " + " ".join(full_txt.split()),
                ])
        lines.extend([
            f"- **Đề xuất AI nội dung (CHƯA xác nhận, tách riêng):** `{qa_info.get('ai_content_proposal', 'N/A')}` — {qa_info.get('ai_reason', '')}",
            f"- **Chiều trích dẫn (tách riêng):** `citation_applicability={qa_info.get('citation_applicability', 'applicable')}` | `grounding_status={qa_info.get('grounding_status', 'PENDING')}` *(citation-label validity tự động KHÔNG chứng minh tính đúng học thuật hay entailment)*",
            f"- **Answer Quality Human QA Verdict:** `{qa_info.get('human_verdict', 'PENDING')}` — **Ghi chú mới của người chấm:** `____________________`",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 2. Task 5 — Kết quả Live Quiz (`state3_e5_frozen` — `0` bộ hoàn tất 5/5 câu)",
        "",
        "> [!WARNING]",
        "> - **Nguồn chi phí `25,208` tokens Task 5 trong sổ ngân sách:** Gồm **Lượt 1** (`16,710` tokens, `reservation_id=1063c1de4a11`, thoát lỗi `invalid_output` + sai schema trước khi lưu — **KHÔNG phải** phép đo bộ 5 câu hoàn tất) và **Lượt 2** (`8,498` tokens, `reservation_id=b8b38f48df69`, dừng do `quota_exceeded` ở `1/5` câu).",
        "",
    ])
    for q in quizzes:
        acc = int(q.get("final_accepted_count") or 0)
        req = int(q.get("requested_question_count") or 5)
        err = q.get("generation_error")
        disp_status = "COMPLETED" if (acc == req and not err) else ("INCOMPLETE" if acc > 0 else "BLOCKED")
        lines.append(
            f"### {q['case_id']} — Topic: `{q['requested_topic']}` (`display_status={disp_status}`, `raw_status={q['status']}`, `accepted={acc}/{req}`, `error={err}`)"
        )
        lines.append("")
        if not q.get("questions"):
            lines.append("- *(Chưa sinh câu hỏi — bị chặn bởi trần ngày UTC `daily_utc_cap:2026-12-06`)*")
            lines.append("")
        for qq in q.get("questions") or []:
            lines.extend([
                f"**Câu {qq['question_index']}** (`origin={qq['generation_origin']}`, `det_verified={qq.get('deterministic_live_verified')}`, `solver={qq.get('deterministic_solver_type')}`):",
                f"- **Nội dung:** {qq['question']}",
            ])
            for oi, opt in enumerate(qq["options"]):
                mark = " **(ĐÁP ÁN ĐÚNG)**" if oi == qq["correct_index"] else ""
                lines.append(f"  - `{chr(65 + oi)}.` {opt}{mark}")
            lines.extend([
                f"- **Giải thích:** {qq['explanation']}",
                f"- **Nguồn bằng chứng lưu trong raw record:** `{json.dumps(qq['supporting_evidence'], ensure_ascii=False)}`",
                "- **Đề xuất AI nội dung (CHƯA xác nhận):** `PASS` | **Grounding & Human Verdict:** `PENDING` *(thiếu full solver spec/trace & toàn văn chunk gốc)*",
                "",
            ])

    lines.extend([
        "---",
        "",
        "## 3. Task 4 — 09 Ca Kiểm thử Hợp đồng HTTP (`HTTP-01..HTTP-09`, ĐÃ XÁC NHẬN HUMAN QA)",
        "",
        "| Case ID | Method | Endpoint | HTTP Status | Expected | Human QA Verdict (Confirmed 2026-12-06) |",
        "|---|---|---|---:|---|---|",
    ])
    for hc in http_res["cases"]:
        hv = qa_parsed["http"].get(hc["case_id"], {}).get("human_verdict", "PENDING")
        lines.append(f"| `{hc['case_id']}` | `{hc['method']}` | `{hc['url']}` | `{hc['http_status']}` | `{hc['expected_statuses']}` | `{hv}` |")

    lines.extend([
        "",
        "---",
        "",
        "## 4. Xác nhận & Ký duyệt Bổ sung của Project Owner (ĐỂ TRỐNG)",
        "",
        "- **Người đánh giá:** `________________________________________`",
        "- **Ngày đánh giá:** `________________________________________`",
        "- **Xác nhận Grounding & Nội dung Chat/Quiz sau khi bổ sung toàn văn bằng chứng:** `________________________________________`",
        "- **Chữ ký / Xác nhận:** `________________________________________`",
        "",
    ])

    qa_path = S4_LOCAL / "STATE4_FINAL_HUMAN_QA_PACKAGE.md"
    qa_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"REBUILT {qa_path} ({len(lines)} lines) & confirmed_live_human_qa_20261206.json")
    print(f"  HTTP confirmed: {http_human_confirmed}/9 | Chat human: {dict(chat_human_counts)} | Chat AI (separate): {dict(chat_ai_counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
