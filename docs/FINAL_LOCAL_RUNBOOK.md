# FINAL LOCAL RUNBOOK & DEMO GUIDE

**Target Branch:** `integration/state-6-final`  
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
   - `GROQ_API_KEY` (valid Groq key; set `GROQ_REQUESTS_PER_MINUTE`, `GROQ_TOKENS_PER_MINUTE`, `GROQ_TOKENS_PER_DAY` per verified quota)
   - Set `TUTOR_RAG_ENABLED=true` once System KB v1.1.0 is indexed into `dsa_chunks_v2_e5`.
3. Build and start the Core Learning Stack (runs unified `auth-migrate`: **Alembic `6a04` + Learning `6c02`** automatically):
   ```powershell
   docker compose up -d --build
   ```
4. Verify system readiness:
   - Health & readiness: `http://127.0.0.1:8080/api/ready` → expect `"status": "ready"`, `"learning_schema_ready": true`, `"learning_schema_version": "6c02"`, `"collection": "dsa_chunks_v2_e5"`.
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
1. Verify `http://127.0.0.1:8080/api/ready` (`learning_schema_ready=true`, `collection=dsa_chunks_v2_e5`).
2. Confirm Groq quota remaining via dashboard (`>= 50,000` TPD headroom).
3. If demonstrating live Judge0, run `scripts/verify_execution_preflight.py --json` (`live_judge0_ready=true`).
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
