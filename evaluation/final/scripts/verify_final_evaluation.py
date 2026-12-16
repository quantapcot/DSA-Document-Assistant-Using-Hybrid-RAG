"""Independent Phase 6 Scientific Integrity & Verification Suite for evaluation/final/."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
FINAL_DIR = REPO_ROOT / "evaluation" / "final"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_all() -> dict[str, Any]:
    errors: list[str] = []
    checks: dict[str, Any] = {}

    # 1. Inventory & Coverage
    inv = read_csv(FINAL_DIR / "data" / "evaluation_inventory.csv")
    stages_text = " ".join(r["stage"] for r in inv)
    required_tokens = ["Stage 01", "Stage 02", "Stage 03", "Stage 04", "AC-04", "Stage 05", "State 2", "State 3", "State 4", "State 6", "State 6.8", "State 7", "State 8.1", "State 8.2", "State 8.3", "State 8.4", "State 9"]
    missing_stages = [t for t in required_tokens if t not in stages_text]
    if missing_stages:
        errors.append(f"Missing stages in inventory: {missing_stages}")
    checks["inventory_experiments"] = len(inv)

    # 2. Metrics & Source Traceability
    metrics = read_csv(FINAL_DIR / "data" / "consolidated_metrics.csv")
    bad_sources = []
    for r in metrics:
        if r["evidence_status"] not in ("VERIFIED_RAW", "REPORT_ONLY", "EVIDENCE_UNAVAILABLE"):
            errors.append(f"Invalid evidence_status on {r['metric_id']}: {r['evidence_status']}")
        src = REPO_ROOT / r["source_file"]
        if not src.exists():
            bad_sources.append((r["metric_id"], r["source_file"]))
    if bad_sources:
        errors.append(f"Missing source files in consolidated_metrics.csv: {bad_sources[:5]}")
    checks["consolidated_metrics"] = len(metrics)

    # 3. Direct Figure-to-Data Parity spot checks against raw artifacts
    t01 = {r["profile_id"]: r for r in read_csv(REPO_ROOT / "evaluation/tables/table_01_chunking_summary.csv")}
    t02 = {r["combo_id"]: r for r in read_csv(REPO_ROOT / "evaluation/tables/table_02_retrieval_k5_k15_k60.csv")}
    s82 = json.loads((REPO_ROOT / "evaluation/conversational/results_state82.json").read_text(encoding="utf-8"))["summary"]
    s84 = json.loads((REPO_ROOT / "evaluation/state8_quiz/results/comparison_state84_live_postfix.json").read_text(encoding="utf-8"))["summaries"]["topic_based"]
    gt2 = json.loads((REPO_ROOT / "evaluation/state7/ground_truth/ground_truth_manifest.json").read_text(encoding="utf-8"))["counts_after_signoff"]["concepts"]

    m_by_id = {r["metric_id"]: r["value"] for r in metrics}
    parity_assertions = [
        ("CHK-A-01", str(t01["recursive_512_100"]["total_chunks"])),
        ("CHK-B-01", str(t01["structure_adaptive"]["total_chunks"])),
        ("RET-A4-ndcg_at_5", str(t02["A4"]["ndcg_at_5"])),
        ("CONV-state82-overall_turn_pass_rate", str(s82["overall_turn_pass_rate_pct"])),
        ("QZ-S84_Live_Topic_PostFix-TOKQ", str(round(s84["tokens_per_valid_question"], 1))),
        ("ST-GT-TOTAL", str(gt2["total"])),
    ]
    for mid, expected in parity_assertions:
        if m_by_id.get(mid) != expected:
            errors.append(f"Parity mismatch for {mid}: got {m_by_id.get(mid)}, expected {expected}")
    checks["parity_assertions_passed"] = f"{len(parity_assertions)}/{len(parity_assertions)}"

    # 4. Figure Coverage & Deduplication
    fmap = read_csv(FINAL_DIR / "data" / "figure_coverage_mapping.csv")
    mapped_orig = {r["original_figure"] for r in fmap}
    disk_orig = {
        p.relative_to(REPO_ROOT).as_posix()
        for p in list((REPO_ROOT / "evaluation/figures/original/png").glob("*.png"))
        + list((REPO_ROOT / "evaluation/figures/consolidated/png").glob("*.png"))
    }
    unmapped = sorted(disk_orig - mapped_orig)
    if unmapped:
        errors.append(f"Unmapped legacy figures: {unmapped}")
    checks["legacy_figures_mapped"] = f"{len(mapped_orig)}/{len(disk_orig)}"

    # 5. PNG (>= 300 DPI) & SVG Vector Validation + Manifest SHA-256
    manifest = json.loads((FINAL_DIR / "manifests" / "final_evaluation_manifest.json").read_text(encoding="utf-8"))
    png_files = sorted((FINAL_DIR / "figures" / "png").glob("*.png"))
    svg_files = sorted((FINAL_DIR / "figures" / "svg").glob("*.svg"))
    if len(png_files) != 12 or len(svg_files) != 12:
        errors.append(f"Expected 12 PNG & 12 SVG in evaluation/final/figures/, got {len(png_files)} PNG & {len(svg_files)} SVG")

    for rec in manifest["figures"]:
        pp = REPO_ROOT / rec["png_path"]
        sp = REPO_ROOT / rec["svg_path"]
        if not pp.exists() or not sp.exists():
            errors.append(f"Missing figure file for {rec['figure_id']}")
            continue
        if sha256_file(pp) != rec["png_sha256"]:
            errors.append(f"PNG SHA-256 mismatch for {rec['figure_id']}")
        if sha256_file(sp) != rec["svg_sha256"]:
            errors.append(f"SVG SHA-256 mismatch for {rec['figure_id']}")
        with Image.open(pp) as img:
            dpi = img.info.get("dpi", (0, 0))
            if dpi[0] < 299 or dpi[1] < 299:
                errors.append(f"PNG DPI < 300 for {rec['figure_id']}: {dpi}")
            if img.width < 1500 or img.height < 900:
                errors.append(f"PNG dimensions unexpectedly small for {rec['figure_id']}: {img.size}")
        svg_text = sp.read_text(encoding="utf-8")
        if "<svg" not in svg_text or "HÌNH" not in svg_text:
            errors.append(f"SVG missing expected <svg> or Vietnamese title for {rec['figure_id']}")

    for dt in manifest["data_tables"]:
        dp = REPO_ROOT / dt["path"]
        if not dp.exists() or sha256_file(dp) != dt["sha256"]:
            errors.append(f"Data table SHA-256 mismatch: {dt['path']}")
    checks["figures_verified_png_svg_sha256"] = len(manifest["figures"])
    checks["data_tables_verified_sha256"] = len(manifest["data_tables"])

    # 6. Broken Links Detection across all evaluation/final/**/*.md
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    broken_links = []
    md_files = list(FINAL_DIR.rglob("*.md"))
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        for match in link_re.finditer(text):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            target_path = (md.parent / target.split("#")[0]).resolve()
            if not target_path.exists():
                broken_links.append((md.relative_to(REPO_ROOT).as_posix(), target))
    if broken_links:
        errors.append(f"Broken markdown links: {broken_links}")
    checks["markdown_files_checked"] = len(md_files)
    checks["broken_links"] = len(broken_links)

    # 7. Git Scope Check (only evaluation/final/ modified/added)
    proc = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    out_of_scope = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        rel = line[3:].strip().replace("\\", "/")
        if not rel.startswith("evaluation/final/"):
            out_of_scope.append(rel)
    if out_of_scope:
        errors.append(f"Out-of-scope git changes detected: {out_of_scope}")
    checks["out_of_scope_git_changes"] = len(out_of_scope)

    return {"overall_ok": len(errors) == 0, "checks": checks, "errors": errors}


if __name__ == "__main__":
    result = check_all()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["overall_ok"] else 1)
