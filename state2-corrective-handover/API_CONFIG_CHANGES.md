# API & Configuration Changes (State 2 Corrective Round 2)

1. **D-06 — Fail-Closed Live Quota Enforcement (`backend/app/core/config.py`, `backend/.env.example`, `backend/app/generation/llm_client.py`):**
   - **Quyết định đã duyệt:** Đường gọi live fail-closed khi `GROQ_REQUESTS_PER_MINUTE=0`, `GROQ_TOKENS_PER_MINUTE=0`, và `GROQ_REQUESTS_PER_DAY=0` (chặn 0 SDK call, ném `LLMError("not_configured")` khi `raise_errors=True` hoặc trả `""`).
   - **Biến cấu hình mới:** `GROQ_ALLOW_UNCONFIGURED_QUOTA: bool = False` (chỉ dùng opt-in tường minh cho phát triển cục bộ / mock-clock; không dùng cho live acceptance).
   - **Tương thích ngược:** Không thêm mã lỗi mới (dùng lại `not_configured` đã có trong `ERROR_MESSAGES` và `frontend/api_client.py`); offline/mock/empty-workspace không bị ảnh hưởng.

2. **D-07 — Quiz Topic Validation Policy (`backend/app/schemas/quiz_topics.py`, `docs/data_contracts.md`):**
   - Mở rộng bộ phân tách danh sách bắt `or`, `hoặc`, `/`, `+` (bảo toàn token `C++`).
   - Chấp nhận `"Độ phức tạp thời gian và không gian"` cùng nhóm `Complexity`.
   - **Quyết định đã duyệt:** Từ chối chủ đề quá rộng bao trùm toàn môn học như `"Cấu trúc dữ liệu và giải thuật"` bằng HTTP 422 (0 lượt retrieval/LLM).

3. **D-05 — Strict Citation Range Validation (`backend/app/generation/citations.py`, `backend/app/generation/rag_engine.py`):**
   - Nhãn citation ngoài phạm vi `1..len(evidence)` (ví dụ `[0]`, `[99]` nằm ngoài code block / inline code và không gắn liền tên biến như `arr[0]`) không còn được giữ ở `generation_mode="llm"`, mà fallback sang `generation_mode="extractive"` kèm `generation_error="invalid_output"` và trích dẫn 1-based hợp lệ.

4. **D-01 / D-02 — `ChatQueryPlan` Internal Extension (`backend/app/orchestration/intent_router.py`):**
   - Bổ sung field tùy chọn `complexity_facet: str | None = None` (`"time"`, `"space"`, `"both"`, `None`) tương thích ngược 100% với mọi caller hiện có.
