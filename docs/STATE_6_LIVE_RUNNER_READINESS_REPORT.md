# State 6 — Live Evaluation Runner Readiness Report (C68)

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Runner:** `scripts/run_live_eval_waves.py`
- **Tests:** `tests/unit/test_live_eval_runner.py`
- **Live LLM API Calls Executed:** `0`

## 1. Authoritative Dataset Verification (Zero Synthetic Fallback)

| Wave | Authoritative Source | Exact Cases | SHA-256 Prefix | Fail-Closed Behavior |
|---|---|---:|---|---|
| **Wave 1 (Chat HO20)** | `evaluation/state4/datasets/heldout_20_v2.jsonl` | `20` (`HO4-01`..`HO4-20`) | `25b62bd7d0670685` | Raises `FileNotFoundError` / `ValueError` if missing or count != 20 |
| **Wave 2 (Quiz)** | `evaluation/state4/option_b_manifest.json` (`frozen_task5_quiz_matrix`) | `10` (`QZ_01`..`QZ_08` + `QZ_08` & `QZ_03_RAW_VALIDATION` probes) | `f046774771b95229` | Raises `FileNotFoundError` if manifest missing |
| **Wave 3 (Roadmap)** | `evaluation/state4/option_b_manifest.json` (`frozen_task6_legacy_roadmap_subset`) | `2` (`RM_02`, `RM_03`) | `f046774771b95229` | Raises `FileNotFoundError` if manifest missing |
| **Wave 4 (Tutor)** | Deferred (`BLOCKED_PENDING_STATE_6_4_AND_6_5`) | `0` | N/A | Explicitly blocked until State 6.4/6.5 handover |

## 2. Execution Readiness, Budget & Checkpoint Integrity

- **Default Dry-Run Interlock:** Defaults to `dry_run=True` (`0` live calls). Live execution (`_live_runtime_executor` calling real `RetrievalEngine` + `build_chat_response`/`generate_quiz`/`generate_roadmap`) is blocked unless `--live --approve-live-budget --approval-token <TOKEN>` AND `LIVE_EVAL_APPROVED=1` are ALL provided.
- **Persistent Cumulative Budget:** Tracks `api_attempts`, `retry_attempts`, `cumulative_reserved_tokens`, and `cumulative_actual_tokens` per provider call, persists them atomically (`os.replace`) after every case into `checkpoint_dry_run.json` or `checkpoint_live.json`, and reloads them on resume without resetting counters.
- **Fingerprint Verification:** Computes immutable candidate fingerprint from Git `HEAD`, `configs/retrieval.mvp.yaml`, `heldout_20_v2.jsonl`, `option_b_manifest.json`, and E5/BGE model IDs. Rejects resume (`FingerprintMismatchError`) on any mismatch or mode switch (`dry_run` vs `live`).
- **Non-Destructive Exports:** Merges `human_review_export_<mode>.json` by `item_id` (never overwriting prior session outputs) and tags dry-run outputs `MOCKED_NOT_LIVE`.

## 3. Verification Results

- **Full 32-Case Authoritative Dry-Run:** `newly_processed=32`, `total_completed=32`, `api_attempts=32`, `cumulative_reserved_tokens=104,200`, `cumulative_actual_tokens=78,400`, `live_llm_calls=0`.
- **Unit Suite (`tests/unit/test_live_eval_runner.py`):** `4/4 PASS` (authoritative counts & fail-closed, live approval interlock, quota stop + resume counter persistence + zero duplicate execution + fingerprint mismatch rejection, C70 E2E Groq hard-block).
