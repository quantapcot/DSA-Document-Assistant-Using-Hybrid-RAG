# State 6.7.3 — Persistent Learning History Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `VERIFIED (Offline + Real PostgreSQL 16 + Frontend)`
- **Live LLM API Calls:** `0`

## 1. Scope Implemented

- **Chat Conversations & Messages (`learning_conversations`, `learning_chat_messages`):**
  - `GET /api/learning/conversations` (paginated `limit`/`offset`, ordered by `updated_at DESC`)
  - `POST /api/learning/conversations` (account-owned creation)
  - `GET /api/learning/conversations/{conversation_id}` (restores messages with `citations`, `generation_mode`, `generation_error`, `provenance`, `is_abstained`, and annotates deleted source documents with `source_deleted: true` when no longer indexed in the user's account workspace)
  - `POST /api/learning/conversations/{conversation_id}/messages` (persists user & assistant turns; failed/abstained assistant responses are stored with `is_abstained=true` for auditability and NEVER logged as learning achievement)
  - `PATCH /api/learning/conversations/{conversation_id}` (rename)
  - `DELETE /api/learning/conversations/{conversation_id}` (user-initiated history deletion with `ON DELETE CASCADE`)
- **Quiz Attempt History (`GET /api/learning/quiz-history`):** Paginated history of submitted and in-progress attempts with server-graded scores and timestamps.
- **Tutor Interaction History (`learning_tutor_interactions`):**
  - `GET /api/learning/tutor-history`, `POST /api/learning/tutor-history`, `DELETE /api/learning/tutor-history/{interaction_id}`
  - **Privacy Enforcement:** `RecordTutorInteractionRequest` uses `extra="forbid"` (rejects `source_code` with `422`), and PostgreSQL enforces `CHECK (source_code_stored = FALSE)` so raw source code is NEVER persisted by default. No secrets, hidden testcases, reference solutions, or fake Judge history are stored.
- **Learning Activities (`learning_activities`):** Idempotent event log with unique `dedupe_key` preventing duplicate records on replays.
- **Frontend Integration:** `frontend/web/src/pages/ChatPage.tsx` integrates a saved conversations bar in Account Workspace mode (`workspaceMode === "account"`), allowing users to reopen, continue, or delete persisted conversations while keeping Guest mode unchanged.

## 2. Verification Evidence

- `tests/unit/test_state673_675_learning_features.py`: Conversation CRUD, pagination, abstained exclusion, deleted-source citation indicator, raw source code `422` rejection, cross-account `403` — `PASS`
- `tests/learning/test_state67_postgres.py`: Real PostgreSQL 16 end-to-end persistence & cross-account isolation — `PASS`
- `frontend/web`: `tsc --noEmit`, `66/66` Vitest, `vite build` — `PASS`
