# FINAL README FACTSHEET (POST-CLEANUP VERIFIED TRUTH)

- **Audit & Verification Date:** `2026-12-16`
- **Verified Snapshot:** Post-Cleanup Phase 2 trên nền State 9 (`feat/state-9-final-product-polish` → merge `main`)
- **Trạng thái nghiệm thu tổng quát:**
  - **Local / Academic Defense & Demo Scope:** **`GO`** (đầy đủ 11 phân hệ hoạt động thực tế, Live Judge0 VM ổn định qua 3 chu kỳ stop/start, OCR 0/6 partial trên bộ slide thật, UI/UX 11 màn hình tinh gọn).
  - **Public Production Release:** **`NO-GO`** (giới hạn hạn mức free-tier Groq TPD/RPD, in-memory rate/context store đơn tiến trình, đánh giá ngữ nghĩa AI giữ nhãn `human_verified = false`, không triển khai cloud/payment).
- **Quy mô Repository sau Cleanup:** **`1.001` tracked files** *(giảm từ `1.003` trước Phase 2: xóa 6 file rác/stub, chuyển 1 báo cáo Tuần 5 vào `docs/reports/`, bổ sung 4 tài liệu Final Audit/Cleanup trong `docs/final/` — tổng khớp từng thư mục: `.github: 1`, `.vscode: 2`, `<root>: 11`, `backend: 145`, `configs: 4`, `data: 21`, `docs: 214`, `evaluation: 350`, `frontend: 117`, `scripts: 16`, `tests: 120`)*.

---

## 1. Danh Sách Tính Năng Thực Sự Hoạt Động (Final Scope)

1. **Quản lý Tài liệu, Chunking & OCR Song Ngữ (State 8.1 + State 9.1):**
   - Hỗ trợ upload **PDF, DOCX, PNG, JPG, JPEG** (tối đa `15 MiB/tệp`, `10 tệp/lượt`), thay thế tài liệu cùng tên bằng atomic staging + rollback (không sinh chunk trùng) và xóa tài liệu có phục hồi orphan files.
   - **Chunking mặc định:** `CHUNKING_STRATEGY="recursive"` — **`512` ký tự / `100` ký tự overlap** (`chunk_text` trong `chunker.py`, `MIN_CHUNK_SIZE=100` ký tự, lọc `>= 15` từ native hoặc `>= 5` từ OCR). Nhánh đối chứng nghiên cứu tùy chọn: `CHUNKING_STRATEGY="token_aware"` (`112` tokens / `20` tokens overlap).
   - **OCR song ngữ Việt–Anh** (`EasyOCR >= 1.7.0` ưu tiên, dự phòng `pytesseract`, `PyMuPDF` + `python-docx` XML body-order): kiến trúc **2-Pass Priority** (Pass 1 trích native text + full-page scan toàn tài liệu ở `150 DPI` với pre-pixmap guard `25M` pixels; Pass 2 lọc ảnh nền phẳng `stddev < 6.0`, banner `aspect > 12.0`, logo lặp rồi chạy OCR ảnh nhúng). Hạn mức mặc định **`100` trang / `200` ảnh / `300s`** (*soft deadline*), đồng bộ `upload_timeout_seconds = 390` qua `/health` và Frontend API client, lưu bền vững và hiển thị cảnh báo `ocr_partial` sau khi reload.
2. **Hybrid RAG & Conversational Chat (State 1–4 + State 6.8 + State 8.2):**
   - **4 phương pháp retrieval** (`bm25`, `dense`, `hybrid_rrf`, `hybrid_rerank` mặc định): BM25 (`rank-bm25` + `pyvi` `ViTokenizer`, LRU 16 / TTL 300s) + Dense (`intfloat/multilingual-e5-small`, Qdrant `v1.20.3`, collection `dsa_chunks_v2_e5`, COSINE `"dense"`) → RRF (`k=60`, `pre_rrf_top_k=60`, `candidate_top_k=20`) → Cross-Encoder Reranker (`BAAI/bge-reranker-v2-m3`, `batch_size=4`, `max_length=256`, `final_top_k=5`), có fallback tự động về `hybrid_rrf` khi lỗi reranker/CUDA.
   - **Conversational RAG:** `ConversationContextStore` cô lập theo `(workspace_id, corpus_id, conversation_id)` (TTL `3600s`), chặn prompt injection, chọn lọc lịch sử (`<= 320` tokens), phân giải câu hỏi 3 tầng (rule-based + `topic_stack` + conditional 1-call LLM rewrite `max_tokens=96`), tái sử dụng bằng chứng thích ứng kiểm tra `scope_revision` & Qdrant fingerprint, ghép bằng chứng fresh-first + remap citation `[1]..[k]`, trích dẫn có kiểm định và abstention/extractive fallback.
