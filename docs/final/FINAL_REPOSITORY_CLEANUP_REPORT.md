# FINAL REPOSITORY CLEANUP REPORT — PHASE 2 CLOSURE

- **Date:** `2026-12-16`
- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Scope:** Thực thi trọn vẹn Final Repository Cleanup Phase 2 theo quyết định đã phê duyệt của Project Owner & Independent Reviewer (dừng State 10 Membership/VNPAY; chưa viết lại `README.md`).

---

## 1. Initial & Final Commit SHAs

| Mốc Git | Branch / Ref | Commit SHA | Nội dung |
|---|---|---|---|
| **Pre-Phase 2 `main`** | `main` / `origin/main` | `8ac984b77a721a76c79bee3761b59b30e6624673` | Merge State 8.4 Topic-based Quiz |
| **Pre-Phase 2 State 9** | `feat/state-9-final-product-polish` | `e96f6bf03788dc8401807bce24e33cfffb3ab63b` | State 9 OCR/UI polish (`bcffef7`) + Judge0 lifecycle fix (`e96f6bf`) |
| **Phase 2 Commit 1 (Cleanup)** | `feat/state-9-final-product-polish` | `21a8865` | `chore(cleanup): remove verified dead code, obsolete stubs, and unused frontend dependencies` |
| **Phase 2 Commit 2 (Config/Docs)** | `feat/state-9-final-product-polish` | `089411ac288af1fbc4190816d2d9b51df57467c6` | `chore(config): sync env templates, VS Code tasks, CI triggers, and Final audit docs` |
| **Merge Commit vào `main`** | `main` / `origin/main` | `7acb38bdce561de93079428780f4243fac6a3d9f` | Merge toàn bộ State 9 + Judge0 lifecycle fix + Cleanup Phase 2 vào `main` (CI Run `49811124333`: **SUCCESS**) |

---

## 2. Danh Sách Files Đã Xóa, Di Chuyển & Cập Nhật

### 2.1. Files Đã Xóa (`6` tracked files)
- `generate_docs_pdf.py` (script one-off Tuần 4–5 hardcode đường dẫn máy cá nhân, cần `reportlab` không có trong dependencies)
- `TONG_QUAN_DU_AN_DSA_HYBRID_RAG.pdf` (binary PDF Tuần 4–5 lỗi thời)
- `configs/generation.example.yaml` (file mẫu 5 dòng không được ứng dụng nạp, `0` tham chiếu)
- `evaluation/scripts/run_redteam.py` (file rỗng 0 byte, `0` tham chiếu)
- `evaluation/metrics/answer_metrics.py` (stub 1 dòng `"Not implemented."`)
- `evaluation/metrics/safety_metrics.py` (stub 1 dòng `"Scaffold only; not implemented."`)

### 2.2. Files Đã Di Chuyển (`1` file)
- `BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md` → [docs/reports/BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md](../reports/BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md) *(cập nhật chỉ mục trong `docs/INDEX.md`)*.

### 2.3. Files Đã Cập Nhật (Cleanup, Đồng Bộ Cấu Hình & Tài Liệu)
- **Dead-code cleanup:** `backend/app/generation/rag_engine.py`, `backend/app/orchestration/request_flow.py`, `backend/app/generation/citations.py`, `backend/app/orchestration/query_rewriter.py`, `backend/app/document_processing/document_parser.py`, `backend/app/document_processing/ocr_engine.py`, `backend/app/document_processing/text_cleaner.py`, `backend/app/document_processing/__init__.py`, `backend/app/generation/prompts/dsa_prompts.py`, `backend/app/schemas/contracts.py`, `backend/app/core/config.py`.
- **Frontend dependencies:** `frontend/web/package.json`, `frontend/web/package-lock.json`.
- **Historical annotations & refreshed module READMEs/docstrings:** `backend/app/safety/README.md`, `scripts/state65/benchmark-synthetic.py`, `backend/app/document_processing/README.md`, `backend/app/orchestration/README.md`, `backend/app/generation/prompts/README.md`, `backend/app/retrieval/__init__.py`, `backend/app/generation/__init__.py`, `configs/README.md`, `evaluation/metrics/README.md`.
- **Config, IDE, CI & Final Docs:** `.env.example`, `backend/.env.example`, `.vscode/launch.json`, `.vscode/tasks.json`, `.github/workflows/ci-offline-regression.yml`, `docs/INDEX.md`, `docs/final/FINAL_ARCHITECTURE_AUDIT.md`, `docs/final/FINAL_REPOSITORY_CLEANUP_PLAN.md`, `docs/final/FINAL_README_FACTSHEET.md`, `docs/final/FINAL_REPOSITORY_CLEANUP_REPORT.md`.

---

## 3. Dead Functions, Schemas & Dependencies Đã Loại Bỏ

