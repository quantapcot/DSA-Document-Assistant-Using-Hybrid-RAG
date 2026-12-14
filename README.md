# Intelligent Document Workspace — DSA Document Assistant Using Hybrid RAG

**Academic Release Baseline:** `academic-rc-v1` (`main` @ `f1e6468d6bbc4dd5ab8019368bbca5ee9f850411`)  
**Status:** Academic Final Release Candidate — **NOT Production-Ready** (known live LLM quality limitations & deferred Judge0 VM live post-integration verification documented honestly below).

---

## 1. Project Overview & Problem Statement

Sinh viên học môn **Cấu trúc Dữ liệu & Giải thuật (DSA)** thường phải chuyển đổi rời rạc giữa slide bài giảng PDF/DOCX, công cụ hỏi đáp AI thiếu nguồn dẫn (dễ ảo giác), hệ thống trắc nghiệm thủ công và nền tảng luyện code tách biệt.

**Intelligent Document Workspace** hợp nhất toàn bộ vòng học DSA vào một nền tảng duy nhất:
- Trả lời câu hỏi lý thuyết từ tài liệu học tập bằng **Hybrid RAG** có trích dẫn nguồn (`[1]`, `[2]`) và kiểm soát từ chối trả lời (abstention) khi thiếu bằng chứng.
- Sinh **Quiz trắc nghiệm** có xác minh toán học bằng solver Python tất định và chấm điểm phía server (chế độ `exam` chống lộ đáp án).
- Trích xuất **Chủ đề học tập (Study Topics)** và xây dựng **Lộ trình ôn tập (Learning Roadmap)** dạng đồ thị tiên quyết có hướng không chu trình (DAG).
- Tích hợp **DSA Problem Bank**, **Coding Workspace (Monaco Editor — Python 3 & C++17)**, **AI Code Tutor (9 chế độ)** có chống lộ lời giải từng cấp, và **Personal Learning Dashboard**.

---

## 2. Main Features

1. **Document Management & Corpus Hygiene:** Upload/xóa tài liệu PDF/DOCX theo từng phiên hoặc tài khoản, làm sạch nhiễu slide/header, tách đoạn `512/100`, kiểm soát chất lượng nguồn (*lưu ý: OCR cho PDF scan không thuộc phạm vi Final*).
2. **Hybrid RAG Chat with Citations:** Kết hợp **BM25 + Dense (`intfloat/multilingual-e5-small`, 384-d) + RRF + Cross-Encoder Reranker (`BAAI/bge-reranker-v2-m3`)** trên **Qdrant `v1.20.3`**, có kiểm tra trích dẫn và từ chối khi thiếu bằng chứng.
3. **Quiz Generation & Server-Side Grading:** Kết hợp mẫu câu hỏi định lượng/độ phức tạp xác minh bằng Python (`quiz_solvers.py`) với sinh/kiểm duyệt JSON có cấu trúc; chế độ `exam` ẩn đáp án trước khi nộp và chấm điểm tất định phía backend.
4. **Study Topics & Learning Roadmap:** Nhận diện khái niệm DSA song ngữ Việt–Anh (`92.86%` Precision / `97.50%` Recall offline benchmark), tạo lộ trình ôn tập dạng DAG ưu tiên khái niệm chuẩn và lưu tiến độ vào PostgreSQL 16.
5. **DSA Problem Bank & Coding Workspace:** Danh mục bài tập có lọc theo chủ đề/độ khó, Monaco Editor (Python 3 / C++17), lưu nháp tự động và tùy chọn thực thi qua **PostgreSQL Execution Queue + Worker + Judge0 CE VM** (tắt mặc định an toàn).
6. **AI Code Tutor (9 Modes):** Giải thích code, hỏi đáp theo ngữ cảnh, debug tĩnh (hoặc gắn kết quả Judge xác thực phía server), code review, gợi ý 3 cấp độ L1–L3 chống lộ lời giải, giải thích thuật toán, phân tích độ phức tạp, gợi ý tối ưu và tra cứu **System DSA Knowledge Base v1.1.0**.
7. **Authentication & Personal Learning Dashboard:** Đăng ký/xác minh email (Mailpit local), JWT + refresh rotation, phân tách không gian tài khoản (`acct-...`) vs khách, bảng điều khiển lịch sử học & luyện code.

