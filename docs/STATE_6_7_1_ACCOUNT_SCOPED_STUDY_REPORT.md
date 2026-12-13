# State 6.7.1 — Account-Scoped Study Workspaces Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `VERIFIED (Offline + Real PostgreSQL 16 + Isolated Real Qdrant v1.20.3)`
- **Live LLM API Calls:** `0`

## 1. Objective & Scope

State 6.7.1 introduces persistent, account-owned study workspaces built on top of the merged State 6.1 Authentication system, while preserving 100% backward compatibility with anonymous guest sessions (`study-sessions` / `session-*`) and strict protection of the approved read-only System DSA Knowledge Base (`system_dsa_v1` / `system_dsa_knowledge`).

## 2. Architecture & Implementation Summary

### 2.1 Deterministic Account Scope & Isolation
- **Module:** `backend/app/learning/workspaces.py`
  - `ACCOUNT_CORPUS = "account-study"`
  - `account_workspace_id(user_id: UUID) -> f"acct-{user_id.hex}"` (strict 37-char lowercase hex identifier, derived exclusively from authenticated `Principal.user.id` on the server).
  - `account_upload_dir(runtime_root, workspace_id)` stores authenticated uploads under `<SESSION_RUNTIME_DIR>/accounts/acct-<32hex>/uploads`, structurally disjoint from guest `<SESSION_RUNTIME_DIR>/sessions/session-*/uploads`.
  - `ensure_account_workspace(engine, user_id)` lazily and idempotently persists a `LearningWorkspace` record in PostgreSQL.

### 2.2 Independent Learning Schema Strategy (Zero Conflict with State 6.3 / 6.5)
- **Modules:** `backend/app/learning/models.py` (`LearningBase`), `backend/app/learning/schema.py` (`upgrade_learning_schema`, `downgrade_learning_schema`, `learning_schema_ready`)
- **Finding verified on Real PostgreSQL 16:** The published Alembic chain (`6a01 -> 6a02 -> 6a03`) is tested against least-privilege `practice_migrator` roles (which intentionally lack `CREATE` privilege on `schema public`) and asserts `check_schema()` at `6a03`. Furthermore, State 6.5 (`6a04`) is pending handover.
- **Decision:** Keep `LearningBase` decoupled from `app.auth.models.Base` and manage the 4 `learning_*` tables via idempotent PostgreSQL DDL (`upgrade_learning_schema` / `downgrade_learning_schema`) enforcing `REFERENCES auth_users(id) ON DELETE CASCADE`, regex `CHECK (workspace_id ~ '^acct-[0-9a-f]{32}$')`, and indexes. `backend/alembic/versions/` remains untouched at `6a03`.

### 2.3 API & Scope Resolution
- **`GET /api/learning/workspace`** (`backend/app/api/routes/learning.py`): Requires `Depends(get_current_user)`, lazily provisions `LearningWorkspace`, returns `{workspace_id, corpus_id, user_id, persistent: true, created_at}`.
- **`resolve_scope()`** (`backend/app/orchestration/study_sessions.py`):
  - When `Authorization: Bearer <account_jwt>` is sent **with explicit opt-in** (`X-Workspace-Scope: account` or `corpus_id="account-study"`) and without `X-Study-Session-Token`, verifies the JWT via `app.state.auth_service`, derives `acct-<32hex>`, rejects `403` on mismatched client workspace/corpus (including cross-account and System KB spoofing), and returns `(acct-<32hex>, "account-study")`.
  - Preserves `401` when ONLY an Account JWT is sent without opt-in (`tests/auth/test_study_compatibility.py` contract).
  - Blocks unauthenticated `acct-*` / `account-study` spoofing even in `development`/`test` environments (`401`).
- **CORS:** Added `X-Workspace-Scope` to `CORSMiddleware.allow_headers` in `backend/app/auth/application.py`.
- **Upload & Documents Routes:** `backend/app/api/routes/upload.py` and `backend/app/api/routes/documents.py` route `account-study` physical files to `account_upload_dir()`.
- **Frontend Client:** `frontend/web/src/api/client.ts` & `frontend/web/src/types/api.ts` add `getAccountWorkspace()` and `setWorkspaceScope("guest" | "account")` (defaulting to `"guest"` for full backward compatibility).

## 3. Security & Lifecycle Guarantees Verified

1. **Server-Derived Ownership:** Client-supplied `workspace_id`/`user_id` is never trusted; cross-account headers return HTTP `403`.
2. **Persistence Across Logout & Re-Login:** Revoking an access token via logout denies requests with the old token (`401`); logging back in with a new token resolves to the exact same `acct-<32hex>` workspace and retains all uploaded documents.
3. **Guest Cleanup Isolation:** Expiring guest sessions and running `SessionRegistry.cleanup()` purges `sessions/session-*` and Qdrant `study-sessions` points only; `accounts/acct-*` files and `account-study` Qdrant points are untouched.
4. **System KB Protection:** Attempting to target `system_dsa_v1` via account scope returns `403`, and Qdrant 4-way isolation (`acct-A`, `acct-B`, `session-G`, `system_dsa_v1`) is verified on `qdrant/qdrant:v1.20.3`.
5. **No Silent Guest-to-Account Merge:** Guest data is never auto-merged into an account without explicit ownership policy.

## 4. Verification Evidence

- **Unit Tests:** `tests/unit/test_state671_account_workspaces.py` — `4/4 PASS`
- **Real PostgreSQL 16:** `tests/learning/test_state67_postgres.py` (`upgrade`/`downgrade`/`upgrade`, `ensure_account_workspace`, `ON DELETE CASCADE`), `tests/auth/test_study_compatibility.py`, `tests/auth/test_practice_migrations.py` — `PASS`
- **Isolated Real Qdrant `v1.20.3`:** 4-way scope isolation + guest-purge safety — `PASS`
- **Frontend Vitest:** `frontend/web/src/test/learningIntegration.test.ts` — `PASS`
