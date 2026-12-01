# Kiểm thử

Thư mục kiểm thử tự động của dự án (dùng `pytest` với `conftest.py` tự thêm `backend/` vào `sys.path`):

- `unit/`: 12 file test với tổng cộng 130 hàm `test_*` kiểm tra từng module độc lập (dùng provider/client giả lập để chạy nhanh và tái lập).
- `integration/`: 9 file test với tổng cộng 34 hàm `test_*` kiểm tra luồng kết nối API, lifecycle tài liệu, cách ly phiên học, cấu hình production và benchmark/annotation pipeline.
- `fixtures/`: Dữ liệu kiểm thử nhỏ; hiện mới có tài liệu hướng dẫn (các fixture chủ yếu được tạo trực tiếp trong từng file test).
- Smoke scripts ở cấp `tests/`:
  - `smoke_backend_integration.py`: Kiểm tra khởi tạo `RetrievalEngine` và truy vấn thật.
  - `smoke_reranker.py`: Đo thử `BAAI/bge-reranker-v2-m3` trên tập câu hỏi mẫu.
  - `smoke_groq.py`: Kiểm tra Chat, Quiz và Roadmap với Groq API thật (trả exit code `77` nếu thiếu `GROQ_API_KEY`).

## Cách chạy

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
