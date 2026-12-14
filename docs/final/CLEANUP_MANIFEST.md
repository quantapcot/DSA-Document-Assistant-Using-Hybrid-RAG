# Repository Classification & Cleanup Manifest (Phase C4)

**Date:** `2026-12-14`  
**Branch:** `chore/final-project-cleanup` (based on `feat/final-quality-improvement` @ `9e31406`)

---

## 1. Repository & Local Workspace Classification

| # | Category | Paths | Proposed Action | Dependency / Safety Check |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Active Runtime Source** | `backend/app/`, `frontend/web/src/`, `frontend/app.py` | **KEEP** (surgical unused-import cleanup only) | FastAPI (`18` routes), React SPA, optional legacy Streamlit profile |
| 2 | **Tests** | `tests/`, `frontend/web/src/test/`, `frontend/web/e2e/` | **KEEP** | `869` Backend offline tests + `81` Frontend Vitest + Playwright E2E |
| 3 | **Configuration** | `.env.example`, `docker-compose.yml`, `Dockerfile.*`, `nginx/`, `alembic.ini`, `.github/workflows/`, `backend/requirements.txt`, `requirements-test.txt`, `frontend/web/package*.json` | **KEEP** | `docker compose config` PASS, `pip check` clean, CI GREEN |
| 4 | **Documentation** | `README.md`, `docs/` | **KEEP & INDEX** | Consolidated via `docs/INDEX.md`; zero frozen reports deleted |
| 5 | **Research Datasets** | `evaluation/state4/datasets/`, `evaluation/state7_ground_truth/`, `data/corpus/system_dsa_v1/` | **PRESERVE IMMUTABLE** | SHA-256 verified by `verify_final_reports_consistency.py` & `--preflight` |
| 6 | **Evaluation Scripts** | `scripts/` | **KEEP** | Used for State 7 scoring, preflight, consistency & execution verification |
| 7 | **Historical Evidence** | `evaluation/state4/`, `evaluation/state7_semantic/` | **PRESERVE IMMUTABLE** | Anchored to `state-4-evaluation-closed-v1` & `academic-rc-v1` |
| 8 | **Generated Artifacts (Local)** | `artifacts/state7_live_eval_v*`, `artifacts/state7_autonomous_closure/` | **PRESERVE LOCAL (UNTRACKED)** | Contains `v1–v6` live outputs & hashes; never deleted or force-committed |
| 9 | **Local Runtime Data** | `data/runtime/qdrant_local/`, Docker PG16/Qdrant volumes | **PRESERVE** | Required for local demo & retrieval (`6,366` user + `152` System KB points) |
| 10 | **Temporary / Cache Files** | `__pycache__/`, `.pytest_cache/`, `frontend/web/dist/` | **IGNORED BY `.gitignore`** | Regenerable caches; `.venv/` and `node_modules/` preserved intact |
| 11 | **Private / Secrets** | `.env`, `D:\DSA-Private\golden-private.json`, `D:\DSA-Human-Validation\` | **STRICTLY EXCLUDED FROM GIT** | Confirmed `0` secrets in tracked files via `git grep` |
| 12 | **Unused Candidates (Verified)** | `5` unused Python imports in `backend/app/` (`Citation`, `func`, `replace`, `MAX_EVIDENCES`, `defaultdict`) | **REMOVED (`3fd8b51`)** | Verified `0` cross-module references; full regression PASS |

---

## 2. `.gitignore` Audit Summary

- Root `.gitignore` explicitly ignores `__pycache__/`, `.pytest_cache/`, `.venv/`, `.env` / `.env.*` (except `!.env.example`), `data/runtime/**/*` (preserving `README.md`), `evaluation/results/**/*` (preserving `README.md`), and `*.log`.
- `frontend/web/.gitignore` explicitly ignores `node_modules/`, `dist/`, Playwright reports, and local env files.
- `artifacts/` remains untracked locally so live evaluation outputs are preserved on disk without polluting Git commits; all staging uses explicit file paths (never `git add .` or `git add -A`).
