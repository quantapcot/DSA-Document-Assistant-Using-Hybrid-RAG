# FINAL ARCHITECTURE AUDIT — DSA Document Assistant Using Hybrid RAG

- **Audit Phase:** Phase 1 — Audit & Planning Only (không chỉnh sửa source code, cấu hình hay dữ liệu runtime)
- **Audit Date:** `2026-12-16`
- **Audited HEAD:** `feat/state-9-final-product-polish @ e96f6bf03788dc8401807bce24e33cfffb3ab63b` *(2 commits ahead of `main @ 8ac984b77a721a76c79bee3761b59b30e6624673`)*
- **Phạm vi:** Toàn bộ 11 phân hệ Backend, Frontend, Infrastructure, Scripts, Configs và thành phần nghiên cứu cần bảo toàn cho phiên bản Final (dừng State 10 Membership/VNPAY).

---

## 1. Tổng Quan Kiến Trúc Runtime Chính Thức

Toàn bộ hệ thống đã loại bỏ hoàn toàn các framework PoC cũ (**0 tham chiếu** đến `chroma`, `gemini`, `langchain`, `faiss`, `ollama` trên toàn bộ repository). Kiến trúc runtime Final gồm:

```text
[React 19 + Vite 6 + TypeScript SPA (frontend/web/)]
   ├── Production/Docker: Nginx (:8080) -> /api/*, /ready, /health -> FastAPI (:8000)
   └── Native Local Dev:  Vite (:5173)  -> proxy /api/*            -> FastAPI (:8000)
                                 │
                                 ▼
              [FastAPI Application — backend/app/main.py]
   ├── 1. Ingestion & OCR       -> PyMuPDF (2-pass) / python-docx (XML order) / EasyOCR (vi,en) -> Chunker 512/100 -> Qdrant
   ├── 2. Hybrid Retrieval      -> BM25 (rank-bm25 + PyVi, LRU/TTL) + Dense (E5-small) -> RRF (k=60) -> BGE Reranker v2-m3
   ├── 3. Conversational RAG    -> ConversationContextStore + 3-Tier QueryRewriter + Adaptive Reuse -> Groq (gpt-oss-120b)
   ├── 4. Study Topics (0 LLM)  -> ConceptInventory (Qdrant scroll + SHA-256 cache + bilingual regex)
   ├── 5. Dual-Mode Quiz        -> Topic-based (Default, <=2 calls, 17 Python solvers) & Document-grounded (Citations)
   ├── 6. Study Roadmap         -> CurriculumInventory + StudyPlanner (DAG) + RevisionGenerator + PG16 persistence
   ├── 7. Auth & Isolation      -> JWT + HttpOnly refresh + Email Outbox Worker (Mailpit) + SQLite/Account scopes
   ├── 8. Coding Workspace      -> 18 DSA Problems (PG16 6a03/6a04) -> Execution Queue -> Worker -> Judge0 CE VM (2 MiB)
   ├── 9. AI Code Tutor         -> 9 Modes + PG Rate Limiter + Optional System KB v1.1.0 RAG + Verified Judge Adapter
   └── 10. Learning Dashboard   -> PG16 (Schema 6c03) History, Progress, Weak Topics & Coding Progress
```

---

## 2. Kiểm Toán Chi Tiết 11 Phân Hệ Runtime

