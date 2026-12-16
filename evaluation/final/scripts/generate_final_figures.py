"""Orchestrator to reproducibly generate all 12 Final Consolidated Figures (PNG 300 DPI + SVG) and manifests."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from style_final import apply_final_style, sha256_file
from figures_part1 import (
    generate_fig01,
    generate_fig02,
    generate_fig03,
    generate_fig04,
    generate_fig05,
    generate_fig06,
)
from figures_part2 import (
    generate_fig07,
    generate_fig08,
    generate_fig09,
    generate_fig10,
    generate_fig11,
    generate_fig12,
)

REPO_ROOT = SCRIPT_DIR.parents[2]
MANIFEST_DIR = REPO_ROOT / "evaluation" / "final" / "manifests"


def build_historical_evidence_inventory(repo_root: Path) -> dict[str, Any]:
    orig_pngs = sorted((repo_root / "evaluation" / "figures" / "original" / "png").glob("*.png"))
    leg_pngs = sorted((repo_root / "evaluation" / "figures" / "consolidated" / "png").glob("*.png"))
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "policy": (
            "All 34 original Stage 04/05/AC-04 figures and 10 legacy Stage 01-05 consolidated figures "
            "are preserved untouched in evaluation/figures/ to protect frozen SHA-256 manifests and "
            "existing regression tests (test_consolidation.py, test_stage05_visualizations.py, test_ac04_completion.py). "
            "None of them are included in the new official deliverables directory evaluation/final/figures/."
        ),
        "original_stage04_05_ac04_count": len(orig_pngs),
        "legacy_consolidated_count": len(leg_pngs),
        "total_preserved_historical_figures": len(orig_pngs) + len(leg_pngs),
        "original_figures": [
            {"path": p.relative_to(repo_root).as_posix(), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in orig_pngs
        ],
        "legacy_consolidated_figures": [
            {"path": p.relative_to(repo_root).as_posix(), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in leg_pngs
        ],
    }


def main() -> None:
    apply_final_style()
    generators = [
        ("fig01_corpus_chunking_indexing", 6, generate_fig01),
        ("fig02_embedding_retrieval_quality", 6, generate_fig02),
        ("fig03_evidence_coverage_context_packing", 6, generate_fig03),
        ("fig04_retrieval_performance_resources", 6, generate_fig04),
        ("fig05_chat_answer_generation_quality", 6, generate_fig05),
        ("fig06_quiz_generation_verification", 6, generate_fig06),
        ("fig07_study_topics_learning_roadmap", 4, generate_fig07),
        ("fig08_conversational_rag_context_awareness", 4, generate_fig08),
        ("fig09_robustness_safety_reliability", 4, generate_fig09),
        ("fig10_e2e_performance_token_efficiency", 6, generate_fig10),
        ("fig11_ablation_statistics_research", 4, generate_fig11),
        ("fig12_functional_testing_final_acceptance", 4, generate_fig12),
    ]

    figure_records: list[dict[str, Any]] = []
    for fid, panels, fn in generators:
        meta = fn(REPO_ROOT)
        meta["panel_count"] = panels
        figure_records.append(meta)
        print(f"Generated {fid}: PNG={meta['png_bytes']:,}B, SVG={meta['svg_bytes']:,}B ({panels} panels)")

    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    hist_inv = build_historical_evidence_inventory(REPO_ROOT)
    (MANIFEST_DIR / "historical_evidence_inventory.json").write_text(
        json.dumps(hist_inv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    data_files = sorted((REPO_ROOT / "evaluation" / "final" / "data").glob("*.csv"))
    final_manifest = {
        "manifest_version": "final_evaluation_v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "total_consolidated_figures": len(figure_records),
        "total_panels": sum(r["panel_count"] for r in figure_records),
        "figures": figure_records,
        "data_tables": [
            {"path": p.relative_to(REPO_ROOT).as_posix(), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in data_files
        ],
    }
    (MANIFEST_DIR / "final_evaluation_manifest.json").write_text(
        json.dumps(final_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"\nSUCCESS: Generated {len(figure_records)} figures ({final_manifest['total_panels']} total panels) + manifests.")


if __name__ == "__main__":
    main()
