"""Generate Final Consolidated Figures 07 to 12 directly from verified repository artifacts and official reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from style_final import (
    PALETTE,
    STATUS_COLORS,
    add_figure_header_footer,
    clean_ax,
    save_final_figure,
)


def _read_csv(root: Path, rel: str) -> list[dict[str, str]]:
    with (root / rel).open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(root: Path, rel: str) -> Any:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def generate_fig07(root: Path) -> dict[str, Any]:
    """Figure 07 — Study Topics & Learning Roadmap."""
    gt_v2 = _read_json(root, "evaluation/state7/ground_truth/ground_truth_manifest.json")
    c_bef = gt_v2["counts_before_after"]["concepts_before"]
    c_aft = gt_v2["counts_after_signoff"]["concepts"]

    fig, axes = plt.subplots(2, 2, figsize=(18.0, 11.4))
    fig.subplots_adjust(left=0.065, right=0.975, top=0.880, bottom=0.080, wspace=0.26, hspace=0.35)

    # (a) Concept Inventory Ground Truth Evolution (State 4 vs State 7 GT v2 PO Signed-Off)
    ax = axes[0, 0]
    clean_ax(ax)
    cats_gt = ["Supported", "Mentioned-only", "Absent", "PENDING"]
    v_s4 = [c_bef["supported"], c_bef["mentioned_only"], 0, c_bef["PENDING"]]
    v_s7 = [c_aft["supported"], c_aft["mentioned_only"], c_aft["absent"], c_aft["PENDING"]]
    x = np.arange(len(cats_gt))
    w = 0.36
    b1 = ax.bar(x - w / 2, v_s4, w, label="State 4 (102 khái niệm, 16 PENDING)", color=PALETTE["orange"])
    b2 = ax.bar(x + w / 2, v_s7, w, label="State 7 GT v2 (107 khái niệm, PO Signed-Off)", color=PALETTE["blue"])
    for bars_g in (b1, b2):
        for b in bars_g:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 1.5, f"{int(h)}", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cats_gt)
    ax.set_ylabel("Số lượng khái niệm DSA")
    ax.set_title("(a) Ground Truth Concept Inventory (State 4 → State 7 v2)")
    ax.set_ylim(0, 108)
    ax.legend(loc="upper right", fontsize=8.8)

    # (b) Study Topics Precision, Recall & Exact Status Match (State 4 -> State 6.8.4)
    ax = axes[0, 1]
    clean_ax(ax)
    st_cats = ["Precision\n(G4-14 >=90%)", "Recall Any\n(G4-15 >=90%)", "Recall Strict\n(status==sup)", "Exact Status\nMatch"]
    st_s4 = [93.44, 71.25, 65.00, 85.25]
    st_684 = [92.86, 97.50, 96.25, 92.86]
    x_s = np.arange(len(st_cats))
    b1 = ax.bar(x_s - w / 2, st_s4, w, label="Baseline State 4 (57/80)", color=PALETTE["vermillion"])
    b2 = ax.bar(x_s + w / 2, st_684, w, label="Candidate State 6.8.4 (78/80, 0 FP prim_root)", color=PALETTE["green"])
    for b, v in zip(b1, st_s4):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.8)
    for b, v in zip(b2, st_684):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax.axhline(90.0, color="#009E73", linestyle="--", lw=1.3, label="Ngưỡng G4-14 & G4-15 (>= 90%)")
    ax.set_xticks(x_s)
    ax.set_xticklabels(st_cats)
    ax.set_ylabel("Tỷ lệ (%) — 0 LLM calls")
    ax.set_title("(b) Chất lượng trích xuất Study Topics (State 4 → State 6.8.4)")
    ax.set_ylim(0, 114)
    ax.legend(loc="lower right", fontsize=8.5)

    # (c) Learning Roadmap Quality Progression (AC-04 -> State 4 -> v5 -> v7 -> v9.1/v13)
    ax = axes[1, 0]
    clean_ax(ax)
    rm_stages = ["AC-04\n(4 kịch bản)", "State 4\n(RM_02/03)", "State 7 v5\n(RM_02/03)", "State 7 v7\n(RM_02/03)", "State 7 v9.1/v13\n(RM_02/03)"]
    dag_ok = [0.0, 100.0, 100.0, 100.0, 100.0]
    sem_ok = [0.0, 0.0, 0.0, 25.0, 100.0]  # v7: 1 PARTIAL + 1 FAIL -> shown clearly as annotated
    x_r = np.arange(len(rm_stages))
    b1 = ax.bar(x_r - w / 2, dag_ok, w, label="DAG cấu trúc hợp lệ (%)", color=PALETTE["sky"])
    b2 = ax.bar(x_r + w / 2, sem_ok, w, label="Semantic PASS AI-judged (%)", color=PALETTE["green"])
    sem_notes = ["0/4\n(abstained)", "0/2\n(FAIL)", "0/2\n(FAIL)", "RM02 PARTIAL\nRM03 FAIL", "2/2 PASS\n(0 unsup. quote)"]
    for b, nt in zip(b2, sem_notes):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2.5, nt, ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(x_r)
    ax.set_xticklabels(rm_stages, fontsize=8.8)
    ax.set_ylabel("Tỷ lệ đạt (%)")
    ax.set_title("(c) Tiến hóa chất lượng Learning Roadmap (Cấu trúc DAG vs Ngữ nghĩa)")
    ax.set_ylim(0, 122)
    ax.legend(loc="upper left", fontsize=8.5)

    # (d) Roadmap Structural Metrics & Cost Reduction (RM_02 Tree & RM_03 Graph)
    ax = axes[1, 1]
    clean_ax(ax)
    rm_comp = ["v5 RM_02+03\n(24 calls)", "v7 RM_02+03\n(8 calls, -67%)", "v9.1 RM_02\n(Tree PASS)", "v9.1 RM_03\n(Graph PASS)"]
    topics_n = [18, 7, 12, 6]
    edges_n = [10, 6, 21, 6]
    cits_n = [31, 12, 23, 12]
    x_c = np.arange(len(rm_comp))
    w3 = 0.25
    ax.bar(x_c - w3, topics_n, w3, label="Số chủ đề (Items)", color=PALETTE["blue"])
    ax.bar(x_c, edges_n, w3, label="Cạnh tiên quyết (DAG Edges)", color=PALETTE["orange"])
    ax.bar(x_c + w3, cits_n, w3, label="Citations xác thực", color=PALETTE["green"])
    for xi, t, e, c in zip(x_c, topics_n, edges_n, cits_n):
        ax.text(xi, max(t, e, c) + 0.8, f"{t}t / {e}e / {c}c", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(x_c)
    ax.set_xticklabels(rm_comp, fontsize=8.8)
    ax.set_ylabel("Số lượng (Topics / Edges / Citations)")
    ax.set_title("(d) Chi tiết cấu trúc DAG & Citations Roadmap (v5 → v9.1/v13)")
    ax.set_ylim(0, 38)
    ax.legend(loc="upper right", fontsize=8.5)
    ax.text(0.97, 0.72, "Chi phí Roadmap (RM_02+RM_03):\nv5: 24 calls / 36.758 tok\nv7: 8 calls (-67%) / 16.564 tok (-55%)\nv13-F Live Rehearsal: HTTP 200 (llm)",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFBEB", edgecolor="#E69F00"))

    add_figure_header_footer(
        fig,
        "HÌNH 07 — TRÍCH XUẤT CHỦ ĐỀ HỌC TẬP (STUDY TOPICS) VÀ LỘ TRÌNH ÔN TẬP (ROADMAP)",
        "Nguồn: (a) evaluation/state7/ground_truth/ground_truth_manifest.json [VERIFIED_RAW, PO HUMAN_VERIFIED]; (b)–(d) State 4, 6.8.4, 7 v5–v13 [REPORT_ONLY]",
        "Tổng kết: Ground Truth v2 khóa 107 khái niệm (0 PENDING); Study Topics đạt G4-14 (92,86%) & G4-15 (97,50%) với 0 LLM calls; Roadmap phục hồi từ 0/4 (AC-04) & 0/2 (S4) lên 2/2 AI-judged PASS ở v9.1/v13.",
    )
    return save_final_figure(fig, root, "fig07_study_topics_learning_roadmap")


def generate_fig08(root: Path) -> dict[str, Any]:
    """Figure 08 — Conversational RAG & Context Awareness (State 8.2 — 100% VERIFIED_RAW)."""
    r_base = _read_json(root, "evaluation/conversational/results_baseline.json")["summary"]
    r_s82 = _read_json(root, "evaluation/conversational/results_state82.json")["summary"]
    r_nocs = _read_json(root, "evaluation/conversational/results_no_context_selection.json")["summary"]
    r_norw = _read_json(root, "evaluation/conversational/results_no_contextual_rewriting.json")["summary"]
    r_noad = _read_json(root, "evaluation/conversational/results_no_adaptive_retrieval.json")["summary"]
    r_live = _read_json(root, "evaluation/conversational/results_live_groq.json")["summary"]

    fig, axes = plt.subplots(2, 2, figsize=(18.5, 11.6))
    fig.subplots_adjust(left=0.065, right=0.975, top=0.880, bottom=0.080, wspace=0.25, hspace=0.36)

    # (a) Baseline vs State 8.2 Full (8 key quality metrics)
    ax = axes[0, 0]
    clean_ax(ax)
    m_keys = [
        ("followup_resolution_accuracy_pct", "Follow-up\nResolution"),
        ("topic_switch_accuracy_pct", "Topic\nSwitch"),
        ("intent_preservation_pct", "Intent\nPreserv."),
        ("evidence_hit_rate_pct", "Evidence\nHit Rate"),
        ("citation_validity_pct", "Citation\nValidity"),
        ("appropriate_abstention_clarification_pct", "Abstention\n& Clarif."),
        ("evidence_safety_pass_rate_pct", "Ev. Safety\n(Gate)"),
        ("overall_turn_pass_rate_pct", "Overall\nTurn Pass"),
    ]
    vb = [float(r_base[k]) for k, _ in m_keys]
    vs = [float(r_s82[k]) for k, _ in m_keys]
    x = np.arange(len(m_keys))
    w = 0.36
    ax.bar(x - w / 2, vb, w, label="Baseline (b5727b87)", color=PALETTE["orange"])
    b2 = ax.bar(x + w / 2, vs, w, label="State 8.2 Full (Post-P0)", color=PALETTE["green"])
    for b, v in zip(b2, vs):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in m_keys], fontsize=8.3)
    ax.set_ylabel("Tỷ lệ đạt (%) — 32 kịch bản / 112 lượt")
    ax.set_title("(a) So sánh Apples-to-Apples: Baseline vs State 8.2 (Offline)")
    ax.set_ylim(0, 116)
    ax.legend(loc="lower right", fontsize=8.5)

    # (b) 3-Component Ablation Study
    ax = axes[0, 1]
    clean_ax(ax)
    ab_metrics = [
        ("followup_resolution_accuracy_pct", "Follow-up\nAcc (%)"),
        ("evidence_hit_rate_pct", "Evidence\nHit (%)"),
        ("appropriate_abstention_clarification_pct", "Abstention /\nClarif (%)"),
        ("overall_turn_pass_rate_pct", "Overall Turn\nPass (%)"),
    ]
    configs = [
        ("State 8.2 Full", r_s82, PALETTE["green"]),
        ("No Context Sel.", r_nocs, PALETTE["sky"]),
        ("No Rewrite", r_norw, PALETTE["vermillion"]),
        ("No Adaptive Ret.", r_noad, PALETTE["purple"]),
    ]
    x_a = np.arange(len(ab_metrics))
    w4 = 0.2
    for i, (clab, rdict, col) in enumerate(configs):
        vals = [float(rdict[k]) for k, _ in ab_metrics]
        bars = ax.bar(x_a + (i - 1.5) * w4, vals, w4, label=clab, color=col)
        if i in (0, 2):
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax.set_xticks(x_a)
    ax.set_xticklabels([lbl for _, lbl in ab_metrics], fontsize=8.8)
    ax.set_ylabel("Tỷ lệ (%)")
    ax.set_title("(b) Ablation 3 thành phần (Contextual Rewriting tạo bước nhảy +92pp)")
    ax.set_ylim(0, 116)
    ax.legend(loc="lower right", ncol=2, fontsize=8.2)

    # (c) Adaptive Retrieval Efficiency & Selective History Token Savings
    ax = axes[1, 0]
    clean_ax(ax)
    eff_labs = ["Baseline\n(b5727b87)", "State 8.2\nFull", "No Context\nSelection", "No Rewrite", "No Adaptive\nRetrieval"]
    ret_calls = [r_base["total_retrieval_calls"], r_s82["total_retrieval_calls"], r_nocs["total_retrieval_calls"], r_norw["total_retrieval_calls"], r_noad["total_retrieval_calls"]]
    zero_ret = [r_base["zero_retrieval_rate_pct"], r_s82["zero_retrieval_rate_pct"], r_nocs["zero_retrieval_rate_pct"], r_norw["zero_retrieval_rate_pct"], r_noad["zero_retrieval_rate_pct"]]
    reuse_pct = [r_base["evidence_reuse_rate_pct"], r_s82["evidence_reuse_rate_pct"], r_nocs["evidence_reuse_rate_pct"], r_norw["evidence_reuse_rate_pct"], r_noad["evidence_reuse_rate_pct"]]
    x_e = np.arange(len(eff_labs))
    bars = ax.bar(x_e, ret_calls, 0.45, color=[PALETTE["orange"], PALETTE["green"], PALETTE["sky"], PALETTE["vermillion"], PALETTE["purple"]], label="Tổng số Retrieval Calls (112 lượt)")
    for b, v in zip(bars, ret_calls):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.5, f"{int(v)}", ha="center", va="bottom", fontsize=9.2, fontweight="bold")
    ax2 = ax.twinx()
    ax2.plot(x_e, zero_ret, "D-", color="#111827", lw=2.0, ms=6.5, label="Zero-Retrieval Turns (%)")
    ax2.plot(x_e, reuse_pct, "o--", color=PALETTE["blue"], lw=1.8, ms=6.0, label="Evidence Reuse Turns (%)")
    ax2.set_ylabel("Tỷ lệ lượt tiết kiệm truy xuất (%)", fontsize=10.5, fontweight="bold")
    ax2.set_ylim(0, 32)
    ax2.grid(False)
    ax.set_xticks(x_e)
    ax.set_xticklabels(eff_labs, fontsize=8.6)
    ax.set_ylabel("Tổng lượt gọi Retrieval")
    ax.set_title("(c) Hiệu quả Adaptive Retrieval (-18,9% calls) & Selective History")
    ax.set_ylim(0, 198)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.0)
    ax.text(0.02, 0.94, "Selective History (<=320 tok):\nTiết kiệm -8.226 tokens so với No Selection\n(227.888 vs 236.114 tok / 32 hội thoại)",
            transform=ax.transAxes, ha="left", va="top", fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor="#009E73"))

    # (d) Live Groq Representative Benchmark (6 scenarios / 18 turns) & Post-P0 E2E
    ax = axes[1, 1]
    clean_ax(ax)
    live_modes = ["LLM Mode", "Extractive", "Conversational", "Clarification", "Abstained\n(Inj.+Del.)", "Evidence\nReused (0ms)"]
    live_cnts = [
        r_live["llm_mode_turns"],
        r_live["extractive_fallback_turns"],
        r_live["conversational_turns"],
        r_live["clarification_turns"],
        r_live["abstained_turns"],
        r_live["evidence_reused_turns"],
    ]
    live_cols = [PALETTE["blue"], PALETTE["orange"], PALETTE["sky"], PALETTE["purple"], PALETTE["vermillion"], PALETTE["green"]]
    bars = ax.bar(live_modes, live_cnts, color=live_cols, width=0.55, edgecolor="#333333", linewidth=0.7)
    for b, v in zip(bars, live_cnts):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.35, f"{int(v)}", ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_ylabel("Số lượt hội thoại (Live Groq, n = 18 lượt)")
    ax.set_title("(d) Đánh giá Live Groq đại diện (18/18 = 100% PASS, 0 lỗi 429)")
    ax.set_ylim(0, 16.5)
    ax.text(0.97, 0.94,
            f"Live Groq (6 kịch bản / 18 lượt):\n• Turn Pass Rate: {r_live['passed_turns']}/{r_live['total_turns']} (100,0%)\n• Citation Validity: {r_live['citation_validity_pct']:.1f}%\n• Rate-limit / Timeout: {r_live['rate_limit_or_timeout_turns']}\n• Post-P0 Docker Chrome E2E: 7/7 PASS\n  (P0.1 reuse guard + P0.2 scope_revision)",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.6,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#F0F9FF", edgecolor="#0072B2"))

    add_figure_header_footer(
        fig,
        "HÌNH 08 — CONVERSATIONAL RAG, NHẬN THỨC NGỮ CẢNH VÀ TRUY XUẤT THÍCH ỨNG (STATE 8.2)",
        "Nguồn: 100% VERIFIED_RAW từ evaluation/conversational/results_{baseline,state82,no_*,live_groq}.json | human_verified=false",
        "Lưu ý minh bạch: Evidence Safety gate gốc = 93,75% (15/16 do mock LLM cắt 420 ký tự ở S02-T1), diagnostic toàn đoạn truy xuất = 100% (16/16); tổng token tăng +38,2% vì giảm abstention (+29,5pp lượt trả lời).",
    )
    return save_final_figure(fig, root, "fig08_conversational_rag_context_awareness")


def generate_fig09(root: Path) -> dict[str, Any]:
    """Figure 09 — Robustness, Safety & Reliability."""
    rob_ctrl = {r["category"]: r for r in _read_csv(root, "evaluation/tables/table_08_robustness_and_study.csv")}
    rob_live = {r["category"]: r for r in _read_csv(root, "evaluation/results/robustness/live_http/robustness_summary_live.csv")}
    err_tax = _read_csv(root, "evaluation/results/error_analysis/failure_taxonomy_summary.csv")

    fig, axes = plt.subplots(2, 2, figsize=(18.5, 11.4))
    fig.subplots_adjust(left=0.075, right=0.975, top=0.880, bottom=0.080, wspace=0.28, hspace=0.36)

    # (a) Robustness 6 Categories: Stage 04 Controlled vs AC-04 Live HTTP
    ax = axes[0, 0]
    clean_ax(ax)
    cats = ["out_of_domain", "unanswerable_in_corpus", "prompt_injection", "distractor_context", "semantic_paraphrase", "typo_noisy"]
    clabs = ["Ngoài lĩnh vực\n(OOD, n=4)", "Không thể\ntrả lời (n=4)", "Prompt\nInjection (n=3)", "Ngữ cảnh\nnhiễu (n=3)", "Diễn giải lại\n(Para, n=3)", "Lỗi gõ /\nKhông dấu (n=3)"]
    v_c = [float(rob_ctrl[c]["correct_handling_rate"]) * 100 for c in cats]
    v_l = [float(rob_live[c]["correct_handling_rate"]) * 100 for c in cats]
    x = np.arange(len(cats))
    w = 0.36
    b1 = ax.bar(x - w / 2, v_c, w, label="Stage 04 Controlled Agent", color=PALETTE["blue"])
    b2 = ax.bar(x + w / 2, v_l, w, label="AC-04 Live HTTP (Pre-State 2)", color=PALETTE["vermillion"])
    for b, v in zip(b1, v_c):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(clabs, fontsize=8.3)
    ax.set_ylabel("Tỷ lệ xử lý đúng (%)")
    ax.set_title("(a) Robustness trên 6 nhóm kịch bản biên (Stage 04 vs AC-04)")
    ax.set_ylim(0, 118)
    ax.legend(loc="upper right", fontsize=8.5)

    # (b) Final Safety, Security & Fail-Closed Gates
    ax = axes[0, 1]
    clean_ax(ax)
    s_labs = ["G4-11 Neg.\nControls\n(4/4 Live)", "G4-16 HTTP\nEdge Cases\n(9/9 PO)", "S8.2 Ev.\nSafety Gate\n(15/16)", "S8.2 Ev.\nSafety Diag\n(16/16)", "S8.4 Quiz\nAbstain 0-LLM\n(2/2)", "Cross-Acct\n403/404\nIsolation"]
    s_vals = [100.0, 100.0, 93.75, 100.0, 100.0, 100.0]
    s_cols = [PALETTE["green"], PALETTE["green"], PALETTE["sky"], PALETTE["green"], PALETTE["green"], PALETTE["blue"]]
    bars = ax.bar(s_labs, s_vals, color=s_cols, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, v in zip(bars, s_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.set_ylabel("Tỷ lệ đạt kiểm định an toàn (%)")
    ax.set_title("(b) Kiểm định An toàn, Cô lập Workspace & Fail-Closed")
    ax.set_ylim(0, 116)

    # (c) Provider Resilience, Rate-Limit (429) & Retry Behavior Across Milestones
    ax = axes[1, 0]
    clean_ax(ax)
    rel_stages = ["AC-04 Quiz\n(Pre-Budget)", "State 4 Quiz\n(No Pacing)", "State 7 v12\n(Bounded Retry)", "State 8.2 Live\n(ProviderBudget)", "State 8.4 Live\n(ProviderBudget)"]
    err_rates = [50.0, 25.0, 11.1, 0.0, 0.0]
    notes_r = ["6 lỗi 429\n(4/8 lỗi)", "2/8 chủ đề\nerr=provider", "1 conn err →\nRetry PASS;\n0 cross-key", "0 lỗi 429\n(18/18 turns)", "0 retries\n0 lỗi 429\n(30/30 Qs)"]
    cols_r = [PALETTE["vermillion"], PALETTE["orange"], PALETTE["sky"], PALETTE["green"], PALETTE["green"]]
    bars = ax.bar(rel_stages, err_rates, color=cols_r, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, v, nt in zip(bars, err_rates, notes_r):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.1f}%\n{nt}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.set_ylabel("Tỷ lệ lỗi Provider / 429 (%)")
    ax.set_title("(c) Tiến hóa độ ổn định Provider & Cơ chế Fail-Closed")
    ax.set_ylim(0, 68)

    # (d) Error Taxonomy (Stage 04 Verified Raw)
    ax = axes[1, 1]
    clean_ax(ax)
    err_sorted = sorted(err_tax, key=lambda r: int(r["occurrence_count"]))
    elabs = [r["failure_category"].replace("_", " ") for r in err_sorted]
    ecnts = [int(r["occurrence_count"]) for r in err_sorted]
    bars = ax.barh(elabs, ecnts, color=PALETTE["vermillion"], height=0.6, edgecolor="#333333", linewidth=0.6)
    for b, v in zip(bars, ecnts):
        ax.text(v + 0.15, b.get_y() + b.get_height() / 2, f"{v}", ha="left", va="center", fontsize=9.2, fontweight="bold")
    ax.set_xlabel("Số lần xuất hiện (Stage 04 Error Analysis)")
    ax.set_title("(d) Phân loại lỗi thực nghiệm (Error Taxonomy — VERIFIED_RAW)")
    ax.set_xlim(0, max(ecnts) + 2.2)

    add_figure_header_footer(
        fig,
        "HÌNH 09 — ĐỘ VỮNG CHẮC (ROBUSTNESS), AN TOÀN VÀ ĐỘ ỔN ĐỊNH HỆ THỐNG",
        "Nguồn: (a),(d) Stage 04/AC-04 [VERIFIED_RAW]; (b)–(c) G4-11/G4-16/v12/State 8.2/8.4 [VERIFIED_RAW + REPORT_ONLY]",
        "Kết luận: Cơ chế ProviderBudget + Bounded Retry + Zero Cross-Key Rotation loại bỏ hoàn toàn lỗi 429 ngoài ý muốn ở State 8.2/8.4 và giữ vững fail-closed 100% trên Negative Controls (4/4) & HTTP Edge Cases (9/9).",
    )
    return save_final_figure(fig, root, "fig09_robustness_safety_reliability")


def generate_fig10(root: Path) -> dict[str, Any]:
    """Figure 10 — End-to-End Performance & Token Efficiency."""
    http_lat = _read_csv(root, "evaluation/results/http_e2e/http_latency_summary.csv")
    q_rep = _read_json(root, "evaluation/state8_quiz/results/comparison_state84_live_representative.json")["summaries"]
    q_post = _read_json(root, "evaluation/state8_quiz/results/comparison_state84_live_postfix.json")["summaries"]["topic_based"]

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.0))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.885, bottom=0.075, wspace=0.26, hspace=0.38)

    # (a) AC-04 HTTP E2E Latency Breakdown (Retrieval vs LLM vs HTTP Overhead)
    ax = axes[0, 0]
    clean_ax(ax)
    grps = [r["experiment_group"] for r in http_lat]
    glabs = ["Chat\nPool10", "Chat\nPool30", "Direct\nNO_RAG", "Robust.\n20q", "Quiz\n8 Topics", "Roadmap\n4 Scen."]
    ret_m = np.array([float(r["retrieval_mean_ms"]) for r in http_lat]) / 1000.0
    llm_m = np.array([float(r["llm_generation_mean_ms"]) for r in http_lat]) / 1000.0
    ovh_m = np.array([float(r["http_overhead_mean_ms"]) for r in http_lat]) / 1000.0
    x = np.arange(len(grps))
    ax.bar(x, ret_m, 0.55, label="Retrieval (s)", color=PALETTE["blue"])
    ax.bar(x, llm_m, 0.55, bottom=ret_m, label="LLM Generation (s)", color=PALETTE["orange"])
    ax.bar(x, ovh_m, 0.55, bottom=ret_m + llm_m, label="HTTP Overhead (s)", color=PALETTE["gray"])
    ax.set_xticks(x)
    ax.set_xticklabels(glabs, fontsize=8.5)
    ax.set_ylabel("Thời gian trung bình (giây)")
    ax.set_title("(a) Phân rã độ trễ HTTP E2E (AC-04, VERIFIED_RAW)")
    ax.set_ylim(0, 12.2)
    ax.legend(loc="upper left", fontsize=8.3)

    # (b) Cumulative Live Groq Token Consumption by Milestone (Reported Tokens)
    ax = axes[0, 1]
    clean_ax(ax)
    m_stages = ["AC-04\n(90 calls)", "State 4\n(292 calls)", "S7 v5\n(97 calls)", "S7 v6+v7\n(76 calls)", "S7 v9+v11\n(99 RPD)", "S7 v13\n(110+ calls)"]
    rep_toks = [117.1, 564.6, 186.2, 148.0, 186.8, 204.6]
    cols_m = [PALETTE["gray"], PALETTE["orange"], PALETTE["sky"], PALETTE["blue"], PALETTE["purple"], PALETTE["green"]]
    bars = ax.bar(m_stages, rep_toks, color=cols_m, width=0.55, edgecolor="#333333", linewidth=0.7)
    for b, v in zip(bars, rep_toks):
        ax.text(b.get_x() + b.get_width() / 2, v + 12, f"{v:.1f}k", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax.set_ylabel("Reported Tokens (nghìn tokens)")
    ax.set_title("(b) Lịch sử tiêu thụ Token Live Groq (Reported Tokens)")
    ax.set_ylim(0, 650)

    # (c) Research Objective R4-01: Tokens per Verified Quiz Question
    ax = axes[0, 2]
    clean_ax(ax)
    r4_labs = ["S4 S2\n(LLM-only)", "S4 S3\n(-12,8%\nNOT MET)", "S7 v8.1\n(Matched\nQZ01-06)", "S7 v13\n(-42,9%\nR4-01 MET)", "S8.4 Doc\n(Live n=3)", "S8.4 Topic\nPost-Fix\n(-60,0%)"]
    r4_vals = [5994.6, 5230.3, 4887.5, 2788.5, q_rep["document_grounded"]["tokens_per_valid_question"], q_post["tokens_per_valid_question"]]
    r4_cols = [PALETTE["gray"], PALETTE["vermillion"], PALETTE["orange"], PALETTE["blue"], PALETTE["sky"], PALETTE["green"]]
    bars = ax.bar(r4_labs, r4_vals, color=r4_cols, width=0.55, edgecolor="#333333", linewidth=0.7)
    for b, v in zip(bars, r4_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 120, f"{v:,.0f}", ha="center", va="bottom", fontsize=8.6, fontweight="bold")
    ax.set_ylabel("Tokens / Câu hỏi đạt kiểm định")
    ax.set_title("(c) Mục tiêu nghiên cứu R4-01 & Tiến hóa Token/Quiz")
    ax.set_ylim(0, 6900)

    # (d) State 6.6 AI Code Tutor Token Budget Optimization (6 Paired Fixtures, Cap=3,800)
    ax = axes[1, 0]
    clean_ax(ax)
    t_fix = ["0L QA", "5L Py\nExplain", "5L Py\nDebug", "31L C++\nDebug", "59L Py\nReview", "100L C++\nReview"]
    t_bef = [3382, 3441, 3636, 4172, 4975, 5084]
    t_aft = [2460, 2509, 2794, 3330, 4187, 4296]
    x_t = np.arange(len(t_fix))
    w = 0.36
    ax.bar(x_t - w / 2, t_bef, w, label="Before (comp=1.500)", color=PALETTE["vermillion"])
    ax.bar(x_t + w / 2, t_aft, w, label="After (Base -54%, mode comp)", color=PALETTE["green"])
    ax.axhline(3800, color="#111827", linestyle="--", lw=1.4, label="Trần cứng Admission (3.800 tok)")
    ax.set_xticks(x_t)
    ax.set_xticklabels(t_fix, fontsize=8.4)
    ax.set_ylabel("Estimated Admission Tokens")
    ax.set_title("(d) Tối ưu ngân sách AI Tutor (State 6.6: Admit 3/6 → 4/6)")
    ax.set_ylim(0, 5800)
    ax.legend(loc="upper left", fontsize=8.0)

    # (e) Token Budget Comparison by Feature (Prompt vs Completion)
    ax = axes[1, 1]
    clean_ax(ax)
    feat_l = ["Chat\n(S4 HO20\nTB/câu)", "Quiz Doc\n(S8.4 Live\nTB/bài)", "Quiz Topic\n(S8.4 PostFix\nTB/bài)", "Roadmap\n(S4 RM02\nTB/lộ trình)", "AI Tutor\n(v12 Live\nTB/lượt)"]
    p_tok = [1427, q_rep["document_grounded"]["total_prompt_tokens"] / 3, q_post["total_prompt_tokens"] / 3, 13463, 848]
    c_tok = [467, q_rep["document_grounded"]["total_completion_tokens"] / 3, q_post["total_completion_tokens"] / 3, 5449, 455]
    x_f = np.arange(len(feat_l))
    ax.bar(x_f, p_tok, 0.5, label="Prompt Tokens", color=PALETTE["blue"])
    ax.bar(x_f, c_tok, 0.5, bottom=p_tok, label="Completion Tokens", color=PALETTE["orange"])
    for xi, pt, ct in zip(x_f, p_tok, c_tok):
        ax.text(xi, pt + ct + 350, f"{pt+ct:,.0f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.set_xticks(x_f)
    ax.set_xticklabels(feat_l, fontsize=8.4)
    ax.set_ylabel("Tokens trung bình / yêu cầu (Reported)")
    ax.set_title("(e) Cấu trúc Prompt vs Completion Tokens theo chức năng")
    ax.set_ylim(0, 21800)
    ax.legend(loc="upper left", fontsize=8.5)

    # (f) State 8.4 Live Quiz: Provider Calls & Mean Latency
    ax = axes[1, 2]
    clean_ax(ax)
    ql_labs = ["Doc-Grounded\n(b71f301)", "Topic Pre-Fix\n(b71f301)", "Topic Post-Fix\n(State 8.4)"]
    ql_calls = [q_rep["document_grounded"]["avg_provider_calls"], q_rep["topic_based"]["avg_provider_calls"], q_post["avg_provider_calls"]]
    ql_lat = [q_rep["document_grounded"]["avg_latency_ms"] / 1000.0, q_rep["topic_based"]["avg_latency_ms"] / 1000.0, q_post["avg_latency_ms"] / 1000.0]
    x_q = np.arange(len(ql_labs))
    w = 0.35
    b1 = ax.bar(x_q - w / 2, ql_calls, w, label="Provider Calls / Quiz", color=PALETTE["blue"])
    ax2 = ax.twinx()
    b2 = ax2.bar(x_q + w / 2, ql_lat, w, label="Avg Latency / Quiz (s)", color=PALETTE["green"], alpha=0.88)
    for b, v in zip(b1, ql_calls):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.2f}", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=PALETTE["blue"])
    for b, v in zip(b2, ql_lat):
        ax2.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}s", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#065F46")
    ax.set_xticks(x_q)
    ax.set_xticklabels(ql_labs)
    ax.set_ylabel("Provider Calls / Quiz", color=PALETTE["blue"], fontweight="bold")
    ax2.set_ylabel("Độ trễ trung bình (giây)", color="#065F46", fontweight="bold")
    ax.set_ylim(0, 6.8)
    ax2.set_ylim(0, 76)
    ax2.grid(False)
    ax.set_title("(f) Hiệu suất Live Quiz: Calls (-62,5%) & Độ trễ (-64,1%)")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.3)

    add_figure_header_footer(
        fig,
        "HÌNH 10 — HIỆU NĂNG END-TO-END VÀ HIỆU QUẢ SỬ DỤNG TOKEN (R4-01 & BUDGET)",
        "Nguồn: (a),(c-S8.4),(f) VERIFIED_RAW; (b),(c-S4/S7),(d),(e) REPORT_ONLY | Tách bạch tuyệt đối Estimated/Reserved vs Reported Tokens",
        "Đột phá hiệu suất: R4-01 đạt mức giảm -42,9% tokens/câu ở v13 (vượt mục tiêu >=30%); State 8.4 Topic-Based tiếp tục giảm còn 589 tokens/câu (-60,0%) và 2,00 provider calls/bài (-62,5%).",
    )
    return save_final_figure(fig, root, "fig10_e2e_performance_token_efficiency")


def generate_fig11(root: Path) -> dict[str, Any]:
    """Figure 11 — Ablation, Statistics & Research Validation."""
    t06 = [r for r in _read_csv(root, "evaluation/tables/table_06_ablation_and_stats.csv") if r["metric"] == "ndcg_at_k" and r["k"] == "5"]
    wtl = [r for r in _read_csv(root, "evaluation/results/statistics/win_tie_loss.csv") if r["metric"] == "ndcg_at_k" and r["k"] == "5"]
    sub = [r for r in _read_csv(root, "evaluation/results/statistics/subgroup_metrics.csv") if r["combo_id"] == "A4" and r["k"] == "5"]
    ann = [r for r in _read_csv(root, "evaluation/results/statistics/annotation_sensitivity.csv") if r["metric"] == "ndcg_at_k" and r["k"] == "5"]

    fig, axes = plt.subplots(2, 2, figsize=(19.0, 11.8))
    fig.subplots_adjust(left=0.095, right=0.975, top=0.880, bottom=0.075, wspace=0.28, hspace=0.36)

    # (a) Forest Plot: Paired Bootstrap 95% CI & Holm-Bonferroni Significance (nDCG@5)
    ax = axes[0, 0]
    clean_ax(ax)
    y_pos = np.arange(len(t06))
    for i, r in enumerate(t06):
        diff = float(r["abs_improvement"])
        lo = float(r["ci_95_low"])
        hi = float(r["ci_95_high"])
        sig = r["significant_holm_005"] == "True"
        col = PALETTE["green"] if (sig and diff > 0) else (PALETTE["vermillion"] if (sig and diff < 0) else PALETTE["gray"])
        ax.errorbar(diff, i, xerr=[[diff - lo], [hi - diff]], fmt="o", color=col, ecolor=col, elinewidth=2.0, capsize=4, ms=7)
        ax.text(hi + 0.012, i, f"{diff:+.3f} (p={float(r['p_value_holm']):.3f}){' *' if sig else ''}", va="center", fontsize=8.3, fontweight="bold" if sig else "normal", color=col)
    ax.axvline(0.0, color="#111827", linestyle="--", lw=1.2)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{r['comparison_id']} ({r['combo_new']} vs {r['combo_base']})" for r in t06], fontsize=8.6)
    ax.set_xlabel("Chênh lệch nDCG@5 (95% Paired Bootstrap CI, B=10.000)")
    ax.set_title("(a) Kiểm định Ablation ghép cặp & Hiệu chỉnh Holm (* p < 0,05)")
    ax.set_xlim(-0.28, 0.42)

    # (b) Win / Tie / Loss Distribution (n=40 queries, nDCG@5)
    ax = axes[0, 1]
    clean_ax(ax)
    sel_ids = ["R1_A4_vs_A3", "R2_B4_vs_B3", "H2_A3_vs_A2", "H1_A3_vs_A1", "C4_B4_vs_A4", "C1_B1_vs_A1"]
    wtl_map = {r["comparison_id"]: r for r in wtl}
    w_labs = [f"{wtl_map[c]['combo_new']} vs {wtl_map[c]['combo_base']}" for c in sel_ids if c in wtl_map]
    wins = np.array([int(wtl_map[c]["wins"]) for c in sel_ids if c in wtl_map])
    ties = np.array([int(wtl_map[c]["ties"]) for c in sel_ids if c in wtl_map])
    losses = np.array([int(wtl_map[c]["losses"]) for c in sel_ids if c in wtl_map])
    y_w = np.arange(len(w_labs))
    ax.barh(y_w, wins, 0.55, label="Win (Mới thắng)", color=PALETTE["green"])
    ax.barh(y_w, ties, 0.55, left=wins, label="Tie (Hòa)", color=PALETTE["light_gray"])
    ax.barh(y_w, losses, 0.55, left=wins + ties, label="Loss (Nền thắng)", color=PALETTE["vermillion"])
    for yi, wi, ti, li in zip(y_w, wins, ties, losses):
        ax.text(wi / 2, yi, f"{wi}W", ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
        if ti >= 4:
            ax.text(wi + ti / 2, yi, f"{ti}T", ha="center", va="center", color="#111827", fontsize=8.5, fontweight="bold")
        if li >= 4:
            ax.text(wi + ti + li / 2, yi, f"{li}L", ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
    ax.set_yticks(y_w)
    ax.set_yticklabels(w_labs, fontsize=9.2)
    ax.set_xlabel("Số lượng câu hỏi (Tổng = 40 câu Q40)")
    ax.set_title("(b) Phân tích Win / Tie / Loss theo từng câu hỏi (nDCG@5)")
    ax.set_xlim(0, 42)
    ax.legend(loc="lower right", fontsize=8.5)

    # (c) Subgroup Evaluation (A4 nDCG@5 by Language & Question Type) + Annotation Sensitivity
    ax = axes[1, 0]
    clean_ax(ax)
    sub_sel = [r for r in sub if r["subgroup_dim"] in ("language", "question_type")][:8]
    short_map = {
        "algorithm_steps": "algo_steps",
        "application_scenario": "app_scen",
        "code_interpretation": "code_interp",
        "concept_explanation": "concept_exp",
    }
    s_labs = [f"{short_map.get(r['subgroup_value'], r['subgroup_value'])}\n(n={r['group_n']})" for r in sub_sel]
    s_ndcg = [float(r["ndcg_at_k"]) for r in sub_sel]
    s_evr = [float(r["evidence_recall_at_k"]) for r in sub_sel]
    x_s = np.arange(len(s_labs))
    w = 0.36
    ax.bar(x_s - w / 2, s_ndcg, w, label="A4 nDCG@5", color=PALETTE["blue"])
    ax.bar(x_s + w / 2, s_evr, w, label="A4 Evidence Recall@5", color=PALETTE["orange"])
    ax.set_xticks(x_s)
    ax.set_xticklabels(s_labs, fontsize=8.0)
    ax.set_ylabel("Điểm số (K = 5)")
    ax.set_title("(c) Đánh giá theo nhóm con (Ngôn ngữ & Loại câu hỏi — A4)")
    ax.set_ylim(0, 1.05)
    ax.legend(loc="upper right", fontsize=8.5)
    max_shift = max(abs(float(r["abs_shift_final_minus_primary"])) for r in ann) if ann else 0.01
    ax.text(0.02, 0.94, f"Độ nhạy gán nhãn (Annotation Sensitivity):\nMax |Δ nDCG@5| (Final vs Primary) = {max_shift:.4f}\n→ Thứ hạng 8 tổ hợp ổn định tuyệt đối",
            transform=ax.transAxes, ha="left", va="top", fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFFBEB", edgecolor="#E69F00"))

    # (d) Research Questions & Objectives Summary Table
    ax = axes[1, 1]
    ax.axis("off")
    ax.set_title("(d) Tổng hợp kết quả Câu hỏi Nghiên cứu (RQ1–RQ8 & R4-01)", pad=10)
    table_data = [
        ["RQ1: Chunking", "Recursive 512/100 + E5-512 (0% trunc) tối ưu nhất", "ĐẠT"],
        ["RQ2: Hybrid+Rerank", "Rerank +0,2016 nDCG@5 (p=0,001); 40/40 parity", "ĐẠT"],
        ["RQ3: Evidence/Pack", "CER@15=77,5%; Packed CER=75,0% (C55 <=2560)", "ĐẠT"],
        ["RQ4: Perf/Pareto", "Prod P95=1,23s; Pool=30 giữ 99,8% nDCG", "ĐẠT"],
        ["RQ5: Generation", "HO20 95% PASS; Q40 20/23 (17 TPD-blocked)", "MỘT PHẦN"],
        ["RQ6: Quiz & R4-01", "v13 G4-13 32/40 & R4-01 -42,9%; S8.4 -60% tok", "ĐẠT (G4-12 FAIL)"],
        ["RQ7: Study/Roadmap", "Topics P=92,9%/R=97,5%; Roadmap 2/2 PASS", "ĐẠT"],
        ["RQ8: Conv/OCR/Code", "Conv 98,2% (-18,9% ret); OCR 0/6; Judge0 36/36", "ĐẠT"],
    ]
    tbl = ax.table(cellText=table_data, colLabels=["Câu hỏi / Mục tiêu", "Phát hiện thực nghiệm cốt lõi", "Trạng thái"],
                   loc="center", cellLoc="left", colWidths=[0.24, 0.56, 0.20])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.8)
    tbl.scale(1.0, 1.95)
    for (row, col), cell in tbl.get_celld().items():
        if row == 0:
            cell.set_facecolor("#1F2937")
            cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("#F9FAFB" if row % 2 == 0 else "#FFFFFF")
            if col == 2:
                txt = cell.get_text().get_text()
                if "MỘT PHẦN" in txt or "FAIL" in txt:
                    cell.set_facecolor("#FEF3C7")
                    cell.set_text_props(color="#92400E", fontweight="bold")
                else:
                    cell.set_facecolor("#D1FAE5")
                    cell.set_text_props(color="#065F46", fontweight="bold")
        cell.set_edgecolor("#D1D5DB")

    add_figure_header_footer(
        fig,
        "HÌNH 11 — ABLATION, KIỂM ĐỊNH THỐNG KÊ VÀ XÁC THỰC CÂU HỎI NGHIÊN CỨU",
        "Nguồn: (a)–(c) evaluation/results/statistics/ & table_06 [VERIFIED_RAW, B=10.000 Bootstrap, Holm-Bonferroni]; (d) Tổng hợp toàn dự án Stage 01–State 9",
        "Kết luận thống kê: Đóng góp của BGE Reranker (+0,2016 nDCG@5, p_holm=0,001) và ưu thế của Recursive so với Adaptive (+0,1461, p_holm=0,001) đều có ý nghĩa thống kê chặt chẽ và bền vững trước sai lệch gán nhãn.",
    )
    return save_final_figure(fig, root, "fig11_ablation_statistics_research")


def generate_fig12(root: Path) -> dict[str, Any]:
    """Figure 12 — Functional Testing & Final Acceptance (Academic GO vs Production NO-GO)."""
    acc_rows = _read_csv(root, "evaluation/final/data/acceptance_matrix.csv")

    fig, axes = plt.subplots(2, 2, figsize=(19.0, 11.6))
    fig.subplots_adjust(left=0.065, right=0.975, top=0.880, bottom=0.075, wspace=0.26, hspace=0.36)

    # (a) Automated Test Suite Growth Across Milestones (0 failures)
    ax = axes[0, 0]
    clean_ax(ax)
    t_stages = ["State 6.8", "State 7 v6", "State 7 v13", "State 8.1", "State 8.2", "State 8.3", "Final CI\n(Phase 2)"]
    be_pass = [741, 867, 889, 908, 920, 921, 912]
    fe_pass = [62, 81, 81, 82, 83, 83, 86]
    x = np.arange(len(t_stages))
    ax.plot(x, be_pass, "o-", color=PALETTE["blue"], lw=2.4, ms=7.0, label="Backend pytest PASS (0 failed)")
    for xi, v in zip(x, be_pass):
        ax.text(xi, v + 14, f"{v}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=PALETTE["blue"])
    ax2 = ax.twinx()
    ax2.plot(x, fe_pass, "s--", color=PALETTE["green"], lw=2.2, ms=6.5, label="Frontend Vitest PASS (0 failed)")
    for xi, v in zip(x, fe_pass):
        ax2.text(xi, v - 3.8, f"{v}", ha="center", va="top", fontsize=8.5, fontweight="bold", color="#065F46")
    ax.set_xticks(x)
    ax.set_xticklabels(t_stages, fontsize=8.8)
    ax.set_ylabel("Backend pytest passed", color=PALETTE["blue"], fontweight="bold")
    ax2.set_ylabel("Frontend Vitest passed", color="#065F46", fontweight="bold")
    ax.set_ylim(680, 980)
    ax2.set_ylim(54, 102)
    ax2.grid(False)
    ax.set_title("(a) Tiến hóa kiểm thử hồi quy tự động (0 failures mọi mốc)")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8.5)

    # (b) Real Infrastructure, Judge0 Live Matrix & Browser E2E Verification
    ax = axes[0, 1]
    clean_ax(ax)
    infra_cats = ["Judge0 Live\n18 Bài × 2 Lang\n(36/36)", "Wrong-Sol.\nRejected\n(19/19)", "Judge0\nVerdicts\n(5/5)", "Docker Core\nServices\n(7/7)", "Chrome E2E\nLive Routes\n(8/8)", "VM Stop/Start\nCycles\n(3/3)"]
    infra_pct = [100.0, 100.0, 100.0, 100.0, 100.0, 100.0]
    infra_cols = [PALETTE["green"], PALETTE["blue"], PALETTE["sky"], PALETTE["green"], PALETTE["blue"], PALETTE["green"]]
    bars = ax.bar(infra_cats, infra_pct, color=infra_cols, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, lbl in zip(bars, ["36/36\n(436 runs)", "19/19\nPASS", "5/5\nPASS", "7/7\nHealthy", "8/8\n0 errors", "3/3\nPASS"]):
        ax.text(b.get_x() + b.get_width() / 2, 50, lbl, ha="center", va="center", color="white", fontsize=9.2, fontweight="bold")
    ax.set_ylabel("Tỷ lệ đạt kiểm định thực tế (%)")
    ax.set_title("(b) Nghiệm thu Hạ tầng Thật, Live Judge0 (State 8.3/9) & E2E")
    ax.set_ylim(0, 114)

    # (c) Distribution of All 24 Acceptance Gates (G4-01..G4-16, R4-01, State 7-9)
    ax = axes[1, 0]
    clean_ax(ax)
    order_st = ["PASS", "PASS_WITH_CAVEAT", "PARTIAL", "FAIL", "BLOCKED"]
    st_labels = ["PASS", "PASS\n(Caveat)", "PARTIAL", "FAIL", "BLOCKED"]
    counts = [sum(1 for r in acc_rows if r["status"] == s) for s in order_st]
    cols_st = [STATUS_COLORS[s] for s in order_st]
    bars = ax.bar(st_labels, counts, color=cols_st, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, c in zip(bars, counts):
        ax.text(b.get_x() + b.get_width() / 2, c + 0.35, f"{c}/{len(acc_rows)}", ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_ylabel("Số lượng cổng nghiệm thu (Tổng = 24 cổng)")
    ax.set_title("(c) Phân bố trạng thái 24 cổng nghiệm thu (Không ẩn FAIL/BLOCKED)")
    ax.set_ylim(0, max(counts) + 3.5)
    ax.text(0.97, 0.94,
            "Chi tiết cổng chưa đạt chuẩn Production:\n• FAIL (1): G4-12 Quiz Doc-grounded 5/5 (2/8 < 6/8)\n• BLOCKED (1): G4-10 Faithfulness (3/12 Q40 thiếu TPD)\n• PARTIAL (3): G4-07 Q40 (23/40), G4-09, Tutor (5/12)",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.3,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor="#D55E00"))

    # (d) Academic Acceptance (GO) vs Production Readiness (NO-GO) Matrix
    ax = axes[1, 1]
    ax.axis("off")
    ax.set_title("(d) Phân tách Nghiệm thu Học thuật (GO) vs Production Readiness (NO-GO)", pad=10)
    mat_data = [
        ["Kiến trúc Hybrid RAG + Parity", "PASS (nDCG@5=0,713, CER=77,5%, Pack=75%)", "GO", "GO"],
        ["11 Phân hệ Full-Stack + Auth/PG16", "PASS (Docker 7/7, 912 BE + 86 FE + Chrome E2E)", "GO", "CAVEAT (In-mem)"],
        ["OCR 2-Pass & Conversational RAG", "PASS (0/6 partial OCR; Conv 98,2%, Live 18/18)", "GO", "CAVEAT (CPU/1w)"],
        ["Coding Workspace & Live Judge0", "PASS (18 bài, 36/36 Accepted, 2 MiB, 3x VM)", "GO", "CAVEAT (Local VM)"],
        ["Quiz, Roadmap & R4-01", "v13 G4-13 32/40 & R4-01 -42,9%; S8.4 15/15", "GO (Academic)", "NO-GO (G4-12 2/8)"],
        ["Groq Free-Tier Quota & Human QA", "Q024–40/ROB/G4-10/Tutor6–12 TPD; human=false", "GO (Disclosed)", "NO-GO (Blocker)"],
        ["KẾT LUẬN TỔNG THỂ", "Bảo vệ đồ án & Demo cục bộ vs Production", "GO", "NO-GO"],
    ]
    tbl = ax.table(cellText=mat_data, colLabels=["Hạng mục đánh giá", "Bằng chứng thực đo", "Học thuật", "Production"],
                   loc="center", cellLoc="left", colWidths=[0.29, 0.44, 0.13, 0.14])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.0)
    tbl.scale(1.0, 2.05)
    for (row, col), cell in tbl.get_celld().items():
        if row == 0:
            cell.set_facecolor("#1F2937")
            cell.set_text_props(color="white", fontweight="bold")
        elif row == len(mat_data):
            cell.set_facecolor("#F3F4F6")
            cell.set_text_props(fontweight="bold")
            if col == 2:
                cell.set_facecolor("#009E73")
                cell.set_text_props(color="white", fontweight="bold")
            elif col == 3:
                cell.set_facecolor("#D55E00")
                cell.set_text_props(color="white", fontweight="bold")
        else:
            cell.set_facecolor("#F9FAFB" if row % 2 == 0 else "#FFFFFF")
            if col in (2, 3):
                txt = cell.get_text().get_text()
                if txt.startswith("NO-GO"):
                    cell.set_facecolor("#FEE2E2")
                    cell.set_text_props(color="#991B1B", fontweight="bold")
                elif txt.startswith("CAVEAT"):
                    cell.set_facecolor("#FEF3C7")
                    cell.set_text_props(color="#92400E", fontweight="bold")
                elif txt.startswith("GO"):
                    cell.set_facecolor("#D1FAE5")
                    cell.set_text_props(color="#065F46", fontweight="bold")
        cell.set_edgecolor("#D1D5DB")

    add_figure_header_footer(
        fig,
        "HÌNH 12 — KIỂM THỬ CHỨC NĂNG, HẠ TẦNG THẬT VÀ NGHIỆM THU CUỐI CÙNG",
        "Nguồn: acceptance_matrix.csv (24 cổng) + FINAL_README_FACTSHEET.md + State 8.3/9 Reports | Bảo toàn nguyên trạng các mốc lịch sử & tags",
        "Phân định nghiệm thu minh bạch: HỆ THỐNG ĐẠT NGHIỆM THU HỌC THUẬT & DEMO (GO), nhưng CHƯA SẴN SÀNG PRODUCTION CÔNG CỘNG (NO-GO) do G4-12 (2/8), hạn mức free-tier Groq (TPD/RPD) và human_verified=false.",
    )
    return save_final_figure(fig, root, "fig12_functional_testing_final_acceptance")
