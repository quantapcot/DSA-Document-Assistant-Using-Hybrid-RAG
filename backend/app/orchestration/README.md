# Orchestration (`backend/app/orchestration/`)

Phân hệ điều phối toàn bộ luồng dữ liệu giữa API routes, Retrieval Engine và Generation:

- `ingestion_flow.py`: pipeline upload/parse/OCR/clean/chunk/index nguyên tử (staging + rollback snapshot).
- `study_sessions.py`: cô lập phiên học ẩn danh (`session-*` trên SQLite TTL) và không gian tài khoản (`acct-*` qua JWT).
- `conversation_context.py` & `query_rewriter.py`: quản lý bộ nhớ hội thoại theo scope, chặn prompt injection, chọn lọc lịch sử (`<= 320` tokens) và phân giải câu hỏi follow-up 3 tầng (State 8.2).
- `intent_router.py` & `chat_retrieval.py`: lập kế hoạch truy vấn DSA song ngữ và ghép bằng chứng thích ứng (fresh-first + citation remap).
- `concept_inventory.py` & `study_evidence.py`: trích xuất khái niệm Study Topics (`0` LLM calls) và chọn lọc bằng chứng cho Quiz/Roadmap.
- `request_flow.py`: điều phối tập trung cho `/api/chat`, `/api/quiz`, `/api/roadmap` và `/api/quiz/attempts`.
- `debug_chunks.py`: xuất JSONL debug (tắt mặc định, `EXPORT_DEBUG_CHUNKS=false`).
