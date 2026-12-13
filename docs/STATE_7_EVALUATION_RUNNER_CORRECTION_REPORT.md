# State 7 — Evaluation Runner Correction Report

- **Date:** 2026-12-13 (UTC+7)
- **Branch:** `integration/state-6-final`
- **Modified Files:**
  - [telemetry.py](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/backend/app/core/telemetry.py)
  - [llm_client.py](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/backend/app/generation/llm_client.py)
  - [run_live_eval_waves.py](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/scripts/run_live_eval_waves.py)
  - [test_live_eval_runner.py](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/tests/unit/test_live_eval_runner.py)
- **Live LLM Calls Executed:** `0` (`MOCKED_NOT_LIVE` dry-run only; Live Evaluation remains `NOT VERIFIED` until PO budget approval).

---

## 1. Summary of Corrections Implemented

1. **Real Provider Usage & Retry Accounting (`D1–D4` fixed):**
   - Added opt-in `provider_call_records` to `StudyMetrics` (`audit_enabled=True`) and `_last_call_reported_usage` `ContextVar` in `llm_client.py`.
   - Every provider attempt (including retries and multi-stage Quiz/Roadmap inner calls) records exact `stage`, `task`, `attempt`, `is_retry`, `reserved_prompt_tokens`, `reserved_completion_tokens`, `reported_prompt_tokens`, `reported_completion_tokens`, `reported_total_tokens`, `usage_reported`, `status`, and `elapsed_ms`.
   - `aggregate_metrics_usage()` strictly distinguishes:
     - `estimated_case_reservation_tokens` (pre-run planning estimate)
     - `reserved_*_tokens` (exact sum reserved via `llm_client.generate_answer`)
     - `reported_*_tokens` (`int | None`, strictly from actual provider `response.usage`)
     - `usage_status`: `"reported"` | `"partial"` | `"unknown"` | `"no_provider_calls"` | `"mocked_not_live"`
   - Removed all `reservation * 0.7 / 0.3` fake token formulas and hardcoded `provider_attempts=1` / `retry_attempts=0` / `live_llm_calls=1`.

2. **Pre-Provider-Call Cumulative Budget Guard (`D5` fixed):**
   - Added `eval_provider_budget_guard` `ContextVar` in `llm_client.py` checked inside `generate_answer()` immediately BEFORE `provider_budget.acquire(...)` on every attempt.
   - `EvalCallBudgetGuard.before_provider_call(next_call_reservation, stage)` enforces cumulative `max_calls` AND `max_tokens` (`max(reserved, reported) + next_call_reservation`) before every inner stage call and retry, raising `BudgetError("quota_exceeded")` mid-case if exceeded.
   - Incomplete cases halted by quota are NOT marked `completed_ids`, and exact cumulative counters persist atomically across restarts.
   - Added `2` consecutive `provider_unavailable` stop condition (`stop_reason="two_consecutive_provider_unavailable"`).

3. **Un-Truncated Structured Artifacts & Secret Hygiene (`D6` fixed):**
   - Removed `resp.answer[:400]` truncation; `human_review_export_<mode>.json` now stores full `raw_output` (`model_dump(mode="json")`), `citations`, `generation_mode`, `generation_error`, `usage_status`, `provider_attempts`, `retry_attempts`, `reserved_total_tokens`, `reported_total_tokens`, and `verification_traces`.
   - Zero API keys, Authorization headers, or secrets are written to checkpoints, traces, or review exports.

4. **Production Pipeline Parity (`D7` fixed):**
   - Replaced bare `RetrievalEngine().search()` with `ProductionParityRuntimeExecutor`:
     - **Wave 1 (Chat):** `study_request_budget("chat")` + `retrieve_for_study(ChatRequest, req)` + `build_chat_response(..., coverage=coverage)`.
     - **Wave 2 (Quiz):** `study_request_budget("quiz")` + `retrieve_for_quiz(QuizRequest, req)` + `resolve_quiz_concepts(...)` + `generate_quiz(...)`.
     - **Wave 3 (Roadmap):** Mapped `RM_02 -> "Tree"`, `RM_03 -> "Graph"`, executed via `study_request_budget("revision")` + `inventory_for_roadmap(RoadmapRequest, req)` + `generate_roadmap(...)`.
     - **Wave 4 (Non-Judge Tutor):** `TutorService.assist(...)` with `submission_id=None` across all **9/9 enabled Tutor modes**.

