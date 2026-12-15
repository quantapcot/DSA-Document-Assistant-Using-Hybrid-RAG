# STATE 8.2 — CHAT ARCHITECTURE AUDIT (PHASE A)

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-2-conversational-rag`
- **Baseline Commit (`main`):** `b5727b87ec8537321200e69b2535d0dae193d3a5` (State 8.1 OCR Integration — Offline Regression CI `49545857985`: **SUCCESS**)
- **Audit Date:** `2026-12-15`

---

## 1. Luồng xử lý Chat hiện tại (End-to-End Baseline)

```text
[React ChatPage.tsx]
  ├── Lưu lịch sử tạm tại StudyWorkspaceStore (in-memory)
  ├── Account mode: lưu bền vững vào PostgreSQL (ChatConversation / ChatMessageRecord)
  ├── sanitizeChatHistory(): lọc error, cắt tối đa 6 tin nhắn gần nhất, mỗi tin <= 500 ký tự
  └── POST /api/chat { query, history }  [KHÔNG gửi conversation_id]
          │
          ▼
[backend/app/api/routes/chat.py]
  └── study_request_budget("chat") (timeout mặc định 90s)
          │
          ▼
[backend/app/orchestration/request_flow.py :: retrieve_for_study()]
  ├── resolve_scope(request, body.workspace_id, body.corpus_id)
  ├── resolve_conversational_query(query, history)  [allow_llm_fallback=False]
  ├── plan = plan_chat_query(rewrite.retrieval_query)
  ├── BUG/GAP: plan = replace(plan, query=rewrite.retrieval_query)  <-- ghi đè original query
  └── retrieve_chat_evidence(plan, retrieve, workspace, corpus)     <-- luôn chạy retrieval mới (1..4 calls)
          │
          ▼
[backend/app/generation/rag_engine.py :: build_chat_response()]
  ├── CHỈ nhận (plan.query, coverage.passages, plan.intent, coverage)
  ├── KHÔNG nhận history, KHÔNG nhận original_query tách biệt
  ├── Format evidence (tối đa 15 chunks, <= 2560 tokens)
  ├── Gọi Groq API (task="chat", dedicated GROQ_API_KEY_CHAT, max_tokens=1536)
  └── Validate citations [k] -> nếu thiếu/lỗi thì fallback Extractive hoặc Abstain
