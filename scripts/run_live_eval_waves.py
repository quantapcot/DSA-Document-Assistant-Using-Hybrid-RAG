"""Offline-verified Live Evaluation Runner for State 6.8 Waves 1–3 (Phase 6).

Safety interlock:
- Defaults to `--dry-run` (mocked provider, strictly 0 live LLM calls).
- Never modifies frozen datasets, qrels, judgments, or State 4 closure tags.
- Never tunes parameters on HO20.
- Wave 4 (AI Code Tutor) remains explicitly PENDING_INTEGRATION until State 6.4/6.5 handover.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

WAVE_DEFINITIONS: dict[str, dict[str, Any]] = {
    "wave1_chat": {
        "name": "Wave 1 — Chat Groundedness & Citation Faithfulness (HO20)",
        "gates": ["G4-07 (Chat Correctness >= 80%)", "G4-10 (Citation Faithfulness >= 90%, Label Validity 100%)"],
        "dataset_path": "data/evaluation/state4_frozen/ho20_queries.jsonl",
        "estimated_calls": 20,
        "estimated_tokens_per_call": 3200,
    },
    "wave2_quiz": {
        "name": "Wave 2 — Quiz Clean Sets & Joint Pass Rate (QZ_01–QZ_08)",
        "gates": ["G4-12 (Clean Complete Sets >= 6/8)", "G4-13 (Joint Content/Grounding >= 32/40)"],
        "dataset_path": "data/evaluation/state4_frozen/quiz_topics.json",
        "estimated_calls": 18,
        "estimated_tokens_per_call": 3400,
    },
    "wave3_roadmap": {
        "name": "Wave 3 — Learning Roadmap Live Coverage & Verbatim Quotes",
        "gates": ["RM_02/RM_03 live DAG + verbatim quotes"],
        "dataset_path": "data/evaluation/state4_frozen/roadmap_queries.json",
        "estimated_calls": 4,
        "estimated_tokens_per_call": 3100,
    },
}


def compute_candidate_fingerprint() -> dict[str, str]:
    """Compute immutable candidate fingerprint (Git HEAD + retrieval config hash)."""
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()
    except Exception:
        head = "unknown"
    cfg_path = REPO_ROOT / "backend" / "configs" / "retrieval_e5.json"
    cfg_sha = (
        hashlib.sha256(cfg_path.read_bytes()).hexdigest()[:16]
        if cfg_path.exists()
        else "default-config"
    )
    return {
        "git_head": head,
        "retrieval_config_sha256_prefix": cfg_sha,
        "chunking": "recursive_512_100",
        "embedding_model": "intfloat/multilingual-e5-small",
        "reranker_model": "BAAI/bge-reranker-v2-m3",
    }


def load_wave_items(wave_key: str) -> list[dict[str, Any]]:
    meta = WAVE_DEFINITIONS[wave_key]
    path = REPO_ROOT / meta["dataset_path"]
    if path.exists():
        if path.suffix == ".jsonl":
            return [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return raw
        if isinstance(raw, dict):
            for key in ("items", "queries", "topics"):
                if isinstance(raw.get(key), list):
                    return raw[key]
    # Deterministic dry-run synthetic manifest fallback when external frozen file is absent
    return [
        {"item_id": f"{wave_key}_{i + 1:02d}", "query": f"Dry-run item #{i + 1} for {wave_key}"}
        for i in range(min(3, meta["estimated_calls"]))
    ]


def run_waves(
    *,
    waves: list[str],
    output_dir: Path,
    dry_run: bool,
    max_calls: int,
    max_tokens: int,
) -> dict[str, Any]:
    if not dry_run:
        raise RuntimeError(
            "Live Groq calls are disabled in pre-integration verification. Pass --dry-run."
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = output_dir / "checkpoint.json"
    trace_path = output_dir / "audit_trace.jsonl"
    review_path = output_dir / "human_review_export.json"

    completed_ids: set[str] = set()
    if ckpt_path.exists():
        prev = json.loads(ckpt_path.read_text(encoding="utf-8"))
        completed_ids = set(prev.get("completed_ids", []))

    fingerprint = compute_candidate_fingerprint()
    api_attempts = 0
    cumulative_tokens = 0
    quota_stopped = False
    review_rows: list[dict[str, Any]] = []

    with trace_path.open("a", encoding="utf-8") as trace_fp:
        for wave_key in waves:
            meta = WAVE_DEFINITIONS[wave_key]
            items = load_wave_items(wave_key)
            est_tok = int(meta["estimated_tokens_per_call"])

            for idx, item in enumerate(items):
                item_id = str(item.get("item_id") or item.get("id") or f"{wave_key}_{idx + 1:02d}")
                if item_id in completed_ids:
                    continue
                if api_attempts + 1 > max_calls or cumulative_tokens + est_tok > max_tokens:
                    quota_stopped = True
                    break

                api_attempts += 1
                cumulative_tokens += est_tok
                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "mode": "dry_run_mocked_provider",
                    "wave": wave_key,
                    "item_id": item_id,
                    "reserved_tokens": est_tok,
                    "cumulative_tokens": cumulative_tokens,
                    "api_attempt_number": api_attempts,
                    "status": "mocked_ok",
                    "live_llm_calls": 0,
                }
                trace_fp.write(json.dumps(record, ensure_ascii=False) + "\n")
                review_rows.append(
                    {
                        "wave": wave_key,
                        "item_id": item_id,
                        "gates": meta["gates"],
                        "candidate_output": "[DRY-RUN MOCKED OUTPUT — NOT FOR HUMAN GRADING]",
                        "human_verdict": "PENDING",
                    }
                )
                completed_ids.add(item_id)

            ckpt_path.write_text(
                json.dumps(
                    {
                        "fingerprint": fingerprint,
                        "completed_ids": sorted(completed_ids),
                        "api_attempts": api_attempts,
                        "cumulative_tokens": cumulative_tokens,
                        "quota_stopped": quota_stopped,
                        "wave4_tutor_status": "PENDING_INTEGRATION_STATE_6_4_AND_6_5",
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            if quota_stopped:
                break

    review_path.write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "mode": "dry_run",
                "fingerprint": fingerprint,
                "wave4_tutor_status": "PENDING_INTEGRATION_STATE_6_4_AND_6_5",
                "items": review_rows,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return {
        "mode": "dry_run",
        "live_llm_calls": 0,
        "waves_executed": waves,
        "items_processed": len(review_rows),
        "api_attempts": api_attempts,
        "cumulative_tokens_reserved": cumulative_tokens,
        "quota_stopped": quota_stopped,
        "checkpoint_path": str(ckpt_path),
        "trace_path": str(trace_path),
        "review_export_path": str(review_path),
        "wave4_tutor_status": "PENDING_INTEGRATION_STATE_6_4_AND_6_5",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="State 6.8 Live Evaluation Runner (Waves 1–3)")
    parser.add_argument("--wave", choices=["wave1_chat", "wave2_quiz", "wave3_roadmap", "all"], default="all")
    parser.add_argument("--output-dir", default="artifacts/live_eval_dry_run")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--max-calls", type=int, default=50)
    parser.add_argument("--max-tokens", type=int, default=160000)
    args = parser.parse_args(argv)

    selected = list(WAVE_DEFINITIONS.keys()) if args.wave == "all" else [args.wave]
    summary = run_waves(
        waves=selected,
        output_dir=Path(args.output_dir),
        dry_run=args.dry_run,
        max_calls=args.max_calls,
        max_tokens=args.max_tokens,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