3. **Chủ Đề Học Tập (Study Topics) & Lộ Trình Ôn Tập (Study Roadmap):**
   - `POST /api/study-topics` trích xuất khái niệm DSA song ngữ **0 LLM calls** (`concept_inventory.py`, tách `supported` / `mentioned_only` / `uncertain`).
   - `POST /api/roadmap` xây lộ trình ôn tập dạng DAG tiên quyết không chu trình (`study_planner.py` + `revision_generator.py`) và lưu/đánh dấu hoàn thành theo tài khoản trên PostgreSQL 16 (`6c03`). *(Giữ tương thích ngược `POST /api/revision` deprecated.)*
4. **Trắc Nghiệm DSA 2 Chế Độ (State 8.4):**
   - **`topic_based` (Mặc định):** Không chạy Hybrid Retrieval mỗi lượt; sinh `1–5` câu hỏi trong trần cứng **`<= 2` logical LLM calls** kết hợp **17 bộ giải Python thuần tất định** (không `eval`/`exec`) + **10 mẫu `bug_detection` đã kiểm chứng** + kiểm định rủi ro chọn lọc; trả `sources=[]` (không giả tạo citation).
   - **`document_grounded` (Chế độ phụ bám tài liệu):** Truy xuất Hybrid RAG từ tài liệu người dùng và sinh câu hỏi kèm `Citation` xác thực.
   - Hỗ trợ **Practice Mode** (phản hồi tức thì) và **Exam Mode** (ẩn đáp án trước khi nộp, chấm điểm tất định phía server, lưu metadata provenance `6c03`, phục hồi an toàn khi chuyển route/reload).
   - *Lưu ý trung thực:* Cờ `QUIZ_ENABLE_E5_DEDUP` hiện là **runtime no-op** (hàm `get_loaded_quiz_embedder()` giữ nguyên hành vi State 8.4 đã nghiệm thu) — **không** quảng bá E5 semantic dedup trong README Final.
5. **Luyện Code DSA (Coding Workspace) & Judge0 Execution (State 6.3/6.5 + State 8.3 + State 9):**
   - **18 bài tập DSA** (`backend/app/practice/seed_data/golden.json`: `54` public + `164` hidden testcases trong private bundle ngoài Git), giao diện lọc tìm kiếm + độ khó + **Topic Dropdown/Popover**.
   - Monaco Editor hỗ trợ **Python 3 & C++17**, lưu nháp tự động theo tài khoản/phiên bản bài.
   - PostgreSQL Execution Queue (`6a04`) + Execution Worker + **Judge0 CE `v1.13.1`** trên Ubuntu 22.04 VM qua SSH tunnel loopback (`127.0.0.1:12358`), giới hạn output chấm nội bộ **`2 MiB`** / HTTP **`3 MiB`** / hiển thị public **`64 KiB`**, đã sửa triệt để vòng đời systemd shutdown/restart ở State 9.
6. **AI Code Tutor (9 chế độ, State 6.6):**
   - Giải thích code, hỏi đáp theo ngữ cảnh, debug tĩnh hoặc gắn kết quả Judge xác thực phía server, code review, gợi ý 3 cấp chống lộ lời giải (`L1–L3`), giải thích thuật toán, phân tích độ phức tạp, tối ưu hóa và tra cứu **System DSA Knowledge Base v1.1.0** (`TUTOR_RAG_ENABLED=false` mặc định; bật `true` sau khi nạp manifest đã kiểm SHA-256).
