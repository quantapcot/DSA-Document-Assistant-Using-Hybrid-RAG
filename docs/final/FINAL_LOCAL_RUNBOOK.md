# FINAL LOCAL RUNBOOK & DEMO GUIDE

**Academic Baseline (`main` / `academic-rc-v1`):** `f1e6468d6bbc4dd5ab8019368bbca5ee9f850411`  
**Active Cleanup Candidate Branch:** `chore/final-project-cleanup`  
**Updated:** `2026-12-14`

---

## 1. Prerequisites

- **Python:** `3.11+` with `.venv` (`pip install -r backend/requirements.txt`)
- **Node.js:** `22+` (`cd frontend/web && npm ci`)
- **Docker Engine + Docker Compose v2** (required for Core Stack & PostgreSQL 16)
- **Optional (Full Coding Execution only):** Oracle VirtualBox + isolated Ubuntu 22.04 Judge0 CE VM (`dsa-judge0-ubuntu22`) + SSH keys (see `docs/STATE_6_5_JUDGE0_SETUP.md` and `docs/STATE_6_5_LOCAL_RUNBOOK.md`)

---

## 2. Clean Environment Setup (Core Learning Stack via Docker Compose)

1. Copy `.env.example` to `.env` (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Fill required secrets in `.env`:
   - `AUTH_POSTGRES_PASSWORD` (random strong password)
   - `AUTH_DATABASE_URL=postgresql+psycopg://dsa_auth:<url-encoded-password>@postgres:5432/dsa_auth`
   - `AUTH_SECRET_KEY` (`python -c "import secrets; print(secrets.token_hex(32))"`)
   - `AUTH_EMAIL_OUTBOX_KEY` (`python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"`)
   - `GROQ_API_KEY` (valid Groq key; optional task-specific overrides `GROQ_API_KEY_CHAT`, `GROQ_API_KEY_QUIZ`, `GROQ_API_KEY_ROADMAP`, `GROQ_API_KEY_TUTOR` map fixed tasks to credentials with legacy fallback only when unset and zero cross-key retry; set `GROQ_REQUESTS_PER_MINUTE`, `GROQ_TOKENS_PER_MINUTE`, `GROQ_TOKENS_PER_DAY` per verified quota)
   - Set `TUTOR_RAG_ENABLED=true` once System KB v1.1.0 is indexed into `dsa_chunks_v2_e5`.
3. Build and start the Core Learning Stack (runs unified `auth-migrate`: **Alembic `6a04` + Learning `6c02`** under `AUTH_MIGRATION_DATABASE_URL` if set, with optional `LEARNING_RUNTIME_ROLE` least-privilege grants):
   ```powershell
   docker compose up -d --build
   ```
4. Verify system readiness (Nginx proxies `/ready`, `/health`, and `/nginx-health` directly — NOT `/api/ready`):
   - Readiness check: `http://127.0.0.1:8080/ready` → returns HTTP `200` with `"status": "ready"`, `"learning_schema_ready": true`, `"learning_schema_version": "6c02"`, `"collection": "dsa_chunks_v2_e5"` (fails closed with HTTP `503` if Learning schema or any required dependency is unavailable).
   - Liveness check: `http://127.0.0.1:8080/health` and Nginx gateway `http://127.0.0.1:8080/nginx-health`.
   - React Web UI: `http://127.0.0.1:8080`
   - Mailpit (local verification emails): `http://127.0.0.1:8025`
5. Stop without deleting data volumes (NEVER run `down -v` on active data):
   ```powershell
   docker compose down
   ```

---

## 3. Full Coding Execution Stack (Judge0 CE Local Topology)

- **Official Supported Local Topology:**
  - Judge0 CE inside isolated Ubuntu VM listens strictly on guest loopback **`127.0.0.1:2358`**.
  - Host SSH tunnel opened by `start-local.ps1` forwards host loopback **`127.0.0.1:12358` → VM `127.0.0.1:2358`**.
  - Native Windows execution worker (`start-local.ps1`) connects to `PRACTICE_JUDGE0_URL=http://127.0.0.1:12358` using least-privilege DB login `practice_worker`.
  - *Security note:* Docker containers have container-local `127.0.0.1` separate from host loopback, so for local VirtualBox Judge0 execution, use `start-local.ps1` rather than weakening Judge0's loopback-only restriction.
- **Preflight check (never prints secrets):**
  ```powershell
  & .\.venv\Scripts\python.exe scripts\verify_execution_preflight.py --json
  ```
- **Start / Stop native execution stack (on VM-provisioned host):**
  ```powershell
  .\start-local.ps1
  .\stop-local.ps1
  ```

---

## 4. Legacy Streamlit Compatibility Mode

```powershell
docker compose --profile legacy up -d
```
Legacy Streamlit UI runs on `http://127.0.0.1:8501`.

---

## 5. Final Presentation Demo Scenario (14 Steps — Dec 17, 2026)

**Pre-demo checklist (15 min before presentation):**
1. Verify `http://127.0.0.1:8080/ready` (`HTTP 200`, `learning_schema_ready=true`, `collection=dsa_chunks_v2_e5`).
2. Confirm Groq quota remaining via dashboard (`>= 50,000` TPD headroom).
3. If demonstrating live Judge0, run `scripts/verify_execution_preflight.py --json` (`preflight_transport_ready=true`) and verify live Judge0 qualification on the VM host.
4. Prepare a clean demo account (`demo@example.com`) and 1–2 licensed DSA PDF/Markdown slides.

**Live Walkthrough Sequence:**
1. **Authentication:** Register `demo@example.com` → verify email via Mailpit (`:8025`) → Login.
2. **Account Workspace:** Switch to Account Study Workspace (`acct-...`) in status bar.
3. **Document Upload:** Upload DSA lecture PDF → verify document hygiene badges & chunk count.
4. **Hybrid RAG Chat:** Ask a Vietnamese/English DSA question (e.g., Dijkstra vs BFS) → inspect inline citations `[1]`, `[2]` and source snippets.
5. **Quiz Generation:** Generate a 5-question Quiz on Binary Search Tree (exam mode hides answers).
6. **Backend Grading:** Submit answers → show server-graded score and grounded explanations.
7. **Study Topics:** Open Study Topics → filter extracted concepts from uploaded slides.
8. **Learning Roadmap:** Generate & Save a Learning Roadmap → mark 1 milestone complete.
9. **Problem Bank:** Navigate to `/practice` → filter problems by topic/difficulty and open a problem.
10. **Coding Workspace:** Select Python 3 or C++17, view starter code, edit solution (draft auto-persisted).
11. **Run & Submit (when Judge0 VM active):** Click Run (public examples) then Submit → poll live status → inspect verified verdict & submission history.
12. **AI Code Tutor:** Open Tutor Panel → request `progressive_hints` (L1 anti-spoiler) and `debug_assistance` (attaches verified `submission_id` when Judge active, or honest static-only notice when disabled).
13. **Personal Dashboard:** Open `/dashboard` → view persistent Chat/Quiz/Roadmap progress, Coding Practice Progress card, and rule-based recommendations.
14. **Persistence Proof:** Reload browser / Logout & Login again → confirm saved conversations, quiz attempts, roadmap progress, and coding stats persist from PostgreSQL 16.

---

## 6. Judge0 VM Host Handover Package (Execute on VM-Provisioned Host)

For the host with VirtualBox + `dsa-judge0-ubuntu22` VM installed:

1. **Checkout verified integration candidate:**
   ```powershell
   git fetch origin
   git checkout integration/state-6-final
   git pull --ff-only origin integration/state-6-final
   ```
2. **Required environment variables (set locally, NEVER commit or print):**
   - `AUTH_MIGRATION_DATABASE_URL`, `AUTH_DATABASE_URL`, `LEARNING_RUNTIME_ROLE`
   - `PRACTICE_API_DATABASE_URL`, `PRACTICE_EXECUTION_API_DATABASE_URL`, `PRACTICE_EXECUTION_WORKER_DATABASE_URL`, `PRACTICE_EXECUTION_WORKER_ROLE`
   - `PRACTICE_JUDGE0_URL=http://127.0.0.1:12358`, `PRACTICE_JUDGE0_AUTH_TOKEN`, `PRACTICE_JUDGE0_DELETE_TOKEN`
   - `PRACTICE_LOCAL_GUEST_ADMIN_KEY`, `PRACTICE_LOCAL_WORKER_KEY`, `PRACTICE_LOCAL_KNOWN_HOSTS`
3. **Automated single-command qualification & standardized package ingestion (Phase F):**
   ```powershell
   # Run on VM host (executes preflight + 6 live Judge0 tests + workspace-execution.real.spec.ts):
   .\scripts\run_judge0_vm_qualification.ps1 -OutputDir artifacts\judge0_qualification

   # Verify & ingest resulting package (fail-closed; rejects mock verdicts or skipped E2E):
   & .\.venv\Scripts\python.exe scripts\ingest_judge0_qualification.py artifacts\judge0_qualification\judge0_qualification_package.json
   ```
4. **Manual fallback migration + preflight:**
   ```powershell
   Push-Location backend
   & ..\.venv\Scripts\python.exe -m alembic upgrade head
   & ..\.venv\Scripts\python.exe -m app.learning.schema upgrade
   Pop-Location
   & .\.venv\Scripts\python.exe scripts\verify_execution_preflight.py --json
   ```
4. **Start Judge0 VM & native execution stack:** `.\start-local.ps1`
5. **Run the 6 live Judge0 backend tests + real browser execution E2E (synthetic fixtures):**
   ```powershell
   & .\.venv\Scripts\python.exe -m pytest tests/auth/test_execution_worker.py tests/auth/test_judging_engine.py tests/auth/test_execution_api.py -k "live" -v
   Push-Location frontend\web
   $env:E2E_EXECUTION_FIXTURE = "1"
   npx playwright test e2e/workspace-execution.real.spec.ts
   Pop-Location
   ```
6. **Expected Evidence to Return:** Git commit SHA, pytest summary (`6 passed`), Playwright summary (`1 passed`), and `stop-local.ps1` clean teardown confirmation.
