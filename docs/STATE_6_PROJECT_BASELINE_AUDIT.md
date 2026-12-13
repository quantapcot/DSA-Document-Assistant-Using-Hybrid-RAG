# STATE 6 — BÁO CÁO KIỂM TOÁN TOÀN DIỆN NỀN TẢNG DỰ ÁN (PROJECT BASELINE AUDIT)

**Ngày kiểm toán:** `2026-12-12` (UTC `2026-12-12`)  
**Repository:** `https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`  
**Workspace mới (Clean Clone):** `D:\DSA-Document-Assistant-Using-Hybrid-RAG`  
**Nhánh làm việc mới:** `feat/state-6-support` (tách từ `origin/main` @ `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`)  
**Phạm vi kiểm toán:** Toàn bộ mã nguồn Backend, Frontend (React + Legacy Streamlit), Hybrid RAG runtime, Authentication, Coding Practice, Coding Workspace (trên nhánh song song chưa merge), Database/Migrations, Docker/Infrastructure, Evaluation State 4 và toàn bộ các nhánh GitHub đang hoạt động.  
**Kỷ luật kiểm toán:** `0` cuộc gọi LLM API thực tế; `0` lượt chạy lại State 4 Evaluation; `0` chỉnh sửa mã nguồn; không tự suy đoán `PASS` cho các kiểm tra chưa thực thi được (`NOT VERIFIED`).

---

## 1. Executive Summary

Dự án **DSA-Document-Assistant-Using-Hybrid-RAG** tính đến `df9cb3c33fca62edeb8e45db9b98bcc3403d6709` trên `main` đã tích hợp thành công:
1. **State 1–3 Core Hybrid RAG & Learning APIs** (FastAPI, Qdrant v1.20.3, BM25+Dense+RRF+BGE Reranker, Chat, Quiz, Study Topics, Legacy Roadmap, Document Upload/Management, Anonymous Study Sessions).
2. **State 4 Comprehensive Re-evaluation** (hợp nhất đầy đủ qua `PR #27`, bảo toàn tag đóng chính thức `state-4-evaluation-closed-v1` tại `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` cùng `STATE_4_PROCESS_RETROSPECTIVE.md` — kết luận kỹ thuật vẫn là **`CLOSED WITH KNOWN LIMITATIONS — QUALITY NO-GO`**).
3. **State 5 React/Vite/TypeScript Frontend + Docker/Nginx Gateway** (`PR #22`, `PR #23`, `PR #24`).
4. **State 6.1 Account Authentication** (`PR #26`: PostgreSQL 16, Alembic `6a01`/`6a02`, Argon2id via `pwdlib`, JWT access + rotating opaque refresh cookie, CSRF/Origin check, Fernet-encrypted Email Outbox worker, DB rate limiter, 11 endpoints `/api/auth/*`, 6 trang React Auth).
5. **State 6.3 Coding Practice Problem Bank** (`PR #28`, `PR #29`: Alembic `6a03`, schema `practice` tách biệt với 3 DB roles `dsa_practice_api`/`dsa_practice_worker`/`dsa_practice_content`, 8 bài Golden DSA nguyên tác tiếng Việt, 3 endpoints `/api/practice/*`, giao diện danh mục & chi tiết bài tập trên React).

**Phát hiện trọng yếu cần lưu ý ngay cho quá trình hỗ trợ State 6:**
- **Nhánh đang phát triển song song ngoài `main`:** `origin/feat/state-6-coding-workspace` (`bf84a34d580419acf4f6055d2ad5e8df8f4629a3`, `ahead=1, behind=0`, `20` tệp) đã triển khai **State 6.4 Coding Workspace** (Monaco Editor, split-pane resizable, `localStorage` draft theo account/problem/version/language, `WorkspaceHandle.getTutorContext()`, với Run/Submit đang bị khóa chờ State 6.5 Judge).
- **Lệch cấu hình runtime Hybrid RAG:** `configs/retrieval.mvp.yaml` (được `docker-compose.yml` và `backend/app/main.py` nạp mặc định) **vẫn đang chạy `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` + `candidate_top_k: 10`**, chưa chuyển sang `intfloat/multilingual-e5-small` dù State 3/State 4 đã chứng minh MiniLM gây `43.20%` embedding truncation!
- **Phân tách Auth vs Study Sessions chưa hợp nhất:** Chỉ `/api/auth/*` và `/api/practice/*` dùng Account JWT; toàn bộ 7 router học tập (`/api/chat`, `/api/quiz`, `/api/study-topics`, `/api/roadmap`, `/api/upload`, `/api/documents`, `/api/sessions`) vẫn chạy theo `X-Session-Token` ẩn danh (SQLite TTL 8 giờ), **chưa gắn quyền sở hữu theo tài khoản người dùng**.
- **Các năng lực cốt lõi của State 6 còn thiếu hoàn toàn trên `main`:** Code Execution Sandbox / Judge (Run & Submit Code, State 6.5), Submission History & DB persistence, LLM Code Review / Optimization / Coding Tutor, Quiz/Learning Progress Persistence theo tài khoản, và toàn bộ 8 nhóm khắc phục chất lượng RAG `P0/P1` bàn giao từ State 4 (`G4-06` Q40, `G4-07`, `G4-09`, `G4-10`, `G4-12`, `G4-13`, `G4-15`, `RM_02`/`RM_03`).

---

## 2. GitHub Repository Status (Phase 1)

Kiểm tra trực tiếp qua `git fetch origin --prune --tags`, `git ls-remote`, `git rev-list` và `git cherry` tại thời điểm `2026-12-12`:
- **Default branch:** `main` (`ref: refs/heads/main`).
- **`origin/main` HEAD SHA:** `df9cb3c33fca62edeb8e45db9b98bcc3403d6709` (`2026-12-12 11:07:37 +0700` — `Merge pull request #29 from quantapcot/feat/state-6-coding-practice`).
- **Tổng số remote branches:** `31` nhánh (không tính `origin/HEAD` và `origin/main`).
- **Annotated Tags (`2`):**
  - `state-1-5-unified-baseline-v1` → target commit `c771b9cb1be0e9f327ff1c31aac62a272a5e3b1f` (đã nằm trong `origin/main`).
  - `state-4-evaluation-closed-v1` → target commit `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` (**đã merge hoàn toàn vào `origin/main`**, `merge-base --is-ancestor == True`, cùng commit hậu đóng `23f657d5fe739c5c6e6f9e0b5913c0ad83383fc6`).
- **Pull Requests:** GitHub public REST API bị giới hạn tốc độ ẩn danh (`HTTP 403 rate limit exceeded`) và máy không cài `gh` CLI; tuy nhiên lịch sử merge trên `origin/main` xác nhận đầy đủ các PR gần nhất: `#22` (`feat/state-5-frontend`), `#23` (`docker`), `#24` (`don-dep-ui-frontend`), `#26` (`feat/state-6-authentication`), `#27` (`feat/state-4-re-evaluation`), `#28` & `#29` (`feat/state-6-coding-practice`).

### 2.1. Kiểm kê các nhánh State 2–6 & toàn bộ nhánh có `ahead > 0`

