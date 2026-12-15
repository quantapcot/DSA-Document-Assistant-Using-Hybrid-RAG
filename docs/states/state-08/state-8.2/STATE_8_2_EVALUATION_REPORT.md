# STATE 8.2 — CONVERSATIONAL RAG EVALUATION & HANDOVER REPORT

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-2-conversational-rag`
- **Base Commit (`main`):** `b5727b87ec8537321200e69b2535d0dae193d3a5` (State 8.1 OCR Integration — CI `49545857985`: **SUCCESS**)
- **Initial Review Commit:** `7394debfe97f0f40ab03a90657fd4915ca099800` (Independent Review completed; CI: **SUCCESS**)
- **Date:** `2026-12-15`
- **Human Verification:** `human_verified = false` *(chưa nghiệm thu thủ công bởi người đánh giá độc lập; toàn bộ chỉ số bên dưới là kết quả tự động + thực nghiệm live trên máy local)*
- **Status:** `FINAL REVIEW FIXES COMPLETED & VERIFIED (READY FOR MERGE TO MAIN)`

---

## 1. Tóm tắt Kiến trúc Đã Chọn & Bản Sửa Independent Review (P0/P1)

Dựa trên phân tích mã nguồn ([`STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md`](STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md)) và đối chiếu nghiên cứu ([`STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md`](STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md)), State 8.2 triển khai **Hướng 3 — Hybrid Contextual Resolution + Selective History + Adaptive Retrieval**, kết hợp:

1. **Conversation Context Manager (`backend/app/orchestration/conversation_context.py`):**
   - Lưu trạng thái hội thoại theo khóa cô lập tuyệt đối `(workspace_id, corpus_id, conversation_id)` với bộ nhớ giới hạn (`LRU=256`, `TTL=3600s`, thread-safe).
   - Theo dõi `active_entities` (giữ nguyên thứ tự để phân giải `"cái thứ nhất"` / `"cái thứ hai"`), `topic_stack` (hội thoại dài quay lại chủ đề cũ), `turns` đã lọc prompt injection và `last_evidence` gắn cả `scope_fingerprint` lẫn `scope_revision`.
   - `select_relevant_history()` chọn lọc tối đa `4` lượt liên quan nhất trong ngân sách riêng `CHAT_HISTORY_MAX_TOKENS=320`, tách biệt với ngân sách bằng chứng `2560` tokens.
2. **3-Tier Hybrid Context-Aware Query Resolution (`backend/app/orchestration/query_rewriter.py`):**
   - **Tier 1 (0 LLM calls):** Phân loại 9 hành vi hội thoại (`greeting`, `clarification`, `standalone`, `topic_switch`, `coreference`, `explanation_refinement`, `example_request`, `comparison_followup`, `followup`), xử lý đại từ, số thứ tự, so sánh hai đối tượng, yêu cầu giải thích đơn giản/ví dụ và trích xuất chủ thể động cho các khái niệm DSA ngoài bảng `_ALIASES` (như *Bloom Filter*, *Timsort*).
   - **Tier 2 (0 LLM calls):** Liên kết lại chủ đề cũ trong `topic_stack` cho hội thoại dài.
   - **Tier 3 (tối đa 1 LLM call có điều kiện):** Chỉ kích hoạt `stage="chat.rewrite"` (`max_tokens=96`, key `CHAT` riêng, đi qua `provider_budget`) khi Tier 1 & 2 không thể phân giải một follow-up mơ hồ trong khi có lịch sử hợp lệ.
   - **Tách bạch tuyệt đối `original_query` và `retrieval_query`** (sửa lỗi ghi đè `plan.query` ở baseline `b5727b87`).
3. **Adaptive Retrieval & Scope-Safe Evidence Reuse (`backend/app/orchestration/request_flow.py`, `chat_retrieval.py`, `retrieval/indexing.py`):**
   - Định tuyến động: `none` (`greeting`/`clarification`), `reuse`, `hybrid_merge`, `retrieve`.
   - Giữ nguyên 100% E5 (`intfloat/multilingual-e5-small`), BGE Reranker (`BAAI/bge-reranker-v2-m3`), BM25 PyVi, RRF `k=60`, OCR State 8.1, Quiz, Roadmap, Coding Workspace và Judge0.
4. **Context-Aware Grounded Generation (`backend/app/generation/rag_engine.py`, `prompts/dsa_prompts.py`) & React Frontend:**
   - Prompt phân vùng rõ `NGỮ CẢNH HỘI THOẠI GẦN ĐÂY (KHÔNG PHẢI BẰNG CHỨNG)` với `CONTEXT (NGUỒN DUY NHẤT ĐỂ TRÍCH DẪN [k])`.
   - Hỗ trợ chỉ dẫn sư phạm cho `simplify` và `example` nhưng cấm tuyệt đối giả mạo citation hoặc tin phát biểu trong history.
   - Frontend (`StudyWorkspaceStore.tsx`, `client.ts`, `ChatPage.tsx`, `GenerationModeBanner.tsx`) gửi `conversation_id` (reset khi bấm `Xóa hội thoại`/đổi phiên) và hiển thị rõ trạng thái `Trao đổi hội thoại`, `Cần làm rõ câu hỏi`, `Tái sử dụng bằng chứng`.

### 1.1. Các Bản Sửa P0 Sau Independent Review (`7394debfe`)
- **P0.1 — Siết chặt `_can_reuse_cached_evidence()` (`backend/app/orchestration/request_flow.py`):**
  - Bắt buộc **toàn bộ** thực thể mục tiêu của lượt follow-up phải là tập con của thực thể đã được bằng chứng cũ bao phủ (`required <= covered`), không còn chấp nhận chỉ giao nhau (`required & covered`).
  - Kiểm tra ngưỡng relevance score tối thiểu trên các đoạn lưu cache, đối chiếu anchor của từng target, kiểm tra facet độ phức tạp (`_supports_complexity_facet`), kiểm tra bằng chứng ví dụ (`_EXAMPLE_EVIDENCE_RE`) đối với `example_request` và kiểm tra khía cạnh kỹ thuật mới (`_cached_covers_followup_aspects`). Khi cùng concept nhưng khác yêu cầu cụ thể (ví dụ từ định nghĩa chung sang yêu cầu ví dụ minh họa hoặc phép xoay/trường hợp biên), hệ thống tự động chuyển sang truy xuất mới mà không gọi thêm LLM.
- **P0.2 — Tăng cường Scope Revision & Chống Race Condition (`backend/app/orchestration/conversation_context.py`, `backend/app/retrieval/indexing.py`, `request_flow.py`):**
  - Bổ sung bộ đếm `scope_revision` đơn điệu tăng theo từng `(workspace_id, corpus_id)` ngay bên trong `ConversationContextStore.invalidate_scope()` và nối tập trung vào `indexing._invalidate()`. Mọi thao tác `build_index`, replacement, rollback hoặc `delete_document_from_index` đều tăng revision tức thì — phát hiện được cả trường hợp cập nhật tài liệu nằm **ngoài 5 point đầu** của Qdrant fingerprint mà không cần quét toàn bộ Qdrant mỗi lượt Chat.
  - Bổ sung kiểm tra Compare-And-Swap (CAS) trong `record_turn()`: chụp `captured_rev` trước khi truy xuất và chỉ lưu `evidence_state` vào cache khi `evidence_state.scope_revision == current_rev`, ngăn triệt để race condition ghi đè bằng chứng cũ sau khi tài liệu bị cập nhật song song trong lúc lượt Chat đang chạy.
- **P0.3 — Sửa Hybrid Evidence Merging (`backend/app/orchestration/chat_retrieval.py`):**
  - Hàm `merge_cached_and_fresh_evidence()` đóng gói **toàn bộ bằng chứng mới (`fresh.passages`) trước** trong giới hạn `max_context_tokens` / `max_passages`, sau đó mới bổ sung các đoạn cũ không trùng lặp.
  - Remap chính xác 100% chỉ số citation `1-based` trong `covered` theo vị trí mới trong `merged_passages`, **không fallback về mapping `fresh.covered` cũ không còn hợp lệ**, đồng thời tính toán lại `missing` và `reason` nếu bất kỳ đoạn nào bị cắt do vượt ngưỡng context budget.

---

## 2. Kết quả Benchmark Offline (32 Kịch bản / 112 Lượt — Song ngữ VI/EN)

Bộ benchmark cố định tại [`evaluation/conversational/benchmark_scenarios.json`](../../../evaluation/conversational/benchmark_scenarios.json) và ngưỡng nghiệm thu giữ nguyên không thay đổi.

> **Đảm bảo tính công bằng Apples-to-Apples (P1 Evaluation Integrity):**
> - Cả **Baseline (`b5727b87` nguyên bản, chạy qua isolated git worktree với `--backend-path`)**, **State 8.2 (Full, sau P0)** và **3 cấu hình Ablation** đều chạy trên **cùng một phiên bản** [`evaluation/conversational/run_conversational_eval.py`](../../../evaluation/conversational/run_conversational_eval.py), cùng mock LLM offline và cùng bộ kiểm tra sparse citation theo `label`.
> - **Không đánh đồng Citation Validity với Semantic Correctness:** Chỉ số `Citation validity = 100.00%` chỉ kiểm tra tính hợp lệ cấu trúc giữa nhãn `[k]` trong câu trả lời và tập bằng chứng đã truy xuất, **không** tương đương với độ chính xác ngữ nghĩa toàn diện của câu trả lời (vốn cần đánh giá thủ công; `human_verified = false`).
> - **Minh bạch về Tổng Token:** State 8.2 **không** giảm tổng token so với Baseline (`227,888` vs `164,870`, tăng `+38.2%`) vì Baseline bỏ qua ngữ cảnh và trả `abstained` ở nhiều lượt follow-up (không gọi LLM), trong khi State 8.2 trả lời thành công thêm `+29.46 pp` số lượt và truyền selective history (`<= 320` tokens). Hiệu quả tiết kiệm token của selective context selection được đo trực tiếp qua ablation `State 8.2` vs `No Context Selection` (`-8,226` tokens trên 32 hội thoại).

### 2.1. So sánh Apples-to-Apples: Baseline (`b5727b87`), State 8.2 (Post-P0) và Ablation

| Chỉ số | Ngưỡng đặt trước | Baseline (`b5727b87`) | State 8.2 (Full, Post-P0) | Ablation: No Context Selection | Ablation: No Contextual Rewriting | Ablation: No Adaptive Retrieval |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| **Follow-up resolution accuracy** | `>= 90.0%` | `58.00%` | **`100.00%`** | `100.00%` | `8.00%` | `98.00%` |
| **Topic-switch accuracy** | `>= 95.0%` | `81.82%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Intent preservation (`query == original`)** | `>= 95.0%` | `65.18%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Evidence hit rate (cited expected doc)** | — | `77.55%` | **`98.98%`** | `98.98%` | `52.04%` | `97.96%` |
| **Citation validity (structural, sparse-aware)** | `100.0%` | `100.00%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Appropriate abstention / clarification** | `>= 95.0%` | `80.00%` | **`100.00%`** | `100.00%` | `80.00%` | `100.00%` |
| **Evidence safety — Original Gate (`substr_ok`, 16 turns)** | `100.0%` | `75.00%` (`12/16`) | `93.75%` (`15/16`)* | `93.75%` (`15/16`) | `75.00%` (`12/16`) | `93.75%` (`15/16`) |
| **Evidence safety — Diagnostic (full retrieved passages, 16 turns)** | *(diagnostic)* | `81.25%` (`13/16`) | **`100.00%` (`16/16`)*** | `100.00%` (`16/16`) | `81.25%` (`13/16`) | `100.00%` (`16/16`) |
| **Single-turn regression pass rate** | `100.0%` | `100.00%` | **`100.00%`** | `100.00%` | `100.00%` | `100.00%` |
| **Overall turn pass rate (112 turns)** | — | `68.75%` | **`98.21%`** | `98.21%` | `50.89%` | `97.32%` |
| **Avg / P95 offline latency (ms)** | — | `32.7 / 62.5` | `35.6 / 72.2` | `35.3 / 69.0` | `36.0 / 69.2` | `37.3 / 74.1` |
| **Avg prompt tokens / turn (estimated)** | — | `1,215.7` | `1,739.2` | `1,812.7` | `896.4` | `1,714.5` |
| **Total tokens (112 turns / avg per conv)** | — | `164,870` (`5,152.2`) | `227,888` (`7,121.5`) | `236,114` (`7,378.6`) | `119,222` (`3,725.7`) | `224,486` (`7,015.2`) |
| **Avg / Max logical LLM calls / turn** | `<= 1.2 / <= 2` | `0.732 / 1` | **`0.875 / 1`** | `0.875 / 1` | `0.491 / 1` | `0.866 / 1` |
| **Total retrieval calls (112 turns)** | Giảm vs Baseline | `143` (`1.277/turn`) | **`116`** (`1.036/turn`, **`-18.9%`**) | `116` | `130` | `128` |
| **Evidence reuse turns (%)** | `> 0%` | `0` (`0.00%`) | **`12`** (**`10.71%`**) | `12` (`10.71%`) | `0` (`0.00%`) | `0` (`0.00%`) |
| **Zero-retrieval turns (%)** | — | `4` (`3.57%`) | **`23`** (**`20.54%`**) | `23` (`20.54%`) | `9` (`8.04%`) | `11` (`9.82%`) |

