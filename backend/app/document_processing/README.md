# Xử lý tài liệu — B1

Module này chịu trách nhiệm chuyển đổi tài liệu đầu vào (PDF/DOCX) thành danh sách `DocumentChunk` (`app.schemas.contracts.DocumentChunk`) đã được làm sạch và giữ nguyên provenance (`filename`, `page`, `section`, `chunk_id`, `document_id`, `metadata`).

## Các thành phần đã triển khai

- `document_parser.py`: Đọc PDF theo từng trang bằng PyMuPDF (`fitz`) và đọc DOCX theo nhóm heading cấp 1 (`python-docx`) thành `PageText(page, raw_text, file_type)`.
- `text_cleaner.py`: Chuẩn hóa Unicode NFC (xử lý dấu tiếng Việt tổ hợp), loại ký tự điều khiển, nối từ ngắt dòng gạch nối (`struc-\nture` → `structure`), chuẩn hóa bullet, xóa header/footer/số trang lặp và lọc nhiễu qua `is_valid_chunk_text()`.
- `chunker.py`: Recursive chunking theo thứ tự `\n\n` → `\n` → `. ` → ` ` → ký tự với `chunk_size=512`, `chunk_overlap=100`, trích xuất tiêu đề mục làm `section`.
- `metadata.py`: Đóng gói `DocumentChunk` với `document_id` chuẩn hóa từ tên file và `chunk_id` SHA-1 rút gọn. Khi chạy qua `orchestration/ingestion_flow.py`, `document_id` và `chunk_id` được băm SHA-256 theo tên file gốc để tránh trùng giữa các file upload cùng stem.

## Ranh giới trách nhiệm

- Không gọi LLM, không quản lý VectorDB (`retrieval/indexing.py` phụ trách), và không xử lý HTTP upload (`api/routes/upload.py` và `orchestration/ingestion_flow.py` phụ trách).
- Pipeline batch cho corpus benchmark nằm tại `data/corpus/run_pipeline.py` (đã xử lý 54/54 file tạo 5,941 chunks trong `data/corpus/dataset_clean/chunks_all.jsonl`).
