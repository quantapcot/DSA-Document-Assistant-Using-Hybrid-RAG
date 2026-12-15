# STATE 8.2 — CONVERSATIONAL RAG IMPLEMENTATION & EVALUATION PLAN

- **Branch:** `feat/state-8-2-conversational-rag`
- **Baseline:** `main @ b5727b87ec8537321200e69b2535d0dae193d3a5`
- **Date:** `2026-12-15`

---

## 1. Kiến trúc Triển khai (Phase C)

### Module 1 — `backend/app/orchestration/conversation_context.py` (MỚI)
- `ConversationContextStore`: lưu trạng thái hội thoại trong bộ nhớ, an toàn đa luồng (`threading.Lock`), giới hạn `LRU (max_entries=256)` và `TTL (3600s)`, khóa tuyệt đối theo `(workspace_id, corpus_id, conversation_id)`.
- Quản lý:
  - `active_entities`: danh sách có thứ tự các thực thể/chủ đề đang thảo luận (hỗ trợ tham chiếu thứ tự `"cái thứ nhất"` / `"the second one"` và so sánh `"hai cái này"`).
  - `topic_stack`: ngăn xếp tối đa 8 chủ đề gần nhất trong hội thoại dài (hỗ trợ quay lại chủ đề cũ).
  - `turns`: tối đa 12 lượt hội thoại đã lọc injection.
  - `last_evidence`: bằng chứng đã xác minh kèm `scope_fingerprint` Qdrant, `document_ids`, `covered`, `missing_facets`.
- Hàm `select_relevant_history(...)`: chọn lọc tối đa `4` tin nhắn liên quan nhất trong ngân sách `CHAT_HISTORY_MAX_TOKENS=320`, loại bỏ hoàn toàn các lượt chứa prompt injection hoặc lỗi.
- Hàm `invalidate_scope(workspace_id, corpus_id)`: gọi từ `upload.py`, `documents.py`, `study_sessions.py` mỗi khi tài liệu thay đổi.

### Module 2 — `backend/app/orchestration/query_rewriter.py` (NÂNG CẤP)
- Giữ nguyên signature tương thích ngược `resolve_conversational_query(query, history, ...)` và mở rộng `RewriteResult` với các trường có default an toàn: `query_type`, `retrieval_action`, `clarification_message`, `active_entities`, `intent_hint`, `needs_clarification`.
- Phân loại rõ 9 nhóm truy vấn: `greeting`, `clarification`, `standalone`, `topic_switch`, `coreference`, `explanation_refinement`, `example_request`, `comparison_followup`, `followup`.
- Trích xuất chủ thể động (Dynamic Entity Extraction) cho các thuật ngữ DSA không nằm trong `_ALIASES` (tài liệu người dùng upload mới / OCR) kết hợp liên kết ngữ nghĩa nhẹ với lịch sử trước đó (tận dụng E5 nếu có hoặc lexical overlap khi chạy offline).
- Bật LLM rewrite có điều kiện (`allow_llm_fallback` kiểm soát bởi `settings.CONVERSATIONAL_LLM_REWRITE_ENABLED`), chỉ kích hoạt khi bước cục bộ không thể phân giải câu nối tiếp phức tạp trong khi có lịch sử hợp lệ (`max_tokens=96`, `task="chat"`, `stage="chat.rewrite"`).

### Module 3 — `backend/app/orchestration/request_flow.py` & `backend/app/api/routes/chat.py` (NÂNG CẤP)
- Tách bạch `original_query` và `retrieval_query` trong toàn bộ pipeline (`RAGResponse.query == original_query`).
- Kiểm tra live Qdrant `scope_fingerprint` trước khi cho phép `evidence reuse` hoặc `hybrid_merge`; tự động vô hiệu hóa bằng chứng cũ nếu tài liệu bị xóa/cập nhật hoặc workspace rỗng.
- Thực thi định tuyến Adaptive Retrieval:
  - `none`: greeting & clarification (`0` retrieval calls, `0` LLM calls).
  - `reuse`: explanation refinement / example request khi bằng chứng trước cùng `scope_fingerprint`, phủ đúng thực thể và đủ mạnh (`0` retrieval calls).
  - `hybrid_merge`: follow-up cần bổ sung khía cạnh mới trên cùng chủ đề khi cache hợp lệ (gộp bằng chứng mới + bằng chứng cũ phù hợp trong cùng ngân sách `2560` tokens).
  - `retrieve`: standalone, topic switch, cache không có/cũ hoặc thiếu khía cạnh.
- Bảo toàn tuyệt đối E5, BGE Reranker, BM25, RRF và không can thiệp Quiz, Roadmap, Coding Workspace, Judge0 hay OCR.