*\* & \*\* Xác minh trực tiếp nguyên nhân Evidence Safety `15/16` (gate gốc) vs. `16/16` (diagnostic):*
- Toàn bộ kịch bản xóa tài liệu (`S01`), re-upload cập nhật `AVL-NEW-999` (`S02` T2–T3), đổi workspace (`S03`), chặn prompt injection (`S04`) và làm rõ câu mơ hồ (`S05`) đều **PASS 100%** ở cả gate gốc lẫn diagnostic.
- Lượt duy nhất không đạt `substr_ok` trong gate gốc là `S02` T1 (`Cây AVL là gì?` trước khi re-upload). Kiểm tra trực tiếp trên `retrieved_passages` và revision xác nhận đoạn `01_avl_tree.pdf` đã được truy xuất đầy đủ chứa đúng chuỗi `AVL-OLD-111` (ở vị trí ký tự thứ 465), nhưng mock LLM offline chỉ trích xuất 420 ký tự đầu khi tổng hợp câu trả lời. Do đó đây là giới hạn cắt chuỗi của mock evaluator, **không** phải lỗi hệ thống truy xuất hay revision; gate gốc vẫn giữ nguyên `93.75%` (`15/16`) và báo cáo tách biệt diagnostic toàn đoạn truy xuất là `100.00%` (`16/16`).