### 2.1. Document Ingestion, OCR, Chunking & Indexing
- **Entry points & Pipeline hiện tại:**
  - `POST /api/upload` ([upload.py](../../backend/app/api/routes/upload.py)), `GET /api/documents`, `DELETE /api/documents/{document_id}` ([documents.py](../../backend/app/api/routes/documents.py)).
  - Luồng xử lý: `resolve_scope()` → `validate_mutable_scope()` (chặn ghi vào scope chỉ đọc `benchmark-v1`, `dsa-eval-v1`, `system_dsa_v1`) → kiểm tra đuôi (`.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg`) và giới hạn 15 MiB → `process_and_index_document()` ([ingestion_flow.py](../../backend/app/orchestration/ingestion_flow.py)):
    1. Kiểm tra magic bytes (`%PDF-`, ZIP/DOCX, PNG/JPEG).
    2. `parse_document_with_stats()` ([document_parser.py](../../backend/app/document_processing/document_parser.py)): **PDF 2-Pass Priority** (Pass 1 trích native text + full-page OCR toàn bộ tài liệu ở `150 DPI` với pre-pixmap guard `25M` pixels; Pass 2 lọc ảnh nền phẳng `stddev < 6.0`, banner `aspect > 12.0`, logo lặp và chạy OCR ảnh nhúng với phần ngân sách còn lại); **DOCX XML body-order** giữ nguyên thứ tự đoạn văn/bảng/ảnh; **PNG/JPG/JPEG** qua PIL + [ocr_engine.py](../../backend/app/document_processing/ocr_engine.py) (`EasyOCR vi,en`, lazy thread-safe LRU, GPU OOM fallback có `torch.cuda.empty_cache()`, dự phòng `pytesseract`).
    3. Cấu hình mặc định State 9.1 ([config.py](../../backend/app/core/config.py)): `OCR_MAX_PAGES=100`, `OCR_MAX_IMAGES=200`, `OCR_TIMEOUT_SECONDS=300.0` (soft deadline), đồng bộ `upload_timeout_seconds=390` qua `/health` và Frontend API client.
    4. `clean_pages_with_audit()` ([text_cleaner.py](../../backend/app/document_processing/text_cleaner.py)) → `chunk_text(512, 100)` ([chunker.py](../../backend/app/document_processing/chunker.py)) → `build_chunk()` ([metadata.py](../../backend/app/document_processing/metadata.py)) + gắn SHA-256 `document_id`/`chunk_id` → `inspect_passage_source_quality()` ([source_quality.py](../../backend/app/document_processing/source_quality.py)) → `build_index()` ([indexing.py](../../backend/app/retrieval/indexing.py), atomic staging + rollback snapshot) → vô hiệu hóa BM25, Concept Inventory và Conversation Context cache.
- **Implementation cũ / tùy chọn còn tồn tại:**
  - `chunk_text_token_aware(112, 20)` trong `chunker.py`: nhánh opt-in qua `CHUNKING_STRATEGY="token_aware"` (không gọi ở mặc định `"recursive"`).
  - `debug_chunks.py`: chỉ chạy khi bật `EXPORT_DEBUG_CHUNKS=true` (mặc định `False`).
- **Tương thích ngược & Nghiên cứu:**
  - `_legacy_uuid` trong `upload.py` (di trú/xóa file tiền-revision cũ, được test ở `test_document_lifecycle.py`).
  - `parse_document()`, `extract_text_from_image()`, `_sort_and_join_boxes()` (wrapper tương thích test cho `test_document_parser_ocr.py`).
  - `_HEADER_FOOTER_PATTERNS` trong `text_cleaner.py` (được `evaluation/corpus/shared_preprocessor.py` import trực tiếp — **RESEARCH_BASELINE**).
- **Dead code / Stale:**
  - `_inspect_image_dimensions()` (`document_parser.py:215`), `is_ocr_available()` (`ocr_engine.py:356`), `clean_text()` (`text_cleaner.py:244`): **0 caller** toàn repo.
  - `backend/app/document_processing/README.md`: tài liệu scaffold Tuần 4 lỗi thời.
- **Ảnh hưởng nếu loại bỏ:** Xóa 3 hàm dead code và README cũ có rủi ro gần bằng 0 (cần bỏ export tương ứng trong `document_processing/__init__.py`). **Không được xóa** `_HEADER_FOOTER_PATTERNS`, `chunk_text_token_aware`, `_legacy_uuid` hay các test wrapper.

