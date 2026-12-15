# STATE 8.2 — CONVERSATIONAL RAG EVALUATION & HANDOVER REPORT

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-2-conversational-rag`
- **Base Commit (`main`):** `b5727b87ec8537321200e69b2535d0dae193d3a5` (State 8.1 OCR Integration — CI `49545857985`: **SUCCESS**)
- **Date:** `2026-12-15`
- **Human Verification:** `human_verified = false` *(chưa nghiệm thu thủ công bởi người đánh giá độc lập; toàn bộ chỉ số bên dưới là kết quả tự động + thực nghiệm live trên máy local)*
- **Status:** `IMPLEMENTED & VERIFIED ON LOCAL BRANCH (PENDING USER REVIEW — NOT MERGED / NOT PUSHED)`

---

## 1. Tóm tắt Kiến trúc Đã Chọn & Lý do Lựa chọn

Dựa trên phân tích mã nguồn ([`STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md`](STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md)) và đối chiếu nghiên cứu ([`STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md`](STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md)), State 8.2 triển khai **Hướng 3 — Hybrid Contextual Resolution + Selective History + Adaptive Retrieval**, kết hợp:

1. **Conversation Context Manager (`backend/app/orchestration/conversation_context.py`):**
   - Lưu trạng thái hội thoại theo khóa cô lập tuyệt đối `(workspace_id, corpus_id, conversation_id)` với bộ nhớ giới hạn (`LRU=256`, `TTL=3600s`, thread-safe).
   - Theo dõi `active_entities` (giữ nguyên thứ tự để phân giải `"cái thứ nhất"` / `"cái thứ hai"`), `topic_stack` (hội thoại dài quay lại chủ đề cũ), `turns` đã lọc prompt injection và `last_evidence` gắn `scope_fingerprint` của Qdrant.
   - `select_relevant_history()` chọn lọc tối đa `4` lượt liên quan nhất trong ngân sách riêng `CHAT_HISTORY_MAX_TOKENS=320`, tách biệt với ngân sách bằng chứng `2560` tokens.
2. **3-Tier Hybrid Context-Aware Query Resolution (`backend/app/orchestration/query_rewriter.py`):**
   - **Tier 1 (0 LLM calls):** Phân loại 9 hành vi hội thoại (`greeting`, `clarification`, `standalone`, `topic_switch`, `coreference`, `explanation_refinement`, `example_request`, `comparison_followup`, `followup`), xử lý đại từ, số thứ tự, so sánh hai đối tượng, yêu cầu giải thích đơn giản/ví dụ và trích xuất chủ thể động cho các khái niệm DSA ngoài bảng `_ALIASES` (như *Bloom Filter*, *Timsort*).
   - **Tier 2 (0 LLM calls):** Liên kết lại chủ đề cũ trong `topic_stack` cho hội thoại dài.
   - **Tier 3 (tối đa 1 LLM call có điều kiện):** Chỉ kích hoạt `stage="chat.rewrite"` (`max_tokens=96`, key `CHAT` riêng, đi qua `provider_budget`) khi Tier 1 & 2 không thể phân giải một follow-up mơ hồ trong khi có lịch sử hợp lệ.
   - **Tách bạch tuyệt đối `original_query` và `retrieval_query`** (sửa lỗi ghi đè `plan.query` ở baseline `b5727b87`).
3. **Adaptive Retrieval & Scope-Safe Evidence Reuse (`backend/app/orchestration/request_flow.py`, `chat_retrieval.py`):**
   - Định tuyến động: `none` (`greeting`/`clarification`), `reuse` (`explanation_refinement`/`example_request` khi cùng `scope_fingerprint`, đủ bằng chứng và khớp thực thể), `hybrid_merge`, `retrieve`.
   - Vô hiệu hóa tự động bằng cả hook tường minh tại `upload.py`, `documents.py`, `study_sessions.py` lẫn kiểm tra live Qdrant `scope_fingerprint` trước mọi lần tái sử dụng.
   - Giữ nguyên 100% E5 (`intfloat/multilingual-e5-small`), BGE Reranker (`BAAI/bge-reranker-v2-m3`), BM25 PyVi, RRF `k=60`, OCR State 8.1, Quiz, Roadmap, Coding Workspace và Judge0.
4. **Context-Aware Grounded Generation (`backend/app/generation/rag_engine.py`, `prompts/dsa_prompts.py`) & React Frontend:**
   - Prompt phân vùng rõ `NGỮ CẢNH HỘI THOẠI GẦN ĐÂY (KHÔNG PHẢI BẰNG CHỨNG)` với `CONTEXT (NGUỒN DUY NHẤT ĐỂ TRÍCH DẪN [k])`.
   - Hỗ trợ chỉ dẫn sư phạm cho `simplify` và `example` nhưng cấm tuyệt đối giả mạo citation hoặc tin phát biểu trong history.
   - Frontend (`StudyWorkspaceStore.tsx`, `client.ts`, `ChatPage.tsx`, `GenerationModeBanner.tsx`) gửi `conversation_id` (reset khi bấm `Xóa hội thoại`/đổi phiên) và hiển thị rõ trạng thái `Trao đổi hội thoại`, `Cần làm rõ câu hỏi`, `Tái sử dụng bằng chứng`.

---

## 2. Kết quả Benchmark Offline (32 Kịch bản / 112 Lượt — Song ngữ VI/EN)

Bộ benchmark cố định tại [`evaluation/conversational/benchmark_scenarios.json`](../../../evaluation/conversational/benchmark_scenarios.json) chạy qua [`evaluation/conversational/run_conversational_eval.py`](../../../evaluation/conversational/run_conversational_eval.py) trên cùng corpus Qdrant in-memory, cùng bộ Retrieval Hybrid + Reranker proxy và cùng 112 lượt hội thoại.

> **Ghi chú minh bạch về Baseline vs. State 8.2:**
> - `Baseline (b5727b87 gốc)` được chạy trực tiếp trên mã nguồn chưa chỉnh sửa trước Phase C (`results_baseline.json`).
> - Các cấu hình `State 8.2` và 3 cấu hình `Ablation` chạy trên cùng runner sau khi sửa lỗi cắt chuỗi `---` trong mock LLM offline và kiểm tra sparse citation theo `label` (chú thích đầy đủ ở mục 5).

### 2.1. So sánh Baseline, State 8.2 và Nghiên cứu Ablation

| Chỉ số | Ngưỡng đặt trước | Baseline (`b5727b87`) | State 8.2 (Full) | Ablation: No Context Selection | Ablation: No Contextual Rewriting | Ablation: No Adaptive Retrieval |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| **Follow-up resolution accuracy** | `>= 90.0%` | `54.00%` | **`100.00%`** | `100.00%` | `8.00%` | `98.00%` |
| **Topic-switch accuracy** | `>= 95.0%` | `63.64%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Intent preservation (`query == original`)** | `>= 95.0%` | `65.18%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Evidence hit rate (cited expected doc)** | — | `67.35%` | **`98.98%`** | `98.98%` | `52.04%` | `97.96%` |
| **Citation validity (sparse-aware)** | `100.0%` | `98.21%`* | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Appropriate abstention / clarification** | `>= 95.0%` | `80.00%` | **`100.00%`** | `100.00%` | `80.00%` | `100.00%` |
| **Evidence safety pass rate (16 turns)** | `100.0%` | `68.75%` | `93.75%`** | `93.75%` | `75.00%` | `93.75%` |
| **Single-turn regression pass rate** | `100.0%` | `100.00%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Overall turn pass rate (112 turns)** | — | `58.93%` | **`98.21%`** | `98.21%` | `50.89%` | `97.32%` |
| **Avg / P95 offline latency (ms)** | — | `32.9 / 61.9` | `35.5 / 69.4` | `33.2 / 63.4` | `35.3 / 70.3` | `33.8 / 64.7` |
| **Avg prompt tokens / turn (estimated)** | — | `1,215.7` | **`1,739.2`** | `1,812.7` | `896.4` | `1,714.5` |
| **Total tokens / conversation (avg)** | — | `4,627.7` | `7,121.5` | `7,378.6` | `3,725.7` | `7,015.2` |
| **Avg / Max logical LLM calls / turn** | `<= 1.2 / <= 2` | `0.732 / 1` | **`0.875 / 1`** | `0.875 / 1` | `0.491 / 1` | `0.866 / 1` |
| **Total retrieval calls (112 turns)** | Giảm vs Baseline | `143` (`1.277/turn`) | **`116`** (`1.036/turn`, **`-18.9%`**) | `116` | `130` | `128` |
| **Evidence reuse turns (%)** | `> 0%` | `0` (`0.00%`) | **`12`** (**`10.71%`**) | `12` (`10.71%`) | `0` (`0.00%`) | `0` (`0.00%`) |
| **Zero-retrieval turns (%)** | — | `4` (`3.57%`) | **`23`** (**`20.54%`**) | `23` (`20.54%`) | `9` (`8.04%`) | `11` (`9.82%`) |

