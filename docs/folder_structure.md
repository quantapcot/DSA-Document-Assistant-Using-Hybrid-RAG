# Cấu trúc thư mục hiện tại

Tài liệu này phản ánh **đúng cấu trúc và trạng thái thực tế** của toàn bộ repository ở giai đoạn MVP V2.

## Cây thư mục

```text
DSA-Document-Assistant-Using-Hybrid-RAG/
├── backend/
│   ├── app/
│   │   ├── main.py                     # Khởi tạo FastAPI, lifespan, warmup model, TTL worker
│   │   ├── api/
│   │   │   ├── middleware/
│   │   │   │   └── observability.py    # Header X-Process-Time-MS & log StudyMetrics
│   │   │   └── routes/
│   │   │       ├── health.py           # GET /health, GET /ready
│   │   │       ├── sessions.py         # POST /api/sessions, DELETE /api/sessions/current
│   │   │       ├── upload.py           # POST /api/upload (PDF/DOCX <= 15 MB)
│   │   │       ├── documents.py        # GET /api/documents, DELETE /api/documents/{id}
│   │   │       ├── chat.py             # POST /api/chat
│   │   │       ├── quiz.py             # POST /api/quiz
│   │   │       └── revision.py         # POST /api/roadmap (alias deprecated /api/revision)
│   │   ├── core/
│   │   │   ├── config.py               # Settings đọc từ .env / backend/.env
│   │   │   └── telemetry.py            # ContextVar StudyMetrics
│   │   ├── schemas/
│   │   │   └── contracts.py            # Pydantic schemas (DocumentChunk, Citation, RAGResponse, ...)
│   │   ├── orchestration/
│   │   │   ├── study_sessions.py       # SessionRegistry (SQLite), token hash, TTL cleanup
│   │   │   ├── ingestion_flow.py       # Pipeline B1 -> C1 cho upload
│   │   │   ├── intent_router.py        # Rule-based ChatQueryPlan & alias Việt–Anh
│   │   │   ├── chat_retrieval.py       # Bounded retrieval & evidence coverage cho Chat
│   │   │   ├── study_evidence.py       # Topic filter, diverse_evidence, curriculum_inventory
│   │   │   ├── request_flow.py         # Timeout budget, execute_retrieval + RRF fallback
│   │   │   └── debug_chunks.py         # Xuất/dọn JSONL debug chunks
│   │   ├── document_processing/
│   │   │   ├── document_parser.py      # PyMuPDF (PDF) & python-docx (DOCX)
│   │   │   ├── text_cleaner.py         # NFC, hyphen fix, header/footer removal, QA filter
│   │   │   ├── chunker.py              # Recursive splitter (512 chars, 100 overlap)
│   │   │   └── metadata.py             # DocumentChunk builder (SHA-1 chunk_id)
│   │   ├── retrieval/
│   │   │   ├── config.py               # RetrievalConfig dataclass (YAML/env)
│   │   │   ├── embeddings.py           # SentenceTransformer loader & batching
│   │   │   ├── vector_store.py         # Qdrant local/memory/server + scope_filter + model check
│   │   │   ├── vector_search.py        # Dense search
│   │   │   ├── keyword_search.py       # BM25Okapi + PyVi Vietnamese tokenization
│   │   │   ├── hybrid_search.py        # RetrievalEngine + BM25 scope cache + RRF + Rerank
│   │   │   ├── reranker.py             # CrossEncoder BGE reranker
│   │   │   └── indexing.py             # Upsert/delete Qdrant + scope_mutation_lock
│   │   ├── generation/
│   │   │   ├── llm_client.py           # Groq OpenAI-compatible client, retries & error classify
│   │   │   ├── rag_engine.py           # Grounded Chat + extractive fallback + strict JSON helper
│   │   │   ├── quiz_generator.py       # Quiz 3-pass generation & independent verification
│   │   │   ├── revision_generator.py   # Study Roadmap generation & verification
│   │   │   ├── study_planner.py        # Prerequisite graph & topological ordering
│   │   │   ├── study_output.py         # JSON recovery, Pydantic check & supports_quote
│   │   │   ├── citations.py            # Citation mapping & prompt evidence formatting
│   │   │   ├── abstention.py           # Score thresholds & abstention messages
│   │   │   └── prompts/dsa_prompts.py  # System & user prompts
│   │   └── safety/
│   │       ├── guardrail.py            # [RỖNG] Chưa triển khai logic D2
│   │       └── policies.py             # [SCAFFOLD] Chưa triển khai chính sách D2
│   ├── .env.example
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── app.py                          # Entrypoint Streamlit, quản lý phiên & điều hướng
│   ├── api_client.py                   # HTTP client gọi FastAPI kèm Bearer token
│   ├── screens/
│   │   ├── chat_ui.py
│   │   ├── upload_ui.py
│   │   ├── quiz_ui.py
│   │   └── revision_ui.py
│   ├── components/                     # Chỉ có README (chưa tách component riêng)
│   ├── .streamlit/config.toml
│   ├── requirements.txt
│   └── Dockerfile
├── configs/
│   ├── retrieval.mvp.yaml              # YAML cấu hình Retrieval mặc định cho MVP
│   ├── retrieval.example.yaml          # YAML mẫu CPU-only
│   └── generation.example.yaml         # YAML mẫu tham khảo cho Generation
├── data/
│   ├── corpus/
│   │   ├── run_pipeline.py             # Script batch B1 cho toàn bộ dataset_raw
│   │   ├── dataset_raw/                # 54 tài liệu gốc (PDF & DOCX Anh–Việt)
│   │   └── dataset_clean/              # chunks_all.jsonl (5,941 chunks) & pipeline_report.json
│   └── runtime/                        # Dữ liệu phiên, uploads, Qdrant local (gitignored)
├── evaluation/
│   ├── retrieval_results.py            # Schema validation & xuất kết quả benchmark
│   ├── metrics/
│   │   ├── retrieval_metrics.py        # [ĐÃ CODE] P@K, R@K, MRR@K, nDCG@K
│   │   ├── answer_metrics.py           # [CHƯA CODE] Placeholder
│   │   └── safety_metrics.py           # [CHƯA CODE] Placeholder
│   ├── scripts/
│   │   ├── run_benchmark.py            # [ĐÃ CODE] Runner đo quality & warmed latency
│   │   ├── run_ablation.py             # [ĐÃ CODE] Wrapper gọi run_benchmark --methods
│   │   ├── plot_retrieval_metrics.py   # [ĐÃ CODE] Vẽ biểu đồ & xuất CSV summary
│   │   ├── export_annotation_candidates.py # [ĐÃ CODE] Xuất XLSX ứng viên gán nhãn
│   │   └── run_redteam.py              # [RỖNG] Chưa triển khai
│   ├── datasets/                       # [CHỜ DỮ LIỆU] Chưa có ground truth / redteam JSONL
│   ├── results/                        # [CHỜ CHẠY] Chưa có số liệu benchmark (gitignored)
│   └── reports/                        # [CHỜ SỐ LIỆU] Chưa có BENCHMARK_REPORT.md
├── tests/
│   ├── conftest.py
│   ├── smoke_backend_integration.py
│   ├── smoke_reranker.py
│   ├── smoke_groq.py
│   ├── unit/                           # 12 file test (130 hàm test_*)
│   ├── integration/                    # 9 file test (34 hàm test_*)
│   └── fixtures/                       # Chỉ có README
├── docs/                               # Tài liệu thiết kế, kế hoạch, báo cáo & logbook
├── docker-compose.yml                  # 3 services: qdrant, backend, frontend
├── requirements.txt                    # Dependencies tổng để chạy local
├── generate_docs_pdf.py                # Script xuất 2 PDF mốc Tuần 5
├── BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md   # Báo cáo mốc Tuần 5 (B1 pipeline)
└── README.md
```

## Tổng hợp trạng thái các phân hệ chưa hoàn thiện

1. **Safety & Guardrail (D2):** `backend/app/safety/guardrail.py`, `policies.py`, `evaluation/metrics/safety_metrics.py`, `evaluation/scripts/run_redteam.py` và `evaluation/datasets/redteam.jsonl` chưa được triển khai.
2. **Evaluation thực nghiệm (D1):** Bộ công cụ đo Retrieval đã hoàn chỉnh nhưng chưa có Ground Truth thật trong `evaluation/datasets/`, chưa có `answer_metrics.py`, và chưa có kết quả chạy thực tế trong `evaluation/results/` & `evaluation/reports/`.
3. **Orchestration Clarification:** `intent_router.py` và `request_flow.py` chưa có luồng hỏi lại làm rõ khi truy vấn quá mơ hồ.