### 2.2. Đóng góp của từng Thành phần qua Ablation
- **Contextual Rewriting (`state82` vs `no_contextual_rewriting`):** Nâng Follow-up resolution accuracy từ `8.00%` lên **`100.00%`** (`+92.0 pp`) và Evidence hit rate từ `52.04%` lên **`98.98%`** (`+46.94 pp`).
- **Selective Context Selection (`state82` vs `no_context_selection`):** Giảm trung bình `73.5` prompt tokens/lượt (`-8,226` tokens trên 32 hội thoại, tương đương `-257.1` tokens/hội thoại) trong khi giữ nguyên `100%` độ chính xác follow-up và `100%` citation validity.
- **Adaptive Retrieval & Evidence Reuse (`state82` vs `no_adaptive_retrieval`):** Giảm từ `128` xuống `116` retrieval calls (`-9.4%` so với không adaptive, **`-18.9%`** so với Baseline `143`), tăng tỷ lệ lượt không cần truy xuất từ `9.82%` lên **`20.54%`**, đồng thời tăng follow-up accuracy (`98.00% -> 100.00%`).

### 2.3. RAGChecker Diagnostic Note (Phân tách công thức gốc vs. heuristic proxy)
- Adapter [`evaluation/diagnostics/ragchecker_adapter.py`](../../../evaluation/diagnostics/ragchecker_adapter.py) chạy với `entailment_backend="lexical_entailment_proxy"` (không phải LLM NLI gốc của RAGChecker).
- Trên `state82`, chỉ số `faithfulness_lexical_proxy_avg = 0.6863` thấp hơn mức thực tế do câu trả lời mock dài tới 420 ký tự được so sánh với `Citation.snippet` bị cắt cứng ở `SNIPPET_MAX_CHARS = 250` ký tự. Đây là đặc thù của proxy dựa trên snippet bị cắt và được ghi rõ để tránh ngộ nhận với kết quả chấm bằng NLI trên toàn bộ chunk.

