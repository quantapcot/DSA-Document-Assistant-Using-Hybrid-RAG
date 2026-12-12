# State 7 — Evaluation Runner Integrity Audit

- **Date:** 2026-12-13 (UTC+7)
- **Branch:** `integration/state-6-final`
- **Audited Target:** `scripts/run_live_eval_waves.py` (baseline SHA `02ecda1971a5def127175254e6beddaf66ed47bc`)
- **Related Plans & Artifacts Audited:**
  - `docs/STATE_6_CONSOLIDATED_LIVE_EVALUATION_PLAN.md`
  - `docs/STATE_6_LIVE_RUNNER_READINESS_REPORT.md`
  - `docs/STATE_6_8_4_LIVE_EVALUATION_PLAN.md`
  - `evaluation/state4/option_b_manifest.json`
  - `evaluation/state4/datasets/heldout_20_v2.jsonl`
  - `backend/app/generation/llm_client.py`, `backend/app/core/telemetry.py`, `backend/app/orchestration/request_flow.py`
- **Live LLM Calls Executed During Audit:** `0`

---

## 1. Critical Defects Confirmed in Baseline `_live_runtime_executor()`

| # | Defect | Baseline Evidence (`scripts/run_live_eval_waves.py` @ `02ecda1`) | Risk / Impact on State 7 |
|---|---|---|---|
| **D1** | Hardcoded `provider_attempts = 1` | Line 200: `"provider_attempts": 1` | Under-counts multi-stage Quiz (`4–6` inner calls/case) and Roadmap (`6–9` inner calls/case) by 4–9x; breaks call-cap enforcement. |
| **D2** | Hardcoded `retry_attempts = 0` | Line 201: `"retry_attempts": 0` | Hides Groq `429`/`5xx`/timeout retries; obscures real rate-limit pressure. |
| **D3** | Estimated tokens reported as actuals (`0.7 / 0.3`) | Lines 202–203: `int(reservation * 0.7)` & `int(reservation * 0.3)` written to `actual_prompt_tokens` / `actual_completion_tokens` | Corrupts financial/quota audit trail; violates honesty when provider omits `response.usage`. |
| **D4** | Hardcoded `live_llm_calls = 1` | Line 206: `"live_llm_calls": 1` | Misreports actual outbound API calls when retries or multi-stage calls occur or when abstention makes `0` LLM calls. |
| **D5** | Pre-case budget check only (not per provider call) | Line 293: checked once per case before `run_fn(item)` | A single Quiz/Roadmap case making 5–9 inner LLM calls could breach `max_calls` or `max_tokens` mid-case. |
| **D6** | Truncated Chat output (`400` chars) & missing Quiz/Roadmap payloads | Line 187 (`resp.answer[:400]`), Lines 192 & 197 (count previews only) | Insufficient artifacts for authoritative human scoring (`G4-07`, `G4-10`, `G4-12`, `G4-13`, 5D Roadmap rubric). |
| **D7** | Production pipeline parity broken | Lines 182–198 called bare `RetrievalEngine().search()` directly instead of `retrieve_for_study` / `retrieve_for_quiz` / `inventory_for_roadmap` | Bypassed intent routing, query rewrite, packed context budget, source-quality defect filtering, and `StudyMetrics`. Also passed literal `"RM_02"` instead of `"Tree"`. |
| **D8** | Wave 3 & Wave 4 scope mismatch | Consolidated plan listed `RM_02–RM_05` (`4` runs) vs `option_b_manifest.json` (`2` frozen scenarios `RM_02`, `RM_03`); Wave 4 Tutor was hard-blocked even for non-Judge modes after State 6.6.5 completion. | Ambiguous authoritative denominator and inability to evaluate the 9/9 completed non-Judge Tutor modes. |

---

## 2. Dataset & Gate Reconciliation Findings

| Wave | Authoritative Frozen Source | Authoritative Runs | Reconciled Status |
|---|---|---:|---|
| **Wave 1 (Chat HO20)** | `evaluation/state4/datasets/heldout_20_v2.jsonl` | **20** (`HO4-01..HO4-20`) | **Exact match.** Gates: `G4-07 >= 80%`, `G4-10 >= 90%` & `100%` label validity. |
| **Wave 2 (Quiz)** | `evaluation/state4/option_b_manifest.json` (`frozen_task5_quiz_matrix`) | **10** (`QZ_01..QZ_08` + `PROBE_QZ_08` + `PROBE_QZ_03_RAW_VALIDATION`) | **Exact match.** Gates: `G4-12 >= 6/8` clean complete sets, `G4-13 >= 32/40` joint PASS, `QZ_08` regression probe. |
| **Wave 3 (Roadmap)** | `evaluation/state4/option_b_manifest.json` (`frozen_task6_legacy_roadmap_subset`) | **2** (`RM_02="Tree"`, `RM_03="Graph"`) | **Reconciled:** `RM_04` & `RM_05` in `STATE_6_8_4_LIVE_EVALUATION_PLAN.md` are **supplementary diagnostic probes only** — excluded from the authoritative Wave 3 denominator so frozen State 4 scope is never altered. |
| **Wave 4 (Non-Judge Tutor)** | `scripts/run_live_eval_waves.py` (`WAVE4_NON_JUDGE_SCENARIOS`) | **12** across all **9/9** enabled modes (`submission_id=None`) | **Enabled on `integration/state-6-final`.** Judge-dependent cases (`6.6.2B`, `6.6.6` Judge) remain strictly **`BLOCKED_PENDING_STATE_6_5`**. |

---

## 3. Audit Conclusion

Baseline runner `scripts/run_live_eval_waves.py` was **NOT safe for live State 7 execution** due to defects D1–D8. All 8 defects have been remediated and verified offline (see [STATE_7_EVALUATION_RUNNER_CORRECTION_REPORT.md](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/docs/STATE_7_EVALUATION_RUNNER_CORRECTION_REPORT.md)).
