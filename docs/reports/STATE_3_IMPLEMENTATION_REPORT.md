# STATE 3 — BÁO CÁO TRIỂN KHAI (IMPLEMENTATION REPORT)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`
**Trạng thái tổng thể:** **`OFFLINE INTEGRATION COMPLETE — PENDING LIVE ACCEPTANCE & HUMAN QA`**

---

## 1. Tổng quan triển khai State 3 (S3.0–S3.6 & Đóng 6 Gap Tích hợp S3-G01–S3-G06)

Toàn bộ các hạng mục tối ưu hóa RAG và hệ thống học tập DSA đã được triển khai, tích hợp đầy đủ vào đường dẫn runtime (Backend + Frontend tối thiểu) và kiểm chứng offline không gửi live Groq calls:

| Hạng mục / Gap | Các tệp đã tạo / chỉnh sửa | Tóm tắt kỹ thuật |
|---|---|---|
| **S3.1 & S3-G01** — Core RAG Chunking & Upload Integration | `backend/app/document_processing/chunker.py`, `backend/app/core/config.py`, `backend/app/orchestration/ingestion_flow.py` | Bổ sung `chunk_text_token_aware()` có hỗ trợ tokenizer thực tế của mô hình embedding (`add_special_tokens=True`) và tích hợp cờ cấu hình `CHUNKING_STRATEGY` (`recursive` mặc định / `token_aware` tùy chọn), `CHUNK_MAX_TOKENS=112`, `CHUNK_OVERLAP_TOKENS=20` trong `ingestion_flow.py`. Đã thực hiện tái lập chỉ mục cô lập toàn bộ 54 tài liệu (`9,763` chunk) tại `.local-qa/state3/qdrant_token_aware_112_20/` mà không ghi đè chỉ mục đóng băng. |
| **S3.2 & S3-G02** — Conversational Query Rewriting & Token-Budget Context Packing | `backend/app/orchestration/query_rewriter.py`, `backend/app/orchestration/chat_retrieval.py`, `backend/app/generation/rag_engine.py`, `backend/app/schemas/contracts.py` | Bổ sung `resolve_conversational_query()` xử lý câu hỏi nối tiếp đa lượt (bounded history) và lọc chủ đề theo ngữ nghĩa; nâng cấp `chat_retrieval.py::_pack()` với kiểm tra ngân sách token (`max_context_tokens`) và loại bỏ trùng lặp gần đúng (`_near_duplicate()`, ngưỡng overlap `>=0.80`), nối trực tiếp vào `rag_engine.py::build_chat_response()`. |
| **S3.3 & S3-G04** — Shared Concept Inventory, Concept-Specific Evidence & Cache Invalidation | `backend/app/orchestration/concept_inventory.py`, `backend/app/api/routes/study_topics.py`, `backend/app/api/routes/upload.py`, `backend/app/api/routes/documents.py`, `backend/app/orchestration/study_sessions.py` | Triển khai endpoint `POST /api/study-topics` (`0` LLM call mặc định). Nâng cấp `_is_concept_substantively_supported()` để phân loại `supported` vs `mentioned_only` riêng cho **từng khái niệm** thay vì gán chung theo chunk; nâng cấp `_compute_fingerprint()` băm cả nội dung văn bản (`sha256(text)`) và `upload_revision`; gắn `invalidate_concept_cache()` vào `upload.py`, `documents.py`, và `study_sessions.py`. |
| **S3.4 & S3-G03** — Runtime Quiz Pipeline Integration & Deterministic Solvers | `backend/app/generation/quiz_blueprint.py`, `backend/app/generation/quiz_solvers.py`, `backend/app/generation/quiz_generator.py`, `backend/app/orchestration/request_flow.py`, `backend/app/api/routes/quiz.py` | Nối `build_study_topics()` -> `resolve_quiz_concepts()` -> `quiz.py` -> `generate_quiz(concept_names=...)`. Thay thế chọn nguồn round-robin bằng `_select_evidence_labels()` có nhận thức bằng chứng; gắn `_verify_deterministic_candidates()` (5 pure-Python DSA solvers, không dùng `eval`/`exec`) vào `_verified_questions()` để bỏ qua gọi LLM Answer Check thừa trong khi vẫn chạy 100% Explanation Review; bổ sung cắt gọn trích đoạn an toàn theo từng bước (`_cited_passages(max_chars=..., required_quotes=...)`) bảo toàn nguyên văn quote đã xác minh. |
| **S3-G05** — Minimal Functional Frontend Integration | `frontend/api_client.py`, `frontend/screens/chat_ui.py`, `frontend/screens/revision_ui.py` | Bổ sung `build_bounded_history()` (tối đa 6 tin nhắn gần nhất, loại bỏ lỗi, giới hạn 500 ký tự/tin) và tự động reset lịch sử chat khi chuyển `workspace_id`/`corpus_id`. Thêm `get_study_topics()` và giao diện tab `Chủ đề học tập (Study Topics)` song song với tab `Lộ trình ôn tập (Legacy Roadmap)` trong `revision_ui.py`, bảo toàn 100% tương thích ngược. |
| **S3.5 & S3-G06** — RAGChecker Diagnostics, Telemetry & Held-Out Set | `evaluation/diagnostics/ragchecker_adapter.py`, `backend/app/core/telemetry.py`, `.local-qa/state3/heldout_eval_set.jsonl` | Tích hợp telemetry đo `deterministic_verified`, `study_topics_llm_calls`, `study_topics_cache_hit`, bộ chẩn đoán lỗi 6 nhóm `RAGChecker` offline, và bộ đánh giá độc lập held-out 12 câu hỏi chưa từng dùng để tinh chỉnh. |

---

## 2. Xác minh Hồi quy & Độ ổn định (Offline)

- **Toàn bộ bộ kiểm thử `pytest tests`:** **`545 passed, 0 failed`** (`+10` bài test tích hợp mới trong [test_state3_integration_gaps.py](file:///D:/DSA-State2-Review/tests/unit/test_state3_integration_gaps.py), `+15` bài test S3 ban đầu).
- **Live runner safety tests:** **`16/16 passed`** (`test_independent_runner_audit.py` + `test_cumulative_budget.py`).
- **Windows reliability check (`10x` liên tiếp):** **`10/10 PASS`**.
- **Môi trường & định dạng:** `pip check` sạch (`No broken requirements found`), `git diff --check` sạch.
- **Bảo toàn chỉ mục & nhánh đóng băng:** `.local-qa/round3/qdrant_eval_reconstructed/` (`19,756` points) không bị thay đổi; nhánh `fix/state-2-live-resolution` giữ nguyên tại `13377120f7fe059acd267fc7e89d14d2c937c243`; nhánh `main` giữ nguyên tại `ee1cb58f8ff75ae0342a391d791b51001881e8f7`.
