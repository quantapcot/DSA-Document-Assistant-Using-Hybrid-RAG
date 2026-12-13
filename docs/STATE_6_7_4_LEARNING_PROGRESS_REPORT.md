# State 6.7.4 — Learning Progress & Mastery Tracking Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `VERIFIED (Offline + Real PostgreSQL 16)`
- **Live LLM API Calls:** `0`

## 1. Metric Definitions & Non-Negotiable Rules

Implemented in `backend/app/learning/progress.py` (`GET /api/learning/progress`) using strictly deterministic SQL/Python logic (`0` LLM calls):

1. **Canonical Topic Alignment:** Normalizes topics via `canonicalize_topic()`, reusing canonical concept IDs from `app.orchestration.concept_inventory.CANONICAL_CONCEPTS` when matched.
2. **Strict Separation of Engagement vs Assessment vs Mastery:**
   - **Engagement (`engagement`):** `study_activities_count` (Chat turns, Tutor sessions, Practice quizzes, Roadmap saves) and `roadmap_items_completed`. Opening pages or sending Chat messages NEVER upgrades mastery.
   - **Assessment Performance (`assessment`):** `quiz_attempts_count`, `questions_graded`, `questions_correct`, `quiz_accuracy` computed exclusively from submitted **exam-mode** quiz attempts (`practice` mode logs engagement only, per C62).
   - **Estimated Mastery (`estimated_mastery_level`):**
     - `questions_graded < 3` → `insufficient_evidence` *(explicit minimum evidence gate)*
     - `quiz_accuracy < 60.0%` → `needs_review` *(flagged in `weak_topics`)*
     - `60.0% <= quiz_accuracy < 80.0%` → `developing`
     - `quiz_accuracy >= 80.0%` (with `>= 3` graded questions) → `proficient`
3. **Atomic & Replay-Safe Updates:** `update_progress_from_quiz_submission()` executes inside the SAME `SELECT ... FOR UPDATE` transaction as `submit_quiz_attempt()` and guards via `dedupe_key = f"quiz_submitted:{attempt.id}"`. Replaying a quiz submission NEVER double-counts progress.
4. **Coding Practice / Judge Metrics:** Explicitly deferred to State 6.7.6 (`BLOCKED` pending State 6.5 handover).

## 2. Verification Evidence

- `tests/unit/test_state673_675_learning_features.py::test_state674_progress_engagement_vs_mastery_and_replay_idempotency` — `PASS`
- `tests/learning/test_state67_postgres.py::test_postgres_state673_675_full_e2e_workflows_and_cross_account_isolation` — `PASS`
