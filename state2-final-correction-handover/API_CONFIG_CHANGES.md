# API & Configuration Changes (State 2 Corrective Round 3)

1. **D-10 — Facet-Aware Complexity Coverage (`backend/app/orchestration/chat_retrieval.py`, `docs/data_contracts.md`):**
   - `ChatEvidence.missing_facets` hiện phân biệt rõ `độ phức tạp của <algorithm> (thời gian)` và `độ phức tạp của <algorithm> (không gian)` (giữ tương thích ngược với chuỗi con `độ phức tạp của <algorithm>`).
   - Yêu cầu bằng chứng thực chất (có biên/giá trị độ phức tạp, không bị phủ định, đúng thuật toán mục tiêu); câu trả lời giữ phần định nghĩa có căn cứ và ghi chú rõ facet thiếu.

2. **D-11 — Mandatory TPM > 0 for Live Calls (`backend/app/generation/llm_client.py`, `backend/app/core/config.py`, `backend/.env.example`, `docs/data_contracts.md`):**
   - Đường gọi live fail-closed với `LLMError("not_configured")` (0 SDK call) nếu `GROQ_TOKENS_PER_MINUTE <= 0` khi `GROQ_ALLOW_UNCONFIGURED_QUOTA=false` (mặc định), kể cả khi `RPM > 0` hoặc `RPD > 0`.
   - Đối với live acceptance, bắt buộc điền đầy đủ hạn mức thực tế đã xác minh (`RPM`, `TPM`, `RPD`) và giữ `GROQ_ALLOW_UNCONFIGURED_QUOTA=false`.

3. **D-12 — Strict Malformed Citation Rejection (`backend/app/generation/citations.py`, `docs/data_contracts.md`):**
   - Thống nhất grammar kiểm tra citation: chặn `[1, 99]`, `[1, 2]`, `[-1]`, `[0]`, `[99]`, `[1][99]`, `[1-3]`, `[1–3]` bằng fallback `extractive` + `generation_error="invalid_output"`.
   - Bảo toàn inline code, fenced code blocks, truy cập mảng gắn định danh (`arr[0]`, `dp[i][99]`) và cú pháp Markdown hợp lệ (`[1](url)`, `[docs](url)`, `- [ ]`).

4. **D-03 (`A* Search`) (`backend/app/orchestration/intent_router.py`):**
   - Bổ sung nhận diện `"A* Search"` (EN/VI) bằng chuẩn hóa `\ba\*(?!\w)` → `"a star"` trong `match_text()`, không gây dương tính giả với `"a search"`.
