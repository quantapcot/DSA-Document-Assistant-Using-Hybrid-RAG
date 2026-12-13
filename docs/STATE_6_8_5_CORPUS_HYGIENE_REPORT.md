# STATE 6.8.5 — CORPUS HYGIENE & ACADEMIC SOURCE DEFECT REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED` (Offline + Isolated Real Qdrant `v1.20.3` Scope; `0` live LLM calls)  

---

## 1. Cải tiến Corpus Hygiene (`backend/app/document_processing/text_cleaner.py`)
Giữ nguyên chiến lược phân đoạn **Recursive `512/100`**, không thay đổi `E5-small` hay `BGE reranker`.

### Nội dung được làm sạch trước chunking
1. **Repeated Running Headers / Footers (`detect_repeated_headers_footers`):** Tự động phát hiện các dòng đầu/cuối trang lặp lại trên `>= 3` trang (`>= 40%` số trang, `len <= 90` ký tự) chỉ khi trang có ít nhất 3 dòng nội dung thực sự (tránh xóa nhầm trang ngắn chỉ có 1–2 dòng).
2. **Website / Studeersnel / StuDocu Boilerplate:** Loại `Studeersnel`, `StuDocu`, `Course Hero`, `Scribd`, `lOMoARcPSD|...`, `Downloaded by ...`, `not sponsored or endorsed by any college`, `All rights reserved`, `Error! Bookmark not defined`.
3. **Page-Number & TOC Noise:** Loại `Trang X`, `Page X of Y`, `- X -`, dòng chỉ chứa số, và dòng mục lục có dấu chấm dẫn (`.... 12`).
4. **Consecutive Duplicate Lines / Headings:** Gộp các dòng lặp liên tiếp sinh ra bởi bộ trích xuất PDF/DOCX.
5. **Unicode & Control-Char Normalization:** Chuẩn hóa Unicode `NFC` (bảo toàn dấu tiếng Việt) và loại soft hyphen `\u00ad` / ký tự điều khiển.

### Nội dung được bảo toàn tuyệt đối
- **Fenced code blocks (` ```...``` `) và indented code/pseudocode (`>= 4` spaces hoặc `\t`):** Không rút gọn khoảng trắng ngang, không nối hyphen, không xóa nội dung bên trong code.
- **Biểu thức toán học / Big-O (`O(n log n)`, `Θ(...)`, `Ω(...)`), dấu tiếng Việt, điều kiện tiên quyết thuật toán.**
- **Các dòng chứa từ khóa `Goal:`, `Tips:`, `Summary:` có nội dung học thuật thực sự:** Không bị xóa bừa.
- **Tương thích ngược:** Giữ nguyên hàm `clean_text()` và hằng `_HEADER_FOOTER_PATTERNS` cho `evaluation/corpus/shared_preprocessor.py`.

### Cleaning Audit Statistics (`CleaningAuditStats`)
Mỗi lần nạp tài liệu xuất bộ đếm minh bạch (`cleaning_audit`) gồm: `pages_total`, `empty_pages_skipped`, `repeated_headers_footers_removed`, `page_number_lines_removed`, `boilerplate_lines_removed`, `toc_lines_removed`, `duplicate_lines_removed`, `code_blocks_preserved`, `chars_before`, `chars_after`.

---

## 2. Xử lý Lỗi Học thuật từ Tài liệu Nguồn (`backend/app/document_processing/source_quality.py`)

### Phân tách 4 lớp lỗi
- **`source_content_defect`:** Lỗi có sẵn trong văn bản nguồn (ví dụ `RM_03.T21` đánh đồng FIFO Queue với Stack LIFO hoặc Priority Queue).
- **`extraction_error`**, **`retrieval_error`**, **`generation_error`:** Các lớp lỗi tách biệt của pipeline, không đánh đồng với lỗi nguồn.

### Cơ chế Non-Destructive Defect Detection & Provenance
- **Không bao giờ tự sửa nguyên văn tài liệu người dùng hay frozen evaluation corpus.**
- `inspect_passage_source_quality()` và `assess_passages_source_quality()` gắn cảnh báo kèm provenance đầy đủ (`defect_id`, `defect_category`, `severity`, `reason`, `chunk_id`, `filename`, `page`, `passage_sha256`, `advisory_only=True`):
  - `SRC_DEFECT_RM03_T21_QUEUE_CONFLATION`: phát hiện đánh đồng FIFO Queue với Stack (LIFO) / Priority Queue.
  - `SRC_DEFECT_DIJKSTRA_NEGATIVE_WEIGHT`: phát hiện khẳng định Dijkstra chuẩn hoạt động đúng với cạnh trọng số âm.
  - `KNOWN_DEFECTIVE_PASSAGE_HASHES`: registry SHA-256 mở rộng cho các đoạn lỗi nguồn đã xác nhận.
- `assess_passages_source_quality()` tách `safe_passages` (loại các đoạn đã xác nhận lỗi khỏi bằng chứng khẳng định) đồng thời luôn đính kèm `ADVISORY_LIMITATION_NOTE` khẳng định rõ heuristic không thể xác minh tính chính xác học thuật của mọi tài liệu.
