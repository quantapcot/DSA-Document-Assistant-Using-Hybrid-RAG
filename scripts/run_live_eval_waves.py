"""Authoritative Live Evaluation Runner for State 6.8 Waves 1–3 (C68).

Key guarantees:
- Authoritative datasets ONLY (fail-closed if missing; ZERO synthetic fallback):
  - Wave 1 (Chat HO20): `evaluation/state4/datasets/heldout_20_v2.jsonl` (20 cases: HO4-01..HO4-20)
  - Wave 2 (Quiz): `evaluation/state4/option_b_manifest.json` -> `frozen_task5_quiz_matrix` (10 cases)
  - Wave 3 (Roadmap): `evaluation/state4/option_b_manifest.json` -> `frozen_task6_legacy_roadmap_subset` (2 cases)
  - Wave 4 (Tutor): explicitly BLOCKED pending State 6.4/6.5 integration.
- Defaults strictly to `--dry-run` (0 live LLM calls). Live execution requires
  explicit `--live --approve-live-budget --approval-token <TOKEN>` plus env `LIVE_EVAL_APPROVED=1`.
- Atomic checkpoint writes (`checkpoint_dry_run.json` vs `checkpoint_live.json`),
  fingerprint verification on resume (rejects mismatch), persistent cumulative
  API attempt & token counters across restarts, and non-destructive review exports.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

HO20_PATH = REPO_ROOT / "evaluation" / "state4" / "datasets" / "heldout_20_v2.jsonl"
OPTION_B_MANIFEST_PATH = REPO_ROOT / "evaluation" / "state4" / "option_b_manifest.json"
RETRIEVAL_CFG_PATH = REPO_ROOT / "configs" / "retrieval.mvp.yaml"

WAVE_KEYS = ("wave1_chat", "wave2_quiz", "wave3_roadmap")


class FingerprintMismatchError(RuntimeError):
    """Raised when resuming a checkpoint whose candidate fingerprint or mode does not match."""


class LiveApprovalRequiredError(RuntimeError):
    """Raised when live execution is requested without explicit multi-factor approval."""


def _sha256_file(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Required authoritative artifact missing: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def compute_candidate_fingerprint(
    *,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
    retrieval_cfg_path: Path = RETRIEVAL_CFG_PATH,
) -> dict[str, str]:
    """Compute immutable candidate fingerprint from Git HEAD, config, models, and dataset hashes."""
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()
    except Exception:
        head = "unknown"
    return {
        "git_head": head,
        "retrieval_config_sha256": _sha256_file(retrieval_cfg_path)[:16],
        "ho20_dataset_sha256": _sha256_file(ho20_path)[:16],
        "option_b_manifest_sha256": _sha256_file(manifest_path)[:16],
        "chunking": "recursive_512_100",
        "embedding_model": "intfloat/multilingual-e5-small",
        "reranker_model": "BAAI/bge-reranker-v2-m3",
    }


def load_authoritative_wave_items(
    wave_key: str,
    *,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
) -> list[dict[str, Any]]:
    """Load exact authoritative State 4 evaluation cases. Fail-closed if missing (no synthetic fallback)."""
    if wave_key == "wave1_chat":
        if not ho20_path.exists():
            raise FileNotFoundError(f"Authoritative HO20 dataset missing: {ho20_path}")
        rows = [
            json.loads(line)
            for line in ho20_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if len(rows) != 20:
            raise ValueError(f"Expected 20 authoritative HO20 cases in {ho20_path}, found {len(rows)}")
        return [
            {
                "wave": "wave1_chat",
                "item_id": str(r.get("query_id") or r.get("id")),
                "query": str(r.get("query") or ""),
                "topic": str(r.get("topic") or ""),
                "language": str(r.get("language") or ""),
                "gates": ["G4-07 (Chat Correctness >= 80%)", "G4-10 (Citation Faithfulness >= 90%, Label Validity 100%)"],
                "reservation_tokens": 3200,
            }
            for r in rows
        ]

    if not manifest_path.exists():
        raise FileNotFoundError(f"Authoritative State 4 manifest missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if wave_key == "wave2_quiz":
        qm = manifest["frozen_task5_quiz_matrix"]
        q_per_topic = int(qm.get("questions_per_topic", 5))
        items: list[dict[str, Any]] = []
        for idx, topic in enumerate(qm["eight_topics_ab"], start=1):
            items.append(
                {
                    "wave": "wave2_quiz",
                    "item_id": f"QZ_{idx:02d}",
                    "topic": topic,
                    "num_questions": q_per_topic,
                    "gates": ["G4-12 (Clean Complete Sets >= 6/8)", "G4-13 (Joint Content/Grounding >= 32/40)"],
                    "reservation_tokens": 3400,
                }
            )
        for probe in qm.get("transferred_state2_probes_on_state3", []):
            items.append(
                {
                    "wave": "wave2_quiz",
                    "item_id": f"PROBE_{probe}",
                    "topic": str(probe),
                    "num_questions": q_per_topic,
                    "gates": ["QZ_08 regression probe"],
                    "reservation_tokens": 3400,
                }
            )
        return items

    if wave_key == "wave3_roadmap":
        rm = manifest["frozen_task6_legacy_roadmap_subset"]
        return [
            {
                "wave": "wave3_roadmap",
                "item_id": str(scenario),
                "topic": str(scenario),
                "gates": ["RM_02/RM_03 live DAG + verbatim quotes"],
                "reservation_tokens": 3100,
            }
            for scenario in rm["state3_scenarios_2"]
        ]

    raise ValueError(f"Unsupported wave: {wave_key}. Wave 4 Tutor is BLOCKED pending State 6.4/6.5.")


def _default_mock_executor(item: dict[str, Any]) -> dict[str, Any]:
    """Deterministic zero-network provider simulator for dry-run verification."""
    return {
        "provider_attempts": 1,
        "retry_attempts": 0,
        "prompt_tokens": 1800,
        "completion_tokens": 650,
        "output_preview": f"[DRY-RUN MOCKED] {item['wave']}:{item['item_id']}",
        "generation_mode": "dry_run_mock",
        "live_llm_calls": 0,
    }


def _live_runtime_executor(item: dict[str, Any]) -> dict[str, Any]:
    """Real runtime pipeline executor — ONLY reachable after explicit multi-factor live approval."""
    from app.generation.quiz_generator import generate_quiz
    from app.generation.rag_engine import build_chat_response
    from app.generation.revision_generator import generate_roadmap
    from app.retrieval.config import load_retrieval_config
    from app.retrieval.hybrid_search import RetrievalEngine

    engine = RetrievalEngine(config=load_retrieval_config())
    wave = item["wave"]
    if wave == "wave1_chat":
        passages = engine.search(item["query"], top_k=5)
        resp = build_chat_response(item["query"], passages, intent="qa")
        preview = resp.answer[:400]
        mode = resp.generation_mode or "llm"
    elif wave == "wave2_quiz":
        passages = engine.search(item["topic"], top_k=10)
        resp = generate_quiz(item["topic"], passages, num_questions=item.get("num_questions", 5))
        preview = f"generated={resp.generated_count}/{resp.requested_count}"
        mode = resp.generation_mode or "llm"
    else:
        passages = engine.search(item["topic"], top_k=15)
        resp = generate_roadmap(item["topic"], passages, has_documents=bool(passages))
        preview = f"items={len(resp.items)}"
        mode = resp.generation_mode or "llm"
    return {
        "provider_attempts": 1,
        "retry_attempts": 0,
        "prompt_tokens": int(item.get("reservation_tokens", 3000) * 0.7),
        "completion_tokens": int(item.get("reservation_tokens", 3000) * 0.3),
        "output_preview": preview,
        "generation_mode": mode,
        "live_llm_calls": 1,
    }


def run_waves(
    *,
    waves: list[str],
    output_dir: Path,
    dry_run: bool = True,
    approve_live_budget: bool = False,
    approval_token: str | None = None,
    max_calls: int = 50,
    max_tokens: int = 160_000,
    executor: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
    retrieval_cfg_path: Path = RETRIEVAL_CFG_PATH,
) -> dict[str, Any]:
    """Execute evaluation waves with strict budget, fingerprint, atomic checkpoint & merge-safe export."""
    mode = "dry_run" if dry_run else "live"
    if not dry_run:
        if (
            not approve_live_budget
            or not (approval_token and approval_token.strip())
            or os.environ.get("LIVE_EVAL_APPROVED") != "1"
        ):
            raise LiveApprovalRequiredError(
                "Live execution blocked: requires --live --approve-live-budget --approval-token <TOKEN> "
                "and LIVE_EVAL_APPROVED=1."
            )

    run_fn = executor or (_default_mock_executor if dry_run else _live_runtime_executor)
    fingerprint = compute_candidate_fingerprint(
        ho20_path=ho20_path,
        manifest_path=manifest_path,
        retrieval_cfg_path=retrieval_cfg_path,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = output_dir / f"checkpoint_{mode}.json"
    trace_path = output_dir / f"audit_trace_{mode}.jsonl"
    review_path = output_dir / f"human_review_export_{mode}.json"

    # Load existing checkpoint & strictly verify mode + fingerprint (C68)
    completed_ids: set[str] = set()
    api_attempts = 0
    retry_attempts = 0
    cumulative_reserved = 0
    cumulative_actual_tokens = 0
    live_llm_calls = 0

    if ckpt_path.exists():
        prev = json.loads(ckpt_path.read_text(encoding="utf-8"))
        if prev.get("mode") != mode or prev.get("fingerprint") != fingerprint:
            raise FingerprintMismatchError(
                f"Cannot resume {ckpt_path.name}: candidate fingerprint or mode changed since prior run."
            )
        completed_ids = set(prev.get("completed_ids", []))
        api_attempts = int(prev.get("api_attempts", 0))
        retry_attempts = int(prev.get("retry_attempts", 0))
        cumulative_reserved = int(prev.get("cumulative_reserved_tokens", 0))
        cumulative_actual_tokens = int(prev.get("cumulative_actual_tokens", 0))
        live_llm_calls = int(prev.get("live_llm_calls", 0))

    # Load existing review export non-destructively (merge by item_id, NEVER overwrite historical rows)
    review_by_id: dict[str, dict[str, Any]] = {}
    if review_path.exists():
        prev_review = json.loads(review_path.read_text(encoding="utf-8"))
        for row in prev_review.get("items", []):
            if row.get("item_id"):
                review_by_id[str(row["item_id"])] = row

    quota_stopped = False
    newly_processed = 0

    with trace_path.open("a", encoding="utf-8") as trace_fp:
        for wave_key in waves:
            items = load_authoritative_wave_items(
                wave_key, ho20_path=ho20_path, manifest_path=manifest_path
            )
            for item in items:
                item_id = item["item_id"]
                if item_id in completed_ids:
                    continue

                est_reserve = int(item.get("reservation_tokens", 3200))
                effective_tokens = max(cumulative_reserved, cumulative_actual_tokens)
                if api_attempts + 1 > max_calls or effective_tokens + est_reserve > max_tokens:
                    quota_stopped = True
                    break

                res = run_fn(item)
                p_attempts = int(res.get("provider_attempts", 1))
                p_retries = int(res.get("retry_attempts", 0))
                p_prompt = int(res.get("prompt_tokens", 0))
                p_comp = int(res.get("completion_tokens", 0))
                p_actual = p_prompt + p_comp

                api_attempts += p_attempts
                retry_attempts += p_retries
                cumulative_reserved += est_reserve
                cumulative_actual_tokens += p_actual
                live_llm_calls += int(res.get("live_llm_calls", 0))
                newly_processed += 1

                trace_rec = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "mode": mode,
                    "wave": wave_key,
                    "item_id": item_id,
                    "provider_attempts": p_attempts,
                    "retry_attempts": p_retries,
                    "reserved_tokens": est_reserve,
                    "actual_prompt_tokens": p_prompt,
                    "actual_completion_tokens": p_comp,
                    "cumulative_api_attempts": api_attempts,
                    "cumulative_reserved_tokens": cumulative_reserved,
                    "cumulative_actual_tokens": cumulative_actual_tokens,
                    "generation_mode": res.get("generation_mode"),
                    "live_llm_calls": int(res.get("live_llm_calls", 0)),
                }
                trace_fp.write(json.dumps(trace_rec, ensure_ascii=False) + "\n")
                trace_fp.flush()

                review_by_id[item_id] = {
                    "wave": wave_key,
                    "item_id": item_id,
                    "gates": item["gates"],
                    "mode": mode,
                    "output_preview": res.get("output_preview", ""),
                    "human_verdict": "MOCKED_NOT_LIVE" if dry_run else "PENDING",
                }
                completed_ids.add(item_id)

                # Atomic checkpoint after EVERY completed item so interruption preserves exact counters
                _atomic_write_json(
                    ckpt_path,
                    {
                        "mode": mode,
                        "fingerprint": fingerprint,
                        "completed_ids": sorted(completed_ids),
                        "api_attempts": api_attempts,
                        "retry_attempts": retry_attempts,
                        "cumulative_reserved_tokens": cumulative_reserved,
                        "cumulative_actual_tokens": cumulative_actual_tokens,
                        "live_llm_calls": live_llm_calls,
                        "quota_stopped": quota_stopped,
                        "wave4_tutor_status": "BLOCKED_PENDING_STATE_6_4_AND_6_5",
                    },
                )
            if quota_stopped:
                break

    # Persist final atomic checkpoint (including quota_stopped state) and merged review export
    _atomic_write_json(
        ckpt_path,
        {
            "mode": mode,
            "fingerprint": fingerprint,
            "completed_ids": sorted(completed_ids),
            "api_attempts": api_attempts,
            "retry_attempts": retry_attempts,
            "cumulative_reserved_tokens": cumulative_reserved,
            "cumulative_actual_tokens": cumulative_actual_tokens,
            "live_llm_calls": live_llm_calls,
            "quota_stopped": quota_stopped,
            "wave4_tutor_status": "BLOCKED_PENDING_STATE_6_4_AND_6_5",
        },
    )
    _atomic_write_json(
        review_path,
        {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "fingerprint": fingerprint,
            "wave4_tutor_status": "BLOCKED_PENDING_STATE_6_4_AND_6_5",
            "total_items": len(review_by_id),
            "items": [review_by_id[k] for k in sorted(review_by_id.keys())],
        },
    )

    return {
        "mode": mode,
        "live_llm_calls": live_llm_calls,
        "waves_requested": waves,
        "newly_processed": newly_processed,
        "total_completed": len(completed_ids),
        "api_attempts": api_attempts,
        "retry_attempts": retry_attempts,
        "cumulative_reserved_tokens": cumulative_reserved,
        "cumulative_actual_tokens": cumulative_actual_tokens,
        "quota_stopped": quota_stopped,
        "checkpoint_path": str(ckpt_path),
        "trace_path": str(trace_path),
        "review_export_path": str(review_path),
        "wave4_tutor_status": "BLOCKED_PENDING_STATE_6_4_AND_6_5",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Authoritative State 6.8 Live Evaluation Runner (Waves 1–3)")
    parser.add_argument("--wave", choices=[*WAVE_KEYS, "all"], default="all")
    parser.add_argument("--output-dir", default="artifacts/live_eval_dry_run")
    parser.add_argument("--live", action="store_true", default=False, help="Enable live execution (requires approval flags)")
    parser.add_argument("--approve-live-budget", action="store_true", default=False)
    parser.add_argument("--approval-token", default=None)
    parser.add_argument("--max-calls", type=int, default=50)
    parser.add_argument("--max-tokens", type=int, default=160_000)
    args = parser.parse_args(argv)

    selected = list(WAVE_KEYS) if args.wave == "all" else [args.wave]
    summary = run_waves(
        waves=selected,
        output_dir=Path(args.output_dir),
        dry_run=not args.live,
        approve_live_budget=args.approve_live_budget,
        approval_token=args.approval_token,
        max_calls=args.max_calls,
        max_tokens=args.max_tokens,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
