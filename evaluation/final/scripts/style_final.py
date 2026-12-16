"""Publication-grade Vietnamese styling and Okabe-Ito colorblind-safe grammar for Final Evaluation figures."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# Okabe-Ito colorblind-safe palette
PALETTE = {
    "blue": "#0072B2",
    "orange": "#E69F00",
    "green": "#009E73",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "sky": "#56B4E9",
    "yellow": "#F0E442",
    "gray": "#595959",
    "light_gray": "#BDBDBD",
    "dark": "#1F2937",
}

STATUS_COLORS = {
    "PASS": "#009E73",
    "PASS_WITH_CAVEAT": "#56B4E9",
    "PARTIAL": "#E69F00",
    "FAIL": "#D55E00",
    "BLOCKED": "#CC79A7",
    "DEFERRED": "#8C8C8C",
    "NOT RUN": "#BDBDBD",
}

COMBO_STYLE: dict[str, dict[str, Any]] = {
    "A1": {"color": "#0072B2", "ls": "-",  "marker": "o", "mfc": "#0072B2", "hatch": "",   "label": "A1 (Rec + BM25)"},
    "A2": {"color": "#E69F00", "ls": "-",  "marker": "s", "mfc": "#E69F00", "hatch": "",   "label": "A2 (Rec + Dense)"},
    "A3": {"color": "#009E73", "ls": "-",  "marker": "^", "mfc": "#009E73", "hatch": "",   "label": "A3 (Rec + RRF)"},
    "A4": {"color": "#D55E00", "ls": "-",  "marker": "D", "mfc": "#D55E00", "hatch": "",   "label": "A4 (Rec + Rerank)"},
    "B1": {"color": "#0072B2", "ls": "--", "marker": "o", "mfc": "white",   "hatch": "//", "label": "B1 (Adap + BM25)"},
    "B2": {"color": "#E69F00", "ls": "--", "marker": "s", "mfc": "white",   "hatch": "//", "label": "B2 (Adap + Dense)"},
    "B3": {"color": "#009E73", "ls": "--", "marker": "^", "mfc": "white",   "hatch": "//", "label": "B3 (Adap + RRF)"},
    "B4": {"color": "#D55E00", "ls": "--", "marker": "D", "mfc": "white",   "hatch": "//", "label": "B4 (Adap + Rerank)"},
    "NO_RAG": {"color": "#595959", "ls": ":", "marker": "X", "mfc": "#595959", "hatch": "..", "label": "NO_RAG (Không RAG)"},
}

COMBO_ORDER = ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4"]
K_VALUES = [1, 3, 5, 10, 15, 20, 30, 45, 60]
K_POS = list(range(len(K_VALUES)))


def apply_final_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans", "sans-serif"],
        "axes.unicode_minus": False,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FAFAFA",
        "savefig.facecolor": "#FFFFFF",
        "axes.edgecolor": "#CCCCCC",
        "axes.linewidth": 1.0,
        "axes.grid": True,
        "grid.color": "#E2E6EA",
        "grid.linestyle": "-",
        "grid.linewidth": 0.7,
        "grid.alpha": 0.85,
        "axes.axisbelow": True,
        "axes.titlesize": 13.5,
        "axes.titleweight": "bold",
        "axes.titlepad": 9,
        "axes.labelsize": 11.5,
        "axes.labelweight": "bold",
        "xtick.labelsize": 10.0,
        "ytick.labelsize": 10.0,
        "legend.fontsize": 9.5,
        "legend.frameon": True,
        "legend.facecolor": "#FFFFFF",
        "legend.edgecolor": "#D0D7DE",
        "svg.fonttype": "none",
    })


def clean_ax(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def shared_combo_handles(include_no_rag: bool = False) -> list[Line2D]:
    keys = COMBO_ORDER + (["NO_RAG"] if include_no_rag else [])
    handles: list[Line2D] = []
    for k in keys:
        st = COMBO_STYLE[k]
        handles.append(
            Line2D(
                [0], [0],
                color=st["color"],
                linestyle=st["ls"],
                linewidth=2.1,
                marker=st["marker"],
                markersize=6.5,
                markerfacecolor=st["mfc"],
                markeredgecolor=st["color"],
                markeredgewidth=1.4,
                label=st["label"],
            )
        )
    return handles


def add_figure_header_footer(fig: plt.Figure, title: str, subtitle: str, footnote: str) -> None:
    fig.suptitle(title, fontsize=17, fontweight="bold", y=0.985, color="#111827")
    fig.text(0.5, 0.948, subtitle, ha="center", va="top", fontsize=10.5, color="#374151")
    fig.text(0.5, 0.010, footnote, ha="center", va="bottom", fontsize=9.5, style="italic", color="#4B5563")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def save_final_figure(fig: plt.Figure, repo_root: Path, figure_id: str) -> dict[str, Any]:
    png_dir = repo_root / "evaluation" / "final" / "figures" / "png"
    svg_dir = repo_root / "evaluation" / "final" / "figures" / "svg"
    png_dir.mkdir(parents=True, exist_ok=True)
    svg_dir.mkdir(parents=True, exist_ok=True)

    png_path = png_dir / f"{figure_id}.png"
    svg_path = svg_dir / f"{figure_id}.svg"

    fig.savefig(png_path, dpi=300, bbox_inches="tight", pad_inches=0.25)
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)

    return {
        "figure_id": figure_id,
        "png_path": png_path.relative_to(repo_root).as_posix(),
        "svg_path": svg_path.relative_to(repo_root).as_posix(),
        "png_bytes": png_path.stat().st_size,
        "svg_bytes": svg_path.stat().st_size,
        "png_sha256": sha256_file(png_path),
        "svg_sha256": sha256_file(svg_path),
    }