---

## 3. Architecture Overview

```text
[React + Vite + TypeScript UI (Nginx :8080)]
        │  REST API (/api/*, /ready, /health)
        ▼
[FastAPI Backend (:8000)]
  ├── Auth & User Management ──────────────► PostgreSQL 16 (Alembic 6a04, least-privilege roles)
  ├── Learning History & Dashboard ────────► PostgreSQL 16 (Schema 6c02, separate migrator/runtime)
  ├── Practice Problem Bank & Queue ───────► PostgreSQL 16 (6a03/6a04) ──► [Optional Judge0 CE VM :12358]
  ├── Hybrid RAG & System KB v1.1.0 ───────► Qdrant v1.20.3 (dsa_chunks_v2_e5) + E5-small + BGE Reranker
  └── Generation & AI Code Tutor ──────────► Groq LLM Provider (openai/gpt-oss-120b, quota & budget guarded)
```

---

## 4. Technology Stack

- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, psycopg 3.
- **Retrieval & Embeddings:** Qdrant `v1.20.3`, `intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`, BM25 (`rank-bm25`), PyMuPDF, python-docx.
- **LLM Provider:** Groq API (`openai/gpt-oss-120b`) với `ProviderBudget` (RPM/TPM/RPD/TPD) và Admission Token Budget.
- **Database & Mail:** PostgreSQL 16 (`postgres:16-alpine`), Mailpit (local email verification).
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS, Monaco Editor, Vitest, Playwright.
- **Optional Judge Topology:** VirtualBox Ubuntu 22.04 VM chạy Judge0 CE (`127.0.0.1:2358`), kết nối qua SSH tunnel `127.0.0.1:12358` và native execution worker (`start-local.ps1`).
- **Legacy Compatibility UI (optional):** Streamlit (`docker compose --profile legacy up -d` → `:8501`).

---

## 5. Repository Structure

```text
.
├── backend/                 # FastAPI backend, RAG, Generation, Tutor, Auth, Practice, Learning
├── frontend/
│   ├── web/                 # Primary React + Vite + TypeScript SPA & Vitest/Playwright tests
│   └── app.py               # Legacy Streamlit UI (optional compatibility profile)
├── evaluation/              # Frozen State 4 datasets/qrels/judgments & State 7 Ground Truth V2
├── data/                    # System DSA Knowledge Base v1.1.0 & local runtime data guides
├── scripts/                 # Evaluation runners, preflight checks, consistency & scoring scripts
├── tests/                   # Backend unit, tutor, learning, auth, practice & integration tests
├── docs/                    # Architecture, runbooks, final closure reports & docs/INDEX.md
├── docker-compose.yml       # Core Learning Stack (PG16, Qdrant, Mailpit, FastAPI, Nginx)
└── .github/workflows/       # GitHub Actions CI (Offline Backend & Frontend Regression)
```

Xem danh mục tài liệu đầy đủ tại [docs/INDEX.md](docs/INDEX.md).

---

## 6. Prerequisites

- **Python:** `3.11+`
- **Node.js:** `22+`
- **Docker Desktop / Docker Engine** + Docker Compose v2
- *(Tùy chọn — chỉ cho live Judge0 execution)* VirtualBox + Ubuntu 22.04 Judge0 CE VM ([docs/setup/STATE_6_5_JUDGE0_SETUP.md](docs/setup/STATE_6_5_JUDGE0_SETUP.md)).

---

## 7. Installation & Environment Configuration

