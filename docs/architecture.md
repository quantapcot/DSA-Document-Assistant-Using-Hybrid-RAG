# Kiến trúc và luồng dữ liệu

Tài liệu này mô tả kiến trúc **MVP V2 (Intelligent Document Workspace)** đang vận hành thực tế trong mã nguồn, thay thế bản thiết kế PoC Tuần 4 trước đây.

## Tổng quan kiến trúc

Hệ thống được tổ chức theo 4 tầng rõ ràng, sử dụng nguyên tắc **AI chỉ là một thành phần tính toán** kết hợp với các bước xử lý tất định (lọc/trích xuất, sắp xếp topo đồ thị tiên quyết, kiểm tra trích đoạn, ngưỡng từ chối và quản lý phiên):

```mermaid
flowchart LR
  UI["Streamlit UI (4 screens)"] -->|Bearer token / HTTP| GW["FastAPI + ObservabilityMiddleware"]
  GW --> SESS["SessionRegistry (SQLite + TTL worker)"]
  GW --> UP["ingestion_flow (B1 Parse/Clean/Chunk)"]
  UP --> QDRANT["Qdrant + BM25 Cache (C1)"]
  GW --> ORCH["Orchestration (intent_router, chat_retrieval, study_evidence)"]
  ORCH --> RET["Hybrid Retrieval (BM25 + Dense + RRF + BGE Reranker)"]
  RET --> GEN["Generation (rag_engine, quiz_generator, revision_generator)"]
  GEN --> LLM["Groq API (openai/gpt-oss-120b)"]
  GEN -->|Abstention / Extractive fallback / Verified JSON| GW
```

> [!NOTE]
> **Khoảng trống kiến trúc hiện tại:** Tầng `backend/app/safety/` (`guardrail.py`, `policies.py`) chưa được triển khai logic thực tế và chưa được gắn vào đầu luồng `request_flow.py`.

## Luồng dữ liệu đang triển khai

### 1. Quản lý phiên học & Nạp tài liệu (Session & Ingestion Flow)
1. **Tạo phiên:** Streamlit gọi `POST /api/sessions` → `SessionRegistry.create()` sinh `workspace_id` (`session-<hex>`), `corpus_id="study-sessions"`, token ngẫu nhiên 32-byte (chỉ lưu SHA-256 hash trong `data/runtime/study_sessions.sqlite3`, TTL mặc định 8 giờ).
2. **Nạp tài liệu:** `POST /api/upload` xác thực Bearer token qua `resolve_scope()`, kiểm tra định dạng `.pdf`/`.docx` và giới hạn 15 MB, khóa scope bằng `scope_mutation_lock()`, rồi gọi `process_and_index_document()`:
   - **B1 (`document_processing`):** `parse_document()` → `clean_text()` (Unicode NFC, loại header/footer, nối hyphen) → `chunk_text(512, overlap=100)` → `is_valid_chunk_text(min_words=15)` → `build_chunk()` (`DocumentChunk`).
   - **C1 (`retrieval/indexing.py`):** Sinh embedding (`paraphrase-multilingual-MiniLM-L12-v2`), upsert vào Qdrant kèm metadata scope, xóa revision cũ nếu thay thế file trùng tên, và gọi `invalidate_all_bm25_caches()`.
   - Tùy chọn xuất `debug_chunks` nếu `EXPORT_DEBUG_CHUNKS=true`.
3. **Dọn dẹp:** Worker chạy nền `_sweep_sessions()` mỗi `SESSION_CLEANUP_SECONDS` (300 giây) xóa điểm trên Qdrant, cache BM25, thư mục upload và bản ghi SQLite của các phiên hết hạn hoặc đã thu hồi (`DELETE /api/sessions/current`).

### 2. Truy xuất & Hỏi đáp (Chat Flow — `POST /api/chat`)
1. `study_request_budget("chat")` đặt deadline cho cả HTTP request và SDK LLM.
2. `intent_router.plan_chat_query()` phân loại rule-based thành `comparison` (tách tối đa 4 đối tượng, phần vượt quá ghi vào `unsearched`), `overview`, `explanation`, hoặc `simple`, kèm mở rộng alias Việt–Anh.
3. `chat_retrieval.retrieve_chat_evidence()` gọi `execute_retrieval()` (`hybrid_rerank` với `BAAI/bge-reranker-v2-m3`; tự fallback sang `hybrid_rrf` nếu gặp lỗi CUDA/OOM), sau đó lọc bằng `_anchors()` và `_confirmed()` theo `SCORE_THRESHOLDS`.
4. `rag_engine.build_chat_response()`:
   - Nếu không có bằng chứng: trả chế độ `abstained` với lý do (`EMPTY_WORKSPACE_RESPONSE`, `no_results`, `off_topic`, `weak_evidence`).
   - Nếu có bằng chứng: gọi Groq `generate_answer()`, kiểm tra các nhãn `[n]` có trong câu trả lời qua `cited_labels()`. Nếu LLM lỗi hoặc không gắn nhãn nguồn hợp lệ, hệ thống tự fallback sang chế độ `extractive` (trích nguyên văn đoạn nguồn đã xác minh).

