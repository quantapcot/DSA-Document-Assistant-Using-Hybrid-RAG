# State 6.7.2 — Server-Side Quiz Backend Grading Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `VERIFIED (Offline + Real PostgreSQL 16 + Frontend Client Tests)`
- **Live LLM API Calls:** `0`

## 1. Objective & Scope

State 6.7.2 moves quiz scoring authority from the Frontend to the Backend through persisted, account-owned Quiz Attempts (`learning_quiz_attempts`, `learning_quiz_questions`, `learning_quiz_answers`), hiding answers prior to submission in `exam` mode and performing deterministic, idempotent server-side grading with zero LLM calls during submission.

## 2. Implementation Summary

### 2.1 Server-Side Persistence & Grading Engine
- **Module:** `backend/app/learning/quiz_grading.py`
  - `create_quiz_attempt(engine, user_id, workspace_id, topic, quiz, mode="exam")`:
    - Persists attempt metadata (`requested_count`, `generated_count`, `mode`, `status='created'`) and all generated questions (`correct_index`, `explanation`, `options_json`, `evidence_json`) on the server.
    - **Anti-leakage in `exam` mode:** Strips `correct_index` (`null`) and `explanation` (`null`) from the returned payload until submission completes.
    - **Explicit `practice` mode:** Clearly labeled `mode="practice"` when immediate answer reveal is requested.
  - `get_quiz_attempt(engine, user_id, attempt_id)`:
    - Enforces strict account ownership (`404` if missing, `403` if owned by another user).
    - Preserves hidden answers if `mode == "exam"` and `status == "created"`; returns full graded breakdown after submission.
  - `submit_quiz_attempt(engine, user_id, attempt_id, submitted_answers)`:
    - Acquires row-level lock (`SELECT ... FOR UPDATE`) inside an atomic DB transaction.
    - **Idempotent & Concurrent-Safe:** If `status == "submitted"`, returns the persisted graded result (`idempotent_replay=True`) without mutating scores or inserting duplicate answer rows.
    - **Strict Input Validation (`422`):** Rejects duplicate `question_index`, out-of-range `question_index`, out-of-range `selected_index`, and any client-supplied score/correctness fields (`extra="forbid"`).
    - **Deterministic Grading (`0` LLM calls):** Handles unanswered questions (`selected_index=None, is_correct=False`) and partial quiz sets (`generated_count < requested_count`), computing `score_percent = round(100.0 * correct_count / generated_count, 2)`.

### 2.2 Authenticated Endpoints
- **Module:** `backend/app/api/routes/learning.py`
  - `POST /api/quiz/attempts` — Generates quiz via existing `retrieve_for_quiz` + `generate_quiz` in the user's account workspace (`acct-<32hex>`, `account-study`) and persists an attempt (or returns `status="empty", attempt_id=None` if `generated_count == 0`).
  - `GET /api/quiz/attempts/{attempt_id}` — Owner-only retrieval.
  - `POST /api/quiz/attempts/{attempt_id}/submit` — Deterministic server-side grading.
- Existing guest `POST /api/quiz` endpoint remains 100% backward compatible.

### 2.3 Frontend Integration
- **Modules:** `frontend/web/src/types/api.ts`, `frontend/web/src/api/client.ts`
  - Added typed contracts (`QuizAttemptResponse`, `QuizAttemptQuestion`, `QuizAnswerSubmission`, `QuizMode`) and client methods (`createQuizAttempt`, `getQuizAttempt`, `submitQuizAttempt`).
  - `submitQuizAttempt` sends only `{ answers: [{ question_index, selected_index }] }` — never client-computed scores.
  - Zero edits to Coding Workspace (`PracticeProblemPage.tsx`), Judge, or Frontend Tutor.

## 3. Verification Evidence

- **Unit Tests:** `tests/unit/test_state672_quiz_grading.py` — `3/3 PASS` (exam answer hiding, practice mode distinction, tamper rejection `422`, partial sets + unanswered scoring, `0` LLM calls during grading, idempotent replay, cross-account `403`, missing `404`, invalid indices `422`, empty quiz handling).
- **Real PostgreSQL 16 Concurrency Test:** `tests/learning/test_state67_postgres.py::test_postgres_concurrent_quiz_submission_atomicity_and_idempotency` — `PASS` (8 concurrent threads hitting `submit_quiz_attempt` simultaneously under `SELECT FOR UPDATE`: exact 1 commit + 7 idempotent replays, identical score across all 8 threads, exact 3 persisted answer rows, zero duplicates).
- **Frontend Vitest:** `frontend/web/src/test/learningIntegration.test.ts` — `PASS` (64/64 total Frontend tests PASS, `tsc --noEmit` PASS, `vite build` PASS).