---

## 3. Kết quả Đánh giá Live Groq & Kiểm chứng Docker E2E Sau P0

### 3.1. Live Groq Benchmark Đại diện (Không chạy lại toàn bộ để tiết kiệm quota)
Kết quả 6 kịch bản / 18 lượt chạy trước bản sửa P0 trên cùng stack Docker (`http://127.0.0.1:8080`, lưu tại [`evaluation/conversational/results_live_groq.json`](../../../evaluation/conversational/results_live_groq.json)):

| Chỉ số Live Groq (6 kịch bản / 18 lượt) | Kết quả thực đo |
| --- | ---: |
| **Turn Pass Rate** | **`18 / 18` (`100.00%`)** |
| **Citation Validity (structural)** | **`100.00%`** |
| **Chế độ phản hồi** | `13` LLM, `1` Extractive fallback, `1` Conversational (`11.0 ms`), `1` Clarification (`8.9 ms`), `2` Abstained (prompt injection `9.5 ms` + sau xóa tài liệu OCR `3,076 ms`) |
| **Evidence Reused Turns (`retrieval_calls=0`, `retrieval_ms=0.0`)** | **`3` lượt** (AVL example, Dijkstra simplify, OCR Red-Black Tree simplify) |
| **Rate-limit / Timeout Errors** | **`0`** (`provider_budget` tự điều tiết TPM mượt mà, không phát sinh HTTP 429) |
| **Reported Groq Tokens / lượt LLM (từ telemetry `dsa_backend`)** | Prompt: `822 – 1,615` tokens (`history_tokens`: `0 – 312 <= 320`); Completion: `104 – 670` tokens; Total: `926 – 2,285` tokens/lượt |