### 3. Sinh trắc nghiệm kiểm chứng 3 bước (Quiz Flow — `POST /api/quiz`)
1. `retrieve_for_quiz()` lọc bằng chứng theo chủ đề đơn lẻ và đa dạng hóa theo chương (`diverse_evidence`).
2. `quiz_generator.generate_quiz()` chạy tối đa `MAX_PASSES = 3` lượt trong ngân sách thời gian:
   - **Pass 1 (`quiz.candidate`):** Sinh nháp câu hỏi 4 lựa chọn (`strict` JSON Schema), loại các câu thiếu lựa chọn khác biệt hoặc chứa tham chiếu ẩn (`_HIDDEN_REFERENCE` như *"theo tài liệu trên"*).
   - **Pass 2 (`quiz.checker`):** Bộ giải độc lập chỉ nhận đề bài + đáp án + nguồn trích dẫn (không thấy đáp án/giải thích của draft), xác minh `unique_answer`, `on_topic`, `self_contained`, `vietnamese`, khớp `correct_index` và kiểm chứng trích đoạn nguyên văn bằng Python (`supports_quote()`).
   - **Pass 3 (`quiz.explanation`):** Kiểm tra tính hợp lý của giải thích và độ trùng lặp ý (`SequenceMatcher >= 0.90`).

### 4. Lộ trình ôn tập có tiên quyết (Study Roadmap — `POST /api/roadmap`)
1. `curriculum_inventory()` quét toàn bộ chunk thuộc scope hiện tại khớp với chủ đề yêu cầu (không trộn corpus benchmark).
2. `study_planner.py` gom nhóm khái niệm (`build_curriculum`), suy luận cạnh phụ thuộc tiên quyết (`curriculum_dependencies` dựa trên từ khóa phụ thuộc + bảng `FOUNDATIONS`), và sắp xếp topo từ cơ bản đến nâng cao (`order_topics`), chia batch theo `ROADMAP_SOURCE_BUDGET`.
3. `revision_generator.py` gọi Groq sinh `objective`, `key_knowledge`, `support_quote` (bước draft) và kiểm duyệt (`roadmap.review`), xác minh trích đoạn qua `supports_quote()`. Các mục không đạt được đưa vào `uncovered_topics`.

## Vai trò các tầng

- **API (`backend/app/api/`):** Quản lý giao tiếp HTTP, OpenAPI schema, header `X-Process-Time-MS` và ghi log telemetry (`ObservabilityMiddleware`).
- **Orchestration (`backend/app/orchestration/`):** Quản lý phiên học, điều phối router/retrieval/budget/fallback.
- **Document Processing (`backend/app/document_processing/`):** Tách trang PDF/DOCX, làm sạch NFC, chia đoạn và bảo toàn metadata nguồn.
- **Retrieval (`backend/app/retrieval/`):** Quản lý Qdrant (local/memory/server), BM25 cache theo scope + fingerprint, RRF fusion và Cross-Encoder Reranker.
- **Generation (`backend/app/generation/`):** Client Groq thống nhất, sinh câu trả lời/Quiz/Roadmap có kiểm chứng trích dẫn và cơ chế `abstained` / `extractive` fallback.
- **Safety (`backend/app/safety/`):** Vị trí của D2; hiện mới có khung file rỗng/scaffold, chưa được triển khai và tích hợp.
- **Frontend (`frontend/`):** Streamlit gọi HTTP qua `api_client.py` với Bearer token, không import code backend.

## Cấu hình và dữ liệu

- `backend/app/core/config.py` nạp biến môi trường từ `.env` / `backend/.env` (Groq API, timeouts, `SESSION_TTL_SECONDS`, `EXPORT_DEBUG_CHUNKS`).
- `backend/app/main.py` nạp cấu hình Retrieval từ `configs/retrieval.mvp.yaml` (hoặc `RETRIEVAL_CONFIG_PATH`), cho phép override `QDRANT_MODE` và `QDRANT_URL` qua biến môi trường.
- `data/corpus/` lưu 54 tài liệu gốc và `chunks_all.jsonl` (read-only đối với API upload/delete). `data/runtime/` lưu SQLite registry, uploads theo phiên và Qdrant local (được `.gitignore` bỏ qua).
