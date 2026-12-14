# STATE 6.8.5 — DOCUMENT MANAGEMENT & GOVERNANCE HARDENING REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED` (Offline + Isolated Real Qdrant `v1.20.3` Scope; `0` live LLM calls)  

---

## 1. Audit Vòng đời Tài liệu (Upload → Delete)
Đã rà soát toàn bộ chuỗi:
`upload.py` → `ingestion_flow.py` → `document_parser.py` → `text_cleaner.py` → `chunker.py` → `indexing.py` → `documents.py` → `debug_chunks.py` → `concept_inventory.py` → `hybrid_search.py` → `study_sessions.py`.

### Lỗ hổng & Điểm yếu phát hiện được trong Audit
1. **Lỗ hổng bảo vệ System Knowledge Base (`upload.py`):** `validate_mutable_scope()` trước đây chỉ chặn `("benchmark-v1", "research")` và `("dsa-eval-v1", "evaluation")`, **chưa chặn `("system_dsa_v1", "system_dsa_knowledge")`** — cho phép API upload/delete ghi đè hoặc xóa nhầm Approved System KB v1.1.0.
2. **Thiếu kiểm tra magic bytes PDF & ký tự điều khiển trong filename:** `ingestion_flow.py` chỉ kiểm tra `is_zipfile()` cho `.docx`, chưa kiểm tra header `%PDF-` cho `.pdf`; `upload.py` chưa chặn NUL byte `\x00` / control chars / tên file quá dài (`> 200` ký tự).
3. **Thiếu `document_sha256` và cảnh báo trùng nội dung:** Metadata tài liệu chưa lưu SHA-256 nội dung thô nên không phân biệt được re-upload giống hệt nội dung với re-upload cập nhật, và `GET /api/documents` chưa trả `document_sha256`, `embedding_model`, `source_quality_warning_count`.

---

## 2. Cải tiến đã Triển khai

### 2.1. Quản trị 3 Lớp Corpus & Bảo vệ System KB (`backend/app/api/routes/upload.py`)
- Bảo toàn nghiêm ngặt 3 lớp corpus độc lập:
  1. **Frozen Evaluation Corpus** (`benchmark-v1` / `research`, `dsa-eval-v1` / `evaluation`) — **Read-only (`403`)**.
  2. **Approved System DSA Knowledge Base v1.1.0** (`system_dsa_v1` / `system_dsa_knowledge`) — **Read-only (`403`)**, không tự động sửa hoặc reindex, không bị ảnh hưởng bởi session cleanup (`session-temp`).
  3. **Personal Document Corpus** (session/user scopes) — mutable trong phạm vi khóa `scope_mutation_lock`.
- Không đưa 54 tài liệu nghiên cứu chưa xác minh bản quyền vào System Knowledge Base.

### 2.2. Bảo mật & Tính toàn vẹn Dữ liệu (`upload.py`, `ingestion_flow.py`, `documents.py`)
- `_sanitize_upload_filename()`: chặn NUL bytes, control chars, `.` / `..`, độ dài `> 200`, và chuẩn hóa path traversal (`../../evil.pdf -> evil.pdf`).
- Kiểm tra magic bytes `%PDF-` trong 1024 byte đầu của file `.pdf` (trả `400 InvalidDocumentError` với file giả mạo/hỏng) và `is_zipfile()` cho `.docx`.
- Lưu `document_sha256` trong metadata; trả `duplicate_content: bool` cùng `replaced: bool` và `cleaning_audit` trong phản hồi `POST /api/upload`.
- `GET /api/documents` trả thêm `document_sha256`, `embedding_model`, `source_quality_warning_count` (giữ nguyên toàn bộ trường hiện có, không thay đổi hợp đồng Frontend).
- `DELETE /api/documents/{document_id}`:
  - Từ chối `document_id` rỗng/control chars (`400`) và scope read-only (`403`).
  - Xóa đồng bộ dưới `scope_mutation_lock`: Qdrant points → BM25 cache invalidation → Concept Inventory cache invalidation → debug chunk snapshot (`remove_debug_document`) → file vật lý trên đĩa.
  - Gọi lại lần 2 trả `404` nhất quán (idempotent); lỗi khi nạp xóa sạch file tạm và rollback Qdrant snapshot trong `_commit_index()`.
- Giữ nguyên mô hình truy cập theo session hiện hành (account-scoped ownership thuộc State 6.7).
