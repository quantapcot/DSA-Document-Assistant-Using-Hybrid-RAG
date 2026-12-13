# State 6 — Final Integration & Deadline-Driven Execution Plan

- **Date:** 2026-12-13 (Updated after Pre-Judge Integration on `integration/state-6-final`)
- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Target Code Freeze:** End of day **2026-12-15**
- **Submission Deadline:** **2026-12-16**
- **Final Presentation:** **2026-12-17**

---

## 1. Actual GitHub Branch & PR Status (Audited 2026-12-12)

| Branch / Ref | HEAD SHA | Status vs `origin/main` | Readiness |
|---|---|---|---|
| `origin/main` | `df9cb3c33f` | Baseline (PR `#26` State 6.1 + PR `#28`/`#29` State 6.3) | `PROTECTED` |
| `origin/feat/state-6-coding-workspace` (State 6.4) | `bf84a34d58` | `1` commit ahead, `0` behind `main` (`20` files) | **`MERGE READY`** (PO manual + `67` Vitest + `18` Playwright reported PASS) |
| `origin/feat/state-6-support` (6.6/6.7/6.8/7-prep) | `d06684a306` | `35` commits ahead, `0` behind `main` | **`PRE-INTEGRATION VERIFIED`** (`760/760` Backend + `66/66` Frontend + `15/15` Golden/Practice PG16 + `15/15` Learning PG16 + Real Edge E2E PASS) |
| State 6.5 (Code Execution & Judging) | `N/A` | **`0` branches, `0` commits, `0` PRs on GitHub** | **`HANDOVER PENDING (BLOCKER)`** |
| Tag `state-4-evaluation-closed-v1` | `b37e13c59c` | Immutable State 4 closure baseline | `INTACT` |

## 2. Integration Dependency & Conflict Matrix

