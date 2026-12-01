# Corpus — D1

Thư mục quản lý kho tài liệu gốc DSA (`dataset_raw/`) và phiên bản đã làm sạch/chia đoạn (`dataset_clean/`) phục vụ lập chỉ mục benchmark và phát triển hệ thống.

## Hiện trạng dữ liệu thực tế

Theo kết quả chạy `data/corpus/run_pipeline.py` được ghi lại trong `data/corpus/dataset_clean/pipeline_report.json`:

| Thư mục con | Định dạng / Ngôn ngữ | Số file | Số chunks hợp lệ | Trạng thái |
| --- | --- | ---: | ---: | --- |
| `dataset_raw/docx_Files/end_docx/` | DOCX (Tiếng Anh) | 6 | 31 | Đã xử lý (0 lỗi) |
| `dataset_raw/docx_Files/vie_docx/` | DOCX (Tiếng Việt) | 7 | 175 | Đã xử lý (0 lỗi) |
| `dataset_raw/pdf_Files/eng_pdf/` | PDF (Tiếng Anh) | 20 | 491 | Đã xử lý (0 lỗi) |
| `dataset_raw/pdf_Files/vie_pdf/` | PDF (Tiếng Việt) | 21 | 5,244 | Đã xử lý (0 lỗi) |
| **Tổng cộng** | **54 tài liệu PDF/DOCX** | **54** | **5,941** | **21.31 giây** |

File đầu ra chuẩn hóa đặt tại `dataset_clean/chunks_all.jsonl` (theo schema `DocumentChunk`).

## Lưu ý & phần cần bổ sung

- Tách biệt hoàn toàn dữ liệu corpus đánh giá (`workspace_id=research`, `corpus_id=benchmark-v1`) với dữ liệu upload theo phiên của người dùng (`data/runtime/`). Upload/Delete API chặn chỉnh sửa trực tiếp scope benchmark (`HTTP 403`).
- **Chưa hoàn thiện provenance nguồn gốc:** Hiện chưa có bảng kê nguồn xuất xứ gốc (tác giả/giáo trình/URL/license) của 54 file trong `dataset_raw/`; cần Team D1 bổ sung bảng metadata nguồn để đáp ứng đầy đủ tiêu chí R3 (*documented provenance*).