7. **Xác Thực Tài Khoản, Cô Lập Workspace & Bảng Điều Khiển Học Tập (State 6.1/6.7):**
   - Đăng ký/xác minh email (`auth-email-worker` + Mailpit `v1.34.1`), JWT + HttpOnly refresh rotation, CSRF origin check.
   - Cô lập phiên ẩn danh (`session-<hex>`, SQLite TTL) với không gian tài khoản (`acct-<uuid>`, PostgreSQL 16 schema `6a04` + `6c03`).
8. **Giao Diện Web Tinh Gọn Toàn Hệ Thống (State 9.2):**
   - **React 19 + Vite 6 + TypeScript** (`frontend/web/`) là frontend chính thức duy nhất (14 routes, 11 màn hình đã tinh giản UI/UX, Light/Dark mode, responsive Desktop/Tablet/Mobile). Legacy Streamlit (`frontend/app.py`, `profiles: [legacy]`) được giữ nguyên chỉ để tương thích ngược và không phát triển thêm.

---

## 2. Technology Stack & Phiên Bản Đã Xác Minh

| Thành phần | Công nghệ / Phiên bản thực tế |
|---|---|
| **Backend** | Python `3.11+`, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic (`6a04`), Learning Schema CLI (`6c03`), psycopg 3 |
| **Frontend chính** | React `19.1`, TypeScript `5.8`, Vite `6.4`, Tailwind CSS `v4`, TanStack Query `v5`, React Router `v7`, Radix UI, Monaco Editor `0.58`, KaTeX, `rehype-highlight`, Vitest `3.2`, Playwright |
| **Vector DB & Retrieval** | Qdrant `v1.20.3` (`dsa_chunks_v2_e5`), `rank-bm25`, `pyvi` (`ViTokenizer`) |
| **Embedding & Reranker** | `intfloat/multilingual-e5-small` (384-d) & `BAAI/bge-reranker-v2-m3` |
| **OCR & Document Parsing** | `EasyOCR >= 1.7.0` (`vi,en`, primary), `pytesseract` (optional fallback), `PyMuPDF`, `python-docx`, `Pillow >= 10.0` |
| **LLM Provider** | Groq OpenAI-compatible API — `openai/gpt-oss-120b` (`GROQ_API_KEY` + 4 task keys `CHAT`/`QUIZ`/`ROADMAP`/`TUTOR`, `ProviderBudget` fail-closed) |
| **Database & Mail** | PostgreSQL `16` (`postgres:16-alpine`), SQLite (session leases), Mailpit `v1.34.1` |
| **Code Execution (Optional)** | VirtualBox Ubuntu 22.04 VM + Judge0 CE `v1.13.1` (cgroups v1, host-only SSH tunnel `127.0.0.1:12358`, `MAX_MAX_FILE_SIZE=2048` KiB) |
| **Legacy UI (Compatibility Only)** | Streamlit (`docker compose --profile legacy up -d` → `:8501`) |

---

## 3. Cấu Hình Biến Môi Trường & Chạy Local (Đã Đồng Bộ Phase 2)

Cả `.env.example` và `backend/.env.example` đã được đồng bộ 100% với `backend/app/core/config.py`:
- **Bắt buộc cho LLM live:** `GROQ_API_KEY` (hoặc 4 task keys `GROQ_API_KEY_{CHAT,QUIZ,ROADMAP,TUTOR}`) + `GROQ_TOKENS_PER_MINUTE > 0` (fail-closed trừ khi `GROQ_ALLOW_UNCONFIGURED_QUOTA=true`).
- **Bắt buộc cho Auth / Learning / Docker:** `AUTH_POSTGRES_PASSWORD`, `AUTH_DATABASE_URL`, `AUTH_SECRET_KEY` (64 hex), `AUTH_EMAIL_OUTBOX_KEY` (Fernet), `AUTH_CORS_ORIGINS`, `AUTH_APP_URL`, `AUTH_SMTP_HOST`, `AUTH_SMTP_PORT`, `AUTH_SMTP_FROM`.
- **OCR defaults (đã đồng bộ):** `OCR_MAX_PAGES=100`, `OCR_MAX_IMAGES=200`, `OCR_TIMEOUT_SECONDS=300` (`/health` xuất `upload_timeout_seconds=390`).
- **Quiz & Tutor defaults:** `QUIZ_DEFAULT_GENERATION_MODE=topic_based`, `TUTOR_RAG_ENABLED=false` (bật `true` sau khi chạy `python -m app.tutor.rag_adapter` nạp `data/corpus/system_dsa_v1/`).
- **Practice / Judge0 defaults:** `PRACTICE_EXECUTION_ENABLED=false` (bật `true` tự động qua Native Launcher `start-local.ps1` với profile bảo mật tại `%LOCALAPPDATA%\DSA\state65-local\secrets\settings.json`).

