# State 7 — Corrected Live Evaluation Budget Plan & Execution Runbook

- **Date:** 2026-12-13 (UTC+7)
- **Branch:** `integration/state-6-final`
- **Runner:** [run_live_eval_waves.py](file:///d:/DSA-Document-Assistant-Using-Hybrid-RAG/scripts/run_live_eval_waves.py) (`runner_schema_version=state7_eval_v3`)
- **Verified Local Groq Config (`--preflight`, `0` live calls):** `openai/gpt-oss-120b`, `RPM=30`, `TPM=8,000`, `RPD=1,000`, `TPD=200,000` (`groq_api_key_configured=true`)
- **Execution Status:** **`PROPOSED CAPS — AWAITING PROJECT OWNER BUDGET APPROVAL`** (`0` live LLM calls executed; NOT yet PO-approved)
- **Hard Governance Rules:**
  - ZERO HO20 tuning.
  - ZERO self-issued approval tokens.
  - Per-provider-call cumulative budget guard (`EvalCallBudgetGuard`) enforced BEFORE every inner stage call and retry.
  - `concurrency = 1` (sequential single-process execution with `ProviderBudget` RPM/TPM/RPD/TPD & header-driven pacing).

---

## 1. Reconciled Wave Budget Matrix (Runs vs Inner API Calls vs Retry Headroom)

| Wave | Scope & Authoritative Source | Evaluation Runs | Est. Inner API Calls (No Retry) | Approved Hard Call Cap (`--max-calls`, incl. ~25% retry headroom) | Est. Reserved Tokens | Approved Hard Token Cap (`--max-tokens`) | Authoritative Acceptance Gates |
|---|---|---:|---:|---:|---:|---:|---|
| **Wave 1 (P1)** | **Chat HO20** (`evaluation/state4/datasets/heldout_20_v2.jsonl`) | **20** (`HO4-01..HO4-20`) | `20` | **`26`** | `~64,000` | **`85,000`** | `G4-07` Chat Correctness `>= 80%`; `G4-10` Citation Faithfulness `>= 90%` & Label Validity `100%` |
| **Wave 2 (P2)** | **Quiz Matrix** (`option_b_manifest.json -> frozen_task5_quiz_matrix`) | **10** (`QZ_01..QZ_08` + `2` probes) | `45–55` | **`70`** | `~140,000` | **`180,000`** | `G4-12` Clean Complete Sets `>= 6/8`; `G4-13` Joint Content/Grounding `>= 32/40`; `QZ_08` probe |
| **Wave 3 (P3)** | **Roadmap Frozen** (`option_b_manifest.json -> frozen_task6_legacy_roadmap_subset`) | **2** (`RM_02=Tree`, `RM_03=Graph`) | `12–16` | **`22`** | `~36,000` | **`50,000`** | `100%` mandatory KU coverage, valid pedagogical DAG, `100%` verbatim quotes *(Note: `RM_04`/`RM_05` excluded as non-authoritative diagnostic probes)* |
| **Subtotal Waves 1–3** | **Authoritative State 4/6.8 Live Gates** | **32 runs** | **`77–91` calls** | **`118` calls** | **`~240,000` tok** | **`315,000` tok** | Run sequentially per wave with separate atomic checkpoints & daily Groq TPD pacing |
| **Wave 4 (P4)** | **AI Code Tutor — Service-Level Non-Judge Scope** (`9/9` enabled modes, `submission_id=None`; distinct from full HTTP API acceptance) | **12** (`TUT_01..TUT_12`) | `12` | **`16`** | `~45,600` | **`55,000`** | Schema/provenance `100%`, anti-spoiler L1–L3, Required-RAG grounding & abstention (requires `TUTOR_RAG_ENABLED=true` + Qdrant System KB `1.1.0`), zero Judge fabrication |
| **Wave 4 (Judge)** | **AI Code Tutor — Judge Scope (`6.6.2B` / `6.6.6` Judge)** | `0` | `0` | `0` | `0` | `0` | **`BLOCKED_PENDING_STATE_6_5`** |
| **GRAND TOTAL (Waves 1–4 Non-Judge)** | **Full State 7 Pre-Judge Live Scope** | **44 runs** | **`89–103` calls** | **`134` calls** | **`~285,600` tok** | **`370,000` tok** | **Split across 2 UTC days if Groq TPD cap is `200,000` tok/day** |

> [!IMPORTANT]
> **TPD / Daily Cap Disclosure:** If the configured Groq tier enforces `200,000` tokens/day (`GROQ_TOKENS_PER_DAY=200000`), execute **Wave 1 + Wave 3 + Wave 4** on Day 1 (`<= 190,000` cap) and **Wave 2 (Quiz)** on Day 2 (`<= 180,000` cap), relying on `checkpoint_live.json` for safe resume with zero duplicate executions.

---

## 2. Exact Live Execution Commands (Run ONLY After Project Owner Approval)

Replace `<PO_APPROVAL_TOKEN>` with the token issued by the Project Owner and ensure `GROQ_API_KEY`, `GROQ_TOKENS_PER_MINUTE`, `GROQ_REQUESTS_PER_MINUTE`, `GROQ_REQUESTS_PER_DAY`, and `GROQ_TOKENS_PER_DAY` are set in the shell environment (never committed to Git):

```powershell
# 0. Pre-flight: set multi-factor approval env var (ONLY after Project Owner sign-off)
$env:LIVE_EVAL_APPROVED = "1"

# 1. Wave 1 — Chat HO20 (20 authoritative cases, hard cap 26 calls / 85,000 tokens)
.\.venv\Scripts\python.exe scripts\run_live_eval_waves.py `
  --wave wave1_chat `
  --output-dir artifacts\state7_live_eval\wave1_chat `
  --live --approve-live-budget --approval-token "<PO_APPROVAL_TOKEN>" `
  --max-calls 26 --max-tokens 85000

# 2. Wave 2 — Quiz Matrix (10 authoritative cases, hard cap 70 calls / 180,000 tokens)
.\.venv\Scripts\python.exe scripts\run_live_eval_waves.py `
  --wave wave2_quiz `
  --output-dir artifacts\state7_live_eval\wave2_quiz `
  --live --approve-live-budget --approval-token "<PO_APPROVAL_TOKEN>" `
  --max-calls 70 --max-tokens 180000

# 3. Wave 3 — Roadmap Frozen Subset (RM_02=Tree, RM_03=Graph; hard cap 22 calls / 50,000 tokens)
.\.venv\Scripts\python.exe scripts\run_live_eval_waves.py `
  --wave wave3_roadmap `
  --output-dir artifacts\state7_live_eval\wave3_roadmap `
  --live --approve-live-budget --approval-token "<PO_APPROVAL_TOKEN>" `
  --max-calls 22 --max-tokens 50000

# 4. Wave 4 — AI Code Tutor Non-Judge (12 scenarios across 9/9 modes; hard cap 16 calls / 55,000 tokens)
.\.venv\Scripts\python.exe scripts\run_live_eval_waves.py `
  --wave wave4_tutor_non_judge `
  --output-dir artifacts\state7_live_eval\wave4_tutor `
  --live --approve-live-budget --approval-token "<PO_APPROVAL_TOKEN>" `
  --max-calls 16 --max-tokens 55000
```

---

## 3. Automated Stop Conditions & Post-Run Audit
- **Immediate Halt:** Runner halts immediately on `quota_exceeded` (either pre-call `EvalCallBudgetGuard` or Groq 429/402 quota) OR `2` consecutive `provider_unavailable` errors after retry, persisting `checkpoint_live.json` atomically.
- **Usage Transparency:** `audit_trace_live.jsonl` and `human_review_export_live.json` record `estimated_case_reservation_tokens`, `reserved_*_tokens`, `reported_*_tokens`, `usage_status`, `unreported_usage_calls`, and complete un-truncated `raw_output` for independent human scoring.