```

---

## 2. Phân tích chi tiết từng thành phần

### 2.1. Lưu trữ, truyền tải và sử dụng History
- **React Frontend (`frontend/web/src/pages/ChatPage.tsx`, `frontend/web/src/api/validation.ts`, `frontend/web/src/api/client.ts`):**
  - Toàn bộ tin nhắn phiên hiện tại nằm trong `StudyWorkspaceStore`. Với tài khoản đã đăng nhập (`isAccountChatMode`), mỗi lượt hỏi/đáp được lưu bất đồng bộ vào PostgreSQL qua `/api/learning/conversations` (`backend/app/learning/history.py`).
  - Trước khi gửi `POST /api/chat`, `sanitizeChatHistory()` loại các tin nhắn `error: true`, cắt mỗi tin xuống `500` ký tự và chỉ giữ tối đa `6` tin nhắn (`MAX_HISTORY_MESSAGES = 6`, tương đương 3 lượt hỏi-đáp).
  - Payload `ChatRequest` **chưa truyền `conversation_id`** lên `/api/chat` nên backend hoàn toàn stateless giữa các lượt và không duy trì được conversation state (topic stack, active entities, previous evidence refs) cho hội thoại dài.
- **Backend (`backend/app/orchestration/request_flow.py`, `backend/app/api/routes/chat.py`):**
  - `body.history` **chỉ được dùng một lần duy nhất** tại `resolve_conversational_query(query, history)` ở dòng 78 `request_flow.py`.
  - Sau bước rewrite, `history` bị bỏ qua hoàn toàn: `chat_endpoint` gọi `build_chat_response(plan.query, coverage.passages, plan.intent, coverage=coverage)` mà không truyền bất kỳ ngữ cảnh hội thoại nào sang bước sinh câu trả lời.

### 2.2. Vì sao câu hỏi follow-up chưa được xử lý tự nhiên?
Qua kiểm tra trực tiếp mã nguồn [`backend/app/orchestration/query_rewriter.py`](../../../backend/app/orchestration/query_rewriter.py) và [`backend/app/orchestration/intent_router.py`](../../../backend/app/orchestration/intent_router.py), có **6 hạn chế cấu trúc rõ rệt**:

1. **Ghi đè `original_query` trước khi vào Generation (`request_flow.py:80-82`):**
   - Comment ghi *"Keep the student's original question for generation"* nhưng mã thực tế thực hiện `plan = replace(plan, query=rewrite.retrieval_query)`.
   - Kết quả: LLM không thấy câu hỏi gốc tự nhiên của sinh viên, không biết sinh viên vừa yêu cầu "giải thích đơn giản hơn" hay "cho ví dụ về trường hợp đó", và `RAGResponse.query` trả về chuỗi đã bị nối đuôi cơ học (ví dụ `"... (AVL)"`).
2. **Danh sách regex/anaphora quá hẹp trong `_FOLLOWUP_ANAPHORA` và `_PRONOUN_REPLACE_VI/EN`:**
   - Câu `"Cho tôi ví dụ về trường hợp đó."` (7 từ, chứa `"trường hợp đó"` không có trong regex) → `_needs_resolution()` trả về `False` → mất hoàn toàn chủ đề trước đó (AVL Tree).
   - Câu `"Tôi vẫn chưa hiểu, giải thích đơn giản hơn đi."` (10 từ, không có đại từ) → `_needs_resolution()` trả về `False` → truy xuất chuỗi thô và bị hệ thống trả về `abstained` (`off_topic`).
3. **Không xử lý được tham chiếu thứ tự (ordinal) và so sánh ngầm (contextual comparison):**
   - Sau câu `"Giải thích Stack và Queue."`:
     - `"Hai cái này khác nhau ở đâu?"` nối đuôi `(Stack và Queue)` nên không đi đúng nhánh so sánh tự nhiên và không phân tách mục tiêu rõ ràng.
     - `"Khi nào nên dùng cái thứ nhất?"` không nhận ra `"cái thứ nhất"` tương ứng `Stack` (phần tử thứ 0 trong danh sách thực thể đang thảo luận), dẫn đến bỏ sót hoặc nhầm cả hai đối tượng.
4. **Phụ thuộc hoàn toàn vào bảng `_ALIASES` hardcode (`intent_router.py:10-92`):**
   - `_recent_concepts()` chỉ trích xuất các thực thể khớp `concept_targets()`.
   - Nếu sinh viên tải lên tài liệu PDF/OCR mới chứa chủ đề ngoài bảng alias (ví dụ *Timsort*, *Bloom Filter*, *Cuckoo Hashing*, *KMP*, *Manacher*), `_recent_concepts()` trả về rỗng `()`, khiến toàn bộ follow-up thất bại dù ngữ cảnh ngay ở lượt trước.
   - Chế độ `allow_llm_fallback` tồn tại ở `query_rewriter.py:129` nhưng bị tắt cứng (`False`) trong `request_flow.py:78`.
5. **Không phân biệt lời chào xã giao (greeting) và câu hỏi follow-up mơ hồ (ambiguous reference):**
   - `"Xin chào"`, `"Cảm ơn bạn"` vẫn chạy full Hybrid Retrieval + BGE Reranker (`~4–6s` trên CPU) rồi từ chối `off_topic`.
   - Follow-up mơ hồ không có chủ thể trước đó (ví dụ lượt 1 hỏi `"Nó có độ phức tạp bao nhiêu?"` hoặc `"Cái thứ hai nhanh hơn không?"`) vẫn gọi retrieval rồi báo không tìm thấy tài liệu thay vì yêu cầu sinh viên làm rõ.
6. **Không có Adaptive Retrieval / Evidence Reuse:**
   - Mọi lượt hỏi nối tiếp — kể cả `"Giải thích đơn giản hơn đi"` ngay trên cùng đoạn bằng chứng vừa truy xuất ở lượt trước — đều chạy lại toàn bộ BM25 + E5 + RRF + BGE Reranker (`1–4` lượt retrieval, tốn `~4–7s` trên CPU).
   - Ngược lại, khi tài liệu bị xóa/cập nhật hoặc chuyển workspace, hệ thống hiện không có tầng quản lý trạng thái hội thoại gắn với `scope_fingerprint` để quản lý vòng đời bằng chứng một cách an toàn.

---

## 3. Hiện trạng Token, Latency và Provider Quota

| Chỉ số vận hành (đo thực tế trên Docker local / CPU + Groq `openai/gpt-oss-120b`) | Giá trị Baseline (`b5727b87`) | Ghi chú |
| --- | --- | --- |
| Retrieval calls / turn | `1 – 4` (mặc định `MAX_CHAT_RETRIEVALS=4`, thường `1–2` calls) | Luôn chạy mới, kể cả câu chào hoặc yêu cầu diễn đạt lại |
| Retrieval latency (CPU, E5 + BGE Reranker) | `~2.5s – 6.8s` / turn | Đo thực tế trên Docker local State 8.1 (`6,825 ms` cho 2 calls) |
| Logical LLM calls / turn | `1` (hoặc `0` nếu abstain trước generation) | `allow_llm_fallback` đang tắt nên rewrite = `0` LLM calls |
| Reserved prompt + completion budget | `~1,100 – 2,900` tokens (`max_tokens=1536`, evidence cap `2560` tokens) | Quản lý qua `provider_budget.py` (rolling RPM/TPM/RPD/TPD) |
| Dedicated credential group | `CHAT` (`GROQ_API_KEY_CHAT`, không dùng chéo key `QUIZ`/`ROADMAP`/`TUTOR`) | Được bảo vệ cứng trong `llm_client.py` |
| History token budget | Chưa tách ngân sách token riêng (chỉ giới hạn `6` tin × `500` ký tự phía client, chưa đưa vào generation) | Cần giới hạn cứng khi bật context-aware generation |

---

## 4. Kết luận Audit & Ràng buộc cho Thiết kế State 8.2

1. **Giữ nguyên 100% Retrieval core** (`intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`, BM25 PyVi, RRF `k=60`, `512/100` chunking) và OCR pipeline State 8.1.
2. **Giữ nguyên tương thích ngược** cho `ChatRequest`, `RAGResponse`, `resolve_conversational_query()`, `build_chat_response()` và toàn bộ `908` backend tests + `82` frontend tests hiện có (bao gồm `MAX_HISTORY_MESSAGES = 6` trên `validation.ts`).
3. **Nâng cấp có kỷ luật:** Bổ sung `ConversationContextManager` cô lập theo `(workspace_id, corpus_id, conversation_id)`, nâng cấp Query Resolution theo kiến trúc lai 3 tầng (Lightweight Rules/Ordinals/Dynamic Entity → Semantic Topic Linking → Conditional Budgeted LLM Rewrite), bổ sung Adaptive Retrieval với Evidence Reuse kiểm chứng bằng `scope_fingerprint`, và kích hoạt Context-aware Generation tách bạch tuyệt đối `Conversation History` với `Verified Document Evidence`.