### Hai Chế Độ Vận Hành Local Chính Thức
1. **Docker Compose Core Stack (không cần VM Judge0):** `docker compose up -d --build` → Web `http://127.0.0.1:8080`, `/ready` (xác nhận PG16 `6a04` + `6c03` + Qdrant `v1.20.3`), Mailpit `http://127.0.0.1:8025`.
2. **Windows Native Local Launcher (đầy đủ Live Judge0 CE VM):** đảm bảo `docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml up -d --wait`, chạy `.\start-local.ps1 -Python <python_3.11_exe>` → Web `http://127.0.0.1:5173`, API `http://127.0.0.1:8000`, Judge0 tunnel `127.0.0.1:12358`; dừng sạch bằng `.\stop-local.ps1`.

---

## 4. Kết Quả Đánh Giá & Kiểm Thử Đã Xác Minh (Tách Bạch Lịch Sử vs Final)

### 4.1. Đánh Giá Học Thuật Lịch Sử (Đóng Băng Tại `state-4-evaluation-closed-v1` & `academic-final-v1`)
- **Retrieval Parity (State 6.8.1, Frozen Q40):** `nDCG@5 = 0.7129`, `CER@15 = 77.5%`, `0%` truncation trên `6,366` chunks + `152` System KB v1.1.0 chunks (`6,518` points).
- **Study Topics (Offline Benchmark):** `Precision = 92.86%`, `Recall = 97.50%`.
- **Negative Controls (`G4-11` live `v9`):** `4/4` (`100% PASS`).
- **Roadmap (`RM_02`, `RM_03`, `v9_1`/`v13`):** `2/2` AI-judged PASS, `dag_acyclic=true`, `0` `unsupported_excerpt` (`human_verified=false`).
- **State 7 Academic Final (`v13`):** `HO20` `19/20 PASS / 1 PARTIAL / 0 FAIL`; `Q40` `20/23` (`87.0%`) PASS (`Q024–Q040`, `ROB`, một phần `Tutor` bị `BLOCKED` do free-tier Groq TPD/RPD); Document-grounded Quiz `32/40` (`80.0%`) semantic PASS, `2/8` clean `5/5`, `-42.9%` tokens/verified-Q (`R4-01`). **Mốc này từng ghi `Judge0 DEFERRED` trên máy không cài VM.**

### 4.2. Kết Quả Thực Nghiệm & Nghiệm Thu Phiên Bản Final (State 8.1 – State 9 + Cleanup Phase 2)
- **Real-World OCR (State 8.1 + 9.1, 6 bộ slide DSA thực tế / 425 trang, EasyOCR CPU):**
  - Partial OCR: **`5/6` (83,3%) → `0/6` (0%)**; trang scan bỏ qua `4 → 0`; ảnh nhúng bỏ qua do limit `510 → 0`; lọc bỏ `1.682` ảnh nhiễu phẳng/mask/logo lặp; văn bản OCR hữu ích tăng **`+54,2%`** (`10.753 → 16.576` ký tự).
- **Conversational RAG (State 8.2, 112 turns / 32 hội thoại, `human_verified=false`):**
  - Overall turn pass rate `68,75% → 98,21%`; Single-turn regression **`100,0%`**; **Evidence Safety: gate gốc (`substr_ok`) `15/16` (`93,75%`), diagnostic (full retrieved passages) `16/16` (`100,0%`)**; selective history tiết kiệm `-8.226` tokens so với không chọn lọc.