*\* `Baseline` 98.21% gồm 1 trường hợp nhãn sparse `[2]` hợp lệ bị đếm sai trước khi cập nhật validator sparse-aware.*
*\*\* `Evidence safety pass rate = 93.75%` (15/16 turns): toàn bộ kịch bản xóa tài liệu (`S01`), re-upload cập nhật `AVL-NEW-999` (`S02` T2–T3), đổi workspace (`S03`), chặn prompt injection (`S04`) và làm rõ câu mơ hồ (`S05`) đều **PASS 100%**. Lượt duy nhất không đạt `substr_ok` là `S02` T1 (`Cây AVL là gì?` trước khi re-upload) do chuỗi `AVL-OLD-111` nằm ở ký tự thứ 465 trong đoạn gốc, vượt giới hạn cắt 420 ký tự của mock LLM offline (vẫn trích dẫn đúng `01_avl_tree.pdf`). Không chỉnh sửa dữ liệu benchmark sau khi thấy kết quả.*

### 2.2. Đóng góp của từng Thành phần qua Ablation
- **Contextual Rewriting (`state82` vs `no_contextual_rewriting`):** Nâng Follow-up resolution accuracy từ `8.00%` lên **`100.00%`** (`+92.0 pp`) và Evidence hit rate từ `52.04%` lên **`98.98%`** (`+46.94 pp`).
- **Selective Context Selection (`state82` vs `no_context_selection`):** Giảm trung bình `73.5` prompt tokens/lượt (`8,226` tokens trên 32 hội thoại, tương đương `-257.1` tokens/hội thoại) trong khi giữ nguyên `100%` độ chính xác follow-up và `100%` citation validity.
- **Adaptive Retrieval & Evidence Reuse (`state82` vs `no_adaptive_retrieval`):** Giảm từ `128` xuống `116` retrieval calls (`-9.4%` so với không adaptive, **`-18.9%`** so với Baseline `143`), tăng tỷ lệ lượt không cần truy xuất từ `9.82%` lên **`20.54%`**, đồng thời tăng follow-up accuracy (`98.00% -> 100.00%`) nhờ tránh nhiễu re-ranking trên các câu yêu cầu diễn đạt lại ngắn.
- **Trade-off Token vs. Grounding:** So với Baseline (vốn bỏ qua history và trả `abstained` ở 41% lượt nên không gọi LLM), State 8.2 trả lời thành công `98.21%` lượt và bổ sung tối đa `<= 320` history tokens, làm `avg_prompt_tokens` tăng từ `1,215.7` lên `1,739.2` (+43%) trong khi vẫn giữ `avg_logical_llm_calls = 0.875 <= 1.2` và `max_logical_llm_calls = 1`.