### 2.2. Retrieval Engine (BM25, Dense, Hybrid RRF & Reranking)
- **Entry points & Pipeline hiện tại:**
  - Singleton `RetrievalEngine` ([hybrid_search.py](../../backend/app/retrieval/hybrid_search.py)) khởi tạo trong `study_lifespan()` ([main.py](../../backend/app/main.py)) từ [configs/retrieval.mvp.yaml](../../configs/retrieval.mvp.yaml) (có background `_warmup_models()`).
  - Gọi bởi `execute_retrieval()` ([request_flow.py](../../backend/app/orchestration/request_flow.py)) — mặc định `hybrid_rerank`, tự fallback sang `hybrid_rrf` khi gặp lỗi CUDA/OOM/reranker — và bởi `HybridRAGAdapter` ([rag_adapter.py](../../backend/app/tutor/rag_adapter.py)) khi bật Tutor RAG.
  - Cấu hình active:
    - **BM25** ([keyword_search.py](../../backend/app/retrieval/keyword_search.py)): `BM25Okapi` (`k1=1.5`, `b=0.75`) + `pyvi.ViTokenizer`, cache per-engine `_BM25Cache` (LRU 16, TTL 300s, fingerprint + invalidation theo scope).
    - **Dense** ([embeddings.py](../../backend/app/retrieval/embeddings.py), [vector_store.py](../../backend/app/retrieval/vector_store.py), [vector_search.py](../../backend/app/retrieval/vector_search.py)): `intfloat/multilingual-e5-small` (tự động gắn prefix `query: ` / `passage: `), Qdrant `v1.20.3` collection `dsa_chunks_v2_e5` (COSINE `"dense"`).
    - **Hybrid RRF + Rerank** ([reranker.py](../../backend/app/retrieval/reranker.py)): `pre_rrf_top_k=60`, `rrf_k=60`, `candidate_top_k=20`, Cross-Encoder `BAAI/bge-reranker-v2-m3` (`batch_size=4`, `max_length=256`) → `final_top_k=5`.
- **Implementation cũ / Nghiên cứu:**
  - 3 phương pháp baseline `bm25`, `dense`, `hybrid_rrf` trong `RetrievalEngine.retrieve()` vẫn được giữ làm **RESEARCH_BASELINE** cho benchmark và fallback runtime (`hybrid_rrf`).
  - `configs/retrieval.legacy-minilm.yaml` và default cũ (`MiniLM-L12-v2` / `dsa_chunks_v1`) trong `RetrievalConfig` dataclass: dùng cho kiểm thử rollback State 6.8.1 (`test_state681_rag_alignment.py`) và unit tests.
  - `check_model_exhaustive()` (`vector_store.py:136`): dùng bởi `evaluation/corpus/benchmark_builder.py`, `evaluation/stage03/pooling.py` và 2 bộ unit tests.
  - `BM25Retriever.from_jsonl()` (`keyword_search.py:81`) và alias `invalidate_bm25_cache` (`hybrid_search.py:190`): chỉ dùng trong unit tests (`test_keyword_search.py`, `test_optimizations.py`).
- **Config không còn tác dụng trên `Settings`:**
  - `Settings.QDRANT_URL` ([config.py](../../backend/app/core/config.py):18) có **0 lượt đọc qua `settings.QDRANT_URL`**; `retrieval/config.py` đọc trực tiếp `os.getenv("QDRANT_URL")`. *(Lưu ý: biến môi trường `QDRANT_URL` trong OS/Docker vẫn đang hoạt động — chỉ thuộc tính Pydantic trong `Settings` là dư thừa.)*

