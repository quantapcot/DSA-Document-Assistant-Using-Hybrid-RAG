# Dữ liệu khi chạy

Thư mục này chứa toàn bộ dữ liệu phát sinh khi vận hành hệ thống và được `.gitignore` loại trừ (trừ các file `README.md`):

- `study_sessions.sqlite3`: Registry lưu hash token phiên học và hạn dùng TTL (`orchestration/study_sessions.py`).
- `sessions/<workspace_id>/uploads/`: File upload tạm của từng phiên ẩn danh (tự động xóa khi hết hạn hoặc thu hồi phiên).
- `qdrant_local/`: Lưu trữ Qdrant local khi chạy `qdrant_mode: local`.
- `debug_chunks/`: Xuất hiện khi bật `EXPORT_DEBUG_CHUNKS=true` để kiểm tra chất lượng chunking.
- `uploads/`, `processed/`, `indexes/`: Thư mục cho scope legacy hoặc công cụ phụ trợ trước khi chuyển sang quản lý theo `sessions/`.