### 2.3. RAGChecker Diagnostic Note (Phân tách công thức gốc vs. heuristic proxy)
- Adapter [`evaluation/diagnostics/ragchecker_adapter.py`](../../../evaluation/diagnostics/ragchecker_adapter.py) chạy với `entailment_backend="lexical_entailment_proxy"` (không phải LLM NLI gốc của RAGChecker).
- Trên `state82`, chỉ số `faithfulness_lexical_proxy_avg = 0.6863` thấp hơn mức thực tế do câu trả lời mock dài tới 420 ký tự được so sánh với `Citation.snippet` bị cắt cứng ở `SNIPPET_MAX_CHARS = 250` ký tự. Đây là đặc thù của proxy dựa trên snippet bị cắt và được ghi rõ để tránh ngộ nhận với kết quả chấm bằng NLI trên toàn bộ chunk.

---

## 3. Kết quả Đánh giá Live Groq Đại diện (Docker Stack — E5 + BGE + EasyOCR + Groq `CHAT`)

Chạy trực tiếp qua [`evaluation/conversational/run_live_groq_eval.py`](../../../evaluation/conversational/run_live_groq_eval.py) trên phiên học ẩn danh cô lập tại `http://127.0.0.1:8080` (tài liệu native `dsa_core_notes.pdf` + tài liệu scan OCR `rbt_ocr_scan.pdf`), kết quả lưu tại [`evaluation/conversational/results_live_groq.json`](../../../evaluation/conversational/results_live_groq.json):