| Remote Branch | HEAD SHA | Ahead / Behind vs `origin/main` | `git cherry` (`+` unique / `-` eq) | Diff vs Merge-Base | Phân loại tích hợp |
|---|---|---:|---|---|---|
| `origin/fix/state-2-live-resolution` | `23f96bea87` | `0 / 82` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` |
| `origin/feat/state-3-rag-optimization` | `2f32ff8bdf` | `0 / 67` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` |
| `origin/feat/state-4-re-evaluation` | `23f657d5fe` | `0 / 36` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` (`PR #27`) |
| `origin/feat/state-5-frontend` | `fd2d3eea88` | `0 / 47` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` (`PR #22`) |
| `origin/feat/state-6-authentication` | `18e389a240` | `0 / 26` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` (`PR #26`) |
| `origin/feat/state-6-coding-practice` | `03a5c5bbf0` | `0 / 16` | `0 / 0` | `0` files | Đã merge đầy đủ vào `main` (`PR #28`, `#29`) |
| **`origin/feat/state-6-coding-workspace`** | **`bf84a34d58`** | **`1 / 0`** | **`+1 / -0`** | **`20` files (+1088/-227)** | **CHƯA MERGE — Nhánh State 6.4 đang hoạt động (tác giả `quantapcot`, 2026-12-12)** |
| `origin/data_preprocessing` | `f4d94765d7` | `1 / 103` | `+1 / -0` | `13` files (adaptive chunking + EasyOCR) | Chưa merge lịch sử từ `2026-11-28` (cũ hơn 103 commits) |
| `origin/docs/sync-project-docs-w4-w9` | `cc5f6ea2e2` | `1 / 103` | `+1 / -0` | `23` files (docs W4–W9) | Chưa merge lịch sử từ `2026-12-01` (cũ hơn 103 commits) |
| `origin/backup-main` | `108118aad9` | `1 / 95` | `0 / 0` | **`0` files** | Merge-only commit cũ (`PR #15`), **không có code chưa tích hợp** |
| `origin/don-dep-ui-frontend` | `92d189341f` | `1 / 45` | `0 / 0` | **`0` files** | Merge ngược `PR #25` sau khi đã vào `main` qua `PR #24`, **không có code chưa tích hợp** |

*(Tất cả `20` nhánh lịch sử còn lại đều `ahead=0` — đã tích hợp toàn bộ vào `origin/main`.)*

---

## 3. Local Workspace Cleanup Report (Phase 2)

**Trạng thái Phase 2:** **`PARTIAL (SAFE HALT ON ACTIVE WORKSPACE BLOCKER)`**

### 3.1. Kết quả rà soát ổ `D:\` (độ sâu tới 5 cấp)
- **Thư mục dự án cũ tìm thấy trên ổ `D:\`:** Chỉ tồn tại **DUY NHẤT 01** bản clone Git của repository này là **`D:\DSA-State2-Review`** (`origin = https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git`).
- **Thư mục đích `D:\DSA-Document-Assistant-Using-Hybrid-RAG`:** Đã **không tồn tại** trước khi bắt đầu Phase 3 (đường dẫn đích trống sẵn, không có thư mục dự án cũ thứ hai trên ổ `D:\`). Một worktree tạm cũ (`baseline_0a0eefa`) đã nằm sẵn trong `D:\$RECYCLE.BIN`.
- **Thư mục không phải bản clone (KHÔNG XÓA):** `D:\DSA-State4-Backups` (`NO_GIT`, kho lưu trữ `12` bản backup SHA-256 của State 4) — được giữ nguyên tuyệt đối.
- **Docker volumes:** Docker Desktop daemon không chạy (`npipe:////./pipe/dockerDesktopLinuxEngine` không sẵn sàng); không đụng tới bất kỳ Docker volume nào.

### 3.2. Kiểm kê & Sao lưu Dữ liệu Chưa có trên GitHub trong `D:\DSA-State2-Review`
- **Git status:** Working tree sạch; `0` stash; toàn bộ nhánh local (kể cả `fix/state-2-evaluation-integrity` @ `303be43` và `feat/state-4-re-evaluation` @ `23f657d`) đều đã có trong `origin/main` (`is-ancestor == True`).
- **Dữ liệu cục bộ/ignored chưa có trên GitHub đã sao lưu an toàn:**
  - `.local-qa/` (`830` files, `200.33 MB` — hồ sơ QA State 2–4 & 2 kho Qdrant local)
  - `data/runtime/` (`7` files, `0.02 MB` — `study_sessions.sqlite3` & `qdrant_local/`)
  - `backend/.env` (`1,623` bytes — chứa secret cục bộ, **KHÔNG đọc/in nội dung**)
