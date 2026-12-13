# DSA Document Assistant Using Hybrid RAG

**Intelligent Document Workspace** là nền tảng hỗ trợ học tập và luyện lập trình môn **Cấu trúc Dữ liệu & Giải thuật (DSA)** kết hợp **Hybrid RAG** (BM25 + Dense `intfloat/multilingual-e5-small` + RRF + `BAAI/bge-reranker-v2-m3` trên Qdrant `v1.20.3`), **React + Vite + TypeScript**, **FastAPI**, **PostgreSQL 16**, **AI Code Tutor (9 chế độ)**, **Learning History & Dashboard**, và **Coding Workspace + Judge0 CE** (chạy trong Ubuntu VM cô lập).

---

## Tài liệu chính thức (Single Source of Truth — Final)

- **Lộ trình & kiểm kê toàn dự án (State 1–7):** [FINAL_MASTER_ROADMAP.md](docs/FINAL_MASTER_ROADMAP.md)
- **Kiểm toán Git, PR, Workspace & Kiến trúc:** [FINAL_SYSTEM_AUDIT_REPORT.md](docs/FINAL_SYSTEM_AUDIT_REPORT.md)
- **Báo cáo kiểm chứng hệ thống & bảo mật:** [FINAL_INTEGRATION_VERIFICATION_REPORT.md](docs/FINAL_INTEGRATION_VERIFICATION_REPORT.md)
- **Báo cáo đánh giá State 4 & State 7:** [FINAL_EVALUATION_CLOSURE_REPORT.md](docs/FINAL_EVALUATION_CLOSURE_REPORT.md)
- **Checklist 20 cổng phát hành (RG-01 – RG-20):** [FINAL_RELEASE_READINESS_CHECKLIST.md](docs/FINAL_RELEASE_READINESS_CHECKLIST.md)
- **Hướng dẫn vận hành local & kịch bản Demo Final:** [FINAL_LOCAL_RUNBOOK.md](docs/FINAL_LOCAL_RUNBOOK.md)

---

## Chức năng chính

1. **Quản lý tài liệu & Hybrid RAG Chat:** Upload PDF/DOCX (làm sạch nhiễu học thuật, chunking 512/100; *lưu ý: OCR cho PDF scan không thuộc phạm vi Final*), hỏi đáp có trích dẫn `[1]`, `[2]` theo nguồn và kiểm soát từ chối trả lời khi thiếu bằng chứng.
2. **Sinh Quiz & Chấm điểm Server-side:** Sinh bộ câu hỏi trắc nghiệm từ tài liệu (chế độ `exam` ẩn đáp án trước khi nộp, chấm điểm tất định phía backend, lưu lịch sử trên PostgreSQL 16).
3. **Chủ đề học tập (Study Topics) & Lộ trình ôn tập (Learning Roadmap):** Trích xuất khái niệm DSA song ngữ Việt–Anh, tạo và lưu lộ trình học tập theo phiên bản kèm theo dõi tiến độ.
4. **Ngân hàng bài tập (DSA Problem Bank) & Coding Workspace:** Danh mục bài tập có lọc theo chủ đề/độ khó, trình soạn thảo Monaco hỗ trợ **Python 3** và **C++17**, lưu bản nháp tự động, và thực thi qua **PostgreSQL Execution Queue + Execution Worker + Judge0 CE VM** (tắt mặc định an toàn).
5. **AI Code Tutor (9 chế độ):** Giải thích code, hỏi đáp ngữ cảnh, debug tĩnh & gắn kết quả Judge xác thực phía server (`ExecutionStoreJudgeAdapter`), review code, gợi ý từng cấp 1–3 chống lộ lời giải, phân tích độ phức tạp, tối ưu hóa và tra cứu System DSA Knowledge Base v1.1.0.
6. **Xác thực & Personal Learning Dashboard:** Đăng ký/xác minh email (Mailpit local), đăng nhập JWT/refresh token, chuyển đổi không gian học tài khoản (`acct-...`) vs khách, bảng điều khiển tổng hợp tiến độ học & luyện code.

---

## Khởi chạy nhanh bằng Docker Compose

Xem hướng dẫn chi tiết tại [FINAL_LOCAL_RUNBOOK.md](docs/FINAL_LOCAL_RUNBOOK.md).

