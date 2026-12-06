# Bốn màn hình — A2

`frontend/app.py` quản lý phiên học ẩn danh (tạo/gia hạn/xóa phiên qua Bearer token) và điều hướng sang 4 màn hình chức năng trong thư mục này thông qua `frontend/api_client.py` (không import code backend trực tiếp).

## Các màn hình đã triển khai

- `chat_ui.py`: Giao diện hỏi đáp DSA kèm gợi ý câu hỏi mẫu, hiển thị câu trả lời, chế độ `llm` / `extractive` / `abstained`, điểm hỗ trợ nguồn (`confidence_score`), độ trễ API (`X-Process-Time-MS`) và danh sách trích dẫn (`filename`, `page`, `section`, `snippet`).
- `upload_ui.py`: Giao diện gồm 2 tab — **Nạp tài liệu** (upload tuần tự tối đa 10 file PDF/DOCX, 15 MB/file, thay thế file trùng tên) và **Quản lý kho** (tìm nhanh, xem số trang/chunks/dung lượng, xác nhận xóa tài liệu).
- `quiz_ui.py`: Giao diện tạo bài trắc nghiệm theo chủ đề đơn lẻ (1–5 câu), làm bài trắc nghiệm 4 lựa chọn, chấm điểm, gợi ý chủ đề cần ôn lại và mở xem đoạn trích dẫn xác minh cho từng câu.
- `revision_ui.py`: Giao diện **Kế hoạch học tập** (Roadmap theo chủ đề), hiển thị các bước học theo thứ tự tiên quyết gồm mục tiêu và kiến thức trọng tâm từ tài liệu trong phiên.