### 2.3. Conversational RAG, Query Rewriting, Context Selection & Chat Generation
- **Entry points & Pipeline hiện tại:**
  - `POST /api/chat` ([chat.py](../../backend/app/api/routes/chat.py)) với `study_request_budget("chat")` (`90s`).
  - `retrieve_for_study()` ([request_flow.py](../../backend/app/orchestration/request_flow.py)) điều phối:
    - [conversation_context.py](../../backend/app/orchestration/conversation_context.py): `ConversationContextStore` scoped theo `(workspace_id, corpus_id, conversation_id)` (LRU 256, TTL `3600s`), `is_prompt_injection()`, `select_relevant_history()` (tối đa 4 lượt, ngân sách riêng `CHAT_HISTORY_MAX_TOKENS=320`).
    - [query_rewriter.py](../../backend/app/orchestration/query_rewriter.py): `resolve_conversational_query()` 3 tầng (Tier 1 rule-based greeting/topic switch/ordinal/comparison/anaphora → Tier 2 `topic_stack` re-link → Tier 3 conditional 1-call LLM rewrite `max_tokens=96` khi bật `CONVERSATIONAL_LLM_REWRITE_ENABLED`).
    - Adaptive Evidence Reuse (`_can_reuse_cached_evidence()` với `scope_revision` + Qdrant fingerprint + đủ entity/anchor/facet) hoặc truy xuất mới qua [intent_router.py](../../backend/app/orchestration/intent_router.py) + [chat_retrieval.py](../../backend/app/orchestration/chat_retrieval.py) (`MAX_CHAT_RETRIEVALS=4`, `merge_cached_and_fresh_evidence()` ưu tiên fresh trước, remap citation chuẩn, đóng gói `<= 2560` tokens / 15 passages).
  - `build_chat_response()` ([rag_engine.py](../../backend/app/generation/rag_engine.py)) + [llm_client.py](../../backend/app/generation/llm_client.py) + [provider_budget.py](../../backend/app/generation/provider_budget.py) + [abstention.py](../../backend/app/generation/abstention.py) + [citations.py](../../backend/app/generation/citations.py) + [dsa_prompts.py](../../backend/app/generation/prompts/dsa_prompts.py): gọi Groq (`openai/gpt-oss-120b`, `GROQ_API_KEY_CHAT`), lọc source quality, kiểm tra citation, có structured extractive fallback và abstention.
  - `record_chat_turn_state()` cập nhật bộ nhớ hội thoại theo CAS `scope_revision`.
- **Dead code & Thành phần không đạt hiệu lực:**
  - `rag_engine.build_answer()` (`rag_engine.py:414`), `request_flow.build_citations()` (`request_flow.py:923`), `citations.filter_actual_citations()` (`citations.py:54`), `query_rewriter._needs_resolution()` (`query_rewriter.py:331`): **0 caller** toàn repo.
  - `backend/app/safety/` (`guardrail.py` 0 byte, `policies.py` 1 dòng stub) và `GuardrailResult` (`schemas/contracts.py:241`): **0 import runtime**, nhưng **CẢNH BÁO PHỤ THUỘC ĐÁNH GIÁ:** `evaluation/stage04/generation_eval.py:297` gọi `stat()` trực tiếp vào `backend/app/safety/guardrail.py` để ghi nhận kiến trúc State 3/4. Không xóa `guardrail.py` nếu chưa xử lý hook này.
  - `configs/generation.example.yaml`: **0 tham chiếu** toàn repo.
  - `strip_markdown_code_for_citation_check()` & `validate_sparse_citations()` (`citations.py`), `ProviderBudget.snapshot()` (`provider_budget.py`), `groq_credential_status()` (`llm_client.py`): **RESEARCH_BASELINE / ACTIVE_SUPPORT** cho evaluation runners & tests.

### 2.4. Concept Extraction & Study Topics
- **Entry points & Pipeline hiện tại:**
  - `POST /api/study-topics` ([study_topics.py](../../backend/app/api/routes/study_topics.py)) → `build_study_topics()` ([concept_inventory.py](../../backend/app/orchestration/concept_inventory.py), phiên bản `state6.8.4-v2`).
  - Hoạt động **0 LLM calls**: quét Qdrant payload theo scope → tính SHA-256 + `scope_revision` → cache trong `_CONCEPT_CACHE` → `extract_concepts_from_chunks()` phân nhóm 7 mảng DSA, phân tách `supported` / `mentioned_only` / `uncertain`, lọc mục lục/nhiễu.
  - Cũng được gọi trực tiếp bởi Topic-based Quiz (`resolve_topic_for_quiz`) và Document-grounded Quiz (`resolve_quiz_concepts`).