- **Bản sao lưu xác minh SHA-256:** `D:\DSA-Workspace-Cleanup-Backup-20261212\` (**`838` files, `0` mismatches**, kèm `manifest_sha256.json`).

### 3.3. Lý do dừng xóa `D:\DSA-State2-Review` (Blocker An toàn)
1. Chỉ có **01** thư mục dự án cũ thực tế tồn tại (`D:\DSA-State2-Review`), không phải 02 thư mục.
2. `D:\DSA-State2-Review` hiện là **Active Workspace & Command Working Directory** của chính phiên agent này (đồng thời cung cấp interpreter `D:\DSA-State2-Review\.venv\Scripts\python.exe`). Xóa thư mục đang bị khóa làm CWD của tiến trình đang chạy sẽ phá vỡ các lệnh thực thi ở Phases 3–7.
3. **Thao tác dọn dẹp an toàn có thể khôi phục (Recycle Bin) sau khi bạn chuyển IDE sang `D:\DSA-Document-Assistant-Using-Hybrid-RAG`:**
   ```powershell
   Add-Type -AssemblyName Microsoft.VisualBasic
   [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory('D:\DSA-State2-Review', 'OnlyErrorDialogs', 'SendToRecycleBin')
   ```

---

## 4. New Workspace Verification (Phase 3)

**Trạng thái Phase 3:** **`SUCCESS`**
- **Đường dẫn clone sạch:** `D:\DSA-Document-Assistant-Using-Hybrid-RAG` (`887` tracked files).
- **Clone đầy đủ (non-shallow):** `git rev-parse --is-shallow-repository` = `false`.
- **Đối chiếu SHA:** `Local main HEAD` = `origin/main` = `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`.
- **Remote URL:** `https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git`.
- **Toàn vẹn Git objects, LFS & Submodules:** `git fsck --no-progress` trả `0` lỗi; `git submodule status` rỗng (không dùng submodule); `git lfs ls-files` rỗng (không dùng LFS); working tree sạch trước khi xuất báo cáo Phase 7.

---

## 5. Branch Creation Verification (Phase 4)

**Trạng thái Phase 4:** **`SUCCESS`**
- **Tên nhánh mới:** `feat/state-6-support` (kiểm tra trước xác nhận chưa tồn tại ở cả local lẫn remote).
- **Remote branch URL:** `https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/feat/state-6-support`
- **Xác minh 3-điểm SHA:**
  - `HEAD` (`feat/state-6-support`): `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`
  - `origin/main`: `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`
  - `origin/feat/state-6-support`: `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`
- **Tách biệt công việc:** Chưa merge `origin/feat/state-6-coding-workspace`; không chỉnh sửa `main` hay nhánh thành viên khác.

---

## 6. System Architecture Overview

```mermaid
flowchart LR
    Browser["Browser (React 19 + Vite + Tailwind)"] -->|Same-Origin :8080 / Vite Proxy :5173| Nginx["Nginx Gateway (Docker) / Vite Dev"]
    Nginx -->|/api/*| FastAPI["FastAPI Backend (:8000, app/main.py)"]
    FastAPI -->|Account JWT & Outbox| PGAuth["PostgreSQL 16 (public.auth_*)"]
    FastAPI -->|Least-Privilege dsa_practice_api| PGPrac["PostgreSQL 16 (practice.* + public view)"]
    FastAPI -->|Anonymous X-Session-Token 8h TTL| SQLite["SQLite (data/runtime/study_sessions.sqlite3)"]
    FastAPI -->|Hybrid Dense+BM25+RRF+BGE| Qdrant["Qdrant v1.20.3 (:6333)"]
    FastAPI -->|OpenAI-compatible HTTPS| Groq["Groq LLM (openai/gpt-oss-120b)"]
    Worker["auth-email-worker (Fernet decrypt)"] -->|Poll outbox| PGAuth
    Worker -->|SMTP| Mailpit["Mailpit (:1025 / UI :8025)"]
```

- **Backend (`backend/app/`, `105` files):** Kiến trúc phân lớp rõ ràng: `api/routes/` (9 routers, 24 endpoints), `api/middleware/observability.py`, `auth/` (15 modules), `practice/` (7 modules + `seed_data/golden.json`), `orchestration/` (9 modules), `retrieval/` (7 modules), `generation/` (12 modules), `document_processing/` (4 modules), `safety/` (2 modules), `schemas/` (2 modules).
- **Frontend (`frontend/web/`, `88` files chính):** React 19.1, TypeScript, Vite, React Router v7, TanStack Query v5, Radix UI, Tailwind CSS v4, KaTeX + `react-markdown` + `highlight.js`, MSW v2 mock server, Vitest + Playwright E2E. Vẫn còn lưu legacy Streamlit UI tại `frontend/app.py` (`profiles: [legacy]` trong `docker-compose.yml`).
- **Persistence kép:** PostgreSQL 16 (`public.auth_*` + `practice.*` qua Alembic `6a01`–`6a03`) cho Account Auth & Practice Catalog; SQLite (`study_sessions.sqlite3`) + Qdrant v1.20.3 cho Study Sessions & Vector/Chunk Index.

---

## 7. Full Feature Inventory

> **Quy ước trạng thái:** `VERIFIED WORKING` (đã xác minh chạy đạt trong phiên này) · `IMPLEMENTED` (có mã nguồn đầy đủ nhưng chưa chạy xác minh runtime/DB trong phiên này) · `PARTIAL` (triển khai chưa đầy đủ) · `MOCK/STUB` (chỉ có dữ liệu giả/placeholder) · `NOT IMPLEMENTED` (chưa có mã nguồn) · `IN PROGRESS` (đang phát triển trên nhánh khác ngoài `main`) · `NOT VERIFIED` (chưa đủ điều kiện môi trường kiểm chứng).

| ID | Module | Feature | Backend | Frontend | Tests | Status | Evidence | Remaining Work |
|---|---|---|---|---|---|---|---|---|
| **F-01** | Core RAG | Document Upload & Parsing (PDF/DOCX) | `POST /api/upload`, `document_parser.py`, `ingestion_flow.py` | `DocumentsPage.tsx` | `test_document_lifecycle.py` (PASS) | `VERIFIED WORKING` | `backend/app/api/routes/upload.py`, `pymupdf`/`python-docx` | Không có OCR trên `main` (OCR nằm ở nhánh cũ `origin/data_preprocessing`) |
| **F-02** | Core RAG | Text Cleaning & Chunking (`recursive` 512/100 & `token_aware`) | `text_cleaner.py`, `chunker.py` | N/A | `test_adaptive_chunking.py` (PASS) | `VERIFIED WORKING` | `backend/app/document_processing/chunker.py`, `config.py:44-46` | Chưa có boilerplate/slide-header filter (`P0-05`) |
| **F-03** | Core RAG | Hybrid Retrieval (BM25 + Dense + RRF + BGE Reranker) | `hybrid_search.py`, `keyword_search.py`, `vector_search.py`, `reranker.py` | N/A | `test_hybrid_search.py`, `test_reranker.py`, `test_retrieval_pipeline.py` (PASS) | `PARTIAL` | `configs/retrieval.mvp.yaml` **vẫn dùng MiniLM** + `candidate_top_k=10` | Chuyển runtime YAML sang `E5-small`, sửa Context Packing (`G4-06` Q40 `60% < 70%`) |
| **F-04** | Learning | Conversational Chat + Citations + Abstention | `POST /api/chat`, `rag_engine.py`, `query_rewriter.py`, `citations.py`, `abstention.py` | `ChatPage.tsx`, `CitationList.tsx`, `GenerationModeBanner.tsx` | `test_state3_chat_*.py` (PASS offline); API tests cần `sqlalchemy` | `PARTIAL` | `backend/app/api/routes/chat.py`; State 4 `G4-07 FAIL (40% HO20)`, `G4-09 FAIL (94.2%)`, `G4-10 FAIL (80.83%)` | Khắc phục P0-01 (correctness/truncation/abstention), P0-03 (citations/faithfulness), gắn Account JWT |
| **F-05** | Learning | Document Management (List/Delete per Session) | `GET/DELETE /api/documents` | `DocumentsPage.tsx` | `test_document_lifecycle.py` (PASS) | `PARTIAL` | `backend/app/api/routes/documents.py` dùng `X-Session-Token` (TTL 8h) | Chưa phân tách/lưu lâu dài theo `auth_users.id` |
| **F-06** | Learning | Study Sessions (Anonymous Workspace Lifecycle) | `POST /api/sessions`, `DELETE /api/sessions/current`, `study_sessions.py` | `SessionContext.tsx`, `SessionStatusBar.tsx` | `test_study_sessions.py` (`NOT VERIFIED` - cần `sqlalchemy`) | `IMPLEMENTED` | `backend/app/orchestration/study_sessions.py` (SQLite + sweeper) | Hợp nhất hoặc liên kết với Account Session |
| **F-07** | Learning | Hybrid Quiz Generation (Deterministic + LLM) | `POST /api/quiz`, `quiz_generator.py`, `quiz_solvers.py`, `quiz_blueprint.py` | `QuizPage.tsx` | `test_state3_quiz_optimization.py` (PASS offline) | `PARTIAL` | State 4 `G4-12 FAIL (1/8)`, `G4-13 FAIL (13/40 Joint PASS)`, `R4-01 NOT MET` | Sửa P0-04 (duplicate options, preconditions, `QZ_08`), P1-02 (mở rộng solver), P1-03 (lưu trace) |
| **F-08** | Learning | Quiz Interactive Taking & Client-Side Scoring | Không có backend endpoint | `QuizPage.tsx` (`selectedAnswers`, `submitted`, `score`, `explanation`) | `frontend/web/src/test/quiz.test.tsx` (`NOT VERIFIED` local) | `PARTIAL` | `frontend/web/src/pages/QuizPage.tsx` (chấm điểm trên client, mất khi reload) | Thiếu backend submission/grading persistence, wrong-answer retry/revision & history |
| **F-09** | Learning | Study Topics Extraction & Concept Inventory | `POST /api/study-topics`, `concept_inventory.py` | `StudyTopicsPage.tsx` | `test_state3_study_topics.py` (`NOT VERIFIED` - cần `sqlalchemy`) | `PARTIAL` | State 4 `G4-15 FAIL (Recall 71.25% <= 72.62% < 90%)`, `G4-14 PROVISIONAL` | Nâng Recall ≥ 90% bằng trích xuất thân văn bản & alias Việt–Anh (`P1-01`) |
| **F-10** | Learning | Legacy Study Roadmap (`/api/roadmap`, `/api/revision`) | `POST /api/roadmap`, `revision_generator.py`, `study_planner.py` | Chỉ có trong `api/client.ts` & legacy Streamlit `revision_ui.py` (không có route React) | `test_study_quality.py` (PASS offline) | `PARTIAL` | State 4 `RM_02` & `RM_03` đều `FAIL/FAIL` semantic QA; thiếu `AVL`/`BFS`; lỗi corpus `T21` | Khắc phục P0-05 hoặc quyết định retire/expose có kiểm soát |
| **F-11** | Learning | Learning History & Progress Tracking (Persistent) | Không có | Chỉ lưu tạm state phiên trong `StudyWorkspaceStore.tsx` | N/A | `NOT IMPLEMENTED` | `QuizPage.tsx` (`history=0`, `localStorage=0`); không có bảng DB learning history | Thiết kế schema & API lưu lịch sử Chat/Quiz/Practice progress theo tài khoản |
| **F-12** | Auth | Registration, Email Verification & Resend | `POST /api/auth/register`, `/verify-email`, `/resend-verification`, `outbox.py`, `email_worker.py` | `RegisterPage`, `VerifyEmailPage` (`src/auth/pages.tsx`) | `tests/auth/test_api.py`, `test_outbox.py` (`NOT VERIFIED` local - cần Postgres/deps) | `IMPLEMENTED` | `backend/app/auth/*`, Alembic `6a01` & `6a02`, Fernet-encrypted outbox | Xác minh trên môi trường Python/Postgres đầy đủ & full Docker |
| **F-13** | Auth | Login, Rotating Refresh Cookie, Logout & Logout-All | `POST /api/auth/login`, `/refresh`, `/logout`, `/logout-all`, `security.py` | `LoginPage`, `AccountActions.tsx`, `src/auth/context.tsx` | `tests/auth/test_api.py`, `frontend/web/src/test/auth.test.tsx` (`NOT VERIFIED` local) | `IMPLEMENTED` | Argon2id (`pwdlib`), JWT HS256, `HttpOnly` cookie + Origin/CSRF check, DB rate limiter | Xác minh full Docker/Nginx proxy cookie forwarding |
| **F-14** | Auth | Account Profile & Password Lifecycle (`me`, forgot/reset/change) | `GET /api/auth/me`, `POST /forgot-password`, `/reset-password`, `/change-password` | `AccountPage`, `ForgotPasswordPage`, `ResetPasswordPage` | `tests/auth/test_api.py` (`NOT VERIFIED` local) | `IMPLEMENTED` | `backend/app/api/routes/auth.py:121-139` | Đã có trên `main`, chưa có role management UI cho Admin |
| **F-15** | Auth | Account-Scoped Data Isolation for Study Workspace | Chỉ áp dụng cho `/api/practice/*` (`require_role`) | `PracticeAuthGate.tsx` & `PracticeAuthCacheSync` | `test_study_compatibility.py` (`NOT VERIFIED` local) | `PARTIAL` | `chat.py`, `quiz.py`, `documents.py`, `upload.py`, `study_topics.py` có `auth_jwt=False` | Gắn `user_id` từ Account JWT cho Study routes khi mở rộng State 6 |
| **F-16** | Practice | Golden DSA Problem Bank & Seed Pipeline (8 bài, 4 ngôn ngữ) | `practice/models.py`, `seed.py`, `seed_data/golden.json`, `alembic/versions/6a03_practice_catalog.py`, `practice_grants.sql` | N/A | `tests/practice/test_schemas.py` (**PASS**); DB seed tests cần Postgres & `golden-private.json` | `IMPLEMENTED` | `8` bài (`4` Easy, `4` Medium, `0` Hard), `python3`/`cpp17`/`cpp20`/`cpp23`, `24` public examples + `64` private testcases (tách riêng qua SHA-256) | Mở rộng thêm bài Hard & tài liệu bản quyền rõ ràng; cần `golden-private.json` từ quản lý để seed local |
| **F-17** | Practice | Problem Catalog API & Bank/Detail UI (Search, Filter, Pagination) | `GET /api/practice/problems`, `/problems/{slug}`, `/topics`, `catalog.py` | `PracticeBankPage.tsx`, `PracticeProblemPage.tsx`, `StarterCodeViewer.tsx`, `ExampleCaseList.tsx` | `test_practice_api.py` (`NOT VERIFIED` local); `STATE_6_3_6` báo `PASS` trên native stack | `IMPLEMENTED` | `backend/app/api/routes/practice.py` (JWT + `is_practice_reader` + `Cache-Control: private, no-store`) | `PracticeProblemPage.tsx` trên `main` mới là read-only viewer (editor ở nhánh State 6.4) |
| **F-18** | Coding Workspace | Monaco Code Editor, Split Layout & Local Draft Persistence | Không đổi backend | `CodingWorkspace.tsx`, `WorkspaceEditor.tsx`, `practiceDraft.ts` (**CHỈ CÓ trên `origin/feat/state-6-coding-workspace`**) | `practice-draft.test.ts` (trên nhánh 6.4; `67` Vitest + `18` Playwright báo PASS ở `STATE_6_4`) | `IN PROGRESS` | Commit `bf84a34d58` (`ahead=1` trên `origin/feat/state-6-coding-workspace`), chưa merge vào `main` | Chờ merge PR State 6.4; lưu ý draft chỉ nằm ở `localStorage` trình duyệt (không đồng bộ server) |
| **F-19** | Coding Practice | Run Code, Submit Code & Sandboxed Execution Judge | Không có | Nút Run/Submit bị disable cố ý trong State 6.4 (`types/practiceWorkspace.ts` chỉ là contract dự phòng) | Không có | `NOT IMPLEMENTED` | Không có route `/run` hay `/submit` trong `practice.py`; không có bảng `practice_submissions` | Kế hoạch **State 6.5 Judge** (sandbox isolation, deterministic runner dùng `dsa_practice_worker`) |
| **F-20** | Coding Practice | Submission History, LLM Code Review, Optimization & Coding Tutor | Không có | Chỉ có `WorkspaceHandle.getTutorContext()` ref hook trống trên nhánh 6.4 | Không có | `NOT IMPLEMENTED` | `STATE_6_4_IMPLEMENTATION_REPORT.md`: *"No Tutor UI, request or prompt is introduced here"* | Thiết kế API/UI lưu bài nộp, chấm định tính/review/gợi ý tối ưu & Coding Tutor |
| **F-21** | Evaluation | State 4 Evaluation Preservation & Artifacts | `evaluation/state4/*` (`25` scripts), `datasets/*_v3/v2.jsonl`, `option_b_manifest.json` | N/A | `tests/test_state4_*.py` (**`23/23 PASS`**) | `VERIFIED WORKING` | Đủ 7 báo cáo `STATE_4_*.md`, tag `state-4-evaluation-closed-v1` trong `main`, `chunks.jsonl` (`10.45 MB`) | Giữ bất biến làm đường cơ sở so sánh State 6/7 |
| **F-22** | Infrastructure | Docker Compose Full Stack (Postgres, Mailpit, Qdrant, Backend, Nginx/React) | `docker-compose.yml`, `docker-compose.auth-dev.yml`, `docker-compose.qdrant-v1203.yml` | `frontend/web/Dockerfile`, `nginx/*.conf` | `NOT VERIFIED` (Docker Desktop daemon không chạy) | `NOT VERIFIED` | `STATE_6_3_6` cũng ghi rõ *"Full Docker runtime not run"* | Bắt buộc kiểm thử full Docker build + Nginx proxy + healthcheck ở State 6/7 |

---

## 8. Backend Status

- **Cấu trúc sạch, hiện đại:** FastAPI (`app/main.py`) sử dụng composite lifespan (`auth_lifespan` + `practice_lifespan` + `study_lifespan`), warmup embedding/reranker trên background thread để tránh Docker healthcheck timeout, và `ObservabilityMiddleware`.
- **Tổng số endpoints (`24`):** Auth (`11`), Practice (`3`), Study/RAG (`7`: `/api/chat`, `/api/quiz`, `/api/roadmap`, `/api/revision` [deprecated], `/api/study-topics`, `/api/upload`, `/api/documents`, `/api/documents/{id}` → 8 paths), Sessions (`2`), Health (`2`: `/health`, `/ready`), Root (`1`).
- **Phát hiện phụ thuộc quan trọng:** `backend/app/api/routes/health.py` import `sqlalchemy.exc.SQLAlchemyError` ở mức top-level, nên toàn bộ ứng dụng FastAPI hiện **bắt buộc** cài đủ nhóm dependency State 6 (`SQLAlchemy`, `alembic`, `psycopg[binary]`, `pwdlib[argon2]`, `PyJWT`, `email-validator`, `cryptography`) trong `backend/requirements.txt`.

---

## 9. Frontend Status

- **React Web App (`frontend/web/`):** `13` routes (`OverviewPage`, `DocumentsPage`, `ChatPage`, `QuizPage`, `StudyTopicsPage`, `PracticeBankPage`, `PracticeProblemPage`, `LoginPage`, `RegisterPage`, `VerifyEmailPage`, `ForgotPasswordPage`, `ResetPasswordPage`, `AccountPage`).
- **Tích hợp API thực:** `src/api/client.ts`, `src/auth/api.ts`, `src/api/practice.ts` kết nối đầy đủ với backend FastAPI; MSW v2 (`src/mocks/`) chỉ dùng cho dev/test mock mode.
- **UX & Accessibility:** Đã có dark/light theme (`ThemeContext`), Toast notifications, Radix UI primitives (`Dialog`, `DropdownMenu`, `Tabs`, `Tooltip`), loading skeletons, empty/error states, responsive layout, và cơ chế xóa cache React Query khi đổi user (`PracticeAuthCacheSync` trong `App.tsx`).
- **Khoảng trống Frontend trên `main`:** Chưa có Monaco editor (đang nằm ở nhánh `feat/state-6-coding-workspace`); chưa có trang `/roadmap`; chưa có Dashboard theo dõi tiến độ học tập dài hạn; chưa có UI Run/Submit, lịch sử bài nộp hay Coding Tutor.
- **Legacy Streamlit (`frontend/app.py`):** Vẫn tồn tại trong repo dưới profile `legacy` của Docker Compose; không tích hợp Auth hay Coding Practice.

---

## 10. Hybrid RAG Status (Runtime Thực tế vs Nghiên cứu State 3/4)

| Thành phần | Cấu hình Đánh giá State 3/4 (`state3_e5_frozen`) | Cấu hình Runtime Thực tế trên `main` (`configs/retrieval.mvp.yaml` & `config.py`) | Đánh giá |
|---|---|---|---|
| **Document Parsing & OCR** | PyMuPDF + python-docx (không OCR) | PyMuPDF + python-docx (**không có OCR**; OCR nằm ở nhánh cũ `origin/data_preprocessing`) | Khớp nhưng thiếu OCR cho PDF scan |
| **Chunking** | `recursive` `512` chars / `100` overlap | `CHUNKING_STRATEGY="recursive"` (`chunker.py` 512/100); cũng hỗ trợ `token_aware` (`112/20`) | Khớp `recursive`, thiếu lọc boilerplate |
| **Embedding Model** | **`intfloat/multilingual-e5-small`** (`0.00%` truncation) | **`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`** (`43.20%` truncation!) | **LỆCH NGHIÊM TRỌNG — Runtime chưa nâng lên E5-small!** |
| **Retrieval & Rerank** | BM25 + Dense + RRF(`k=60`) + `BAAI/bge-reranker-v2-m3` (`candidate_top_k=20`, `max_length=256`) | BM25 + Dense + RRF(`k=60`) + `BAAI/bge-reranker-v2-m3` (`candidate_top_k=10`, `max_length=512`, `final_top_k=5`) | **LỆCH `candidate_top_k=10` (thấp hơn pool 20/30)** |
| **LLM & Quota Guard** | Groq `openai/gpt-oss-120b`, fail-closed `GROQ_TOKENS_PER_MINUTE` | Groq `openai/gpt-oss-120b`, fail-closed (`GROQ_ALLOW_UNCONFIGURED_QUOTA=False`) | Khớp, an toàn chi phí |
| **Chất lượng đầu cuối (State 4)** | `G4-06` Q40 `FAIL (60%)`, `G4-07 FAIL (40%)`, `G4-09 FAIL (94.2%)`, `G4-10 FAIL (80.83%)`, `G4-12/13 FAIL`, `G4-15 FAIL` | **Chưa có bất kỳ bản vá P0/P1 State 4 nào được triển khai trên `main`** | **`QUALITY NO-GO` vẫn nguyên hiệu lực** |

---

## 11. Authentication Status

- **Thiết kế bảo mật rất chặt chẽ (`backend/app/auth/`):**
  - Băm mật khẩu bằng **Argon2** (`pwdlib[argon2]`), chuẩn hóa email `lower(btrim(email))` bằng DB `CheckConstraint`.
  - Access JWT ngắn hạn (HS256, bắt buộc khóa bí mật 32 bytes ở môi trường protected) kết hợp **opaque Refresh Token lưu hash SHA-256** trong `auth_refresh_tokens` có cơ chế rotation & revoke theo phiên (`auth_sessions`) hoặc toàn bộ phiên (`/logout-all`).
  - Bảo vệ cookie bằng kiểm tra `Origin`/CSRF (`_ORIGIN`), `HttpOnly`, `SameSite`, `Secure` (tùy cấu hình môi trường).
  - Gửi email xác thực & đặt lại mật khẩu bất đồng bộ qua **Email Outbox mã hóa Fernet** (`auth_email_outbox` + tiến trình riêng `app.auth.email_worker` với cơ chế lease/retry/dead-letter).
  - Giới hạn tần suất lưu trong PostgreSQL (`auth_rate_limits`).
- **Điểm cần lưu ý:** Các route học tập (`/api/chat`, `/api/quiz`, `/api/upload`, `/api/documents`, `/api/study-topics`, `/api/roadmap`) **chưa kết nối với Auth**, nên người dùng đăng nhập và người dùng ẩn danh hiện dùng chung cơ chế Study Session riêng biệt (không đồng bộ dữ liệu học tập theo tài khoản).

---

## 12. Coding Practice Status

- **Đã hoàn thiện vững chắc phần Problem Bank & Privacy (`State 6.3` trên `main`):**
  - **Dữ liệu Golden (`backend/app/practice/seed_data/golden.json`):** `8` bài DSA biên soạn nguyên tác tiếng Việt (ngữ cảnh thực tế, không sao chép nguyên văn đề thi bản quyền): `two-sum`, `binary-search`, `valid-parentheses`, `maximum-subarray`, `binary-tree-inorder-traversal`, `number-of-islands`, `coin-change`, `merge-intervals` (`4` Easy, `4` Medium, `0` Hard).
  - **Ngôn ngữ starter code:** `4` cấu hình (`python3`, `cpp17`, `cpp20`, `cpp23`), `24` public examples (`3`/bài) công khai, `64` private testcases & reference solutions tách hoàn toàn khỏi repo công khai (đối chiếu bằng `private_sha256`).
  - **Bảo mật DB theo nguyên tắc đặc quyền tối thiểu (`practice_grants.sql`):** Backend runtime kiểm tra trực tiếp `is_practice_reader(session)` và từ chối chạy nếu kết nối bằng superuser, role `dsa_practice_content`, hoặc role có quyền đọc bảng `practice_test_cases` hay cột `reference_source`.
  - **Frontend trên `main`:** `PracticeBankPage.tsx` (tìm kiếm, lọc độ khó, lọc chủ đề, phân trang) và `PracticeProblemPage.tsx` (hiển thị đề bài, ràng buộc, ví dụ công khai và `StarterCodeViewer.tsx` chỉ đọc/copy).
- **Chưa có trên `main`:** Code editor, Run/Submit, Sandbox Judge, Submission History, Grading, Review/Optimization, Coding Tutor.

---

## 13. Coding Workspace Status

- **Trên `main`:** **`NOT IMPLEMENTED`** (`PracticeProblemPage.tsx` chỉ hiển thị `StarterCodeViewer.tsx` dạng chỉ đọc).
- **Trên nhánh song song `origin/feat/state-6-coding-workspace` (`bf84a34d58`, State 6.4):** **`IN PROGRESS` (đã hoàn tất và được Project Owner phê duyệt trên nhánh feature, chờ merge):**
  - Tích hợp `@monaco-editor/react@4.7.0`, `monaco-editor@0.58.0`, `react-resizable-panels@4.27.2` (lazy-loaded + same-origin editor worker + local C++/Python grammars, không gọi CDN).
  - Lưu bản nháp tự động vào `localStorage` theo khóa `(accountId, problemId, versionId, language)` với cảnh báo khi storage lỗi và hộp thoại xác nhận khôi phục mã mẫu.
  - Chuẩn bị sẵn `types/practiceWorkspace.ts` (khung kết quả Run/Submit cho State 6.5) và `WorkspaceHandle.getTutorContext()` (hook cho Coding Tutor tương lai).
  - **Giới hạn đã biết:** Nút Run & Submit bị vô hiệu hóa; bản nháp nằm plaintext trên `localStorage` của trình duyệt (không đồng bộ đa thiết bị); Vite phát cảnh báo kích thước chunk (`~3.12 MB` minified / `809 kB` gzip cho Monaco chunk).

---

## 14. State 4 Evaluation Preservation

Kiểm tra trực tiếp trên bản clone sạch `D:\DSA-Document-Assistant-Using-Hybrid-RAG`:
- **Tag đóng chính thức:** `state-4-evaluation-closed-v1` → `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` (đã tích hợp trong `main`).
- **Tài liệu & Báo cáo State 4:** Đầy đủ `100%` (`STATE_4_EVALUATION_PLAN.md`, `STATE_4_DATASET_VALIDATION.md`, `STATE_4_ARTIFACT_MANIFEST.md`, `STATE_4_ACCEPTANCE_MATRIX.md`, `STATE_4_FINAL_REPORT.md`, `STATE_4_TO_STATE_6_7_HANDOVER.md`, `STATE_4_PROCESS_RETROSPECTIVE.md`).
- **Bộ dữ liệu & Artifacts công khai:** Đầy đủ `evaluation/state4/datasets/benchmark_40_v3.jsonl`, `heldout_20_v2.jsonl`, `robustness_v3.jsonl`, `dataset_manifest_v4.json`, `option_b_manifest.json`, và `evaluation/artifacts/recursive_512_100/chunks.jsonl` (`10,451,024` bytes).
- **Hồ sơ QA cục bộ & sổ ngân sách (gitignored):** Không đẩy lên GitHub (đúng quy định bảo mật); đã được sao lưu an toàn tại `D:\DSA-State4-Backups\` (`12` bản) và `D:\DSA-Workspace-Cleanup-Backup-20261212\`.
- **Kiểm thử hạ tầng State 4 trên bản clone sạch:** **`23/23 PASS`**.

---

## 15. Database & Infrastructure Status

- **Alembic Migrations (`backend/alembic/versions/`):** `6a01_auth_schema.py` → `6a02_email_outbox.py` → `6a03_practice_catalog.py` (`head`).
- **PostgreSQL 16 Tables:** `public` (`auth_users`, `auth_sessions`, `auth_refresh_tokens`, `auth_email_tokens`, `auth_rate_limits`, `auth_email_outbox`) + `practice` (`practice_problems`, `practice_problem_versions`, `practice_topics`, `practice_version_topics`, `practice_version_languages`, `practice_test_cases`, view `practice_public_test_cases`, 3 trigger guards).
- **Qdrant:** `qdrant/qdrant:v1.20.3` (`qdrant_data_v1203` volume).
- **Compose Configurations:** `docker-compose.yml` (full stack: Postgres, `auth-migrate`, `auth-email-worker`, Mailpit, Qdrant, Backend, Frontend Nginx `:8080`, legacy Streamlit `:8501`), `docker-compose.auth-dev.yml` (local dev Postgres `:55432` + Mailpit `:8025`), `docker-compose.qdrant-v1203.yml`.
- **Trạng thái kiểm chứng hạ tầng:** **`NOT VERIFIED`** tại phiên này do Docker Desktop Linux engine không chạy (cũng chưa được kiểm chứng runtime full-stack trong `STATE_6_3_6_IMPLEMENTATION_REPORT.md`).

---

## 16. Test Results (Thực thi An toàn trên Clean Clone)

Toàn bộ kiểm thử chạy ở chế độ chỉ đọc (`PYTHONDONTWRITEBYTECODE=1`, pytest cache đặt ngoài repo, `0` cuộc gọi Groq, `0` chỉnh sửa file):

| Nhóm kiểm thử | Phạm vi chạy | Kết quả thực tế trong phiên này | Ghi chú minh bạch |
|---|---|---|---|
| **State 4 Evaluation Infra & Datasets** | `tests/test_state4_*.py` (`3` files) | **`23 passed`** (0 failed) | Xác minh trực tiếp trên bản clone sạch |
| **Practice Pydantic Schemas** | `tests/practice/test_schemas.py` | **PASS** (nằm trong tổng `421` passed) | Xác minh trực tiếp |
| **Backend/RAG Offline Unit Tests** | `27/31` file trong `tests/unit/` (trừ 4 file import `app.main`) | **`421 passed`** (gộp cùng State 4 & Practice schemas, `29.89s`) | Xác minh trực tiếp |
| **Backend/RAG Offline Integration Tests** | `6/11` file trong `tests/integration/` (không import `app.main`) | **`37 passed`** (`13.46s`, 1 deprecation warning `fitz`) | Xác minh trực tiếp (**Tổng xác minh trực tiếp = `458 passed, 0 failed`**) |
| **FastAPI App-Level Tests (`9` files)** | `4` unit + `5` integration files import `app.main` | **`NOT VERIFIED`** (`ModuleNotFoundError: No module named 'sqlalchemy'`) | Môi trường Python chạy thử là `.venv` cũ của State 4 (chưa cài `backend/requirements.txt` mới của State 6) |
| **Auth & Practice DB Tests** | `tests/auth/*`, `tests/practice/test_practice_api.py` | **`NOT VERIFIED`** | Yêu cầu PostgreSQL 16 đang chạy + `backend/requirements.txt` mới + `golden-private.json` |
| **Frontend Vitest / Lint / Build / Playwright** | `frontend/web/` | **`NOT VERIFIED`** | Bản clone sạch chưa chạy `npm ci` (`node_modules` chưa cài; giữ sạch clone) — tham khảo báo cáo lịch sử: `STATE_6_3_6` ghi `62` Vitest + `18` Playwright mock + `3` real PASS trên `main` |
| **Full Docker Stack** | `docker-compose.yml` | **`NOT VERIFIED`** | Docker Desktop daemon không hoạt động |

---

## 17. Incomplete Features

1. **Coding Practice Execution & Judging (State 6.5):** Chưa có endpoint Run/Submit, chưa có execution sandbox (Docker/seccomp/rlimit isolation), chưa có worker chấm hidden testcases, chưa có bảng `practice_submissions`.
2. **AI Coding Review, Optimization & Coding Tutor:** Chưa có API/prompt/UI phản hồi mã nguồn, phân tích độ phức tạp lời giải hay tích hợp `WorkspaceHandle.getTutorContext()`.
3. **Coding Workspace trên `main`:** Đã xong trên nhánh `origin/feat/state-6-coding-workspace` (`bf84a34d`) nhưng chưa merge vào `main`.
4. **Quiz Submission Persistence, Revision & Learning Progress Dashboard:** `QuizPage.tsx` mới chấm tạm trên client; chưa có lưu lịch sử làm bài, theo dõi tiến bộ theo chủ đề hay ôn lại câu sai theo tài khoản.
5. **Account-Scoped Study Workspace:** Tài liệu, chat, quiz, study topics vẫn chạy theo `X-Session-Token` ẩn danh 8 giờ thay vì gắn với `auth_users.id`.
6. **Toàn bộ Backlog Sửa lỗi Chất lượng Hybrid RAG từ State 4 (`P0-01`..`P0-05`, `P1-01`..`P1-03`):** Chưa có hạng mục nào được triển khai trên `main`.
7. **OCR cho PDF scan:** Mã OCR tồn tại trên nhánh cũ `origin/data_preprocessing` (`f4d94765`, behind 103 commits), chưa tích hợp vào `main`.

---

## 18. Bugs & Technical Debt

1. **Runtime Config Drift (`configs/retrieval.mvp.yaml`):** Runtime mặc định vẫn cấu hình `paraphrase-multilingual-MiniLM-L12-v2` + `candidate_top_k=10` thay vì `intfloat/multilingual-e5-small`, gây cắt cụt `43.20%` chunk dài khi chạy thực tế.
2. **Chất lượng RAG/Quiz/Roadmap ở mức `NO-GO` (xác nhận từ State 4):**
   - Chat `HO20` đúng `40%` (`G4-07 FAIL`), `Q40 Packed CER = 60%` (`G4-06 FAIL`), Citation-label `94.2%` (`G4-09 FAIL`), Faithfulness `80.83%` (`G4-10 FAIL`).
   - Quiz `1/8` sạch `5/5`, `13/40` Joint PASS (`G4-12/13 FAIL`), lỗi 2 đáp án cùng đúng (`#03`, `#28`), thiếu tiền điều kiện, lỗi tính toán (`#10`, `#15`), `QZ_08 = 0/5`.
   - Legacy Roadmap `RM_02`/`RM_03` `0/2` semantic QA (thiếu `AVL`/`BFS`, đảo ngược tiên quyết sư phạm `T10→T2`, boilerplate, lỗi tài liệu nguồn `RM_03.T21`).
   - Study Topics Recall `71.25%` (`G4-15 FAIL`).
3. **Thiếu Verification Observability:** Backend không persist `deterministic_problem_spec`, solver trace, `llm_verification_result` hay Roadmap rejected candidates (`NOT_PERSISTED`).
4. **Tight Coupling trong `health.py`:** `health.py` import trực tiếp `SQLAlchemyError` khiến toàn bộ test FastAPI cũ fail nếu thiếu `sqlalchemy`.
5. **Tồn dư Legacy UI & Dead API Client Method:** Legacy Streamlit (`frontend/app.py`) và hàm `generateRoadmap` trong `frontend/web/src/api/client.ts` (không có route React nào gọi) làm tăng chi phí bảo trì.
6. **Nợ kỹ thuật tài liệu & phụ thuộc cũ:** Warning deprecation `fitz` (`pymupdf`); 2 nhánh cũ `data_preprocessing` và `docs/sync-project-docs-w4-w9` bị tụt `103` commits chưa được quyết định đóng hay trích lọc.

---

## 19. Security & Performance Risks

### 19.1. Rủi ro Bảo mật
- **Study Endpoints chưa có Account Auth:** Bất kỳ client nào tạo được `X-Session-Token` đều có thể gọi `/api/chat`, `/api/quiz`, `/api/upload`, `/api/study-topics` (tiêu thụ hạn mức Groq API!) mà không cần đăng nhập tài khoản (`auth_jwt=False`).
- **Sandboxed Execution chưa tồn tại (rủi ro cao nhất cho State 6.5):** Không được phép chạy mã Python/C++ người dùng nộp trực tiếp trên container FastAPI; bắt buộc tách worker cô lập hoàn toàn (non-root, không mạng, `rlimit` CPU/RAM/PIDs/fsize, read-only rootfs, role `dsa_practice_worker` không đọc được `auth_*` hay `reference_source`).
- **Draft `localStorage` plaintext (State 6.4):** Đã được ghi nhận trong `STATE_6_4_IMPLEMENTATION_REPORT.md` — người dùng có quyền truy cập cùng profile trình duyệt đọc được qua DevTools.
- **Bảo vệ Secret tốt ở Auth/Practice:** `practice_grants.sql`, `is_practice_reader()`, Fernet outbox encryption, Argon2id và `Cache-Control: private, no-store` đã được thiết kế đúng chuẩn.

### 19.2. Rủi ro Hiệu năng
- **Độ trễ CPU Reranker & Warmup:** Tải weights `~2.7 GB` khi khởi động lần đầu (đã đưa vào background thread ở `main.py:96`), nhưng khi chạy CPU thuần, Chat trung bình `~19–23s/câu`, Quiz `~2–3 phút/bộ`, Roadmap `~3 phút/kịch bản`.
- **Nút thắt Groq `8,000` TPM:** Chuỗi gọi đa bước của Quiz (`6–9` calls) và Roadmap (`12` calls) dễ gặp `err=provider` hoặc `timeout` khi nhiều người dùng đồng thời.
- **Kích thước bundle Monaco (State 6.4):** Chunk editor `~3.12 MB` minified (`809 kB` gzip) trên trang `/practice/:slug` (đã lazy-load).

---

## 20. Parallel Workstream & Conflict Analysis (Phase 6)

### A. Đã có trên `main` (`df9cb3c33fca62edeb8e45db9b98bcc3403d6709`)
- Toàn bộ Core Hybrid RAG (State 1–3), State 4 Evaluation + Closure Tag, State 5 React Frontend + Docker/Nginx, State 6.1 Auth (Backend + Frontend + Migrations `6a01/6a02`), State 6.3 Practice Problem Bank (Backend + Frontend + Migration `6a03` + Grants + 8 Golden problems).

### B. Nằm ngoài `main` (chỉ đọc qua `git log/show`, KHÔNG merge)
1. **Nhánh State 6 đang phát triển tích cực — `origin/feat/state-6-coding-workspace` (`bf84a34d58`, tác giả `quantapcot`, `2026-12-12 14:07`):**
   - Hoàn tất **State 6.4 Coding Workspace** (`20` files: xóa `StarterCodeViewer.tsx`, sửa `PracticeProblemPage.tsx`, `App.tsx`, `AppShell.tsx`, `practiceDisplay.tsx`, `package.json`, `package-lock.json`, `e2e/app.spec.ts`, `e2e/auth.real.spec.ts`, `practice.test.tsx`; thêm `components/practice/workspace/*`, `types/practiceWorkspace.ts`, `practice-draft.test.ts`, `docs/STATE_6_4_IMPLEMENTATION_REPORT.md`).
   - Bằng chứng trong `STATE_6_4_IMPLEMENTATION_REPORT.md` cho thấy bước tiếp theo dự kiến của luồng Coding Practice là **State 6.5 (Judge / Run & Submit Execution)**.
2. **Hai nhánh lịch sử tụt `103` commits (KHÔNG nên merge trực tiếp):** `origin/data_preprocessing` (OCR/adaptive chunking, `2026-11-28`) và `origin/docs/sync-project-docs-w4-w9` (`2026-12-01`).

### C. Ma trận Xung đột, Phụ thuộc & Khả năng Phát triển Song song

| Khu vực / Module | Mức độ rủi ro xung đột với `feat/state-6-coding-workspace` | Phụ thuộc chính | Khả năng phát triển độc lập trên `feat/state-6-support` |
|---|---|---|---|
| `frontend/web/src/pages/PracticeProblemPage.tsx`, `components/practice/*`, `App.tsx`, `AppShell.tsx`, `package.json` | **CAO (đụng trực tiếp 20 tệp của State 6.4)** | Chờ merge PR State 6.4 trước khi sửa UI trang chi tiết bài tập | **KHÔNG nên sửa trực tiếp trước khi State 6.4 merge** |
| **Hybrid RAG Quality Fixes (`P0-01`..`P0-05`, `P1-01`..`P1-03`)** (`backend/app/retrieval/*`, `generation/*`, `orchestration/*`, `document_processing/*`, `configs/retrieval.mvp.yaml`) | **RẤT THẤP (0 tệp chồng lấn với State 6.4)** | Độc lập hoàn toàn với Coding Workspace | **PHÁT TRIỂN ĐỘC LẬP 100%** |
| **Learning Persistence & Progress Tracking** (lưu lịch sử Chat/Quiz, Quiz Revision, gắn Account JWT cho Study routes) | **THẤP** (chỉ cần phối hợp số thứ tự Alembic migration sau `6a03` và hạn chế sửa `App.tsx`/`AppShell.tsx` lớn) | Phụ thuộc `auth_users` (`6a01`) | **PHÁT TRIỂN ĐỘC LẬP TỐT** (đặc biệt tầng Backend + Migration mới) |
| **Corpus Hygiene & Study Topics Recall (`G4-15`)** (`concept_inventory.py`, `text_cleaner.py`, `metadata.py`) | **RẤT THẤP (0 tệp chồng lấn)** | Độc lập | **PHÁT TRIỂN ĐỘC LẬP 100%** |
| **State 6.5 Sandbox Judge / Run & Submit API** | **TRUNG BÌNH – CAO** (liên kết trực tiếp với `types/practiceWorkspace.ts` & `WorkspaceResults.tsx` ở State 6.4) | Phụ thuộc `practice.*` (`6a03`), `dsa_practice_worker` và contract State 6.4 | Cần xác nhận phân công với thành viên đang làm State 6.4 để tránh trùng việc |
| **Coding Tutor / LLM Code Review** | **TRUNG BÌNH** (tiêu thụ `WorkspaceHandle.getTutorContext()` từ State 6.4) | Phụ thuộc State 6.4 (và tùy chọn State 6.5 result) | Có thể thiết kế Backend API/Prompt độc lập, nối UI sau khi State 6.4 merge |

---

## 21. Remaining Work Before Final Testing (State 7)

*(Chỉ liệt kê khách quan theo bằng chứng kiểm toán — chưa tự quyết định roadmap ưu tiên cuối cùng)*:
1. **Tích hợp PR State 6.4 (`feat/state-6-coding-workspace`)** vào `main`.
2. **Triển khai State 6.5 (Sandboxed Judge, Run/Submit, Submissions DB)** và **AI Code Review / Coding Tutor** nếu thuộc phạm vi MVP State 6.
3. **Khắc phục các cổng `NO-GO` bàn giao từ State 4 (`docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md`):**
   - `P0-01`: Chat Correctness (`G4-07`: `40% → ≥ 80%`) & False Abstention (`HO4-01`, `HO4-14`).
   - `P0-02`: Chuyển runtime YAML sang `E5-small` & sửa Context Packing (`G4-06` Q40: `60% → ≥ 70%`).
   - `P0-03`: Citation-label `100%` (`G4-09`) & Faithfulness `≥ 90%` (`G4-10`).
   - `P0-04`: Quiz `≥ 6/8` sạch & `≥ 32/40` Joint PASS (`G4-12`, `G4-13`), sửa `QZ_08`.
   - `P0-05`: Legacy Roadmap coverage (`AVL`/`BFS`), trình tự sư phạm, lọc boilerplate & vệ sinh corpus (`RM_03.T21`).
   - `P1-01`..`P1-03`: Study Topics Recall `≥ 90%` (`G4-15`), Token Efficiency / TPM Resilience, Verification Trace Observability.
4. **Hợp nhất quyền sở hữu tài khoản cho Study Workspace** (gắn `auth_users` cho Chat/Documents/Quiz + lưu lịch sử & tiến độ học tập) để chống lạm dụng ẩn danh Groq API.
5. **Kiểm thử Full Docker Stack & Môi trường sạch State 6:** Cài mới `.venv` từ `backend/requirements.txt`, `npm ci`, chạy PostgreSQL 16 + Mailpit + Qdrant + Nginx full Compose smoke test.

---

## 22. Blockers & Verification Limitations

1. **Phase 2 Active-Workspace Blocker:** `D:\DSA-State2-Review` là thư mục dự án cũ duy nhất tìm thấy trên ổ `D:\` (không có thư mục cũ thứ hai) và đang bị khóa làm Active Workspace/CWD của phiên chạy hiện tại nên **chưa xóa** (toàn bộ `838` tệp cục bộ đã được sao lưu SHA-256 an toàn sang `D:\DSA-Workspace-Cleanup-Backup-20261212\`).
2. **Docker Desktop Offline:** Daemon `dockerDesktopLinuxEngine` không chạy → `docker ps`, `docker volume ls`, PostgreSQL 16 tests và full Docker Compose đều ở trạng thái **`NOT VERIFIED`**.
3. **Môi trường Python thiếu dependency State 6:** Môi trường dùng để chạy kiểm thử chỉ đọc là `.venv` State 4 (chưa có `sqlalchemy`, `alembic`, `psycopg`, `pwdlib`, `PyJWT`) → `9` file test import `app.main` cùng `tests/auth/*` và `tests/practice/test_practice_api.py` ở trạng thái **`NOT VERIFIED`** (trong khi `458` unit/integration/State-4/schema tests độc lập đã xác minh **`PASS`**).
4. **Frontend chưa cài `node_modules` trong clean clone:** Giữ sạch bản clone nên `Vitest`, `tsc`, `vite build`, `Playwright` ở trạng thái **`NOT VERIFIED`** tại phiên này.
5. **GitHub PR REST API Rate Limit:** Trả `HTTP 403` (ẩn danh) và thiếu `gh` CLI; kiểm toán PR dựa trực tiếp trên `git log --merges` của `origin/main` (xác minh đầy đủ PR `#8`–`#29` đã merge, nhưng chưa truy vấn được danh sách PR đang `OPEN` nếu có PR mở chưa có commit mới).
6. **Private Seed Bundle:** `golden-private.json` không có trong repo công khai (đúng thiết kế bảo mật); cần nhận riêng từ quản lý dự án khi thiết lập local Practice DB.