### 2.1 File Overlap Audit (`origin/feat/state-6-coding-workspace` vs `feat/state-6-support`)
- **Backend overlap:** **`0` files**
- **Alembic / Schema overlap:** **`0` files** (`backend/alembic/versions/` stays untouched at `6a03`; State 6.7 uses independent `LearningBase` + DDL `6c02`, completely conflict-free with State 6.5's upcoming `6a04`!)
- **Frontend overlap:** **ONLY `2` files** with non-overlapping trivial hunks:
  1. `frontend/web/src/App.tsx` (State 6.4 adds `clearDraftFallback` in `PracticeAuthCacheSync`; `support` adds `/dashboard` route).
  2. `frontend/web/src/components/shared/AppShell.tsx` (State 6.4 adds `isPracticeDetail` width `max-w-[100rem]`; `support` adds `isDashboardPage` + `Bảng điều khiển` nav link).

### 2.2 Sub-State Dependency Matrix

| Item | Depends On | Current Status | Can Start Now? |
|---|---|---|---|
| **6.6.5 Frontend Tutor Panel** | Merge State 6.4 (`bf84a34`) into `integration/state-6-final` | **`VERIFIED` (`06e7bfb`, `2c30368`)** | Completed on `integration/state-6-final` |
| **6.6.2B Real JudgeResultAdapter** | State 6.5 handover (`Run/Submit API` + `6a04`) | `BLOCKED` | No — requires verified State 6.5 contract |
| **6.7.6 Coding Practice Progress** | State 6.4 + State 6.5 (`submissions` table/API) | `BLOCKED` | No — requires verified State 6.5 schema |
| **6.9 Full Docker Compose E2E** | `6.4` + `6.5` (or explicit scoped fallback) + `6.6.5` | **`PARTIAL — PRE-JUDGE VERIFIED` (`71ca75e`)** | Pre-Judge Real Edge Full-Stack E2E PASS; Judge E2E waits State 6.5 |
| **State 7 Human Validation (8 concepts + 5 neg controls)** | Human reviewer sign-off (PO / QA) | `READY_FOR_HUMAN` | **YES — Zero code dependency!** |
| **State 7 Live Evaluation Waves 1–3** | PO live Groq budget approval (`~42` calls) | `RUNNER_READY` | **YES — Immediately upon PO budget sign-off!** |
| **State 7 Live Evaluation Wave 4 (Tutor)** | `6.6.5` (+ `6.6.2B` if 6.5 arrives) + PO budget | `PENDING` | After `6.6.5` integration |

## 3. Safe Merge Order

1. **Step 1 (PR #30):** Merge `feat/state-6-coding-workspace` (`bf84a34`) → `main` (fast-forward/squash after CI check; zero backend/migration changes).
2. **Step 2:** Merge `origin/main` into `feat/state-6-support`, resolve the 2 trivial Frontend hunks (`App.tsx`, `AppShell.tsx`), verify `760/760` Backend + `npm ci` + Vitest + `vite build`.
3. **Step 3:** Implement **State 6.6.5** (`TutorPanel` integrating with `WorkspaceHandle.getTutorContext()` on `PracticeProblemPage.tsx` without breaking any State 6.4 tests).
4. **Step 4 (Upon State 6.5 Handover):** Audit State 6.5 PR (sandbox isolation, `6a04` migration, Run/Submit API), merge State 6.5 → `main`, sync into `feat/state-6-support`, and implement **State 6.6.2B** (`JudgeResultAdapter`) + **State 6.7.6** (Coding Practice Progress).
5. **Step 5:** Run **State 6.9** Full Docker Compose E2E + Final Regression, then open Final PR `feat/state-6-support` → `main` before **2026-12-15 Code Freeze**.

## 4. Concrete Execution Blueprints (Phase C)

- **State 6.6.2B (`JudgeResultAdapter`):** Implement `JudgeResultProvider` interface already defined in `backend/app/tutor/context_builder.py` reading strictly sanitized verdict/stderr/public-example status from State 6.5's submission store (zero hidden testcase leakage); enable non-null `submission_id` in `/api/tutor/assist`.
- **State 6.6.5 (`TutorPanel`):** Add collapsible right/bottom `TutorPanel` in `PracticeProblemPage.tsx` reading `{ problemSlug, language, code, cursorLine }` via `WorkspaceHandle.getTutorContext()`, calling `POST /api/tutor/assist` across all `9/9` Backend Tutor Modes with provenance badges, anti-spoiler notice, and rate-limit/timeout handling.
- **State 6.7.6 (`Coding Practice Progress`):** Query verified State 6.5 accepted/attempted submissions per `user_id` into `get_personal_dashboard()` & `get_learning_progress()` (read-only join or service call; zero duplicate schema).
- **State 6.9 (`Full Docker Compose E2E`):** Boot full `docker-compose.yml` (Backend + React + PostgreSQL 16 + Qdrant `v1.20.3` + Mailpit + Judge worker if merged), run `alembic upgrade head` + `python -m app.learning.schema upgrade` + Golden seed + Playwright `.real.spec.ts` suite.
- **State 7 (`Human Validation & Live Eval Waves 1–4`):** Complete `docs/STATE_7_REMAINING_HUMAN_VALIDATION_CHECKLIST.md` (`8` concepts + `5` negative controls), execute `scripts/run_live_eval_waves.py --live --approve-live-budget --approval-token <TOKEN>` for Waves 1–3 (`HO20`, `Quiz`, `Roadmap`), and run targeted Wave 4 Tutor live eval (`12–18` calls).

## 5. P0 / P1 / P2 Task List & Deferred Scope

### P0 — Mandatory Before 15/12 Code Freeze
- [x] **P0-A:** Integrate State 6.4 (`bf84a34`) & `feat/state-6-support` (`80f2453`) into `integration/state-6-final` (`f3120f4`, `0efbe43`).
- [x] **P0-B:** Implement & verify **State 6.6.5** (Frontend Tutor Panel in Coding Workspace — `06e7bfb`, `2c30368`).
- [ ] **P0-C:** Obtain State 6.5 handover (or PO scope decision by **14/12 noon** if 6.5 misses cutoff) → implement `6.6.2B` + `6.7.6` if delivered.
- [x] **P0-D (Pre-Judge Scope):** Execute **State 6.9 Pre-Judge Real Full-Stack E2E** + full regression (`760/760` Backend + `75/75` Frontend + `36/36` PG16 + `1/1` Real Edge E2E PASS — `71ca75e`). *(Judge E2E waits State 6.5.)*
- [ ] **P0-E:** Execute **State 7 Live Evaluation Waves 1–3** (upon PO budget approval) + complete Human Validation of `8` pending concepts & `5` negative controls.

### P1 — High Value Before 16/12 Submission
- [ ] **P1-A:** Wave 4 targeted Live Tutor Evaluation (`12–18` calls) + `docs/STATE_6_6_ACCEPTANCE_REPORT.md`.
- [ ] **P1-B:** Wire `cleanup_account_external_data()` into self-service account deletion if enabled.
- [ ] **P1-C:** Final presentation demo script & slide metrics table (`17/12`).

### P2 — Explicitly Deferred Beyond Final Presentation
- Admin Role Management UI (`C08`).
- Gamification, badges, leaderboards, social sharing.
- OCR pipeline & external URL ingestion.
- Multi-worker Redis distributed rate-limiter (in-memory + PG16 limiter is sufficient for single-node Final demo).

## 6. Deadline-Driven Schedule (`12/12` → `17/12`)

| Date | Milestone | Key Deliverables |
|---|---|---|
| **12/12 (Done)** | Offline & Golden Readiness | State 6.3 Golden `6/6` PASS, State 6.7 `6.7.0–6.7.5` + `6.8` offline PASS, State 7 GT V2 prepared, Integration Audit complete |
| **13/12** | State 6.4 Merge + `6.6.5` + Human Review | Merge State 6.4 → `main`; implement `6.6.5` Frontend Tutor Panel; complete Human Review of `8` pending concepts & `5` neg controls; PO approves Live Eval Waves 1–3 budget |
| **14/12** | State 6.5 Integration Cutoff + Live Waves 1–3 | Receive & merge State 6.5 (cutoff 12:00); implement `6.6.2B` + `6.7.6`; execute Live Eval Waves 1–3 via `run_live_eval_waves.py` |
| **15/12** | **CODE FREEZE (23:59)** | Full Docker Compose E2E (`State 6.9`), Wave 4 Tutor Live Eval, final merge to `main`, freeze release tag |
| **16/12** | **SUBMISSION** | Final report packaging, reproducibility check, submission archive |
| **17/12** | **FINAL PRESENTATION** | Live demo (Auth + Account Workspace + RAG Chat/Quiz/Roadmap + Dashboard + Coding Workspace + AI Tutor) |