- **Tình trạng:** Sạch, không có dead code lớn; cache được invalidate đầy đủ khi upload/delete/session purge.

### 2.5. Topic-Based Quiz & Document-Grounded Quiz
- **Entry points & Pipeline hiện tại:**
  - Guest/Session: `POST /api/quiz` ([quiz.py](../../backend/app/api/routes/quiz.py)).
  - Authenticated Account: `POST /api/quiz/attempts`, `GET /api/quiz/attempts/{id}`, `POST /api/quiz/attempts/{id}/submit` ([learning.py](../../backend/app/api/routes/learning.py) → [quiz_grading.py](../../backend/app/learning/quiz_grading.py), lưu PG16 schema `6c03`, chống lộ đáp án ở chế độ `exam`, hỗ trợ `practice` chấm từng câu).
  - **Cả 2 chế độ đều là tính năng runtime chính thức** (có nút chọn trên `QuizPage.tsx`):
    1. **`topic_based` (Mặc định — State 8.4):** `resolve_topic_for_quiz()` (0 LLM, 0 Hybrid Retrieval) → `generate_topic_quiz()` ([quiz_generator.py](../../backend/app/generation/quiz_generator.py)) kết hợp `quiz_solvers.py` (17 solver Python thuần, không `eval`/`exec` + 10 template `bug_detection` đã kiểm chứng) + `quiz_blueprint.py` (`build_topic_blueprints`, 9 dạng câu hỏi) + `generate_topic_json()` (trần cứng `<= 2` logical LLM calls gồm 1 lần sinh batch + tối đa 1 lần refill hoặc selective high-risk batch audit). Không giả tạo citation (`sources=[]`).
    2. **`document_grounded` (Chế độ phụ bám tài liệu):** `retrieve_for_quiz()` → `generate_quiz()` (tối đa 3 pass: `draft` → `Verification` độc lập → `ExplanationCheck` + deterministic templates), trả về `Citation` xác thực.
- **Tương thích ngược & Lỗi tiềm ẩn phát hiện trong Audit:**
  - **Phát hiện kỹ thuật (RUNTIME NO-OP):** `get_loaded_quiz_embedder()` (`request_flow.py:634-644`) kiểm tra `engine._embedder` / `engine.embedder` — hai thuộc tính này **không tồn tại** trên `RetrievalEngine` (model được cache tại `embeddings._load_cached_model`). Do đó `QUIZ_ENABLE_E5_DEDUP=True` hiện luôn nhận `embedder=None` ở runtime (chỉ chạy trong unit test khi truyền fake embedder). Không sửa trong Phase 1; ghi nhận để PO quyết định ở Phase 2.
  - `_DEFAULT_GENERATE_QUIZ` trong `learning.py:15,224`: shim tương thích test cho phép test cũ monkeypatch `learning.generate_quiz`.
  - `topic_terms()`, `is_known_topic()`, `mentions_topic()` trong `study_evidence.py:177-199`: **0 caller backend**, chỉ giữ cho `tests/unit/test_study_quality.py`.
  - `QUIZ_SYSTEM_PROMPT` trong `prompts/dsa_prompts.py:30-48`: **DEAD_CODE** (không còn đường gọi từ khi chuyển sang structured JSON).

### 2.6. Study Roadmap
- **Entry points & Pipeline hiện tại:**
  - Sinh lộ trình: `POST /api/roadmap` ([revision.py](../../backend/app/api/routes/revision.py)) — đang được React `StudyTopicsPage.tsx` (tab *Lộ trình ôn tập*) gọi qua `apiClient.createRoadmap()`.
  - Lưu & đánh dấu hoàn thành (Account): `GET/POST/DELETE /api/learning/roadmaps...`, `PATCH .../items/{item_key}` ([learning.py](../../backend/app/api/routes/learning.py) → [roadmaps.py](../../backend/app/learning/roadmaps.py)).
  - Pipeline sinh: `inventory_for_roadmap()` → `curriculum_inventory()` ([study_evidence.py](../../backend/app/orchestration/study_evidence.py)) → `generate_roadmap()` ([revision_generator.py](../../backend/app/generation/revision_generator.py)) kết hợp [study_planner.py](../../backend/app/generation/study_planner.py) (xây DAG tiên quyết không chu trình + topological sort) → batch draft/review JSON.
