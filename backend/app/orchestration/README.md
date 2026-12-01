# Điều phối — A1

Tầng điều phối nối API (`backend/app/api/routes/`) với xử lý tài liệu (`document_processing`), truy xuất (`retrieval`), sinh nội dung (`generation`) và quản lý phiên học (`study_sessions`).

## Các module đã triển khai

- `study_sessions.py`: Quản lý phiên ẩn danh bằng token Bearer ngẫu nhiên (lưu SHA-256 hash trong `data/runtime/study_sessions.sqlite3`), ánh xạ sang scope cô lập (`workspace_id=session-<hex>`, `corpus_id=study-sessions`), kiểm tra path traversal/symlink và dọn phiên hết hạn theo TTL.
- `ingestion_flow.py`: Điều phối luồng nạp tài liệu upload: kiểm tra file PDF/DOCX hợp lệ → B1 (`parse_document` → `clean_text` → `chunk_text` → `is_valid_chunk_text` → `build_chunk`) → C1 (`build_index`) → xuất file debug chunks khi bật `EXPORT_DEBUG_CHUNKS`.
- `intent_router.py`: Phân tích câu hỏi Chat thành `ChatQueryPlan` bằng rule/alias song ngữ Việt–Anh (`comparison`, `overview`, `explanation`, `simple`), tách các đối tượng so sánh và giới hạn tối đa `MAX_CHAT_RETRIEVALS = 4` lượt tìm kiếm.
- `chat_retrieval.py`: Thực thi truy xuất có ràng buộc cho Chat, lọc các đoạn bám sát chủ đề (`_anchors`, `_confirmed`), giữ bản đồ phủ bằng chứng (`covered`, `missing`, `unsearched`) và lý do thiếu (`no_results`, `off_topic`, `weak_evidence`).
- `study_evidence.py`: Lọc chứng cứ đa dạng theo chủ đề/chương (`diverse_evidence`, `quiz_topic_filter`) cho Quiz và quét inventory theo scope (`curriculum_inventory`) cho Study Roadmap.
- `request_flow.py`: Cung cấp budget timeout theo tác vụ (`study_request_budget`), gọi retrieval bất đồng bộ với fallback `hybrid_rerank` → `hybrid_rrf` khi gặp lỗi CUDA/OOM, và điều phối retrieval cho Chat, Quiz, Roadmap.
- `debug_chunks.py`: Ghi và dọn file JSONL kiểm tra chất lượng chunk theo từng `workspace_id` / `document_id`.

## Điểm chưa hoàn thiện

- Chưa tích hợp bước kiểm duyệt an toàn (`backend/app/safety/guardrail.py`) vào đầu luồng `request_flow.py` (do module D2 hiện còn rỗng).
- Chưa có nhánh hỏi lại làm rõ (`clarification path`) khi câu hỏi quá mơ hồ.
