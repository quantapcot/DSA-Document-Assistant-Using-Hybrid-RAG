"""Generate Final Consolidated Figures 01 to 06 directly from verified repository artifacts and official reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from style_final import (
    COMBO_ORDER,
    COMBO_STYLE,
    K_POS,
    K_VALUES,
    PALETTE,
    add_figure_header_footer,
    clean_ax,
    save_final_figure,
    shared_combo_handles,
)


def _read_csv(root: Path, rel: str) -> list[dict[str, str]]:
    with (root / rel).open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(root: Path, rel: str) -> Any:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def generate_fig01(root: Path) -> dict[str, Any]:
    """Figure 01 — Corpus, Chunking, Indexing & Bilingual OCR."""
    t01 = {r["profile_id"]: r for r in _read_csv(root, "evaluation/tables/table_01_chunking_summary.csv")}
    diag = _read_json(root, "evaluation/results/chunking/chunking_diagnostics.json")
    rec = t01["recursive_512_100"]
    adp = t01["structure_adaptive"]

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 11.8))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.885, bottom=0.075, wspace=0.25, hspace=0.35)

    # (a) Chunk counts & structural breakdown
    ax = axes[0, 0]
    clean_ax(ax)
    cats = ["Recursive\n(512/100)", "Token-Aware\n(112/20, S3)", "Structure-Adaptive\n(Profile B)"]
    vals = [int(rec["total_chunks"]), 9763, int(adp["total_chunks"])]
    colors = [PALETTE["blue"], PALETTE["green"], PALETTE["vermillion"]]
    bars = ax.bar(cats, vals, color=colors, width=0.55, edgecolor="#333333", linewidth=0.7)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 320, f"{v:,}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
    ax.set_title("(a) Tổng số chunk theo chiến lược (54 tài liệu)")
    ax.set_ylabel("Số lượng chunk")
    ax.set_ylim(0, 15800)
    ax.text(
        0.03, 0.95,
        f"Profile B phân loại cấu trúc:\n• Code/Pseudocode: {int(adp['code_pseudocode_chunks']):,}\n• Công thức: {int(adp['formula_chunks']):,}\n• Bảng: {int(adp['table_chunks']):,}",
        transform=ax.transAxes, ha="left", va="top", fontsize=8.8,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFBEB", edgecolor="#E69F00", alpha=0.95),
    )

    # (b) Character length distribution (Profile A vs Profile B)
    ax = axes[0, 1]
    clean_ax(ax)
    # Extract bucket percentages from chunking_diagnostics.json
    dist_a = diag.get("recursive_512_100", {}).get("char_length_buckets_pct", {})
    dist_b = diag.get("structure_adaptive", {}).get("char_length_buckets_pct", {})
    buckets = ["lt_100", "100_250", "250_400", "400_512", "gt_512"]
    blabels = ["<100", "100–250", "250–400", "400–512", ">512"]
    va = [float(dist_a.get(b, 0.0)) for b in buckets] if dist_a else [0.0, 30.7, 16.4, 52.8, 0.0]
    vb = [float(dist_b.get(b, 0.0)) for b in buckets] if dist_b else [46.8, 35.4, 16.9, 0.7, 0.2]
    x = np.arange(len(buckets))
    w = 0.36
    b1 = ax.bar(x - w / 2, va, w, label="Profile A: Recursive (Med=421)", color=PALETTE["blue"])
    b2 = ax.bar(x + w / 2, vb, w, label="Profile B: Adaptive (Med=112)", color=PALETTE["vermillion"], hatch="//", edgecolor="white")
    for bars_g in (b1, b2):
        for bar in bars_g:
            h = bar.get_height()
            if h >= 1.0:
                ax.text(bar.get_x() + bar.get_width() / 2, h + 1.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(blabels)
    ax.set_title("(b) Phân bố độ dài ký tự chunk (Profile A vs B)")
    ax.set_ylabel("Tỷ lệ chunk (%)")
    ax.set_xlabel("Khoảng độ dài (ký tự)")
    ax.set_ylim(0, 66)
    ax.legend(loc="upper right", fontsize=8.8)

    # (c) Embedding Truncation across Chunking x Embedding
    ax = axes[0, 2]
    clean_ax(ax)
    t_labels = ["Rec 512/100\n+ MiniLM (128)", "Adaptive\n+ MiniLM (128)", "Token-Aware\n+ MiniLM (128)", "Rec 512/100\n+ E5-small (512)"]
    t_vals = [float(rec["emb_truncation_rate_pct"]), float(adp["emb_truncation_rate_pct"]), 0.0, 0.0]
    t_cols = [PALETTE["vermillion"], PALETTE["sky"], PALETTE["orange"], PALETTE["green"]]
    bars = ax.bar(t_labels, t_vals, color=t_cols, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, v, note in zip(bars, t_vals, ["2,750/6,366\n(FAIL)", "0/13,390", "0/9,763\n(S3)", "0/6,366\n(G4-03 PASS)"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.4, f"{v:.2f}%\n{note}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.axhline(10.0, color="#6B7280", linestyle="--", linewidth=1.1, label="Ngưỡng cắt cụt S3 (<=10%)")
    ax.set_title("(c) Tỷ lệ cắt cụt Embedding theo cấu hình")
    ax.set_ylabel("Tỷ lệ chunk bị cắt cụt (%)")
    ax.set_ylim(0, 56)
    ax.legend(loc="upper right", fontsize=8.8)

    # (d) Source coverage, KU retention, Overlap redundancy & Provenance
    ax = axes[1, 0]
    clean_ax(ax)
    m_labels = ["Độ phủ\nnguồn (%)", "Bảo toàn\n91/91 KU (%)", "Dư thừa\noverlap (%)", "Lỗi\nprovenance"]
    va_m = [float(rec["source_coverage_pct"]), 100.0, float(rec["overlap_redundancy_pct"]), float(rec["provenance_missing_count"])]
    vb_m = [float(adp["source_coverage_pct"]), 100.0, float(adp["overlap_redundancy_pct"]), float(adp["provenance_missing_count"])]
    x = np.arange(len(m_labels))
    b1 = ax.bar(x - w / 2, va_m, w, label="Profile A: Recursive", color=PALETTE["blue"])
    b2 = ax.bar(x + w / 2, vb_m, w, label="Profile B: Adaptive", color=PALETTE["vermillion"], hatch="//", edgecolor="white")
    for bars_g in (b1, b2):
        for bar in bars_g:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.1f}" if h > 0 else "0", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(m_labels)
    ax.set_title("(d) Độ phủ nguồn, bảo toàn KU, overlap & provenance")
    ax.set_ylabel("Giá trị (% hoặc số lỗi)")
    ax.set_ylim(0, 118)
    ax.legend(loc="upper right", fontsize=8.8)

    # (e) State 8.1 Synthetic Bilingual OCR Benchmark (CER/WER & Warm Latency)
    ax = axes[1, 1]
    clean_ax(ax)
    samples = ["AVL VI\n(PNG)", "Dijkstra EN\n(JPG)", "AVL Scan\n(PDF 150dpi)", "Hybrid\n(PDF)", "DOCX\n(Table+Img)", "Native\n(PDF)"]
    lat_ms = [12316.5, 1285.5, 2266.0, 1334.7, 1218.9, 12.0]
    bar_cols = [PALETTE["purple"], PALETTE["blue"], PALETTE["blue"], PALETTE["sky"], PALETTE["sky"], PALETTE["green"]]
    bars = ax.bar(samples, [v / 1000.0 for v in lat_ms], color=bar_cols, width=0.55)
    notes = ["Cold 12.3s\nCER 0.00%", "Warm 1.29s\nCER 0.43%", "Warm 2.27s\nCER 0.93%", "Warm 1.33s\nHybrid OCR", "Warm 1.22s\nTable-first", "0.012s\n(0 OCR)"]
    for b, v, nt in zip(bars, lat_ms, notes):
        ax.text(b.get_x() + b.get_width() / 2, v / 1000.0 + 0.3, nt, ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.set_title("(e) Benchmark OCR song ngữ EasyOCR CPU (State 8.1)")
    ax.set_ylabel("Thời gian xử lý (giây)")
    ax.set_ylim(0, 15.2)

    # (f) State 9.1 Real-World 6 DSA Slide Decks (425 pages) Before vs After
    ax = axes[1, 2]
    clean_ax(ax)
    decks = ["Intro\n(5p)", "ADT\n(73p)", "Recurs.\n(67p)", "Anal.\n(87p)", "Search\n(67p)", "Sort\n(126p)"]
    chars_before = [15, 3279, 3201, 2122, 890, 1246]
    chars_after = [15, 4516, 5405, 3143, 2079, 1418]
    x = np.arange(len(decks))
    b1 = ax.bar(x - w / 2, chars_before, w, label="State 8.1 (1-Pass: 5/6 Partial)", color=PALETTE["orange"])
    b2 = ax.bar(x + w / 2, chars_after, w, label="State 9.1 (2-Pass: 0/6 Partial)", color=PALETTE["green"])
    for b, v in zip(b2, chars_after):
        ax.text(b.get_x() + b.get_width() / 2, v + 120, f"{v:,}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(decks)
    ax.set_title("(f) Tối ưu OCR 6 bộ slide thực tế (425 trang, State 9.1)")
    ax.set_ylabel("Ký tự OCR hữu ích trích xuất")
    ax.set_ylim(0, 6600)
    ax.legend(loc="upper right", fontsize=8.5)
    ax.text(
        0.97, 0.72,
        "Tổng 6 bộ (425p): +54,2% ký tự\n(10.753 → 16.576) | Lọc 1.682 nhiễu\nẢnh bỏ qua: 510 → 0 | Partial: 5/6 → 0/6",
        transform=ax.transAxes, ha="right", va="top", fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor="#009E73", alpha=0.95),
    )

    add_figure_header_footer(
        fig,
        "HÌNH 01 — ĐÁNH GIÁ CORPUS, CHUNKING, INDEXING VÀ OCR SONG NGỮ",
        "Nguồn: 54 tài liệu DSA đóng băng (1.733 trang, 91 KU) [VERIFIED_RAW] | State 3 Token-Aware & State 8.1/9.1 OCR 6 bộ slide (425 trang) [REPORT_ONLY]",
        "Quyết định kiến trúc: Giữ Recursive 512/100 kết hợp nâng cấp Embedding E5-small (512 tok) để đạt 0,00% cắt cụt (G4-03 PASS) mà vẫn giữ trọn vẹn ngữ cảnh; State 9.1 triệt tiêu 100% cảnh báo OCR một phần.",
    )
    return save_final_figure(fig, root, "fig01_corpus_chunking_indexing")


def generate_fig02(root: Path) -> dict[str, Any]:
    """Figure 02 — Embedding & Retrieval Quality (Stage 04 8-Combo + MiniLM vs E5 + State 6.8.1 Parity)."""
    ret_rows = _read_csv(root, "evaluation/results/retrieval/retrieval_metrics_summary.csv")
    t02 = {r["combo_id"]: r for r in _read_csv(root, "evaluation/tables/table_02_retrieval_k5_k15_k60.csv")}
    by_ck = {(r["combo_id"], int(r["k"])): r for r in ret_rows}

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.2))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.855, bottom=0.075, wspace=0.25, hspace=0.36)

    # (a) Precision@K, (b) Pooled Recall@K, (c) nDCG@K
    panels_k = [
        (axes[0, 0], "precision_at_k", "(a) Precision@K (Stage 04, Q40 v1)", "Precision@K", (0, 1.05), "K=5 cao nhất: A4 = 0,7000"),
        (axes[0, 1], "pooled_recall_at_k", "(b) Pooled Recall@K (Stage 04, Q40 v1)", "Pooled Recall@K", (0, 1.05), "K=15 cao nhất: A4 = 0,6745"),
        (axes[0, 2], "ndcg_at_k", "(c) nDCG@K phân bậc (Stage 04, Q40 v1)", "nDCG@K", (0.2, 0.92), "K=5 cao nhất: A4 = 0,7053"),
    ]
    for ax, col, title, ylab, ylim, note in panels_k:
        clean_ax(ax)
        for cid in COMBO_ORDER:
            st = COMBO_STYLE[cid]
            ys = [float(by_ck[(cid, k)][col]) for k in K_VALUES]
            ax.plot(K_POS, ys, color=st["color"], ls=st["ls"], marker=st["marker"], mfc=st["mfc"], mec=st["color"], lw=2.0, ms=5.5)
        ax.set_xticks(K_POS)
        ax.set_xticklabels([str(k) for k in K_VALUES])
        ax.set_xlabel("Top-K")
        ax.set_ylabel(ylab)
        ax.set_title(title)
        ax.set_ylim(*ylim)
        ax.text(0.97, 0.94 if col != "pooled_recall_at_k" else 0.08, note, transform=ax.transAxes, ha="right",
                va="top" if col != "pooled_recall_at_k" else "bottom", fontsize=9, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFFBEB", edgecolor="#E69F00"))

    # (d) Summary MRR@5, MAP@5, F1@5, HitRate@5 across 8 combos
    ax = axes[1, 0]
    clean_ax(ax)
    metrics_d = [("mrr_at_5", "MRR@5", PALETTE["blue"]), ("map_at_5", "MAP@5", PALETTE["orange"]),
                 ("f1_at_5", "F1@5", PALETTE["green"]), ("hit_at_5", "Hit@5", PALETTE["vermillion"])]
    x = np.arange(len(COMBO_ORDER))
    w = 0.2
    for i, (mcol, mlab, mcolr) in enumerate(metrics_d):
        vals = [float(t02[c][mcol]) for c in COMBO_ORDER]
        ax.bar(x + (i - 1.5) * w, vals, w, label=mlab, color=mcolr)
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Giá trị chỉ số (K = 5)")
    ax.set_title("(d) MRR@5, MAP@5, F1@5 & Hit@5 (Judged@60 = 1,000)")
    ax.set_ylim(0, 1.15)
    ax.legend(loc="upper right", ncol=2, fontsize=8.5)

    # (e) MiniLM vs Multilingual E5 on Q40 v3 & HO20 v2 (State 4 PO-Confirmed Judgments)
    ax = axes[1, 1]
    clean_ax(ax)
    cats_e = ["Dense\nQ40 v3", "Dense\nHO20 v2", "Rerank\nQ40 v3", "Rerank\nHO20 v2", "Rec@15\nQ40 v3", "Rec@15\nHO20 v2"]
    v_ml = [0.4285, 0.5226, 0.7150, 0.7160, 0.6948, 0.8032]
    v_e5 = [0.5814, 0.6048, 0.7129, 0.7111, 0.7657, 0.8711]
    x = np.arange(len(cats_e))
    w = 0.36
    b1 = ax.bar(x - w / 2, v_ml, w, label="State 2: MiniLM-L12 (128 tok)", color=PALETTE["orange"])
    b2 = ax.bar(x + w / 2, v_e5, w, label="State 3/4: E5-small (512 tok)", color=PALETTE["blue"])
    for b, v in zip(b1, v_ml):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.3f}", ha="center", va="bottom", fontsize=7.8)
    for b, v in zip(b2, v_e5):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.3f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax.axhline(0.70, color="#009E73", linestyle="--", linewidth=1.2, label="Ngưỡng G4-04 nDCG@5 >= 0,70")
    ax.set_xticks(x)
    ax.set_xticklabels(cats_e, fontsize=8.8)
    ax.set_ylabel("Điểm số (Nhãn xác nhận 2.219 cặp)")
    ax.set_title("(e) So sánh MiniLM vs E5-small trên Q40 v3 & HO20 v2")
    ax.set_ylim(0, 1.05)
    ax.legend(loc="upper left", fontsize=8.2)

    # (f) State 6.8.1 Runtime Retrieval Parity Audit (Q40 v3)
    ax = axes[1, 2]
    clean_ax(ax)
    p_metrics = ["Graded\nnDCG@5", "MRR@15\n(g>=2)", "Recall@15\n(g>=2)", "CER@15\n(G4-05)", "Top-15 Exact\nOrder Parity"]
    v_frozen = [0.7129, 0.9279, 0.7657, 0.7750, 1.0000]
    v_unalign = [0.7074, 0.9271, 0.7548, 0.7000, 12.25 / 15.0]
    v_aligned = [0.7129, 0.9279, 0.7657, 0.7750, 1.0000]
    x = np.arange(len(p_metrics))
    w = 0.26
    ax.bar(x - w, v_frozen, w, label="Frozen S4 (pre_rrf=60)", color=PALETTE["gray"])
    ax.bar(x, v_unalign, w, label="Runtime trước sửa (pool=20)", color=PALETTE["vermillion"])
    b3 = ax.bar(x + w, v_aligned, w, label="Runtime sau sửa S6.8.1 (pre_rrf=60)", color=PALETTE["green"])
    for b, v in zip(b3, v_aligned):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.3f}" if v < 1 else "40/40", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(p_metrics, fontsize=8.8)
    ax.set_ylabel("Điểm số / Tỷ lệ tương đương")
    ax.set_title("(f) Đối chiếu Retrieval Parity Runtime vs Frozen (State 6.8.1)")
    ax.set_ylim(0, 1.15)
    ax.legend(loc="lower right", fontsize=8.2)

    fig.legend(handles=shared_combo_handles(), loc="upper center", bbox_to_anchor=(0.5, 0.922), ncol=4, fontsize=9.5)
    add_figure_header_footer(
        fig,
        "HÌNH 02 — CHẤT LƯỢNG EMBEDDING VÀ TRUY XUẤT (RETRIEVAL QUALITY & PARITY)",
        "Lưu ý giao thức: (a)–(d) Q40 v1 nhãn Stage 03 [VERIFIED_RAW]; (e)–(f) Q40 v3 & HO20 v2 nhãn xác nhận 2.219 cặp [REPORT_ONLY] — không trộn mẫu số giữa hai giao thức",
        "Phát hiện chính: Hybrid Rerank (A4) vượt trội ở mọi mốc K; E5-small nâng Dense nDCG@5 (+0,1529) & Recall@15 (+0,0709); State 6.8.1 khôi phục 100% parity (40/40 thứ tự Top-15, CER@15 70%→77,5%).",
    )
    return save_final_figure(fig, root, "fig02_embedding_retrieval_quality")


def generate_fig03(root: Path) -> dict[str, Any]:
    """Figure 03 — Evidence Coverage & Context Packing."""
    ev_rows = _read_csv(root, "evaluation/results/evidence/evidence_metrics_summary.csv")
    t03 = {r["combo_id"]: r for r in _read_csv(root, "evaluation/tables/table_03_evidence_summary.csv")}
    cb_rows = _read_csv(root, "evaluation/results/sensitivity/context_budget_sensitivity.csv")
    by_ck = {(r["combo_id"], int(r["k"])): r for r in ev_rows}

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.2))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.855, bottom=0.075, wspace=0.25, hspace=0.36)

    # (a) Evidence Recall@K
    ax = axes[0, 0]
    clean_ax(ax)
    for cid in COMBO_ORDER:
        st = COMBO_STYLE[cid]
        ys = [float(by_ck[(cid, k)]["evidence_recall_at_k"]) for k in K_VALUES]
        ax.plot(K_POS, ys, color=st["color"], ls=st["ls"], marker=st["marker"], mfc=st["mfc"], mec=st["color"], lw=2.0, ms=5.5)
    ax.set_xticks(K_POS)
    ax.set_xticklabels([str(k) for k in K_VALUES])
    ax.set_xlabel("Top-K")
    ax.set_ylabel("Evidence Recall@K")
    ax.set_title("(a) Evidence Recall@K (Stage 04, Q40 v1)")
    ax.set_ylim(0, 1.05)
    ax.text(0.97, 0.08, "K=15 cao nhất: A4 = 0,9083", transform=ax.transAxes, ha="right", va="bottom", fontsize=9, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFFBEB", edgecolor="#E69F00"))

    # (b) Complete vs Partial Evidence & Semantic KU@5
    ax = axes[0, 1]
    clean_ax(ax)
    x = np.arange(len(COMBO_ORDER))
    w = 0.26
    ax.bar(x - w, [float(t03[c]["complete_ev_k5"]) for c in COMBO_ORDER], w, label="Complete Ev@5", color=PALETTE["blue"])
    ax.bar(x, [float(t03[c]["partial_ev_k5"]) for c in COMBO_ORDER], w, label="Partial Ev@5", color=PALETTE["orange"])
    ax.bar(x + w, [float(t03[c]["semantic_ku_k5"]) for c in COMBO_ORDER], w, label="Semantic KU@5", color=PALETTE["green"])
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Tỷ lệ bao phủ (K = 5)")
    ax.set_title("(b) Complete, Partial Evidence & Semantic KU@5")
    ax.set_ylim(0, 1.08)
    ax.legend(loc="upper right", fontsize=8.5)

    # (c) Evidence Precision@5 & Redundancy@5
    ax = axes[0, 2]
    clean_ax(ax)
    w = 0.36
    b1 = ax.bar(x - w / 2, [float(t03[c]["ev_precision_k5"]) for c in COMBO_ORDER], w, label="Evidence Precision@5", color=PALETTE["blue"])
    b2 = ax.bar(x + w / 2, [float(t03[c]["ev_redundancy_k5"]) for c in COMBO_ORDER], w, label="Evidence Redundancy@5", color=PALETTE["purple"])
    for b in b1:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.01, f"{b.get_height():.2f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Điểm số (K = 5)")
    ax.set_title("(c) Evidence Precision@5 & Redundancy@5")
    ax.set_ylim(0, 0.48)
    ax.legend(loc="upper right", fontsize=8.8)

    # (d) Context Budget Sensitivity (Stage 04 A4 vs B4 cleanly separated)
    ax = axes[1, 0]
    clean_ax(ax)
    a4_cb = sorted([r for r in cb_rows if r["combo_id"] == "A4"], key=lambda r: int(r["token_budget"]))
    b4_cb = sorted([r for r in cb_rows if r["combo_id"] == "B4"], key=lambda r: int(r["token_budget"]))
    budgets = [int(r["token_budget"]) for r in a4_cb]
    ax.plot(budgets, [float(r["answer_correctness_norm"]) for r in a4_cb], "o-", color=PALETTE["blue"], lw=2.2, ms=7, label="A4 Correctness (n=10)")
    ax.plot(budgets, [float(r["answer_completeness_norm"]) for r in a4_cb], "s--", color=PALETTE["vermillion"], lw=2.2, ms=7, label="A4 Completeness (n=10)")
    ax.plot(budgets, [float(r["faithfulness_norm"]) for r in a4_cb], "^:", color=PALETTE["green"], lw=2.0, ms=7, label="A4 Faithfulness (n=10)")
    if b4_cb:
        ax.plot([int(r["token_budget"]) for r in b4_cb], [float(r["answer_correctness_norm"]) for r in b4_cb], "d-.", color=PALETTE["orange"], lw=1.8, ms=6, label="B4 Correctness (n=10)")
    ax.set_xticks(budgets)
    ax.set_xlabel("Ngân sách ngữ cảnh (tokens)")
    ax.set_ylabel("Điểm chất lượng chuẩn hóa")
    ax.set_title("(d) Độ nhạy ngân sách ngữ cảnh (Context Budget)")
    ax.set_ylim(0.50, 1.06)
    ax.legend(loc="lower right", fontsize=8.2)

    # (e) Context Packing Evolution on Q40 v3 (G4-06)
    ax = axes[1, 1]
    clean_ax(ax)
    stages_p = ["S2 Frozen\n(2048/10p)", "S4 Baseline\n(2048/10p)", "S6.8.2 Jaccard\n(2048/15p)", "S6.8.2 C55\n(2560/15p)"]
    vals_p = [45.0, 60.0, 65.0, 75.0]
    nums_p = ["18/40\n(FAIL)", "24/40\n(FAIL)", "26/40\n(-5pp)", "30/40\n(PASS, 0 ov.)"]
    cols_p = [PALETTE["gray"], PALETTE["vermillion"], PALETTE["orange"], PALETTE["green"]]
    bars = ax.bar(stages_p, vals_p, color=cols_p, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, v, nt in zip(bars, vals_p, nums_p):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.8, f"{v:.1f}%\n{nt}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.axhline(70.0, color="#009E73", linestyle="--", lw=1.4, label="Ngưỡng G4-06 (>= 70%)")
    ax.axhline(77.5, color="#0072B2", linestyle=":", lw=1.2, label="Trần CER@15 Q40 (77,5%)")
    ax.set_ylabel("Packed Complete Evidence Recall (%)")
    ax.set_title("(e) Cải tiến Context Packing trên Q40 v3 (State 4 → 6.8.2)")
    ax.set_ylim(0, 95)
    ax.legend(loc="upper left", fontsize=8.3)

    # (f) CER@15 vs Packed CER (Q40 v3 & HO20 v2)
    ax = axes[1, 2]
    clean_ax(ax)
    cats_f = ["Q40 v3\n(State 4)", "Q40 v3\n(State 6.8.2)", "HO20 v2\n(Retrievable)", "HO20 v2\n(All-KU)"]
    cer15_f = [77.5, 77.5, 80.0, 75.0]
    pcer_f = [60.0, 75.0, 75.0, 70.0]
    x = np.arange(len(cats_f))
    w = 0.35
    b1 = ax.bar(x - w / 2, cer15_f, w, label="CER@15 (G4-05 >= 75%)", color=PALETTE["blue"])
    b2 = ax.bar(x + w / 2, pcer_f, w, label="Packed CER (G4-06 >= 70%)", color=PALETTE["green"])
    for bars_g in (b1, b2):
        for b in bars_g:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax.axhline(75.0, color=PALETTE["blue"], linestyle="--", lw=1.0, alpha=0.7)
    ax.axhline(70.0, color=PALETTE["green"], linestyle="--", lw=1.0, alpha=0.7)
    ax.set_xticks(x)
    ax.set_xticklabels(cats_f)
    ax.set_ylabel("Tỷ lệ đủ bằng chứng (%)")
    ax.set_title("(f) Đối chiếu CER@15 & Packed CER (G4-05 & G4-06 PASS)")
    ax.set_ylim(0, 98)
    ax.legend(loc="lower right", fontsize=8.5)

    fig.legend(handles=shared_combo_handles(), loc="upper center", bbox_to_anchor=(0.5, 0.922), ncol=4, fontsize=9.5)
    add_figure_header_footer(
        fig,
        "HÌNH 03 — BAO PHỦ BẰNG CHỨNG (EVIDENCE COVERAGE) VÀ ĐÓNG GÓI NGỮ CẢNH (CONTEXT PACKING)",
        "Nguồn: (a)–(d) Stage 04 Q40 v1 [VERIFIED_RAW]; (e)–(f) State 4 & State 6.8.2 trên Q40 v3 (n=40) & HO20 v2 (n=20) [REPORT_ONLY]",
        "Điểm đột phá: State 6.8.2 chuyển sang lọc trùng Jaccard đối xứng (0,75) + đo chặt full-formatted context <= 2.560 tokens (C55), nâng Q40 Packed CER từ 60,0% (FAIL) lên 75,0% (G4-06 PASS, 0 overshoot).",
    )
    return save_final_figure(fig, root, "fig03_evidence_coverage_context_packing")


def generate_fig04(root: Path) -> dict[str, Any]:
    """Figure 04 — Retrieval Performance, Sensitivity, Pareto & Resource Efficiency."""
    t04 = {r["combo_id"]: r for r in _read_csv(root, "evaluation/tables/table_04_latency_protocols.csv")}
    st_lat = {r["combo_id"]: r for r in _read_csv(root, "evaluation/results/performance/stage_latency.csv") if int(r["k"]) == 5}
    cp_rows = _read_csv(root, "evaluation/results/sensitivity/candidate_pool_sensitivity.csv")
    pf_rows = _read_csv(root, "evaluation/results/tradeoff/pareto_frontier.csv")

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.0))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.885, bottom=0.075, wspace=0.26, hspace=0.36)

    # (a) Warm P50/P95 (pool=120) vs Prod Profile P50/P95 (pool=10)
    ax = axes[0, 0]
    clean_ax(ax)
    x = np.arange(len(COMBO_ORDER))
    w = 0.25
    ax.bar(x - w, [float(t04[c]["warm_k5_pool120_p50_ms"]) for c in COMBO_ORDER], w, label="Warm P50 (pool=120)", color=PALETTE["blue"])
    ax.bar(x, [float(t04[c]["warm_k5_pool120_p95_ms"]) for c in COMBO_ORDER], w, label="Warm P95 (pool=120)", color=PALETTE["vermillion"])
    ax.bar(x + w, [float(t04[c]["prod_profile_k5_pool10_p95_ms"]) for c in COMBO_ORDER], w, label="Prod P95 (pool=10)", color=PALETTE["green"])
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Độ trễ (ms)")
    ax.set_title("(a) Độ trễ Warm (pool=120) vs Prod Profile (pool=10)")
    ax.set_ylim(0, 4200)
    ax.legend(loc="upper left", fontsize=8.5)

    # (b) Retrieval Stage Latency Breakdown
    ax = axes[0, 1]
    clean_ax(ax)
    bm25_ms = np.array([float(st_lat[c]["bm25_search_mean_ms"]) for c in COMBO_ORDER])
    dense_ms = np.array([float(st_lat[c]["query_embed_mean_ms"]) + float(st_lat[c]["qdrant_dense_search_mean_ms"]) for c in COMBO_ORDER])
    rrf_ms = np.array([float(st_lat[c]["rrf_fusion_mean_ms"]) for c in COMBO_ORDER])
    rer_ms = np.array([float(st_lat[c]["rerank_mean_ms"]) for c in COMBO_ORDER])
    ax.bar(x, bm25_ms, 0.55, label="BM25", color=PALETTE["blue"])
    ax.bar(x, dense_ms, 0.55, bottom=bm25_ms, label="Dense + Embed", color=PALETTE["orange"])
    ax.bar(x, rrf_ms, 0.55, bottom=bm25_ms + dense_ms, label="RRF", color=PALETTE["green"])
    ax.bar(x, rer_ms, 0.55, bottom=bm25_ms + dense_ms + rrf_ms, label="BGE Rerank", color=PALETTE["vermillion"])
    ax.annotate("B4 rerank nhanh hơn\nA4 ~41,2% (1.365 vs 2.320ms)", xy=(7, 2200), xytext=(4.2, 3100),
                arrowprops=dict(arrowstyle="->", color="#333"), fontsize=8.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFFBEB", edgecolor="#E69F00"))
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Độ trễ trung bình (ms, K=5, pool=120)")
    ax.set_title("(b) Phân rã độ trễ theo từng giai đoạn truy xuất")
    ax.set_ylim(0, 3800)
    ax.legend(loc="upper left", fontsize=8.5)

    # (c) Resource Usage (Peak VRAM & Process RSS) + Cold Start
    ax = axes[0, 2]
    clean_ax(ax)
    w = 0.35
    ax.bar(x - w / 2, [float(t04[c]["cold_process_rss_mean_mb"]) for c in COMBO_ORDER], w, label="Process RSS RAM (MB)", color=PALETTE["blue"])
    ax.bar(x + w / 2, [float(t04[c]["peak_gpu_alloc_mb"]) for c in COMBO_ORDER], w, label="Peak GPU VRAM (MB)", color=PALETTE["purple"])
    ax2 = ax.twinx()
    ax2.plot(x, [float(t04[c]["cold_start_mean_sec"]) for c in COMBO_ORDER], "D-", color=PALETTE["vermillion"], lw=1.8, ms=5.5, label="Cold Start (s)")
    ax2.set_ylabel("Cold Start (giây)", color=PALETTE["vermillion"], fontsize=10.5, fontweight="bold")
    ax2.set_ylim(0, 42)
    ax2.grid(False)
    ax.set_xticks(x)
    ax.set_xticklabels(COMBO_ORDER)
    ax.set_ylabel("Bộ nhớ sử dụng (MB)")
    ax.set_title("(c) Tài nguyên RAM, Peak VRAM & Cold Start")
    ax.set_ylim(0, 3200)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8.0)

    # (d) Candidate Pool Sensitivity (A4 & B4)
    ax = axes[1, 0]
    clean_ax(ax)
    for cid, col, mk in [("A4", PALETTE["vermillion"], "D"), ("B4", PALETTE["blue"], "o")]:
        sub = sorted([r for r in cp_rows if r["combo_id"] == cid], key=lambda r: int(r["candidate_top_k"]))
        pools = [int(r["candidate_top_k"]) for r in sub]
        ndcgs = [float(r["ndcg_at_5"]) for r in sub]
        lats = [float(r["mean_latency_ms"]) for r in sub]
        ax.plot(pools, ndcgs, marker=mk, lw=2.2, color=col, label=f"{cid}: nDCG@5")
        for p, n, l in zip(pools, ndcgs, lats):
            if p in (10, 30, 120):
                ax.annotate(f"{n:.3f}\n({l/1000:.1f}s)", (p, n), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=7.8)
    ax.axvline(30, color=PALETTE["green"], linestyle="--", lw=1.3, label="Điểm ngọt pool=30 (99,8% nDCG)")
    ax.set_xlabel("Candidate Pool Size (candidate_top_k)")
    ax.set_ylabel("nDCG@5")
    ax.set_title("(d) Độ nhạy Candidate Pool (A4 & B4, Stage 04)")
    ax.set_ylim(0.45, 0.80)
    ax.legend(loc="lower right", fontsize=8.3)

    # (e) Quality-Latency Pareto Frontier (K=5)
    ax = axes[1, 1]
    clean_ax(ax)
    k5_pf = [r for r in pf_rows if int(r["k"]) == 5]
    pareto_pts = []
    for r in k5_pf:
        cid = r["combo_id"]
        st = COMBO_STYLE[cid]
        lat = float(r["mean_latency_ms"])
        ndcg = float(r["ndcg_at_k"])
        is_p = r["is_pareto_optimal"] == "True"
        ax.scatter(lat, ndcg, s=130 if is_p else 75, color=st["color"], marker=st["marker"],
                   edgecolors="#111111" if is_p else st["color"], linewidths=1.8 if is_p else 1.0, zorder=4)
        ax.annotate(cid, (lat, ndcg), textcoords="offset points", xytext=(6, 4), fontsize=9.5, fontweight="bold" if is_p else "normal")
        if is_p:
            pareto_pts.append((lat, ndcg))
    pareto_pts.sort()
    ax.plot([p[0] for p in pareto_pts], [p[1] for p in pareto_pts], "--", color="#111111", lw=1.6, label="Đường biên Pareto (K=5)")
    ax.set_xlabel("Độ trễ trung bình Warm (ms, pool=120)")
    ax.set_ylabel("nDCG@5")
    ax.set_title("(e) Đường biên Pareto Chất lượng – Độ trễ (K = 5)")
    ax.set_xlim(200, 3650)
    ax.set_ylim(0.28, 0.78)
    ax.legend(loc="lower right", fontsize=8.8)

    # (f) State 6.8.6 Internal Pipeline Profiling Optimization (CPU)
    ax = axes[1, 2]
    clean_ax(ax)
    prof_cats = ["Concept Inv.\n(300c Cold)", "Concept Inv.\n(300c P50)", "Concept Inv.\n(300c P95)", "Full 6.366c\n(x10 ms)"]
    v_bef = [651.78, 2047.14, 2077.11, 2050.0]  # 20,500ms scaled /10 for display with exact label
    v_aft = [149.77, 535.59, 542.96, 328.63]    # 3,286.3ms scaled /10
    x_p = np.arange(len(prof_cats))
    w = 0.35
    b1 = ax.bar(x_p - w / 2, v_bef, w, label="Trước tối ưu (State 6.8.6)", color=PALETTE["vermillion"])
    b2 = ax.bar(x_p + w / 2, v_aft, w, label="Sau tối ưu Regex/LRU Cache", color=PALETTE["green"])
    lbl_b = ["652ms", "2.047ms", "2.077ms", "~20,5s"]
    lbl_a = ["150ms\n(-77%)", "536ms\n(-74%)", "543ms\n(-74%)", "3,29s\n(6,2x)"]
    for b, lb in zip(b1, lbl_b):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 40, lb, ha="center", va="bottom", fontsize=8.2)
    for b, la in zip(b2, lbl_a):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 40, la, ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.set_xticks(x_p)
    ax.set_xticklabels(prof_cats, fontsize=8.8)
    ax.set_ylabel("Độ trễ (ms; cột 6.366c thu tỷ lệ 1/10)")
    ax.set_title("(f) Tối ưu hiệu năng CPU nội bộ (State 6.8.6)")
    ax.set_ylim(0, 2550)
    ax.legend(loc="upper left", fontsize=8.3)

    add_figure_header_footer(
        fig,
        "HÌNH 04 — HIỆU NĂNG TRUY XUẤT, TÀI NGUYÊN, ĐỘ NHẠY VÀ ĐƯỜNG BIÊN PARETO",
        "Nguồn: (a)–(e) Stage 04 Q40 v1 [VERIFIED_RAW]; (f) State 6.8.6 CPU Profiling offline [REPORT_ONLY]",
        "Đánh đổi chính: BGE Reranking chiếm ~72% độ trễ A4 (2.320ms ở pool=120), giảm mạnh xuống P95 1.231ms ở Prod pool=10 và 99,8% nDCG tại pool=30; tối ưu regex State 6.8.6 tăng tốc Concept Inventory 5,5–7x.",
    )
    return save_final_figure(fig, root, "fig04_retrieval_performance_resources")


def generate_fig05(root: Path) -> dict[str, Any]:
    """Figure 05 — Chat & Answer Generation Quality."""
    t05 = {r["combo_id"]: r for r in _read_csv(root, "evaluation/tables/table_05_generation_summary.csv")}
    live_g = _read_csv(root, "evaluation/results/generation/live_groq/answer_quality_summary.csv")
    live_all = {r["protocol"]: r for r in live_g if r["subset"] == "all_40_queries"}

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.0))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.885, bottom=0.075, wspace=0.25, hspace=0.36)

    # (a) Controlled Agent Answer Quality (A1-A4, B4 vs NO_RAG)
    ax = axes[0, 0]
    clean_ax(ax)
    sel = ["A1", "A2", "A3", "A4", "B4", "NO_RAG"]
    x = np.arange(len(sel))
    w = 0.2
    ax.bar(x - 1.5 * w, [float(t05[c]["answer_correctness_norm"]) for c in sel], w, label="Correctness", color=PALETTE["blue"])
    ax.bar(x - 0.5 * w, [float(t05[c]["answer_relevancy_norm"]) for c in sel], w, label="Relevancy", color=PALETTE["sky"])
    faith_vals = [float(t05[c]["faithfulness_norm"]) if t05[c]["faithfulness_norm"] != "N/A" else np.nan for c in sel]
    ax.bar(x + 0.5 * w, [0 if np.isnan(v) else v for v in faith_vals], w, label="Faithfulness", color=PALETTE["green"])
    cit_vals = [float(t05[c]["citation_accuracy_norm"]) if t05[c]["citation_accuracy_norm"] != "N/A" else np.nan for c in sel]
    ax.bar(x + 1.5 * w, [0 if np.isnan(v) else v for v in cit_vals], w, label="Citation Acc", color=PALETTE["orange"])
    ax.text(5 + 1.0 * w, 0.08, "N/A\n(No RAG)", ha="center", va="bottom", fontsize=8, color="#595959", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(sel)
    ax.set_ylabel("Điểm chuẩn hóa (0..1)")
    ax.set_title("(a) Controlled Agent: RAG vs NO_RAG (Stage 04, Q40)")
    ax.set_ylim(0, 1.15)
    ax.legend(loc="lower left", ncol=2, fontsize=8.2)

    # (b) AC-04 Live Groq HTTP Baseline (Exposing 82.5% False Abstention Bug)
    ax = axes[0, 1]
    clean_ax(ax)
    prots = ["http_e2e_config_a_prod_default_pool10", "http_e2e_config_b_exploratory_pool30", "direct_live_groq_no_rag"]
    plabs = ["HTTP Config A\n(pool=10)", "HTTP Config B\n(pool=30)", "Direct Groq\n(NO_RAG)"]
    x_p = np.arange(len(prots))
    w = 0.26
    ax.bar(x_p - w, [float(live_all[p]["answer_correctness_norm"]) * 100 for p in prots], w, label="Correctness (%)", color=PALETTE["blue"])
    ax.bar(x_p, [float(live_all[p]["answer_completeness_norm"]) * 100 for p in prots], w, label="Completeness (%)", color=PALETTE["green"])
    fa_ac04 = [int(live_all[p]["n_abstained"]) / 40 * 100 for p in prots]
    b_fa = ax.bar(x_p + w, fa_ac04, w, label="False Abstention (%)", color=PALETTE["vermillion"])
    for b, v in zip(b_fa, fa_ac04):
        ax.text(b.get_x() + b.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x_p)
    ax.set_xticklabels(plabs)
    ax.set_ylabel("Tỷ lệ (%) trên 40 câu Q40")
    ax.set_title("(b) AC-04 Live HTTP Baseline (Phơi bày lỗi 33/40 từ chối sai)")
    ax.set_ylim(0, 102)
    ax.legend(loc="upper right", fontsize=8.3)

    # (c) Live HO20 Chat Quality Evolution (State 4 -> State 7 v5 -> v9/v13)
    ax = axes[0, 2]
    clean_ax(ax)
    st_ho = ["State 4\n(Human Direct)", "State 7 v5\n(Pre-Fix AI)", "State 7 v9/v13\n(Preserved AI)"]
    pass_ho = [40.0, 50.0, 95.0]
    fa_ho = [10.0, 10.0, 0.0]
    cit_ho = [100.0, 94.44, 100.0]
    x_h = np.arange(len(st_ho))
    w = 0.25
    b1 = ax.bar(x_h - w, pass_ho, w, label="Chat PASS (G4-07 >=80%)", color=PALETTE["blue"])
    b2 = ax.bar(x_h, fa_ho, w, label="False Abstention (G4-08 <=10%)", color=PALETTE["vermillion"])
    b3 = ax.bar(x_h + w, cit_ho, w, label="Citation Validity (G4-09=100%)", color=PALETTE["green"])
    for bars_g in (b1, b2, b3):
        for b in bars_g:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.8, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax.axhline(80.0, color=PALETTE["blue"], linestyle="--", lw=1.1, alpha=0.8)
    ax.set_xticks(x_h)
    ax.set_xticklabels(st_ho)
    ax.set_ylabel("Tỷ lệ (%) — HO20 (n = 20)")
    ax.set_title("(c) Tiến hóa chất lượng Chat Live trên tập Held-Out HO20")
    ax.set_ylim(0, 118)
    ax.legend(loc="upper left", fontsize=8.0)

    # (d) State 7 v13 Phase 2 Q40 Partial Execution (Transparently separating BLOCKED)
    ax = axes[1, 0]
    clean_ax(ax)
    q40_cats = ["PASS\n(20/23)", "PARTIAL\n(2/23)", "FAIL\n(1/23)", "BLOCKED\n(17/40 TPD)"]
    q40_cnt = [20, 2, 1, 17]
    q40_cols = [PALETTE["green"], PALETTE["orange"], PALETTE["vermillion"], PALETTE["purple"]]
    bars = ax.bar(q40_cats, q40_cnt, color=q40_cols, width=0.52, edgecolor="#333333", linewidth=0.7)
    for b, v, nt in zip(bars, q40_cnt, ["87,0% executed", "Q009, Q016", "Q014 (FA 4,3%)", "Q024–Q040\n(Chưa chạy)"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v}\n{nt}", ha="center", va="bottom", fontsize=8.6, fontweight="bold")
    ax.set_ylabel("Số câu hỏi (Tổng mẫu số Q40 = 40)")
    ax.set_title("(d) Chat Q40 Live v13 Phase 2 (Tách biệt 17 câu BLOCKED)")
    ax.set_ylim(0, 26)

    # (e) Generation Mode Distribution across Live Milestones
    ax = axes[1, 1]
    clean_ax(ax)
    g_stages = ["AC-04\nConfig A (n=40)", "State 4\nHO20 (n=20)", "State 4\nS2 Paired (n=35)", "State 4\nS3 Paired (n=35)", "State 7 v9\nHO20 (n=20)"]
    llm_pct = np.array([4/40, 16/20, 23/35, 26/35, 19/20]) * 100
    ext_pct = np.array([3/40, 2/20, 6/35, 4/35, 1/20]) * 100
    abs_pct = np.array([33/40, 2/20, 6/35, 5/35, 0/20]) * 100
    x_g = np.arange(len(g_stages))
    ax.bar(x_g, llm_pct, 0.55, label="LLM Generation", color=PALETTE["blue"])
    ax.bar(x_g, ext_pct, 0.55, bottom=llm_pct, label="Extractive Fallback", color=PALETTE["orange"])
    ax.bar(x_g, abs_pct, 0.55, bottom=llm_pct + ext_pct, label="Abstained", color=PALETTE["vermillion"])
    ax.set_xticks(x_g)
    ax.set_xticklabels(g_stages, fontsize=8.6)
    ax.set_ylabel("Tỷ lệ chế độ phản hồi (%)")
    ax.set_title("(e) Phân bố chế độ sinh phản hồi (LLM / Extractive / Abstained)")
    ax.set_ylim(0, 114)
    ax.legend(loc="upper right", ncol=3, fontsize=8.0)

    # (f) Faithfulness & Diagnostic Proxies (Explicitly separated by protocol!)
    ax = axes[1, 2]
    clean_ax(ax)
    f_labels = ["Controlled A4\n(Stage 04, n=40)", "RAGChecker NLI\n(State 4, n=12)", "HO20 AI-Judged\n(State 7 v5, n=18)", "Lexical Proxy\n(State 8.2, n=112)", "v13 G4-10\n(n=12: 3 BLOCKED)"]
    f_vals = [91.87, 80.83, 87.28, 68.63, np.nan]
    f_cols = [PALETTE["sky"], PALETTE["orange"], PALETTE["blue"], PALETTE["gray"], PALETTE["purple"]]
    for i, (lab, val, col) in enumerate(zip(f_labels, f_vals, f_cols)):
        if not np.isnan(val):
            ax.bar(i, val, 0.52, color=col, edgecolor="#333333", linewidth=0.7)
            ax.text(i, val + 1.8, f"{val:.2f}%", ha="center", va="bottom", fontsize=9, fontweight="bold")
        else:
            ax.bar(i, 90.0, 0.52, facecolor="#F3E8FF", edgecolor=PALETTE["purple"], linestyle="--", linewidth=1.6, hatch="///")
            ax.text(i, 45.0, "BLOCKED\n(9/12 ready;\n3 Q40 thiếu\ndo TPD)", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#6B21A8")
    ax.axhline(90.0, color="#009E73", linestyle="--", lw=1.3, label="Ngưỡng G4-10 (>= 90%)")
    ax.set_xticks(range(len(f_labels)))
    ax.set_xticklabels(f_labels, fontsize=8.3)
    ax.set_ylabel("Faithfulness / Entailment (%)")
    ax.set_title("(f) Faithfulness & Diagnostic Proxies (Tách giao thức)")
    ax.set_ylim(0, 110)
    ax.legend(loc="upper right", fontsize=8.3)

    add_figure_header_footer(
        fig,
        "HÌNH 05 — CHẤT LƯỢNG CHAT VÀ SINH CÂU TRẢ LỜI (CONTROLLED AGENT & LIVE GROQ)",
        "Nguồn: (a)–(b) Stage 04/AC-04 [VERIFIED_RAW]; (c)–(f) State 4 & State 7 v5–v13 [REPORT_ONLY] + State 8.2 proxy [VERIFIED_RAW] | Lưu ý: đánh giá AI giữ nhãn human_verified=false",
        "Tổng kết: Lỗi từ chối sai 82,5% ở AC-04 đã được loại bỏ hoàn toàn trên HO20 v9/v13 (95% PASS, 0% FA, 100% Citation); Q40 đạt 20/23 (87%) trên phần đã chạy, còn 17 câu và G4-10 (3/12) BLOCKED do Groq TPD.",
    )
    return save_final_figure(fig, root, "fig05_chat_answer_generation_quality")


def generate_fig06(root: Path) -> dict[str, Any]:
    """Figure 06 — Quiz Generation & Quality Verification (State 4 -> State 7 v13 -> State 8.4)."""
    q_off = _read_json(root, "evaluation/state8_quiz/results/comparison_state84_offline.json")
    q_base = _read_json(root, "evaluation/state8_quiz/results/baseline_main_056d7160_offline.json")
    q_rep = _read_json(root, "evaluation/state8_quiz/results/comparison_state84_live_representative.json")
    q_post = _read_json(root, "evaluation/state8_quiz/results/comparison_state84_live_postfix.json")

    fig, axes = plt.subplots(2, 3, figsize=(20.5, 12.2))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.885, bottom=0.075, wspace=0.25, hspace=0.38)

    # (a) Document-Grounded Quiz Recovery Journey (Core-8, 40 slots)
    ax = axes[0, 0]
    clean_ax(ax)
    q_stages = ["S4 S2\nLLM-only", "S4 S3\nHybrid", "S7 v5\nWave2", "S7 v7", "S7 v11", "S7 v13\nRun 1"]
    yield_pct = [55.0, 55.0, 50.0, 52.5, 67.5, 87.5]
    joint_pct = [27.5, 32.5, 40.0, 42.5, 62.5, 80.0]
    clean_pct = [12.5, 12.5, 0.0, 0.0, 12.5, 25.0]
    x = np.arange(len(q_stages))
    ax.plot(x, yield_pct, "o-", color=PALETTE["blue"], lw=2.2, ms=6.5, label="Generated Yield (/40)")
    ax.plot(x, joint_pct, "D-", color=PALETTE["green"], lw=2.4, ms=7.0, label="Joint Semantic PASS (G4-13 >=80%)")
    ax.plot(x, clean_pct, "s--", color=PALETTE["vermillion"], lw=2.0, ms=6.0, label="Clean 5/5 Sets (G4-12 >=75%)")
    ax.axhline(80.0, color=PALETTE["green"], linestyle=":", lw=1.2)
    ax.axhline(75.0, color=PALETTE["vermillion"], linestyle=":", lw=1.2)
    for xi, jp, yp in zip(x, joint_pct, yield_pct):
        ax.text(xi, jp - 6.5 if xi < 5 else jp - 7.0, f"{jp:.1f}%", ha="center", va="top", fontsize=8.2, fontweight="bold", color=PALETTE["green"])
    ax.text(5, 89.5, "35/40", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=PALETTE["blue"])
    ax.set_xticks(x)
    ax.set_xticklabels(q_stages, fontsize=8.8)
    ax.set_ylabel("Tỷ lệ (%)")
    ax.set_title("(a) Hành trình phục hồi Document-Grounded Quiz (Core-8)")
    ax.set_ylim(0, 104)
    ax.legend(loc="upper left", fontsize=8.0)

    # (b) Per-topic Breakdown of State 7 v13 Run 1 (QZ_01..QZ_08)
    ax = axes[0, 1]
    clean_ax(ax)
    topics = ["QZ_01\nBST", "QZ_02\nAVL", "QZ_03\nQuick", "QZ_04\nMerge", "QZ_05\nDijk.", "QZ_06\nBFS/DFS", "QZ_07\nHash", "QZ_08\nStk/Q"]
    gen_t = [4, 5, 5, 5, 2, 4, 5, 5]
    pass_t = [4, 4, 5, 4, 2, 4, 5, 4]
    x_t = np.arange(len(topics))
    w = 0.36
    ax.bar(x_t - w / 2, gen_t, w, label="Generated (/5)", color=PALETTE["sky"])
    b2 = ax.bar(x_t + w / 2, pass_t, w, label="Strict Semantic PASS (/5)", color=PALETTE["green"])
    for i, (b, p) in enumerate(zip(b2, pass_t)):
        mark = "*" if p == 5 else ""
        ax.text(b.get_x() + b.get_width() / 2, p + 0.12, f"{p}/5{mark}", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(x_t)
    ax.set_xticklabels(topics, fontsize=8.5)
    ax.set_ylabel("Số câu hỏi (trên 5 câu/chủ đề)")
    ax.set_title("(b) Chi tiết 8 chủ đề State 7 v13 Run 1 (32/40 PASS, *=Clean 5/5)")
    ax.set_ylim(0, 6.2)
    ax.legend(loc="lower right", fontsize=8.3)

    # (c) State 8.4 Live Groq Comparison (n=3 topics / 15q)
    ax = axes[0, 2]
    clean_ax(ax)
    dg = q_rep["summaries"]["document_grounded"]
    tp_pre = q_rep["summaries"]["topic_based"]
    tp_post = q_post["summaries"]["topic_based"]
    m_labs = ["Yield\n(%)", "Engineer\nCorrect (%)", "Calls/Quiz\n(x10)", "Tok/Q\n(/20)", "Latency\n(s)"]
    v_dg = [dg["yield_rate"] * 100, np.nan, dg["avg_provider_calls"] * 10, dg["tokens_per_valid_question"] / 20.0, dg["avg_latency_ms"] / 1000.0]
    v_pre = [tp_pre["yield_rate"] * 100, 80.0, tp_pre["avg_provider_calls"] * 10, tp_pre["tokens_per_valid_question"] / 20.0, tp_pre["avg_latency_ms"] / 1000.0]
    v_pst = [tp_post["yield_rate"] * 100, 100.0, tp_post["avg_provider_calls"] * 10, tp_post["tokens_per_valid_question"] / 20.0, tp_post["avg_latency_ms"] / 1000.0]
    x_m = np.arange(len(m_labs))
    w = 0.25
    ax.bar(x_m - w, [0 if np.isnan(v) else v for v in v_dg], w, label="Doc-Grounded (b71f301)", color=PALETTE["orange"])
    ax.bar(x_m, v_pre, w, label="Topic Pre-Fix (b71f301)", color=PALETTE["sky"])
    ax.bar(x_m + w, v_pst, w, label="Topic Post-Fix (State 8.4)", color=PALETTE["green"])
    ax.text(1 - w, 4, "N/A", ha="center", va="bottom", fontsize=7.5, color="#595959")
    for idx, (a, b, c) in enumerate(zip(["100%", "—", "5,33", "1.472", "62,9s"], ["100%", "80%", "1,33", "528", "22,4s"], ["100%", "100%", "2,00", "589", "22,6s"])):
        if idx >= 2:
            ax.text(idx + w, v_pst[idx] + 2.5, c, ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#065F46")
    ax.set_xticks(x_m)
    ax.set_xticklabels(m_labs, fontsize=8.5)
    ax.set_ylabel("Giá trị (đã chuẩn hóa thang hiển thị)")
    ax.set_title("(c) State 8.4 Live Groq (n=3 chủ đề / 15 câu): Doc vs Topic")
    ax.set_ylim(0, 122)
    ax.legend(loc="upper right", fontsize=7.8)

    # (d) Question Source & Type Diversity (State 8.4 Live)
    ax = axes[1, 0]
    clean_ax(ax)
    modes_d = ["Doc-Grounded\n(3 nhóm dạng)", "Topic Pre-Fix\n(9/9 dạng)", "Topic Post-Fix\n(7 dạng + Bug Ver.)"]
    solver_v = [dg["question_sources"].get("solver_verified", 0), tp_pre["question_sources"].get("solver_verified", 0), tp_post["question_sources"].get("solver_verified", 0)]
    doc_v = [dg["question_sources"].get("document_grounded", 0), 0, 0]
    ai_v = [0, tp_pre["question_sources"].get("ai_generated", 0), tp_post["question_sources"].get("ai_generated", 0)]
    x_d = np.arange(len(modes_d))
    ax.bar(x_d, solver_v, 0.48, label="Solver-Verified (Python)", color=PALETTE["blue"])
    ax.bar(x_d, doc_v, 0.48, bottom=solver_v, label="Document-Grounded LLM", color=PALETTE["orange"])
    ax.bar(x_d, ai_v, 0.48, bottom=np.array(solver_v) + np.array(doc_v), label="AI-Generated (Topic)", color=PALETTE["green"])
    for xi, sv, dv, av in zip(x_d, solver_v, doc_v, ai_v):
        ax.text(xi, sv / 2, f"{sv}", ha="center", va="center", color="white", fontweight="bold", fontsize=10)
        if dv > 0:
            ax.text(xi, sv + dv / 2, f"{dv}", ha="center", va="center", color="white", fontweight="bold", fontsize=10)
        if av > 0:
            ax.text(xi, sv + av / 2, f"{av}", ha="center", va="center", color="white", fontweight="bold", fontsize=10)
    ax.set_xticks(x_d)
    ax.set_xticklabels(modes_d, fontsize=8.8)
    ax.set_ylabel("Số câu hỏi (n = 15 câu/chế độ)")
    ax.set_title("(d) Phân bố nguồn câu hỏi & Độ đa dạng dạng câu hỏi")
    ax.set_ylim(0, 18.5)
    ax.legend(loc="upper right", fontsize=8.2)

    # (e) Answer Position Distribution (Offline 40q) & Cross-Attempt Duplication
    ax = axes[1, 1]
    clean_ax(ax)
    pos_keys = ["0", "1", "2", "3"]
    pos_labs = ["Đáp án A (0)", "Đáp án B (1)", "Đáp án C (2)", "Đáp án D (3)"]
    d_base = [q_base["summaries"]["document_grounded"]["correct_index_distribution"].get(k, 0) for k in pos_keys]
    d_doc = [q_off["summaries"]["document_grounded"]["correct_index_distribution"].get(k, 0) for k in pos_keys]
    d_top = [q_off["summaries"]["topic_based"]["correct_index_distribution"].get(k, 0) for k in pos_keys]
    x_pos = np.arange(4)
    w = 0.25
    ax.bar(x_pos - w, d_base, w, label="Baseline main (n=29)", color=PALETTE["gray"])
    ax.bar(x_pos, d_doc, w, label="S8.4 Doc-Grounded (n=40)", color=PALETTE["orange"])
    ax.bar(x_pos + w, d_top, w, label="S8.4 Topic-Based (n=40)", color=PALETTE["green"])
    ax.axhline(10.0, color="#374151", linestyle="--", lw=1.1, label="Phân bố đều lý tưởng (10/40)")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(pos_labs, fontsize=8.8)
    ax.set_ylabel("Số lượng câu hỏi")
    ax.set_title("(e) Phân bố vị trí đáp án (Offline 40q) & Trùng lặp")
    ax.set_ylim(0, 27)
    ax.legend(loc="upper right", fontsize=7.8)
    ax.text(0.97, 0.56, "Cross-Attempt Dup (DEV-01):\nDoc: 60,0% (3/5) → Topic: 20,0% (1/5)\nIntra-Quiz Dup: 0 cặp",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor="#009E73"))

    # (f) Offline Comparison 10 Scenarios (Baseline vs S8.4 Doc vs S8.4 Topic)
    ax = axes[1, 2]
    clean_ax(ax)
    o_base = q_base["summaries"]["document_grounded"]
    o_doc = q_off["summaries"]["document_grounded"]
    o_top = q_off["summaries"]["topic_based"]
    o_cats = ["Yield (%)", "Clean 5/5 (%)", "Abstention\n0-LLM (%)", "Provider Calls\n(x10)"]
    vb_o = [o_base["yield_rate"] * 100, o_base["clean_full_set_rate"] * 100, 100.0, o_base["avg_provider_calls"] * 10]
    vd_o = [o_doc["yield_rate"] * 100, o_doc["clean_full_set_rate"] * 100, 100.0, o_doc["avg_provider_calls"] * 10]
    vt_o = [o_top["yield_rate"] * 100, o_top["clean_full_set_rate"] * 100, 100.0, o_top["avg_provider_calls"] * 10]
    x_o = np.arange(len(o_cats))
    w = 0.25
    ax.bar(x_o - w, vb_o, w, label="Baseline main@056d7160", color=PALETTE["gray"])
    ax.bar(x_o, vd_o, w, label="S8.4 Doc-Grounded", color=PALETTE["orange"])
    ax.bar(x_o + w, vt_o, w, label="S8.4 Topic-Based", color=PALETTE["green"])
    for xi, v1, v3 in zip(x_o, vb_o, vt_o):
        if xi == 3:
            ax.text(xi - w, v1 + 2, "9,0", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
            ax.text(xi + w, v3 + 2, "1,0", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#065F46")
    ax.set_xticks(x_o)
    ax.set_xticklabels(o_cats, fontsize=8.8)
    ax.set_ylabel("Tỷ lệ (%) hoặc Calls × 10")
    ax.set_title("(f) Benchmark Offline 10 kịch bản (8 Dev/HO + 2 Abstention)")
    ax.set_ylim(0, 118)
    ax.legend(loc="lower left", fontsize=8.0)

    add_figure_header_footer(
        fig,
        "HÌNH 06 — SINH CÂU HỎI TRẮC NGHIỆM (QUIZ) VÀ KIỂM ĐỊNH CHẤT LƯỢNG",
        "Nguồn: (a)–(b) State 4 & State 7 v5–v13 Core-8 [REPORT_ONLY]; (c)–(f) State 8.4 Offline & Live JSON [VERIFIED_RAW] | human_verified=false",
        "Kết luận: Document-grounded Quiz đạt mục tiêu G4-13 (32/40 = 80%) ở v13 nhưng G4-12 (2/8 < 6/8) còn FAIL; State 8.4 Topic-Based Post-Fix đạt 15/15 đúng kỹ sư (0/9 lỗi AI), giảm 62,5% calls & 60% tok/Q trên tập mẫu n=3.",
    )
    return save_final_figure(fig, root, "fig06_quiz_generation_verification")