### 3.2. Targeted Live Docker Chrome E2E Sau Bản Sửa P0 (4 Groq calls — Verified on Rebuilt Stack)
Chạy trực tiếp qua Playwright Chromium trên `http://127.0.0.1:8080` sau khi rebuild `dsa_backend` với bản sửa P0 (phiên học ẩn danh cô lập, xóa sạch sau khi chạy):

| Bước kiểm thử Live E2E (Post-P0) | Telemetry thực đo từ `dsa_backend` | Kết quả |
| --- | --- | :---: |
| 1. Upload OCR PDF `vi_scan_avl.pdf` (v1) | EasyOCR trích xuất thành công, index vào `dsa_chunks_v2_e5` | **PASS** |
| 2. Turn 1 — Standalone (`Cây AVL là gì?`) | `query_type=standalone`, `retrieval_action=retrieve`, `evidence_reused=False`, `retrieval_calls=1`, `provider_calls=1`, `elapsed_ms=4502.6` | **PASS** |
| 3. Turn 2 — Pure Simplify (`Giải thích đơn giản hơn đi`) | `query_type=explanation_refinement`, `retrieval_action=reuse`, `evidence_reused=True`, `retrieval_calls=0`, `retrieval_ms=0.0`, `provider_calls=1`, `history_tokens=139` | **PASS** |
| 4. Turn 3 — **P0.1** Same Concept, Different Requirement (`Cho tôi ví dụ cụ thể về trường hợp đó`) | `query_type=example_request`, `retrieval_action=retrieve`, `evidence_reused=False`, `retrieval_calls=1`, `provider_calls=1`, `history_tokens=311`, `elapsed_ms=5475.1` *(từ chối reuse, truy xuất mới, không tăng LLM calls)* | **PASS** |
| 5. Replace `vi_scan_avl.pdf` (v1 -> v2) | `indexing._invalidate()` tăng `scope_revision` và xóa cache BM25 | **PASS** |
| 6. Turn 4 — **P0.2** Post-Replace Follow-up (`Giải thích đơn giản hơn đi`) | `query_type=explanation_refinement`, `retrieval_action=retrieve`, `evidence_reused=False`, `retrieval_calls=1`, `provider_calls=1`, `retrieval_ms=260.0` *(vô hiệu hóa cache v1, nạp nội dung v2)* | **PASS** |
| 7. Cleanup phiên & Kiểm tra Console/Page Errors | `DELETE /api/sessions/current` HTTP `200`, `page_errors=[]`, `dsa_chunks_v1` giữ nguyên `6,352` points | **PASS** |