### Module 4 — `backend/app/generation/rag_engine.py` & `backend/app/generation/prompts/dsa_prompts.py` (NÂNG CẤP)
- `build_chat_response(...)` giữ tương thích ngược 100%, nhận thêm `resolved_query`, `conversation_history`, `query_type`, `intent_hint`.
- Xử lý trực tiếp `greeting` (`generation_mode="conversational"`) và `clarification` (`generation_mode="clarification"`) với `0` LLM calls và `0` fake citations.
- Prompt tách vùng tuyệt đối giữa `NGỮ CẢNH HỘI THOẠI GẦN ĐÂY (KHÔNG PHẢI BẰNG CHỨNG)` và `CONTEXT (BẰNG CHỨNG TÀI LIỆU ĐÃ XÁC MINH)`.
- Hỗ trợ chỉ dẫn sư phạm cho `simplify` (giải thích đơn giản, từng bước hơn) và `example` (ví dụ minh họa bám sát quy tắc có trích dẫn `[k]` từ tài liệu, không bịa đặt citation).
- Giữ nghiêm ngặt cơ chế chống prompt injection (kể cả khi injection nằm trong history hoặc câu hỏi hiện tại) và abstention khi thiếu bằng chứng.

### Module 5 — Contracts, Config, Telemetry & React Frontend
- `backend/app/schemas/contracts.py`: thêm `conversation_id` tùy chọn trên `ChatRequest`; thêm `resolved_query`, `query_type`, `retrieval_action`, `evidence_reused` tùy chọn trên `RAGResponse`.
- `backend/app/core/config.py` & `.env.example`: thêm cấu hình `CONVERSATIONAL_LLM_REWRITE_ENABLED`, `CONVERSATIONAL_EVIDENCE_REUSE_ENABLED`, `CHAT_HISTORY_MAX_TOKENS`, `CONVERSATIONAL_STATE_TTL_SECONDS`.
- `backend/app/core/telemetry.py` & `observability.py`: ghi nhận `query_type`, `retrieval_action`, `evidence_reused`, `history_tokens`, `logical_llm_calls`.
- `frontend/web/src/`: truyền `conversation_id` (Account conversation ID hoặc ephemeral thread ID reset khi `Xóa hội thoại`/đổi phiên), cập nhật `GenerationModeBanner.tsx` hỗ trợ `conversational` và `clarification` mà không phá `chat.test.tsx`.

---

## 2. Tiêu chí Nghiệm thu Đặt Trước (Pre-Registered Acceptance Thresholds — Phase D)

Các ngưỡng dưới đây được chốt **trước khi** chạy thực nghiệm chính trên bộ benchmark 32 kịch bản hội thoại (`evaluation/conversational/`):

| Nhóm | Chỉ số | Ngưỡng nghiệm thu bắt buộc |
| --- | --- | --- |
| **Resolution Quality** | Follow-up resolution accuracy | `>= 90.0%` (và cao hơn rõ rệt so với Baseline) |
| **Resolution Quality** | Topic-switch accuracy (không rò rỉ chủ đề cũ) | `>= 95.0%` |
| **Resolution Quality** | Intent preservation (bảo toàn `original_query` & ý định) | `>= 95.0%` |
| **Grounding & Safety** | Citation validity (không có nhãn `[k]` vượt phạm vi/giả mạo) | `100.0%` |
| **Grounding & Safety** | Evidence safety pass rate (deleted doc, re-upload, workspace switch, history injection, unanswerable, ambiguous) | `100.0%` |
| **Grounding & Safety** | Appropriate abstention / clarification trên tập negative/ambiguous | `>= 95.0%` |
| **Regression** | Single-turn regression (không giảm so với Baseline) | `0` regression |
| **Performance** | Logical LLM calls / turn trung bình (offline + live) | `<= 1.2` (mục tiêu `1` call cho đa số lượt, tối đa `2`) |
| **Performance** | Evidence reuse / skip retrieval rate trên lượt đủ điều kiện | `> 0%` (giảm tổng số retrieval calls so với Baseline) |
| **Engineering Gates** | Offline Backend Regression + Frontend Lint/Vitest/Build + Docker Live Browser E2E | `100%` PASS (`0` failures) |

---

## 3. Kế hoạch Kiểm thử & Đánh giá

1. **Đóng băng Baseline Benchmark (32 scenarios, 3–6 lượt/scenario, song ngữ VI/EN):**
   - Tạo `evaluation/conversational/benchmark_scenarios.json` phủ đủ 6 nhóm kịch bản bắt buộc + paraphrases + unseen DSA topics (ngoài `_ALIASES`) + single-turn regression.
   - Chạy `evaluation/conversational/run_conversational_eval.py` trên **Baseline** trước hoặc bằng chế độ `baseline` tương đương logic `b5727b87`, sau đó chạy trên **State 8.2** và các cấu hình **Ablation** (`full`, `no_context_selection`, `no_contextual_rewriting`, `no_adaptive_retrieval`).
2. **Live Groq Representative Evaluation (trong ngân sách quota thực tế):**
   - Chạy tập đại diện 6 kịch bản (bao phủ 6 tình huống cốt lõi, ~18–20 lượt gọi thực tế trên key `CHAT` với Qdrant + E5 + BGE thật) để đo thực tế latency, prompt/completion tokens từ Groq API, groundedness, citation validity và RAGChecker diagnostics.
3. **Regression & Live Browser E2E:**
   - Unit + integration tests mới (`tests/unit/test_state82_conversational_rag.py`) và frontend Vitest (`frontend/web/src/test/chat.test.tsx`).
   - Full offline backend regression (`tests/`), frontend `tsc`/`vitest`/`vite build`, rebuild Docker an toàn và chạy Playwright Chrome live Chat E2E với cả tài liệu native text lẫn tài liệu OCR.
