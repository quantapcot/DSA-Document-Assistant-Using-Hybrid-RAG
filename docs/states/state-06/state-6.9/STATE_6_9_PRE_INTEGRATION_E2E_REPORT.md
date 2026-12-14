# State 6.9 — Pre-Integration Real Full-Stack E2E Report

- **Date:** 2026-12-12
- **Branch:** `feat/state-6-support`
- **Status:** `PARTIAL (Independent Full-Stack Pre-Integration VERIFIED; Full State 6.9 Acceptance BLOCKED pending State 6.4/6.5)`
- **Live LLM API Calls:** `0`

## 1. Real Full-Stack Environment Executed

- **PostgreSQL 16:** Isolated ephemeral container `postgres:16-alpine` (`127.0.0.1:15436`, `--rm`, zero touch to existing Docker volumes), migrated via Alembic `6a03` + `upgrade_learning_schema` (`6c02`).
- **Qdrant `v1.20.3`:** Isolated ephemeral container `qdrant/qdrant:v1.20.3` (`127.0.0.1:16336`, `--rm`, zero touch to existing volumes/collections).
- **Backend:** Real FastAPI/Uvicorn (`scripts/run_preintegration_backend.py` on `127.0.0.1:18100`) running real Auth, CORS/CSRF, Study Sessions, Retrieval Engine, Learning History, Quiz Grading, Progress, Roadmaps & Dashboard, with ONLY LLM text generation mocked (`0` live Groq calls).
- **Frontend:** Real Vite React SPA (`127.0.0.1:15173`, `VITE_USE_MOCK_API=false`, `VITE_API_BASE_URL=http://127.0.0.1:18100`).
- **Browser:** Real Microsoft Edge (`PLAYWRIGHT_CHANNEL=msedge`) driven by Playwright `1.65.2` (`frontend/web/e2e/pre_integration.real.spec.ts`).

## 2. Distinction: Real Full-Stack E2E vs MSW/Unit Tests

- **Real Full-Stack Browser E2E (`pre_integration.real.spec.ts`):** `1/1 PASS (3.8s)` hitting REAL FastAPI + REAL PostgreSQL 16 + REAL Qdrant `v1.20.3` (zero MSW!).
  - Verified: `/health` (`200`), anonymous Guest Session bootstrap, Alice login (`auth_event=login_succeeded`), switching to Account Workspace (`acct-*`), Chat & Persistent Conversations (`Hội thoại đã lưu:`), Exam Quiz anti-leakage on real wire payload (`correct_index=null`, `explanation=null`, `evidence=[]`), server-side grading (`33.33%`), Roadmap generation & Save (`v1`), Personal Dashboard real metrics & rule-based recommendation (`Ôn tập lại chủ đề AVL`), Roadmap checkbox toggle (`1/2 (50%)`), browser reload persistence (`auth_event=refresh_rotated` + `1/2 (50%)` intact), mobile viewport (`390x844`), CSRF enforcement (`403` without `X-CSRF-Protection`), and cross-account isolation (Bob sees empty Dashboard & receives `403` on Alice's quiz attempt).
- **Frontend Unit/MSW Suite (`frontend/web` Vitest):** `66/66 PASS` + `tsc --noEmit` PASS + `vite build` PASS.
- **Real PostgreSQL 16 Integration Suite (`tests/learning/test_state67_postgres.py` + Auth/Practice/Tutor PG):** `15/15 PASS (24.99s)`.
- **Backend Offline Regression Suite:** `752/752 PASS`.

## 3. Scope Reconciliation & Limitations (C70)

To avoid overstating coverage, the pre-integration E2E smoke explicitly distinguishes what was real vs mocked vs pending:

- **Real Components Exercised:** PostgreSQL 16 (`postgres:16-alpine`), Qdrant `v1.20.3`, FastAPI HTTP/Auth/CSRF/CORS/Learning/Quiz Grading/Roadmap/Dashboard routes, Vite React SPA, Microsoft Edge browser.
- **Mocked / Skipped Components in E2E Runner:**
  - LLM generation functions (`build_chat_response`, `generate_quiz`, `generate_roadmap`) were deterministically mocked; `llm_client._call_groq` and `settings.GROQ_API_KEY` are hard-blocked (`RuntimeError`) so **zero live Groq calls can occur even if local `.env` contains an API key**.
  - E5/BGE model warmup (`_warmup_models`) was skipped in `scripts/run_preintegration_backend.py` for fast startup; real E5/BGE embedding & reranking parity was verified separately in State 6.8.1 (`6,366` chunks, `Q40 G4-04=0.7129`, `G4-05=77.5%`).
- **Not Yet Covered (Deferred to Final State 6.9 Acceptance):**
  - Full production `docker-compose.yml` multi-container build & restart acceptance.
  - Real file upload/search/delete + full RAG retrieval inside the browser E2E script (covered separately by unit, PG16, Qdrant, and MSW suites).
  - Coding Workspace Monaco Editor (State 6.4), Code Execution/Judging (State 6.5), Frontend Tutor Panel (State 6.6.5), Judge-integrated Tutor (State 6.6.2B), Coding Practice progress (State 6.7.6), and Live Groq LLM evaluation (Waves 1–4).