5. **Wave 3 & Wave 4 Reconciliation (`D8` fixed):**
   - Waves 1–3 (`--wave all`) = **32 authoritative frozen cases** (`20` HO20 + `10` Quiz + `2` Roadmap `RM_02`/`RM_03`).
   - Wave 4 Non-Judge (`--wave wave4_tutor_non_judge` or `--wave all_including_wave4`) = **12 non-Judge Tutor scenarios** across all 9/9 modes; Judge-dependent cases remain explicitly `BLOCKED_PENDING_STATE_6_5`.

---

## 2. Offline Verification Evidence (`0` Live LLM Calls)

- **`tests/unit/test_live_eval_runner.py` + `tests/unit/test_state7_ground_truth_v2.py`:** **12/12 PASS** (5.43s) covering:
  - Exact authoritative counts (`20 + 10 + 2` + `12` Wave 4 covering 9/9 modes) & fail-closed missing dataset behavior.
  - Multi-factor live approval interlock (`--live --approve-live-budget --approval-token <TOKEN>` + `LIVE_EVAL_APPROVED=1`).
  - Real multi-stage & retry usage accounting (`provider_attempts=3`, `retry_attempts=1`, `reported_total_tokens=1000`) + unreported usage (`reported_total_tokens=None`, `usage_status="unknown"`, `unreported_usage_calls=1`).
  - Per-provider-call mid-case budget guard stopping before stage 3 of a 3-stage case (`executed_calls=2`, `total_completed=0`, `quota_stopped=True`).
  - Full 32-case quota-stop, atomic checkpoint/resume, zero duplicate executions, un-truncated `1,200`-char output preservation, `MOCKED_NOT_LIVE` tagging, and `FingerprintMismatchError` rejection.
  - Two consecutive `provider_unavailable` stop condition.
  - Production pipeline parity test verifying `retrieve_for_study` + `build_chat_response`.
  - C70 E2E runner `_call_groq` hard-block.
- **44-Case Waves 1–4 Dry-Run Smoke (`--wave all_including_wave4`):**
  - `mode="dry_run"`, `live_llm_calls=0`, `newly_processed=44`, `total_completed=44`, `api_attempts=94`, `cumulative_estimated_tokens=285,600`, `cumulative_reserved_tokens=285,600`, `cumulative_reported_tokens=0`, `quota_stopped=False`.
- **Full Backend Offline Regression:** **768 / 768 PASS** (`0` failures, `0` live LLM calls).

---

## 3. Final Preflight Hardening (`runner_schema_version=state7_eval_v3`)

1. **Per-Case Review-Before-Checkpoint Atomicity:** `_persist_review_export()` executes atomically (`os.replace`) **before** `_persist_checkpoint()` after every single completed case, and resume fails closed with `CheckpointIntegrityError` if any `completed_id` lacks a persisted review record (`raw_output`).
2. **Mid-Case `BudgetError` & Exception Accounting Preservation:** `_account_aborted_case()` extracts spent calls/tokens from `guard.last_metrics` (or `guard.case_calls_used`/`guard.case_reserved_tokens`) on any mid-case `BudgetError` or unhandled exception, persists them to `audit_trace_<mode>.jsonl` and `checkpoint_<mode>.json`, and deducts them from remaining budget on resume.
3. **Fail-Closed Candidate Identity (`CandidateIdentityError`):** `compute_candidate_fingerprint()` fails closed if Git `HEAD` (40-hex), `configs/retrieval.mvp.yaml`, `heldout_20_v2.jsonl`, `option_b_manifest.json`, `evaluation/state7/ground_truth/ground_truth_manifest.json` (`state7_v2`), or `data/corpus/system_dsa_v1/manifest.json` (`1.1.0`) cannot be verified.
4. **Wave 4 Scope & Tutor Provider Path Verification:** Wave 4 is explicitly labeled `service_level_non_judge_not_full_http_api` (distinct from full FastAPI HTTP/JWT/PG16 rate-limiter acceptance in State 6.6.6/6.9). Verified `TutorService.assist` → `GroqTutorGateway` → `llm_client.generate_answer` obeys `EvalCallBudgetGuard` and reports exact token usage (`16/16` tests PASS, incl. `PublicTestcase`, `rate_limiter.check`, and `catalog.get_problem_by_id_and_version` contract fixes).
5. **Verified Local Groq Quota Config (`--preflight`, `0` live calls):** `groq_model=openai/gpt-oss-120b`, `groq_api_key_configured=true`, `RPM=30`, `TPM=8,000`, `RPD=1,000`, `TPD=200,000`, `corpus_collection=dsa_chunks_v2_e5`.