```powershell
Copy-Item .env.example .env
# Điền AUTH_POSTGRES_PASSWORD, AUTH_DATABASE_URL, AUTH_SECRET_KEY, AUTH_EMAIL_OUTBOX_KEY, GROQ_API_KEY
docker compose up -d --build
```

- **React Web UI:** <http://127.0.0.1:8080>
- **Readiness Check (kiểm tra Qdrant + Auth + Learning `6c02`, trả `503` nếu thiếu):** <http://127.0.0.1:8080/ready>
- **Liveness Check:** <http://127.0.0.1:8080/health> và <http://127.0.0.1:8080/nginx-health>
- **Mailpit UI (email xác minh local):** <http://127.0.0.1:8025>
- **Legacy Streamlit UI (tùy chọn):** `docker compose --profile legacy up -d` → <http://127.0.0.1:8501>
- **Full Coding Execution với Judge0 CE VM:** xem mục 3 trong [FINAL_LOCAL_RUNBOOK.md](docs/FINAL_LOCAL_RUNBOOK.md) và kiểm tra preflight bằng:
  ```powershell
  & .\.venv\Scripts\python.exe scripts\verify_execution_preflight.py --json
  ```

---

## Kiểm thử & Đánh giá

```powershell
# Cài đặt đầy đủ phụ thuộc kiểm thử (không đưa eval bloat vào Docker image Backend)
& .\.venv\Scripts\python.exe -m pip install -r requirements-test.txt

# Backend offline regression (0 live LLM calls — khớp GitHub Actions CI)
& .\.venv\Scripts\python.exe -m pytest tests/ --ignore=tests/auth/test_practice_migrations.py --ignore=tests/auth/test_execution_queue.py --ignore=tests/auth/test_execution_worker.py --ignore=tests/auth/test_judging_engine.py --ignore=tests/auth/test_execution_api.py --ignore=tests/auth/test_migrations.py --ignore=tests/auth/test_outbox.py --ignore=tests/auth/test_practice_seed.py --ignore=tests/auth/test_practice_catalog.py --ignore=tests/auth/test_api.py --ignore=tests/auth/test_core.py --ignore=tests/auth/test_study_compatibility.py --ignore=tests/auth/test_workspace_browser.py --ignore=tests/auth/test_local_launcher.py --ignore=tests/learning/test_state67_postgres.py --ignore=tests/tutor/test_tutor_postgres.py -q

# Frontend typecheck, unit tests & production build
Push-Location frontend\web
npm run lint; npm test; npm run build
Pop-Location

# Tái lập chấm điểm tự động State 7 (0 live LLM calls)
& .\.venv\Scripts\python.exe scripts\score_state7_automated.py
```

---

## Phân công ban đầu (Mốc Tuần 4)

| Mã | Thành viên | Vai trò chính | Phần bàn giao cụ thể Tuần 4 |
|---|---|---|---|
| **A1** | Nguyễn Lê Phú Trọng | Backend & Điều phối | Dựng FastAPI Skeleton (`/health`, `/api/chat` mock, `/api/upload`). |
| **A2** | Nguyễn Văn An | Frontend & UI/UX | Dựng Streamlit UI, **Sidebar Navigation**, Chat UI, Quiz UI & Revision UI khung. |
| **A3** | Nguyễn Phú Nguyên Vũ | Hạ tầng & DevOps | Quản lý Git, cấu hình môi trường `.env.example`, `requirements.txt`, `.vscode/`. |
| **B1** | Nguyễn Thanh Danh | Document Intelligence | Thống nhất Data Contract `DocumentChunk`, chuẩn bị parser PDF. |
| **C1** | Trương Minh Quân | Retrieval & VectorDB | Thống nhất cấu hình **Qdrant**, chuẩn bị Hybrid Search (BM25 + Dense). |
| **C2** | Hứa Kiến Quốc | RAG & Content Generation | Thống nhất Data Contract `RAGResponse` và `Citation` cho API mock. |
| **D1** | Đặng Phan Gia Bảo | Evaluation & Benchmark | Chuẩn bị dữ liệu tài liệu DSA, kế hoạch đánh giá chất lượng RAG. |
| **D2** | Nguyễn Minh Cường | Safety & Reliability | Xây dựng bộ testcase Prompt Injection, thiết kế Guardrails. |