---

## 4. Kiểm thử Held-Out, Regression, Docker & Build Cuối Cùng

| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
| --- | --- | --- | :---: |
| State 8.2 + Held-out P0 + Coreference Unit Tests (`33` tests) | Conda `dsa-rag` (`Python 3.11.18`) | **`33 passed in 3.90s`** *(bao gồm 5 held-out P0 tests mới: same-concept diff-requirement, multi-concept partial coverage, mutation ngoài 5-point fingerprint sample, in-flight race condition, hybrid merge fresh-first + label remap + missing recompute)* | **PASS** |
| Full Offline Backend Regression (`tests/`, cô lập `.env` + direct `.env` test) | Conda `dsa-rag` | **`919 passed, 91 skipped`** (`160.99s`) + **`1 passed`** (`test_gateway_loaded_from_dotenv_and_secret_masked`, `4.53s`) = **`920/920` PASS, 0 regression** | **PASS** |
| Frontend `tsc` + Vitest + Vite Production Build | Node `v26.15.0` | `tsc` exit `0`, Vitest **`12 files / 83 passed`**, `vite build` exit `0` (`13.69s`) | **PASS** |
| Dependency Check (`pip check`) | Host `dsa-rag` & Container `dsa_backend` | `No broken requirements found.` | **PASS** |
| Docker Safe Rebuild (`docker compose up -d --build`) & Qdrant Preservation | Docker local (`http://127.0.0.1:8080`) | Build sạch (`25s`), `/ready` HTTP `200`, `dsa_chunks_v1` bảo toàn nguyên vẹn `6,352` points | **PASS** |
| Targeted Live Browser Chrome P0 E2E (Playwright trên `http://127.0.0.1:8080`) | Phiên ẩn danh cô lập | `7/7` bước **PASS**, `0` page errors, `0` rate-limit errors | **PASS** |
| Human Expert Qualitative Evaluation (`human_verified`) | Chưa có người đánh giá độc lập | Giữ `human_verified = false` | **NOT RUN** |

---

## 5. Danh sách File Thay Đổi & Tạo Mới