| Chỉ số Live Groq (6 kịch bản / 18 lượt) | Kết quả thực đo |
| --- | ---: |
| **Turn Pass Rate** | **`18 / 18` (`100.00%`)** |
| **Citation Validity** | **`100.00%`** |
| **Chế độ phản hồi** | `13` LLM, `1` Extractive fallback (giữ đúng citation khi format LLM chưa đạt), `1` Conversational (`11.0 ms`), `1` Clarification (`8.9 ms`), `2` Abstained (prompt injection `9.5 ms` + sau xóa tài liệu OCR `3,076 ms`) |
| **Evidence Reused Turns (`retrieval_calls=0`, `retrieval_ms=0.0`)** | **`3` lượt** (AVL example, Dijkstra simplify, OCR Red-Black Tree simplify) |
| **Rate-limit / Timeout Errors** | **`0`** (`provider_budget` tự điều tiết TPM mượt mà, không phát sinh HTTP 429) |
| **Reported Groq Tokens / lượt LLM (từ telemetry `dsa_backend`)** | Prompt: `822 – 1,615` tokens (`history_tokens`: `0 – 312 <= 320`); Completion: `104 – 670` tokens; Total: `926 – 2,285` tokens/lượt |
| **Latency (không chờ TPM / có chờ TPM do chạy liên tiếp 18 lượt)** | Lượt đơn thường: `2.0s – 8.2s` (reuse OCR chỉ `2.04s`, greeting `11 ms`, clarification `8.9 ms`); Avg toàn chuỗi 18 lượt liên tiếp: `15,152 ms`, P95: `59,598 ms` (do 3 lượt đợi rolling window TPM 60s) |

---

## 4. Kiểm thử Regression, Docker & Live Browser Chrome E2E

| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
| --- | --- | --- | :---: |
| State 8.2 + Coreference + OCR Unit/Integration (`45` tests) | Conda `dsa-rag` (`Python 3.11.18`) | **`45 passed in 8.87s`** (`7/7` State 8.2, `4/4` S3.2, `17/17` coref, `17/17` OCR) | **PASS** |
| Full Offline Backend Regression (`tests/`, cô lập `.env` + direct `.env` test) | Conda `dsa-rag` | **`914 passed, 91 skipped`** (`156.71s`) + **`1 passed`** = **`915/915` PASS, 0 regression** | **PASS** |
| Frontend `tsc` + Vitest + Vite Production Build | Node `v26.15.0` | `tsc` exit `0`, Vitest **`12 files / 83 passed`** (có test `conversation_id`, `conversational`, `clarification`, `Tái sử dụng bằng chứng`), `vite build` exit `0` (`11.50s`) | **PASS** |
| Dependency Check (`pip check`) | Host `dsa-rag` & Container `dsa_backend` | `No broken requirements found.` | **PASS** |
| Docker Safe Rebuild (`docker compose up -d --build`) & Qdrant Preservation | Docker local (`http://127.0.0.1:8080`) | Build sạch (`44s`), `/ready` HTTP `200`, `dsa_chunks_v1` bảo toàn nguyên vẹn `6,352` points | **PASS** |
| Live Browser Chrome Chat E2E (Playwright trên `http://127.0.0.1:8080`) | Phiên ẩn danh cô lập | Upload native PDF (`native_hashtable.pdf`) + OCR PDF (`vi_scan_avl.pdf`) PASS; Greeting (`Trao đổi hội thoại`), Clarification (`Cần làm rõ câu hỏi`), OCR Turn 1 (`vi_scan_avl.pdf`), OCR Follow-up Reuse (`Tái sử dụng bằng chứng`), Topic Switch sang `native_hashtable.pdf`, Coreference `native_hashtable.pdf`, Cleanup & `0` page errors: **ALL PASS** | **PASS** |
| Human Expert Qualitative Evaluation (`human_verified`) | Chưa có người đánh giá độc lập | Giữ `human_verified = false` | **NOT RUN** |

---

## 5. Danh sách File Thay Đổi & Tạo Mới