1. **Khởi tạo file cấu hình môi trường (không commit `.env`):**
   ```powershell
   Copy-Item .env.example .env
   ```
   Điền các biến bắt buộc trong `.env`:
   - `AUTH_POSTGRES_PASSWORD`, `AUTH_DATABASE_URL`, `AUTH_SECRET_KEY`, `AUTH_EMAIL_OUTBOX_KEY`
   - `GROQ_API_KEY` (và `GROQ_REQUESTS_PER_MINUTE`, `GROQ_TOKENS_PER_MINUTE`, `GROQ_TOKENS_PER_DAY`)
   - `TUTOR_RAG_ENABLED=true` (sau khi nạp System KB v1.1.0 vào `dsa_chunks_v2_e5`)
2. **Cài đặt môi trường phát triển & kiểm thử local:**
   ```powershell
   python -m venv .venv
   & .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -r requirements-test.txt
   Push-Location frontend\web; npm ci; Pop-Location
   ```

---

## 8. Run Instructions

### A. Core Learning Stack (Khuyên dùng — Docker Compose)

```powershell
docker compose up -d --build
```
- **React Web UI:** `http://127.0.0.1:8080`
- **Readiness Check (fail-closed `503` nếu thiếu Qdrant/Auth/Learning `6c02`):** `http://127.0.0.1:8080/ready`
- **Liveness Check:** `http://127.0.0.1:8080/health` và `http://127.0.0.1:8080/nginx-health`
- **Mailpit UI:** `http://127.0.0.1:8025`
- **Dừng stack (không xóa volume dữ liệu):** `docker compose down`

### B. Optional Judge0 CE Execution Topology (Trên máy đã cài Ubuntu VM)

```powershell
& .\.venv\Scripts\python.exe scripts\verify_execution_preflight.py --json
.\start-local.ps1   # Khởi chạy SSH tunnel 127.0.0.1:12358 + native practice_worker
.\stop-local.ps1
```
Xem hướng dẫn chi tiết tại [docs/final/FINAL_LOCAL_RUNBOOK.md](docs/final/FINAL_LOCAL_RUNBOOK.md).

### C. Legacy Streamlit UI (Tùy chọn)

```powershell
docker compose --profile legacy up -d   # http://127.0.0.1:8501
```

---

## 9. Testing

```powershell
# Backend offline regression (0 live LLM calls — khớp GitHub Actions CI)
$env:PYTHONPATH=".;backend"
& .\.venv\Scripts\python.exe -m pytest tests/ --ignore=tests/auth/test_practice_migrations.py --ignore=tests/auth/test_execution_queue.py --ignore=tests/auth/test_execution_worker.py --ignore=tests/auth/test_judging_engine.py --ignore=tests/auth/test_execution_api.py --ignore=tests/auth/test_migrations.py --ignore=tests/auth/test_outbox.py --ignore=tests/auth/test_practice_seed.py --ignore=tests/auth/test_practice_catalog.py --ignore=tests/auth/test_api.py --ignore=tests/auth/test_core.py --ignore=tests/auth/test_study_compatibility.py --ignore=tests/auth/test_workspace_browser.py --ignore=tests/auth/test_local_launcher.py --ignore=tests/learning/test_state67_postgres.py --ignore=tests/tutor/test_tutor_postgres.py -q

# Frontend typecheck, unit tests & production build
Push-Location frontend\web; npm run lint; npm test -- --run; npm run build; Pop-Location

# Kiểm tra tính nhất quán tài liệu & artifacts State 7 (0 live LLM calls)
& .\.venv\Scripts\python.exe scripts\verify_final_reports_consistency.py
```

---

## 10. Evaluation Summary (Honest Academic Reporting)

Tất cả kết quả đánh giá ngữ nghĩa AI đều mang nhãn **`human_verified=false`** và gắn SHA-256 output; không tự nâng FAIL thành PASS.