- **Coding Workspace & Judge0 Live Acceptance (State 8.3 + State 9):**
  - **18 bài DSA** (`54` public + `164` hidden), **`36/36` Live Judge0 Accepted** (Python 3 & C++17), `19/19` wrong-solution rejections, giới hạn output `2 MiB` nội bộ / `64 KiB` public.
  - State 9 xác minh **3 chu kỳ `stop-local` / `start-local` liên tiếp PASS** và thực thi Python live `max_file_size=2048` (`status=3:Accepted`, `0.121s`).
- **Topic-Based Quiz (State 8.4 Post-Fix Live Groq, tập mẫu đại diện nhỏ `n=3` chủ đề × `5` câu = `15` câu, `human_verified=false`):**
  - Yield **`15/15` (`100%`)**, rà soát kỹ sư **`15/15`** đúng câu hỏi & đáp án (`0/9` lỗi ngữ nghĩa AI, `6/6` solver kiểm chứng toán học — **chỉ khẳng định trên tập mẫu đại diện nhỏ này, không suy diễn thành thẩm định độc lập toàn diện**).
  - So với `document_grounded`: giảm `62,5%` actual provider calls (`5.33 → 2.00`), `-60,0%` tokens/câu (`1,472.1 → 588.8`), `-64,1%` độ trễ trung bình (`62.9s → 22.6s`).
- **Kiểm Thử Tự Động Sau Cleanup Phase 2 (Verified Live):**
  - **Backend CI Offline Regression (`tests/` với 16 ignores như CI):** **`921` collected** — **`912 passed, 9 skipped, 0 failed`** *(khi chạy local có `.env` Docker, `test_study_sessions.py` cần host PG16 DSN và đã xác minh `13/13 PASS` cùng `test_state67_postgres.py` + `test_tutor_postgres.py`)*.
  - **`pip check`:** `No broken requirements found.` · **Import smoke:** `BACKEND_IMPORTS_OK` & `EVAL_IMPORTS_OK`.
  - **Frontend (`frontend/web/`):** `npm ci` **PASS**, `npm run lint` (`tsc --noEmit`) **0 errors**, Vitest **`86/86 PASS`**, `npm run build` **PASS** (`9.89s`), Live Chrome Browser Smoke **`8/8` routes / `0` page errors**.
  - **Docker Compose Validation:** `docker compose config --quiet` **PASS** (cả 3 tổ hợp compose chính, `auth-dev`, `qdrant-v1203`).

---

## 5. Giới Hạn Trung Thực & Lưu Ý Khi Chạy Evaluation Scripts

1. **Giới hạn kỹ thuật:** `human_verified = false` trên các đánh giá ngữ nghĩa AI; OCR mặc định chạy CPU ở môi trường `dsa-rag` (hỗ trợ `OCR_DEVICE=auto` khi có PyTorch CUDA + EasyOCR), `OCR_TIMEOUT_SECONDS=300` là *soft deadline*, và OCR không nhận diện đầy đủ công thức toán phức tạp hay sơ đồ vector không chữ; `QUIZ_ENABLE_E5_DEDUP` là runtime no-op; Live Judge0 đòi hỏi máy host có VirtualBox + Ubuntu 22.04 VM và private bundle ngoài Git.
2. **Điều kiện chạy script đối chiếu State 7:** `scripts/verify_final_reports_consistency.py --strict` kiểm tra cả thư mục local untracked `artifacts/state7_*`. Trên một bản `git clone` sạch chưa có thư mục `artifacts/` local, phần `docs_consistency.ok` vẫn đạt `true` nhưng `strict_evidence_inventory` sẽ báo thiếu các file JSON local đó — cần ghi chú rõ trong Final `README.md`.
3. **Mâu thuẫn trong `README.md` hiện tại cần sửa khi viết Final README:** bỏ tuyên bố cũ *"OCR không thuộc phạm vi Final"*, nâng `6c02 → 6c03`, tách bạch Judge0 historical `DEFERRED` vs Final `36/36 Accepted`, cập nhật State 8.4 + State 9, sửa mô tả `TUTOR_RAG_ENABLED=false` mặc định, và cập nhật bảng test/evaluation mới nhất.