- **Thành phần dư thừa / cũ:**
  - Endpoint `POST /api/revision` (`revision.py:12`, đã gắn `deprecated=True`): **0 caller** trong toàn bộ Frontend (React & Streamlit), tests, scripts hay evaluation (chỉ xuất hiện trong `observability.py:21`).
  - `REVISION_SYSTEM_PROMPT` trong `prompts/dsa_prompts.py:53-63`: **DEAD_CODE** (0 đường gọi).
  - `validate_prerequisite_dag()` trong `study_planner.py:495`: **ACTIVE_SUPPORT** (dùng bởi 3 file unit test roadmap).

### 2.7. Authentication & Workspace Isolation
- **Entry points & Pipeline hiện tại:**
  - Toàn bộ **16/16 module** trong `backend/app/auth/` đều đang hoạt động (`install_auth`, `auth_lifespan`, 11 endpoints `/api/auth/*`, `AuthRoute` giới hạn 8 KiB, HttpOnly refresh cookie + rotation, CSRF origin check, Argon2/password policy, audit log, rate limit).
  - Standalone worker & CLI: `python -m app.auth.email_worker` (gửi email xác thực/reset qua Mailpit/SMTP từ outbox mã hóa Fernet), `python -m app.auth.cli` (admin bootstrap/lock/prune).
  - Cô lập workspace ([study_sessions.py](../../backend/app/orchestration/study_sessions.py) & [workspaces.py](../../backend/app/learning/workspaces.py)):
    - Khách ẩn danh: `session-<32hex>` / `study-sessions`, quản lý lease qua SQLite `study_sessions.sqlite3`, dọn định kỳ bởi `_sweep_sessions()`.
    - Tài khoản đã xác thực: `acct-<user_uuid.hex>` / `account-study`, suy ra hoàn toàn từ JWT đã xác minh, chặn client giả mạo prefix.
  - Database migrations: Alembic chain `6a01 → 6a02 → 6a03 → 6a04` (`backend/alembic/versions/` + `practice_grants.sql`, `execution_grants.sql`) tách biệt hoàn toàn với Learning schema CLI (`python -m app.learning.schema upgrade` → `6c03`).
- **Tình trạng:** Rất chặt chẽ, **0 dead module** trong `backend/app/auth/`.

### 2.8. Coding Workspace, Execution Worker & Judge0
- **Entry points & Pipeline hiện tại:**
  - Toàn bộ **17/17 module** trong `backend/app/practice/` và 2 route files ([practice.py](../../backend/app/api/routes/practice.py), [executions.py](../../backend/app/api/routes/executions.py)) đều đang hoạt động:
    - Catalog (read-only role): `GET /api/practice/problems`, `GET /api/practice/problems/{slug}`, `GET /api/practice/topics` — phục vụ **18 bài tập DSA** (`seed_data/golden.json`, State 8.3; private hidden testcases lưu ngoài Git).
    - Execution Queue (PG16 `6a04`, tắt mặc định an toàn `PRACTICE_EXECUTION_ENABLED=false`): `GET /execution-capabilities`, `POST /run`, `POST /submit`, `GET /executions/{id}`, `GET /submissions` (idempotency key, redaction log filter).
    - Worker (`python -m app.practice.execution_worker`) → Judge0 CE v1.13.1 trên Ubuntu 22.04 VM qua SSH tunnel loopback `127.0.0.1:12358` với giới hạn chấm nội bộ **`2 MiB`**, HTTP response cap **`3 MiB`**, hiển thị public **`64 KiB`**.
    - Guest VM lifecycle (`scripts/state65/guest/dsa-judge0-local.service` + `run-judge0.sh`): đã khắc phục tận gốc ở State 9 (`KillMode=process`, shutdown ordering trước `docker.service`/`shutdown.target`, tự dọn stale `dsa-judge0-qualification` khi tắt đột ngột).