- **Retrieval Parity (State 6.8.1, Frozen Q40):** `nDCG@5 = 0.7129`, `CER@15 = 77.5%`, `0%` embedding truncation trên `6,366` chunks + `152` System KB v1.1.0 chunks.
- **Study Topics (Offline Benchmark):** `Precision = 92.86%` (`G4-14 PASS`), `Recall = 97.50%` (`G4-15 PASS`).
- **Negative Controls (`G4-11` live `v5`):** `4/4 = 100% PASS`.
- **Chat (`HO20` historical vs `v5`):** `v5` sửa được `5/10` ca lỗi cũ (`8/8` trích dẫn 6 lớp đạt `100%`), nhưng cổng tổng thể `G4-07` (`50%` historical) và `G4-10` chưa đạt chuẩn Production.
- **Roadmap (`RM_02` `v6` targeted):** Giảm số lần gọi LLM từ `12 -> 4` calls (`-67%`), tạo DAG 1 gốc liên thông không còn heading nhiễu trong mục chính (`PARTIAL` `human_verified=false`; một số khái niệm bị loại bởi cổng trích dẫn chặt `unsupported_excerpt`; `RM_03` dừng ở giới hạn ngân sách).
- **AI Code Tutor (`v6` targeted):** `TUT_05_HINT_L1` (Socratic không spoiler) và `TUT_06_HINT_L2` (không truncation/413) đều đạt blinded AI **`PASS`** (`human_verified=false`); `TUT_12` đã sửa exact final-message admission budgeting (xác minh offline).
- **Quiz (`G4-12` / `G4-13`):** Đã mở rộng 7 mẫu câu hỏi xác minh Python + sửa lỗi trùng distractor Linear Probing; full Core 8 live chưa chạy lại do tôn trọng trần ngân sách PO (`110/119` calls, `347,544/348,000` reserved tokens) nên `G4-12`/`G4-13` giữ trạng thái `FAIL`.

Xem chi tiết tại [docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md](docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md) và [docs/final/FINAL_RELEASE_READINESS_CHECKLIST.md](docs/final/FINAL_RELEASE_READINESS_CHECKLIST.md).

---

## 11. Current Limitations

- **Không phải bản Production-Ready:** Các cổng chất lượng ngữ nghĩa `G4-07`, `G4-10`, `G4-12`, `G4-13` và Roadmap tổng thể chưa đạt toàn bộ ngưỡng Production.
- **State 6.5 Judge0 Live Verification:** Được PO chấp thuận **Scoped Academic Acceptance** (dựa trên Historical Qualification `PASS` tại `0f34b16` + bằng chứng `0` dòng thay đổi trong Execution Engine/Worker/API); xác minh live sau tích hợp đang ở trạng thái `DEFERRED — ENVIRONMENT UNAVAILABLE` trên máy thiếu Ubuntu VM.
- **OCR cho PDF scan** và **Admin UI (`C08`)** được hoãn ngoài phạm vi Academic Final.
- **Đánh giá ngữ nghĩa tự động (`human_verified=false`):** Chưa thay thế cho thẩm định thủ công của chuyên gia trên toàn bộ 57 đơn vị.

---

## 12. Tài liệu chính thức

- [docs/INDEX.md](docs/INDEX.md) — Mục lục toàn bộ tài liệu theo State & Evidence Index tái lập.
- [docs/final/FINAL_MASTER_ROADMAP.md](docs/final/FINAL_MASTER_ROADMAP.md) — Lộ trình State 1–7.
- [docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md](docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md) — Tổng kết đánh giá State 4 & State 7 (`v5`–`v8.2`).
- [docs/final/FINAL_INTEGRATION_VERIFICATION_REPORT.md](docs/final/FINAL_INTEGRATION_VERIFICATION_REPORT.md) — Kiểm chứng hệ thống & bảo mật.
- [docs/final/FINAL_RELEASE_READINESS_CHECKLIST.md](docs/final/FINAL_RELEASE_READINESS_CHECKLIST.md) — 20 cổng phát hành (`RG-01 – RG-20`).
- [docs/final/FINAL_LOCAL_RUNBOOK.md](docs/final/FINAL_LOCAL_RUNBOOK.md) — Hướng dẫn cài đặt, chạy local & kịch bản Demo Final.