- **Backend Python (`11` thành phần — đã xác minh `0` caller/reference ngoài định nghĩa & export):**
  1. `rag_engine.build_answer`
  2. `request_flow.build_citations` *(kèm bỏ import `Citation` dư thừa)*
  3. `citations.filter_actual_citations`
  4. `query_rewriter._needs_resolution`
  5. `document_parser._inspect_image_dimensions`
  6. `ocr_engine.is_ocr_available` *(và export tại `document_processing/__init__.py`)*
  7. `text_cleaner.clean_text` *(và export tại `document_processing/__init__.py`)*
  8. `dsa_prompts.QUIZ_SYSTEM_PROMPT`
  9. `dsa_prompts.REVISION_SYSTEM_PROMPT`
  10. `schemas.contracts.GuardrailResult`
  11. `core.config.Settings.QDRANT_URL` *(giữ nguyên hoàn toàn biến môi trường `QDRANT_URL` và cơ chế đọc trực tiếp `os.getenv("QDRANT_URL")` trong `backend/app/retrieval/config.py`)*
- **Frontend npm (`2` dependencies trong `frontend/web/package.json` & đồng bộ `package-lock.json`):**
  1. `@radix-ui/react-tooltip` (`0` import)
  2. `highlight.js` (direct dependency dư thừa; syntax highlighting được bảo toàn hoàn toàn qua `rehype-highlight` và kiểm chứng bằng `npm ci`, `86/86` Vitest, `vite build` và Live Chrome Smoke)

---

## 4. Các Legacy Components Được Giữ Lại & Lý Do

| Thành phần giữ lại | Lý do phê duyệt |
|---|---|
| **Legacy Streamlit UI** (`frontend/app.py`, `screens/*`, `Dockerfile`, `profiles: [legacy]`, `requirements*.txt`) | Giữ tương thích ngược & bảo toàn 4 bộ regression test `AppTest`; React/Vite là frontend chính thức duy nhất (đã chuyển `.vscode/{launch,tasks}.json` sang FastAPI + React/Vite). |
| **`backend/app/safety/`** (`guardrail.py`, `policies.py`, `__init__.py`, `README.md`) | Bảo toàn khả năng tái lập thực nghiệm State 3/4 vì `evaluation/stage04/generation_eval.py:297` đọc kích thước `guardrail.py`. Đã ghi rõ trong `safety/README.md` đây không phải guardrail runtime hiện hành. |
| **`scripts/state65/benchmark-synthetic.py`** | Bảo toàn historical benchmark State 6.5.7 cho snapshot 8 bài (giữ nguyên điều kiện `len(profiles) != 8`, bổ sung ghi chú docstring, không đưa vào runbook vận hành Final). |
| **`get_loaded_quiz_embedder()` & `QUIZ_ENABLE_E5_DEDUP`** | Giữ nguyên hành vi Quiz State 8.4 đã nghiệm thu; ghi nhận minh bạch trong `FINAL_README_FACTSHEET.md` là runtime no-op (không quảng bá tính năng E5 semantic dedup). |
| **`evaluation/scripts/run_ablation.py`** | Giữ nguyên wrapper 5 dòng để bảo toàn tuyệt đối khả năng tái lập lệnh thực nghiệm cũ trong kế hoạch đánh giá. |
| **`POST /api/revision`**, test wrappers, DB migrations (`6a04` + `6c03`), smoke scripts, rollback configs (`retrieval.legacy-minilm.yaml`), `data/corpus/run_pipeline.py` | Tương thích ngược API/tests và khả năng tái lập học thuật. |

---

## 5. Số Lượng Tracked Files Trước & Sau Cleanup

| Thư mục | Trước Phase 2 (`e96f6bf`) | Sau xóa/di chuyển (`21a8865`) | Sau Final Docs (`main` closure) |
|---|---:|---:|---:|
| `.github` | 1 | 1 | 1 |
| `.vscode` | 2 | 2 | 2 |
| `<root>` | 14 | 11 | 11 |
| `backend` | 145 | 145 | 145 |
| `configs` | 5 | 4 | 4 |
| `data` | 21 | 21 | 21 |
| `docs` | 209 | 210 | 214 |
| `evaluation` | 353 | 350 | 350 |
| `frontend` | 117 | 117 | 117 |
| `scripts` | 16 | 16 | 16 |
| `tests` | 120 | 120 | 120 |
| **Tổng cộng (`git ls-files`)** | **`1,003`** | **`997`** (`-6`) | **`1,001`** (`-6` rác/stub, `+4` báo cáo Final) |

---

## 6. Local Temporary Junk Cleanup & Bảo Toàn Dữ Liệu