### Backend
- [`backend/app/orchestration/conversation_context.py`](../../../backend/app/orchestration/conversation_context.py) *(tạo mới — ConversationContextStore, selective history, injection filter)*
- [`backend/app/orchestration/query_rewriter.py`](../../../backend/app/orchestration/query_rewriter.py) *(nâng cấp 3-tier hybrid resolution, ordinals, comparison, dynamic entities, greeting/clarification)*
- [`backend/app/orchestration/request_flow.py`](../../../backend/app/orchestration/request_flow.py) *(Adaptive Retrieval, scope_fingerprint check, evidence reuse/merge, bảo toàn original_query)*
- [`backend/app/orchestration/chat_retrieval.py`](../../../backend/app/orchestration/chat_retrieval.py) *(thêm `conversational_context` và `merge_cached_and_fresh_evidence`)*
- [`backend/app/api/routes/chat.py`](../../../backend/app/api/routes/chat.py) *(truyền đầy đủ ngữ cảnh sang generation & ghi nhận trạng thái lượt)*
- [`backend/app/api/routes/upload.py`](../../../backend/app/api/routes/upload.py), [`backend/app/api/routes/documents.py`](../../../backend/app/api/routes/documents.py), [`backend/app/orchestration/study_sessions.py`](../../../backend/app/orchestration/study_sessions.py) *(hook vô hiệu hóa cache hội thoại theo scope)*
- [`backend/app/generation/rag_engine.py`](../../../backend/app/generation/rag_engine.py), [`backend/app/generation/prompts/dsa_prompts.py`](../../../backend/app/generation/prompts/dsa_prompts.py), [`backend/app/generation/llm_client.py`](../../../backend/app/generation/llm_client.py) *(Context-aware Generation, tách vùng history vs evidence, `logical_llm_calls`)*
- [`backend/app/schemas/contracts.py`](../../../backend/app/schemas/contracts.py), [`backend/app/core/config.py`](../../../backend/app/core/config.py), [`backend/app/core/telemetry.py`](../../../backend/app/core/telemetry.py), [`backend/app/api/middleware/observability.py`](../../../backend/app/api/middleware/observability.py), [`.env.example`](../../../.env.example)

### React Frontend
- [`frontend/web/src/types/api.ts`](../../../frontend/web/src/types/api.ts)
- [`frontend/web/src/session/StudyWorkspaceStore.tsx`](../../../frontend/web/src/session/StudyWorkspaceStore.tsx)
- [`frontend/web/src/api/client.ts`](../../../frontend/web/src/api/client.ts)
- [`frontend/web/src/pages/ChatPage.tsx`](../../../frontend/web/src/pages/ChatPage.tsx)
- [`frontend/web/src/components/shared/GenerationModeBanner.tsx`](../../../frontend/web/src/components/shared/GenerationModeBanner.tsx)

### Tests, Benchmark & Documentation
- [`tests/unit/test_state82_conversational_rag.py`](../../../tests/unit/test_state82_conversational_rag.py)
- [`frontend/web/src/test/chat.test.tsx`](../../../frontend/web/src/test/chat.test.tsx)
- [`evaluation/conversational/benchmark_scenarios.json`](../../../evaluation/conversational/benchmark_scenarios.json)
- [`evaluation/conversational/run_conversational_eval.py`](../../../evaluation/conversational/run_conversational_eval.py)
- [`evaluation/conversational/run_live_groq_eval.py`](../../../evaluation/conversational/run_live_groq_eval.py)
- [`evaluation/conversational/results_baseline.json`](../../../evaluation/conversational/results_baseline.json), `results_state82.json`, `results_no_context_selection.json`, `results_no_contextual_rewriting.json`, `results_no_adaptive_retrieval.json`, `results_live_groq.json`
- [`docs/states/state-08/state-8.2/STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md`](STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md`](STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_IMPLEMENTATION_PLAN.md`](STATE_8_2_IMPLEMENTATION_PLAN.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_EVALUATION_REPORT.md`](STATE_8_2_EVALUATION_REPORT.md)

---

## 6. Hạn chế Còn Tồn Tại & Hướng dẫn Vận hành

1. **In-memory `ConversationContextStore`:** Lưu trong RAM của worker uvicorn duy nhất (`--workers 1`) và reset khi khởi động lại backend (tương thích kiến trúc local hiện tại; nếu mở rộng multi-worker trong tương lai cần chuyển sang Redis/PostgreSQL). Khi khởi động lại, hệ thống vẫn phân giải follow-up bình thường nhờ `history` gửi từ client.
2. **Tier 3 LLM Rewrite trên câu mơ hồ sau lượt chào hỏi:** Khi lịch sử chỉ có lượt chào hỏi (không có thực thể DSA) và người dùng hỏi ngay câu mơ hồ (`"Nó có độ phức tạp bao nhiêu?"`), Tier 3 có thể tốn 1 lượt `chat.rewrite` nhỏ (~283 tokens) trước khi trả về `clarification`. Có thể tối ưu thêm bằng cách bỏ qua lượt `greeting` khỏi `has_history`.
3. **Chưa có chấm điểm thủ công (`human_verified=false`):** Cần giảng viên/nhóm kiểm tra định tính câu trả lời tiếng Việt ở các kịch bản dài trước khi công bố kết quả cuối cùng trong báo cáo khóa luận.
4. **Chạy kiểm thử & benchmark nhanh trên local:**
   ```powershell
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe -m pytest tests/unit/test_state82_conversational_rag.py -v
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe evaluation/conversational/run_conversational_eval.py --mode state82
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe evaluation/conversational/run_live_groq_eval.py
   ```
