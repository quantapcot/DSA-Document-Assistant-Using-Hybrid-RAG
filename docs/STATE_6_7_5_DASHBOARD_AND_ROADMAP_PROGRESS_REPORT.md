# State 6.7.5 — Roadmap Progress & Personal Dashboard Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `VERIFIED (Offline + Real PostgreSQL 16 + Frontend)`
- **Live LLM API Calls:** `0`

## 1. Roadmap Persistence (`backend/app/learning/roadmaps.py`)

- **Endpoints:**
  - `GET /api/learning/roadmaps` (paginated)
  - `POST /api/learning/roadmaps` (saves generated roadmap as a new versioned snapshot `version = max_prev + 1` for the topic; all items initialize to `completed = False` — LLM output NEVER auto-completes progress)
  - `GET /api/learning/roadmaps/{roadmap_id}`
  - `PATCH /api/learning/roadmaps/{roadmap_id}/items/{item_key}` (atomic completion toggle with `completed_at` timestamp and engagement tracking)
  - `DELETE /api/learning/roadmaps/{roadmap_id}`
- **Snapshot Preservation:** Saving a new roadmap for the same topic creates `v2` without erasing `v1` or its item completion state.

## 2. Personal Dashboard & Rule-Based Recommendations (`backend/app/learning/dashboard.py`, `frontend/web/src/pages/DashboardPage.tsx`)

- **Endpoint:** `GET /api/learning/dashboard`
- **Frontend Route:** `/dashboard` (navigable from `AppShell.tsx`, gated behind authentication with clean empty state for brand-new accounts — zero fabricated sample achievements).
- **Deterministic Recommendation Rules (`0` LLM calls):**
  1. `weak_quiz_topic` (`high`): Topics with `estimated_mastery_level == "needs_review"` (`>= 3` graded exam questions, `< 60%` accuracy).
  2. `roadmap_next_prerequisite` (`medium`): First uncompleted item in a saved roadmap whose prerequisites are all completed.
  3. `developing_topic` (`medium`): Topics with `60% <= accuracy < 80%`.
  4. `insufficient_assessment` (`low`): Engaged topics with `< 3` graded exam questions.
- **Coding Practice / Judge Notice:** Clearly displays that Coding Practice & Judge progress is `BLOCKED` pending State 6.4/6.5 handover. Zero edits to Coding Workspace (`PracticeProblemPage.tsx`).

## 3. Verification Evidence

- `tests/unit/test_state673_675_learning_features.py::test_state675_roadmaps_dashboard_recommendations_and_cleanup` — `PASS`
- `tests/learning/test_state67_postgres.py::test_postgres_state673_675_full_e2e_workflows_and_cross_account_isolation` — `PASS`
- `frontend/web/src/test/dashboard.test.tsx` (`2/2` PASS) + `tsc --noEmit` + `66/66` Vitest + `vite build` — `PASS`