- **Thành phần lỗi thời:**
  - `scripts/state65/benchmark-synthetic.py`: **HỎNG/LỖI THỜI** — dòng 48 hardcode `if len(profiles) != 8` nên báo lỗi trên `golden.json` 18 bài hiện tại (0 tham chiếu code/test).

### 2.9. AI Code Tutor
- **Entry points & Pipeline hiện tại:**
  - Toàn bộ **10/10 module** trong `backend/app/tutor/` + [tutor.py](../../backend/app/api/routes/tutor.py) (`GET /api/practice/tutor/modes`, `POST /api/practice/tutor/assist`) đều đang hoạt động.
  - Hỗ trợ 9 chế độ học lập trình, giới hạn thân request 64 KiB / source 32 KiB, `PostgresTutorRateLimiter`, `GroqTutorGateway` (`GROQ_API_KEY_TUTOR`, `LLM_TUTOR_TIMEOUT`), `ExecutionStoreJudgeAdapter` (gắn kết quả Judge xác thực phía server khi có `submission_id`), và tùy chọn `HybridRAGAdapter` (fail-closed SHA-256 trên `data/corpus/system_dsa_v1/manifest.json` khi `TUTOR_RAG_ENABLED=true`).
  - Frontend: `TutorPanel.tsx` + `src/api/tutor.ts` (đã tinh giản copy ở State 9).
- **Tình trạng:** Sạch, **0 dead module**.

### 2.10. Learning Progress & Dashboard
- **Entry points & Pipeline hiện tại:**
  - Toàn bộ **10/10 module** trong `backend/app/learning/` + 18 endpoints trong [learning.py](../../backend/app/api/routes/learning.py) đều đang hoạt động trên PostgreSQL 16 schema **`6c03`** (`workspaces`, `quiz_grading`, `history`, `progress`, `coding_progress`, `roadmaps`, `dashboard`, `models`, `schema`).
  - Frontend: `DashboardPage.tsx`, `QuizPage.tsx` (serverAttempt), `StudyTopicsPage.tsx` (saved roadmaps).
- **Tình trạng:** Sạch, **0 dead module**.

### 2.11. Native Launcher, Docker & Frontend
- **Frontend chính (`frontend/web/`):**
  - React 19 + Vite 6 + TypeScript 5.8 + Tailwind CSS v4 + Monaco Editor + TanStack Query v5 + React Router v7 (14 routes trong `App.tsx`, 11 màn hình đã tinh giản UI/UX ở State 9).
  - **0 file dead code** trong `frontend/web/src/`.
  - **2 npm dependencies dư thừa trong `frontend/web/package.json`:** `@radix-ui/react-tooltip` (0 import toàn frontend) và `highlight.js` (0 import trực tiếp; đã được kéo bắc cầu qua `rehype-highlight`).
- **Frontend legacy (`frontend/` — Streamlit):**
  - `frontend/app.py`, `frontend/api_client.py`, `frontend/screens/*`, `frontend/Dockerfile`, `frontend/requirements.txt`: **KHÔNG phải UI chính** (chỉ gắn `profiles: [legacy]` trong `docker-compose.yml` và `.vscode/{launch,tasks}.json` lỗi thời).
  - **Ràng buộc phụ thuộc quan trọng:** Đang bị khóa bởi **4 file pytest** (`test_document_lifecycle.py`, `test_study_quality_api.py`, `test_generation_fixes.py`, `test_phase1_runtime_config.py`), `docker-compose.yml`, `requirements.txt` và `requirements-test.txt`. Không thể xóa trực tiếp nếu chưa quyết định cắt bỏ profile legacy và cập nhật 4 bài test này.
