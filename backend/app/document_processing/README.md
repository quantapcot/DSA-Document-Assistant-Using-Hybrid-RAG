# Document Processing (`backend/app/document_processing/`)

Phân hệ trích xuất, OCR song ngữ, làm sạch, phân đoạn và kiểm tra chất lượng nguồn tài liệu DSA:

- `document_parser.py`: PyMuPDF (2-Pass Priority: native text + full-page scan trước, sau đó lọc ảnh nhiễu phẳng/banner/logo lặp và OCR ảnh nhúng), python-docx (XML body-order giữ thứ tự bảng & ảnh) và PIL cho ảnh PNG/JPG/JPEG.
- `ocr_engine.py`: EasyOCR song ngữ (`vi,en`, thread-safe lazy LRU, GPU/CPU fallback có `torch.cuda.empty_cache()`) kèm tùy chọn dự phòng `pytesseract`.
- `text_cleaner.py`: chuẩn hóa Unicode NFC, lọc header/footer lặp, bảo toàn khối code và giữ nguyên metadata OCR.
- `chunker.py`: mặc định `chunk_text()` (512 ký tự / 100 ký tự overlap); tùy chọn nghiên cứu `chunk_text_token_aware()` (112 / 20 tokens).
- `metadata.py` & `source_quality.py`: xây dựng `DocumentChunk` và gắn cảnh báo lỗi học thuật không phá hủy.
