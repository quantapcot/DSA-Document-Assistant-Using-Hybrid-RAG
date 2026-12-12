# STATE 6.8.3 — QUIZ GENERATION QUALITY IMPLEMENTATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `PARTIAL` (`OFFLINE VERIFIED`, Live `G4-12` / `G4-13` / `QZ_08` `NOT VERIFIED`)  
**Số lần gọi Live LLM:** `0`  

---

## 1. Bối cảnh & Đối chiếu Baseline State 4

Các tài liệu đánh giá State 4 ghi nhận bốn chỉ số trên các tập con khác nhau — báo cáo này phân tách rõ để tránh nhầm lẫn:

| Chỉ số Baseline | Tập con / Nguồn | Ý nghĩa chính xác |
|---|---|---|
| **`1/8`** (`1/4` S2, `0/4` S3) | `task7_consolidated_summary.json` | Tỷ lệ bộ quiz **5/5 câu hoàn chỉnh** (clean 5-question sets) trên Option B; `0/4` S3 do `invalid_output` + `quota_exceeded`. |
| **`9/15`** (`58.33%`–`60%` joint) | Day 3/4 partial topic sets | Tỷ lệ câu đạt joint content + grounding trên 3 chủ đề (`BST`, `AVL`, `QS`/`MS`). |
| **`13/40`** | `STATE4_ROOT_CAUSE_BACKLOG.md` (Day 5) | Tổng số slot đạt joint PASS trên 40 slots đánh giá (`G4-13`). |
| **`QZ_08 = 0/5`** | State 4 broad-topic failure | Chủ đề tổng quát rộng bị fail toàn bộ do thiếu evidence/quote matching và lỗi điều kiện tiên quyết. |

### Nguyên nhân gốc rễ đã xác định (`P0-04`, `P1-02`)
1. **Đáp án trùng ý nghĩa / đồng thời đúng** (`#03`, `#28`): Kiểm tra exact normalized string không phát hiện được hai lựa chọn diễn đạt khác từ nhưng cùng nội dung (ví dụ `"Hàng đợi ưu tiên dùng min heap"` vs `"Hàng đợi ưu tiên dùng heap min"`).
2. **Thiếu deterministic solver cho Stack/Queue, Binary Search trace, Insertion Sort pass & Canonical Complexity**: Các câu tính toán/truy vết giao cho LLM dễ sai dấu, sai thứ tự hoặc thiếu điều kiện tiên quyết (`#02`, `#05`, `#19`, `#21`, `#23`).
3. **Sửa chữa từng phần & quản lý header Groq 429/TPM**: Chuỗi 6–12 calls dễ đụng `429` hoặc `invalid_output` khi thiếu parsing header duration dạng `"12s"`, `"1m5s"`, `"500ms"`.

---

## 2. Thay đổi đã triển khai

### 2.1. Mở rộng Deterministic Solvers (`backend/app/generation/quiz_solvers.py`)
- Thêm 4 solver tất định thuần Python (không thực thi code người dùng hay LLM):
  - `solve_stack_ops(ops)`: mô phỏng `push`/`pop` LIFO.
  - `solve_queue_ops(ops)`: mô phỏng `enqueue`/`dequeue` FIFO.
  - `solve_binary_search_trace(arr, target)`: truy vết dãy chỉ số `mid` (0-based, `l + (r - l) // 2`).
  - `solve_insertion_sort_pass(arr, pass_idx)`: trạng thái mảng sau lượt chèn thứ `pass_idx`.
- Mở rộng `_CANONICAL_COMPLEXITY` cho `dijkstra`, `bellman_ford`, `hash_table`, `stack_push_pop`, `queue_enqueue_dequeue`.
- Tích hợp vào `SUPPORTED_SOLVERS`, `verify_deterministic_problem()`, và `build_deterministic_questions()`.
- Trong `backend/app/generation/quiz_generator.py`, truyền `pending[1:]` khi `len(pending) >= 2` để giữ `slot 1` cho câu hỏi khái niệm do LLM sinh (bảo toàn tương thích pipeline hiện hữu) và phân bổ câu hỏi tính toán/truy vết tất định vào `slot >= 2`.

### 2.2. Lọc trùng ý nghĩa & Chuẩn hóa Prompt (`backend/app/generation/quiz_generator.py`)
- Bổ sung `_options_semantically_overlapping(options)`:
  - Tính Jaccard similarity trên tập từ đã chuẩn hóa (`>= 0.72`) để loại các phương án trùng ý nghĩa.
  - Bảo toàn ngoại lệ cho các biểu thức Big-O / số học phân biệt (`O(log n)` vs `O(n)` vs `O(n log n)` vs `O(1)`).
- Tăng cường instruction trong `_draft_batch()` về điều kiện tiên quyết thuật toán, tách biệt câu hỏi lý thuyết với câu hỏi tính toán/truy vết, và tính loại trừ lẫn nhau của 4 phương án.

### 2.3. Chống chịu Provider & Parsing Header Duration (`backend/app/generation/llm_client.py`)
- Bổ sung `_parse_duration_seconds(raw)` hỗ trợ `"12s"`, `"1m5s"`, `"500ms"` và số thực.
- Cập nhật `_retry_after(error)` đọc `retry-after`, `x-ratelimit-reset-tokens`, `x-ratelimit-reset-requests` từ HTTP response headers.
- Phân tách rõ `quota_exceeded` (dừng ngay, không retry vô ích) với `rate_limit` / `provider_unavailable` (retry có kiểm soát).

---

## 3. Phạm vi KHÔNG thay đổi (Tuân thủ ràng buộc)
- `0` live Groq/LLM calls.
- Không sửa `backend/app/tutor/`, Frontend, frozen State 4 artifacts, chunking `512/100`, hoặc E5/BGE config.
- Không thêm persistent quiz history (thuộc State 6.7).
- Không tích hợp Judge State 6.5.
