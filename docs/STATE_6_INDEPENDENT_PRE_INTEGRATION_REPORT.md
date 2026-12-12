# State 6 — Independent Pre-Integration Verification Report

- **Date:** 2026-12-12
- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-6-support`
- **Verified `origin/main` HEAD:** `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`
- **State 4 Closure Tag:** `state-4-evaluation-closed-v1` → `b37e13c59c69d6f42ff48d34e6b389fdbde4060e`
- **Scope:** Pre-integration verification of all independent State 6 components (`6.6.1–6.6.4`, `6.7.0–6.7.5`, `6.8.0–6.8.8`). **NOT** final State 6.9 acceptance closure.
- **Live LLM API Calls:** `0` | **Full State 4 / HO20 Reruns:** `0`

## 1. Corrections `C65`–`C67` Closure

### C65 — Complete Roadmap User Workflow
- Wired `StudyTopicsPage.tsx` with **"Lưu lộ trình vào tài khoản"** (`POST /api/learning/roadmaps`) for authenticated Account Workspace users, displaying versioned confirmation (`v{version}`) and a direct link (`Mở Bảng điều khiển →`) to `/dashboard`.
- Preserves guest isolation (guest users see an informational note instead of save mutation).
- Verified end-to-end in a real browser (Microsoft Edge + live FastAPI + real PostgreSQL 16): Generate Roadmap → Save `v1` → Personal Dashboard → Toggle completion (`1/2 (50%)`) → Reload browser → Progress persists!

### C66 — Progress & Concurrency Integrity
- **First-Insert Race Elimination:** `_get_or_create_topic_row()` in `backend/app/learning/progress.py` uses PostgreSQL `INSERT ... ON CONFLICT (user_id, canonical_topic) DO NOTHING` before `SELECT ... FOR UPDATE` (and nested savepoint retry on SQLite). Verified with concurrent quiz submissions from 2 different attempts on the same brand-new canonical topic (`0` `IntegrityError`).
- **Concurrent Roadmap Versioning:** `save_roadmap()` in `backend/app/learning/roadmaps.py` locks the user's `learning_workspaces` row (`SELECT ... FOR UPDATE`) before computing `MAX(version) + 1`, backed by `UNIQUE (user_id, topic, version)`. Verified with 6 concurrent saves yielding exact versions `[1, 2, 3, 4, 5, 6]`.
- **Complete → Uncomplete → Complete & Deletion Consistency:** `sync_roadmap_completed_count_for_topic()` recomputes active completed items directly from `learning_roadmap_items` (`completed=TRUE`) independently of historical `learning_activities` deduplication. Deleting a roadmap updates active completed count to `0` while keeping historical engagement separate.
- **Bilingual Vietnamese/English Canonical Normalization:** `canonicalize_topic()` reuses `app.orchestration.intent_router._ALIASES` with Unicode/diacritic folding (`"Cây AVL"` == `"AVL Tree"` → `("avl", "AVL")`).
- **Server-Owned Provenance:** `history.py` stamps `client_reported_chat` / `client_reported_tutor` on client-submitted history records and validates `generation_mode`/`generation_status` against allowlists — never trusting client-supplied `rag_grounded` or `judge_confirmed` claims.

### C67 — Schema Deployment Governance
- **No Runtime DDL:** Replaced `upgrade_learning_schema()` in `backend/app/main.py` with read-only `learning_schema_status()` check at startup.
- **Separate Deployment Roles:** Added `grant_learning_runtime_role(engine, runtime_role)` in `backend/app/learning/schema.py` granting DML-only (`SELECT, INSERT, UPDATE, DELETE` on operational tables, `SELECT` on `learning_schema_versions`) with ZERO `CREATE`/`DROP` privileges.
- **Fail-Closed Runtime:** `GET /api/learning/workspace` checks `learning_schema_ready(engine)` and returns HTTP `503` when the schema is uninitialized (never returning `persistent=true` falsely).
- **Published Migrations Untouched:** `backend/alembic/versions/` stays at `6a03`.
- **Verified on Real PostgreSQL 16** with a non-superuser role (`learning_rt_*` with `REVOKE CREATE ON SCHEMA public FROM PUBLIC`): `CREATE TABLE` and `DROP TABLE` fail with `ProgrammingError` (`InsufficientPrivilege`), while 100% of learning runtime operations succeed.

## 2. Security & Privacy Preflight Findings

| Control | Status | Verification |
|---|---|---|
| Auth / CSRF / Token Rotation | `VERIFIED` | Real E2E verified `login_succeeded`, `refresh_rotated`, and `403 csrf_denied` without `X-CSRF-Protection` |
| Cross-Account Isolation | `VERIFIED` | Account B receives `403` on Account A's quiz attempts, conversations, roadmaps & workspaces; empty Dashboard |
| Exam Answer Confidentiality | `VERIFIED` | Real network payload asserts `correct_index=null`, `explanation=null`, `evidence=[]` before submit |
| Client-Supplied Provenance | `VERIFIED` | History endpoints ignore untrusted provenance claims; Tutor rejects `source_code` (`422` + DB `CHECK`) |
| Account Deletion Lifecycle | `PARTIAL` | PostgreSQL `ON DELETE CASCADE` verified; external Qdrant/file cleanup helper `cleanup_account_external_data()` implemented & unit-tested, pending full self-service delete-account endpoint wiring in State 6.9 |
| Orphan File Recovery & Upload Validation | `VERIFIED` | Verified in State 6.8.5/6.8.7 (`C61` atomic registry + path traversal guards) |

## 3. Live Evaluation Runner Readiness (Waves 1–3)

- Implemented `scripts/run_live_eval_waves.py` with `--dry-run` safety interlock (`0` live Groq calls), frozen candidate fingerprint, cumulative token reservation, API attempt counting, checkpoint/resume (`checkpoint.json`), audit trace (`audit_trace.jsonl`), and human-review export (`human_review_export.json`).
- Dry-run executed cleanly across `wave1_chat`, `wave2_quiz`, `wave3_roadmap` (`9` items, `29,100` reserved tokens, `0` live calls). Wave 4 (Tutor) remains `PENDING_INTEGRATION`.