- **Đã dọn an toàn:** **`73` thư mục tạm**, **`1,273` file tạm**, tổng dung lượng thu hồi **`74,501,504` bytes (`71.05 MB`)**:
  - `data/runtime/pytest_all_tmp/` (`1.20 MB`)
  - `data/runtime/pytest_p0_tmp/` (`16 KB`)
  - `data/runtime/debug_chunks/` (`1.5 KB`)
  - `data/runtime/processed/smoke_50.jsonl` (`31 KB`)
  - 70 thư mục pytest `--basetemp` cũ đã xác minh bên trong `.venv/`.
- **Kiểm tra đặc biệt `evaluation/results/k15/` (`12` files, `0.62 MB`):** Đối chiếu SHA-256 cho thấy **12/12 file là dữ liệu nghiên cứu độc nhất** chưa có bản sao trong Git tracked `evaluation/` → **ĐÃ BẢO TOÀN NGUYÊN VẸN 100%**, không xóa.
- **Tuyệt đối bảo toàn:** `data/runtime/qdrant_local/`, PostgreSQL 16 volumes, `data/runtime/study_sessions.sqlite3`, `data/runtime/uploads/`, `data/runtime/accounts/`, `.venv/state633-golden-private/golden-private.json`, model caches, Conda envs và `.env` thật.

---

## 7. Branches, Worktrees, Stashes & Tags Trước / Sau

| Tài nguyên Git | Trước Phase 2 | Sau Phase 2 | Chi tiết |
|---|---:|---:|---|
| **Local branches** | `20` | **`1`** (`main`) | Xóa an toàn `18` branch đã xác minh ancestry thuộc `main` (`git branch -d`) + `1` branch `backup/poc-before-rebase` sau khi sao lưu bundle xác minh |
| **Remote branches** | `5` | **`1`** (`origin/main`) | Xóa `4` remote branches đã merge hoàn toàn (`feat/state-8-{1,2,4}*`, `feat/state-9-final-product-polish`) |
| **Git worktrees** | `4` | **`1`** (repo chính `[main]`) | Gỡ `3` extra worktrees trong `.venv/` (`state-6-coding-practice` sau xác minh `mockServiceWorker.js` chỉ lệch CRLF `0` dòng logic + sao lưu `.env`, `state-6-coding-workspace`, `state2-baseline-clean`) |
| **Git stashes** | `3` | **`0`** | Đã sao lưu bundle + `.patch` xác minh cho cả `stash@{0..2}` trước khi `git stash clear` |
| **Academic Tags** | `5` | **`5`** (**100% bảo toàn**) | `academic-final-v1`, `academic-rc-v1`, `defense-final-v1`, `state-1-5-unified-baseline-v1`, `state-4-evaluation-closed-v1` |

---

## 8. Archive Backups & Kiểm Chứng Khả Năng Phục Hồi

