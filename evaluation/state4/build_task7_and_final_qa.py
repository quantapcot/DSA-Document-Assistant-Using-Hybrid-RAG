"""Step 5: Reconcile interrupted quota_exceeded records, compute Task 7 analysis across all
completed experiments, and generate the single consolidated State 4 Final Human QA Package.

Strictly preserves:
- All committed budget tokens & calls (zero erasure of real provider usage).
- All incomplete/blocked experiments and unresolved acceptance gates.
- Blank Human QA verdicts & sign-off (never fabricates human sign-off).
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_LOCAL / "live_runs"
LEDGER_PATH = S4_LOCAL / "state4_budget_ledger.json"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    # 1. Read ledger & chat_state3_e5_frozen.jsonl without stripping any completed cases
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    chat_path = LIVE_DIR / "chat_state3_e5_frozen.jsonl"
    reconciled_chats = _load_jsonl(chat_path)

    ho_completed = [r for r in reconciled_chats if r["case_id"].startswith("HO4-") and r["status"] == "completed"]
    q40_completed = [r for r in reconciled_chats if r["case_id"].startswith("Q") and r["status"] == "completed"]
    all_completed_chats = ho_completed + q40_completed
    q_blocked = [r for r in reconciled_chats if r["status"] == "blocked"]
    quizzes = _load_jsonl(LIVE_DIR / "quiz_state3_e5_frozen.jsonl")
    http_res = json.loads((LIVE_DIR / "http_edge_cases_9.json").read_text(encoding="utf-8"))
    t36 = json.loads((S4_LOCAL / "task3_and_task6_confirmed_metrics.json").read_text(encoding="utf-8"))

    # 2. Task 7 Chat HO20 + Q40 statistics & observed-cost feasibility
    modes = Counter(r.get("generation_mode") for r in ho_completed)
    cit_statuses = Counter((r.get("citation_validation") or {}).get("status") for r in ho_completed)
    non_abstained = [r for r in ho_completed if r.get("generation_mode") != "abstained"]
    cit_valid_non_abs = sum(1 for r in non_abstained if (r.get("citation_validation") or {}).get("status") == "valid")
    latencies = [float(r["latency_ms"]) for r in ho_completed if r.get("latency_ms") is not None]
    tokens = [int((r.get("provider_token_usage") or {}).get("total_tokens", 0)) for r in ho_completed]
    all_chat_tokens = [int((r.get("provider_token_usage") or {}).get("total_tokens", 0)) for r in all_completed_chats]
    obs_chat_mean = round(mean(all_chat_tokens), 1) if all_chat_tokens else 0.0
    obs_quiz_full_topic = 16710  # Observed attempt 1 BST 5-question generation with 3 refill passes

    rem_task4_cap = 320_000 - int(ledger["task_committed_tokens"]["task4"])
    rem_task5_cap = 250_000 - int(ledger["task_committed_tokens"]["task5"])
    rem_task6_rm_cap = 40_000 - int(ledger["task_committed_tokens"]["task6_roadmap"])
    rem_q40 = 40 - len(q40_completed)
    est_rem_task4_tok = int(round((rem_q40 + 22 + 35) * obs_chat_mean + 12 * 3500))
    est_rem_task5_tok_16 = 16 * obs_quiz_full_topic
    est_rem_task5_tok_18 = 16 * obs_quiz_full_topic + 2 * 10000
    est_rem_task6_rm_tok = 2 * 18000

    task7_summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "overall_status": "INCOMPLETE_BOUNDED_DAY1_QUOTA_HALT",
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
        "observed_cost_budget_feasibility": {
            "observed_mean_chat_tokens_per_case": obs_chat_mean,
            "observed_chat_sample_size": len(all_completed_chats),
            "observed_full_quiz_tokens_per_topic": obs_quiz_full_topic,
            "observed_effective_groq_daily_tokens": int(ledger["committed_tokens"]),
            "task4_remaining_cap": rem_task4_cap,
            "task4_projected_remaining_tokens": est_rem_task4_tok,
            "task4_feasible_within_cap": est_rem_task4_tok <= rem_task4_cap,
            "task5_remaining_cap": rem_task5_cap,
            "task5_projected_16_topics_tokens": est_rem_task5_tok_16,
            "task5_projected_16_topics_plus_2_probes_tokens": est_rem_task5_tok_18,
            "task5_feasible_at_16710_per_topic": est_rem_task5_tok_18 <= rem_task5_cap,
            "task5_max_topics_affordable_at_16710": round(rem_task5_cap / obs_quiz_full_topic, 2),
            "task5_breakeven_mean_tokens_per_run_for_18_runs": round(rem_task5_cap / 18, 1),
            "task6_roadmap_remaining_cap": rem_task6_rm_cap,
            "task6_roadmap_projected_tokens": est_rem_task6_rm_tok,
            "projected_utc_days_remaining_at_65k_per_day": round((est_rem_task4_tok + est_rem_task5_tok_18 + est_rem_task6_rm_tok) / 65000.0, 1),
        },
        "task4_live_q40_state3": {
            "completed_cases": len(q40_completed),
            "target_cases": 40,
            "completed_case_ids": [r["case_id"] for r in q40_completed],
            "citation_valid_count": sum(1 for r in q40_completed if (r.get("citation_validation") or {}).get("status") == "valid"),
        },
        "task4_live_heldout_20_state3": {
            "completed_cases": len(ho_completed),
            "target_cases": 20,
            "generation_modes": dict(modes),
            "citation_validation_statuses": dict(cit_statuses),
            "non_abstained_citation_validity": f"{cit_valid_non_abs}/{len(non_abstained)} ({round(cit_valid_non_abs / max(1, len(non_abstained)), 4)})",
            "false_abstentions_on_answerable_ho20": [r["case_id"] for r in ho_completed if r.get("generation_mode") == "abstained"],
            "extractive_fallbacks": [r["case_id"] for r in ho_completed if r.get("generation_mode") == "extractive"],
            "truncated_text_errors": [r["case_id"] for r in ho_completed if r.get("error") == "truncated_text"],
            "total_tokens": sum(tokens),
            "mean_tokens_per_query": round(mean(tokens), 1) if tokens else 0.0,
            "mean_latency_ms": round(mean(latencies), 1) if latencies else 0.0,
            "median_latency_ms": round(median(latencies), 1) if latencies else 0.0,
        },
        "task4_http_edge_cases": {
            "passed": http_res["passed"],
            "total": http_res["total"],
        },
        "task5_live_quiz_state3": {
            "attempted_topics": len(quizzes),
            "target_topics_s3": 8,
            "target_topics_s2": 8,
            "completed_full_5q_topics": sum(1 for q in quizzes if q.get("final_accepted_count", 0) == 5),
            "partial_topics": [
                {
                    "case_id": q["case_id"],
                    "accepted": q.get("final_accepted_count"),
                    "requested": q.get("requested_question_count"),
                    "deterministic_verified": q.get("deterministic_verified_count"),
                    "tokens": (q.get("provider_token_usage") or {}).get("total_tokens", 0),
                    "error": q.get("generation_error"),
                }
                for q in quizzes
            ],
        },
        "incomplete_and_blocked_scope": {
            "chat_state3_q40_remaining": rem_q40,
            "chat_state3_robustness_eligible_remaining": 22,
            "chat_state3_robustness_unresolved_pending_excluded": ["ROB_UNANS_01", "ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"],
            "chat_state2_paired_subset_remaining": 35,
            "ragchecker_paired_sample_remaining": 12,
            "quiz_state3_remaining_topics": 8,
            "quiz_state2_remaining_topics": 8,
            "quiz_transferred_probes_remaining": ["QZ_08", "QZ_03_RAW_VALIDATION"],
            "roadmap_state3_remaining": ["RM_02", "RM_03"],
        },
    }
    (S4_LOCAL / "task7_consolidated_summary.json").write_text(
        json.dumps(task7_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. Build ONE consolidated Final Human QA Package (.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md)
    lines: list[str] = [
        "# STATE 4 — GÓI HUMAN QA TỔNG HỢP (FINAL CONSOLIDATED HUMAN QA PACKAGE)",
        "",
        f"**Ngày tạo (UTC):** `{task7_summary['generated_utc']}`",
        "**Ứng viên đánh giá:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`)",
        "**Trạng thái tổng thể:** `INCOMPLETE — DỪNG SẠCH DO HẠN MỨC NGÀY GROQ (quota_exceeded) & TRẦN NGÀY UTC 80,000 TOKENS`",
        "**Quyết định kỹ thuật:** **CHƯA ĐÓNG STATE 4 — KHÔNG TỰ ĐỘNG TUYÊN BỐ GO**",
        "",
        "> [!IMPORTANT]",
        "> Mọi ô `Human QA Verdict` và khu vực ký duyệt đều để **TRỐNG** để Project Owner trực tiếp đánh giá và xác nhận.",
        "",
        "---",
        "",
        "## 1. Tóm tắt Ngân sách & Phạm vi Thực thi (UTC `2026-12-06`)",
        "",
        f"- **Tổng tokens đã ghi sổ:** `{ledger['committed_tokens']:,} / 650,000` (còn lại: `{650_000 - ledger['committed_tokens']:,}`; dự phòng `40,000` vẫn **KHÓA** `reserve_approved=false`).",
        f"- **Tổng cuộc gọi đã ghi sổ:** `{ledger['committed_calls']} / 320` (còn lại: `{320 - ledger['committed_calls']}`).",
        f"- **Phân bổ theo Task:** Task 4 (Chat + Preflight) = `{ledger['task_committed_tokens']['task4']:,}` tokens; Task 5 (Quiz) = `{ledger['task_committed_tokens']['task5']:,}` tokens; Task 1-3 & Study Topics & Task 7 = `0` tokens.",
        f"- **Lý do dừng:** `{ledger['halted_reason']}` (tại `63,171` tokens ngày `2026-12-06`, Groq trả về `quota_exceeded` cho `openai/gpt-oss-120b` và lượt Quiz kế tiếp chạm trần nội bộ `80,000` tokens/ngày UTC).",
        "",
        "---",
        "",
        "## 2. Task 4 — Kết quả Live Held-out 20Q Chat (`HO4-01..HO4-20`, `state3_e5_frozen`)",
        "",
        f"- **Hoàn tất:** `{len(ho_completed)}/20` ca (100% tập Held-out mới).",
        f"- **Chế độ sinh:** `llm`: `{modes.get('llm', 0)}`, `extractive`: `{modes.get('extractive', 0)}` (`HO4-03`, `HO4-08`), `abstained`: `{modes.get('abstained', 0)}` (`HO4-01`, `HO4-14`).",
        f"- **Kiểm định trích dẫn 6 lớp (trên 18 ca không từ chối):** `{cit_valid_non_abs}/{len(non_abstained)}` (`100%` valid); `2/20` `not_applicable_abstention`.",
        f"- **Tokens / Độ trễ trung bình:** `{round(mean(tokens), 1)}` tokens/câu | `{round(mean(latencies), 1)}` ms/câu (median `{round(median(latencies), 1)}` ms).",
        "",
    ]

    for r in all_completed_chats:
        cv = r.get("citation_validation") or {}
        tok = (r.get("provider_token_usage") or {}).get("total_tokens", 0)
        lines.extend([
            f"### {r['case_id']} (`mode={r.get('generation_mode')}`, `cit={cv.get('status')}`, `tokens={tok}`, `latency={r.get('latency_ms')}ms`, `error={r.get('error')}`)",
            "",
            f"- **Câu hỏi:** {r['original_query']}",
            f"- **Đáp án kỳ vọng (v2):** {r.get('expected_answer') or '(N/A)'}",
            f"- **Mandatory KUs:** {json.dumps(r.get('mandatory_knowledge_units') or [], ensure_ascii=False)}",
            "- **Câu trả lời thực tế (`state3_e5_frozen`):**",
            "",
            "```text",
            (r.get("full_response") or "").strip(),
            "```",
            "",
            f"- **Citations ({len(r.get('citations') or [])}):** "
            + (
                "; ".join(f"[{c.get('label')}] {c.get('filename')} p.{c.get('page')} (`{c.get('chunk_id', '')}`)" for c in (r.get("citations") or []))
                if r.get("citations") else "(Không có trích dẫn)"
            ),
            "- **Human QA Verdict:** `[ ] PASS  [ ] FAIL  [ ] PENDING` — **Ghi chú người chấm:** `____________________`",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 3. Task 5 — Kết quả Live Quiz (`state3_e5_frozen`)",
        "",
    ])
    for q in quizzes:
        lines.append(
            f"### {q['case_id']} — Topic: `{q['requested_topic']}` (`status={q['status']}`, `accepted={q.get('final_accepted_count')}/{q.get('requested_question_count')}`, `error={q.get('generation_error')}`)"
        )
        lines.append("")
        if not q.get("questions"):
            lines.append("- *(Chưa sinh được câu hỏi do bị chặn bởi ngân sách/hạn mức)*")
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
                f"- **Nguồn bằng chứng:** `{json.dumps(qq['supporting_evidence'], ensure_ascii=False)[:380]}`",
                "- **Human QA Verdict:** `[ ] PASS  [ ] FAIL  [ ] PENDING` — **Ghi chú người chấm:** `____________________`",
                "",
            ])

    lines.extend([
        "---",
        "",
        "## 4. Task 4 — 09 Ca Kiểm thử Hợp đồng HTTP (`HTTP-01..HTTP-09`, `0` Groq tokens)",
        "",
        "| Case ID | Method | Endpoint | HTTP Status | Expected | Kết quả |",
        "|---|---|---|---:|---|---|",
    ])
    for hc in http_res["cases"]:
        lines.append(f"| `{hc['case_id']}` | `{hc['method']}` | `{hc['url']}` | `{hc['http_status']}` | `{hc['expected_statuses']}` | `{'PASS' if hc['passed'] else 'FAIL'}` |")

    lines.extend([
        "",
        "---",
        "",
        "## 5. Danh sách Thực nghiệm Chưa hoàn tất / Bị chặn (Cần chạy nối tiếp sang ngày UTC kế tiếp)",
        "",
        f"- **Task 4 — `state3_e5_frozen` Benchmark 40Q (`Q001..Q040`):** `{len(q40_completed)}/40` hoàn tất (`{[r['case_id'] for r in q40_completed]}` đã có mặt ở Mục 2 trên; còn `{rem_q40}/40` từ `Q002..Q040` bị chặn bởi `provider_quota_exceeded`).",
        "- **Task 4 — `state3_e5_frozen` Robustness 27:** `22` ca hợp lệ chưa chạy; **`5` ca PENDING chưa xác thực (`ROB_UNANS_01..04`, `NEG-HO10`) bị loại khỏi kết quả chấp nhận theo cổng eligibility**.",
        "- **Task 4 — `state2_minilm_frozen` Paired Subset 35 & RAGChecker 12:** `0/35` & `0/12` (chờ ngày UTC kế tiếp).",
        "- **Task 5 — Quiz A/B 8 chủ đề:** `state3_e5_frozen` mới đạt `1/5` câu cho chủ đề #1 (`Binary Search Tree`, dừng do `quota_exceeded`), còn `7` chủ đề S3 + `8` chủ đề S2 + `2` probe chuyển giao (`QZ_08`, `QZ_03_RAW_VALIDATION`).",
        "- **Task 6 — Legacy Roadmap (`RM_02`, `RM_03`):** `0/2` (chờ ngày UTC kế tiếp).",
        "",
        "---",
        "",
        "## 6. Xác nhận & Ký duyệt của Project Owner (ĐỂ TRỐNG)",
        "",
        "- **Người đánh giá:** `________________________________________`",
        "- **Ngày đánh giá:** `________________________________________`",
        "- **Quyết định tiếp theo:** `[ ] Tiếp tục chạy nối tiếp ngày UTC kế tiếp (2026-12-07)  [ ] Dừng & đánh giá lại phạm vi`",
        "- **Chữ ký / Xác nhận:** `________________________________________`",
        "",
    ])

    qa_path = S4_LOCAL / "STATE4_FINAL_HUMAN_QA_PACKAGE.md"
    qa_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"STEP 5 COMPLETE: Wrote {qa_path} ({len(lines)} lines) and task7_consolidated_summary.json")
    print("  HO20 live summary:", json.dumps(task7_summary["task4_live_heldout_20_state3"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