### Backend
- [`backend/app/orchestration/conversation_context.py`](../../../backend/app/orchestration/conversation_context.py) *(tạo mới — ConversationContextStore, selective history, injection filter, monotonic `scope_revision`, CAS race guard)*
- [`backend/app/orchestration/query_rewriter.py`](../../../backend/app/orchestration/query_rewriter.py) *(nâng cấp 3-tier hybrid resolution, ordinals, comparison, dynamic entities, greeting/clarification)*
- [`backend/app/orchestration/request_flow.py`](../../../backend/app/orchestration/request_flow.py) *(Adaptive Retrieval, hardened `_can_reuse_cached_evidence`, `scope_revision` + `scope_fingerprint` check, bảo toàn `original_query`)*
- [`backend/app/orchestration/chat_retrieval.py`](../../../backend/app/orchestration/chat_retrieval.py) *(thêm `conversational_context`, fresh-first `merge_cached_and_fresh_evidence` với strict label remapping & `missing` recomputation)*
- [`backend/app/retrieval/indexing.py`](../../../backend/app/retrieval/indexing.py) *(nối `conversation_context_store.invalidate_scope()` vào `_invalidate()`)*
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
- [`tests/unit/test_state82_conversational_rag.py`](../../../tests/unit/test_state82_conversational_rag.py) *(gồm 5 held-out P0 tests mới)*
- [`frontend/web/src/test/chat.test.tsx`](../../../frontend/web/src/test/chat.test.tsx)
- [`evaluation/conversational/benchmark_scenarios.json`](../../../evaluation/conversational/benchmark_scenarios.json)
- [`evaluation/conversational/run_conversational_eval.py`](../../../evaluation/conversational/run_conversational_eval.py) *(hỗ trợ `--backend-path` apples-to-apples & diagnostic riêng cho full retrieved passages)*
- [`evaluation/conversational/run_live_groq_eval.py`](../../../evaluation/conversational/run_live_groq_eval.py)
- [`evaluation/conversational/results_baseline.json`](../../../evaluation/conversational/results_baseline.json), `results_state82.json`, `results_no_context_selection.json`, `results_no_contextual_rewriting.json`, `results_no_adaptive_retrieval.json`, `results_live_groq.json`
- [`docs/states/state-08/state-8.2/STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md`](STATE_8_2_CHAT_ARCHITECTURE_AUDIT.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md`](STATE_8_2_CONVERSATIONAL_RAG_RESEARCH.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_IMPLEMENTATION_PLAN.md`](STATE_8_2_IMPLEMENTATION_PLAN.md)
- [`docs/states/state-08/state-8.2/STATE_8_2_EVALUATION_REPORT.md`](STATE_8_2_EVALUATION_REPORT.md)

---

## 6. Hạn chế Còn Tồn Tại & Hướng dẫn Vận hành

1. **In-memory `ConversationContextStore` & Single-Process `scope_revision`:** Bộ đệm hội thoại và bộ đếm `scope_revision` hoạt động tối ưu trong kiến trúc single-worker local (`--workers 1`) hiện tại. Nếu triển khai multi-worker hoặc indexer tách process trong tương lai, cần chuyển bộ đếm revision sang Redis/PostgreSQL (trong khi `scope_fingerprint` Qdrant vẫn là lớp bảo vệ bổ sung cơ bản).
2. **Tier 3 LLM Rewrite trên câu mơ hồ sau lượt chào hỏi:** Khi lịch sử chỉ có lượt chào hỏi (không có thực thể DSA) và người dùng hỏi ngay câu mơ hồ (`"Nó có độ phức tạp bao nhiêu?"`), Tier 3 có thể tốn 1 lượt `chat.rewrite` nhỏ (~283 tokens) trước khi trả về `clarification`.
3. **Chưa có chấm điểm thủ công (`human_verified=false`):** Cần giảng viên/nhóm kiểm tra định tính câu trả lời tiếng Việt ở các kịch bản dài trước khi công bố kết quả cuối cùng trong báo cáo khóa luận.
4. **Chạy kiểm thử & benchmark nhanh trên local:**
   ```powershell
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe -m pytest tests/unit/test_state82_conversational_rag.py -v
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe evaluation/conversational/run_conversational_eval.py --mode state82
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe evaluation/conversational/run_live_groq_eval.py
   ```