Toàn bộ dữ liệu lịch sử chưa nằm trong `main` được lưu **ngoài repository** (không push lên GitHub) tại `%LOCALAPPDATA%\DSA\git-archives\20261216-phase2-cleanup\`:

| File Backup | Nguồn gốc / SHA | Kiểm chứng phục hồi |
|---|---|---|
| `backup-poc-before-rebase.bundle` | `backup/poc-before-rebase` (`63a971c726e516896ca19a014e75dc87f8d86fb1`) | `git bundle verify` → **`is okay`**, complete history (`refs/heads/backup/poc-before-rebase`) |
| `stash-0.bundle` + `stash-0.patch` | `stash@{0}` (`b943909825e5ee75b0dcb2f0265292ba5b36861a`) | `git bundle verify` → **`is okay`**, complete history |
| `stash-1.bundle` + `stash-1.patch` | `stash@{1}` (`84743295f84169a07e9c6f48d26dff5dd19c227d`) | `git bundle verify` → **`is okay`**, complete history |
| `stash-2.bundle` + `stash-2.patch` | `stash@{2}` (`1126deba71c2bca5890691dd58c387503959b57e`) | `git bundle verify` → **`is okay`**, complete history |
| `worktree-state6.env.bak` | Bản `.env` cũ từ worktree `state-6-coding-practice` | Bản sao cục bộ phòng hờ (không track Git) |

---

## 9. Research Preservation Verification

- **SHA-256 Checksums Trước vs Sau Cleanup (`4/4` KHỚP TUYỆT ĐỐI):**
  - `data/corpus/system_dsa_v1/manifest.json`: `C590CEFF72A4FF401C41198057E3F03E3630E6BF5BFD47A7526159187B8757D6`
  - `evaluation/state7/ground_truth/ground_truth_manifest.json`: `6FB11DBD34D38B43E0E25047067386431E0999C1F9A811D4E2DBF6EB4B4712E3`
  - `data/corpus/dataset_clean/chunks_all.jsonl`: `DCCDECDCF7EF8FD81860F44860E553E1026EE19A4E56E39D2DFE95B38B872C90`
  - `backend/app/practice/seed_data/golden.json`: `AD8BFE584EC36A6EB2D3E127B6489DAEC54464175D20897A58ACAA499DC1B70D`
- **Evaluation Imports & CLI Smoke:** `EVAL_IMPORTS_OK` (`retrieval_metrics`, `generation_eval`, `deterministic_validators`, `run_conversational_eval`, `state8_quiz.runner`) + `python evaluation/scripts/run_benchmark.py --help` **PASS**.
- **Papers, Baselines & Rollback Configs:** 5/5 PDF trong `docs/papers/final/`, `FINAL_PAPER_TO_CODE_MAPPING.md`, `configs/retrieval.legacy-minilm.yaml`, `bm25`/`dense`/`hybrid_rrf`/`hybrid_rerank`, `topic_based` & `document_grounded` Quiz được bảo toàn 100%.

---

## 10. Kết Quả Regression Sau Cleanup (Backend, Frontend, Infra)

| Hạng mục | Kết quả xác minh |
|---|---|
| **Backend `pip check` & Import Smoke** | `No broken requirements found.` · `BACKEND_IMPORTS_OK` |
| **Backend Offline Regression (CI suite, `921` collected)** | Local: `911 passed, 9 skipped` + `13/13 PASS` khi chạy `test_study_sessions.py`, `test_state67_postgres.py`, `test_tutor_postgres.py` với host PG16 `:55432` (**`912` CI offline + `10` PG integration = `0` lỗi**) |
| **Frontend (`frontend/web/`)** | `npm ci` **PASS**, `npm run lint` (`0` errors), Vitest **`86/86 PASS`**, `npm run build` **PASS** (`9.89s`), Live Chrome Browser Smoke **`8/8` routes / `0` page errors** |
| **Docker Compose Validation** | `docker compose config --quiet` **PASS** (main, `auth-dev`, `qdrant-v1203`) |
| **Local Launcher & Judge0 Lifecycle** | `test_local_launcher_regression.py` **`6/6 PASS`** |

---

## 11. Trạng Thái Runtime & Judge0

- Hệ thống local đang vận hành ổn định (`start-local.ps1`):
  - `GET /health`: `status=healthy`, `upload_timeout_seconds=390`
  - `GET /ready`: `status=ready`, `retrieval=ready`, `qdrant=ready`, `auth=ready`, `execution_enabled=true`, `learning_schema_version=6c03`
  - Frontend: `http://127.0.0.1:5173` (`HTTP 200`)
  - Judge0 CE `v1.13.1` VM (`127.0.0.1:12358`): giới hạn `max_max_file_size=2048` (2 MiB), đã nghiệm thu 3 chu kỳ `stop-local` / `start-local` liên tiếp và live Python execution `status=3:Accepted`.

---

## 12. Kết Quả GitHub Actions CI

- **Feature branch (`feat/state-9-final-product-polish @ 089411a`, Run `49809937464`):** **SUCCESS** (`Backend Offline Regression`: `success`, `Frontend Lint, Unit Tests & Production Build`: `success`).
- **Merged `main` (`7acb38b`, Run `49811124333`):** **SUCCESS** (`Backend Offline Regression`: `success`, `Frontend Lint, Unit Tests & Production Build`: `success`).

---

## 13. Limitations & Blockers Còn Tồn Tại

- **Chưa viết lại `README.md` chính** (chủ đích tách sang bước Final README tiếp theo, đã có đầy đủ dữ liệu xác minh tại [FINAL_README_FACTSHEET.md](FINAL_README_FACTSHEET.md)).
- **`Production Release` vẫn ở mức `NO-GO`** (Local / Academic Defense Scope: **`GO`**) do hạn mức Groq free-tier, single-process in-memory stores và nhãn `human_verified = false`.
- **`QUIZ_ENABLE_E5_DEDUP`** được giữ nguyên dưới dạng runtime no-op theo quyết định bảo toàn hành vi State 8.4.
- **`verify_final_reports_consistency.py --strict`** cần thư mục untracked local `artifacts/state7_*` (trên bản clone sạch chỉ kiểm tra `docs_consistency.ok = true`).

---

## 14. Tài Liệu Sẵn Sàng Cho Final README

- [FINAL_README_FACTSHEET.md](FINAL_README_FACTSHEET.md) đã được cập nhật đầy đủ số liệu post-cleanup (`1,001` tracked files khớp tổng thư mục, đơn vị chunking `512/100` ký tự, cấu hình OCR `100/200/300`, schema `6c03`, kết quả test/CI mới nhất và toàn bộ lưu ý trung thực) để triển khai bước viết Final `README.md`.