- **Native Launcher & Docker:**
  - `start-local.ps1`, `stop-local.ps1`, `scripts/state65/local-common.ps1`, `scripts/state65/local-service.py`: **ACTIVE_RUNTIME** cho vận hành local đầy đủ kèm Judge0 VM.
  - `docker-compose.yml` (Core stack: PG16, `auth-migrate`, `auth-email-worker`, `mailpit`, Qdrant `v1.20.3`, Backend, Nginx/React `:8080`, optional profiles `execution` & `legacy`).
  - `docker-compose.auth-dev.yml` (**ACTIVE_SUPPORT**: dev PG16 `:55432` + Mailpit + `tests/auth/docker_smoke.py`).
  - `docker-compose.qdrant-v1203.yml` (**ACTIVE_SUPPORT**: override local runtime dir `/app/data/runtime/qdrant-v1203`).

---

## 3. Ma Trận Thành Phần Nghiên Cứu & Tương Thích Ngược Bắt Buộc Bảo Toàn

| Nhóm thành phần | Vị trí | Vai trò học thuật / kiểm chứng | Yêu cầu bảo toàn |
|---|---|---|---|
| **Baseline Retrieval (4 chế độ)** | `backend/app/retrieval/hybrid_search.py`, `configs/retrieval.legacy-minilm.yaml`, `vector_store.check_model_exhaustive` | Đối chứng `bm25`, `dense`, `hybrid_rrf`, `hybrid_rerank` và rollback MiniLM-L12-v2 (`State 3/4/6.8.1`) | **BẮT BUỘC GIỮ NGUYÊN** |
| **Dual Quiz Modes** | `quiz_generator.py` (`generate_topic_quiz` + `generate_quiz`), `quiz_solvers.py`, `quiz_blueprint.py` | Cả 2 chế độ đang hoạt động trên React UI và dùng cho so sánh State 8.4 | **BẮT BUỘC GIỮ NGUYÊN** |
| **Evaluation Runners, Datasets & Metrics** | `evaluation/` (`state4/`, `state7/`, `state7_semantic/`, `conversational/`, `state8_quiz/`, `stage03–05/`, `corpus/`, `datasets/`, `manifests/`, `results/`, `figures/`, `tables/`) | Khối dữ liệu đối chứng, qrels, ground truth V2, ablation, kết quả thực nghiệm (đa phần được CI import trực tiếp) | **BẮT BUỘC GIỮ NGUYÊN** (chỉ cân nhắc 3 stub rỗng 0–1 dòng) |
| **Academic Papers & Mapping** | `docs/papers/final/` (5 PDFs), `docs/research/FINAL_PAPER_TO_CODE_MAPPING.md` | Cơ sở khoa học cho luận văn & bảo vệ đồ án | **BẮT BUỘC GIỮ NGUYÊN** |
| **Historical Reports & Tags** | `docs/states/state-01..09/`, `docs/final/`, `docs/reports/`, Git tags (`academic-final-v1`, `defense-final-v1`, `academic-rc-v1`, `state-4-evaluation-closed-v1`, `state-1-5-unified-baseline-v1`) | Bằng chứng tiến độ và các mốc đóng băng học thuật | **BẮT BUỘC GIỮ NGUYÊN** |
| **System DSA KB v1.1.0 & Clean Corpus** | `data/corpus/system_dsa_v1/` (11 files, SHA-256 verified), `data/corpus/dataset_clean/` (`chunks_all.jsonl` 5.941 chunks) | KB runtime cho AI Code Tutor & corpus benchmark gốc | **BẮT BUỘC GIỮ NGUYÊN** |
| **DB Migrations & Private Bundles** | `backend/alembic/`, `backend/app/learning/schema.py`, local PG16/Qdrant volumes, private `golden-private.json` ngoài repo | Toàn vẹn lược đồ `6a04` + `6c03` và dữ liệu ẩn chấm bài | **BẮT BUỘC GIỮ NGUYÊN** |
