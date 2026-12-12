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
| **`1/8`** (`1/4` ở Day 3 checkpoint; `1/8` trên cả hai nhánh ở Day 5) | `STATE4_DRAFT_QUALITY_GATE_UPDATE.md` & `STATE4_ROOT_CAUSE_BACKLOG.md` | Tỷ lệ bộ quiz **5/5 câu hoàn chỉnh đạt QA (`G4-12`)**; target chính thức là **`>= 6/8` (`>= 75%`)** clean complete sets. |
| **`9/15`** (`60.0%` joint trên 15 câu đã chạy ở Day 3) | `STATE4_DRAFT_QUALITY_GATE_UPDATE.md` | Tỷ lệ câu đạt joint content + grounding tại checkpoint trung gian Day 3 (`Content PASS 13/15`, `Joint PASS 9/15`, grounding `58.33%`). |
| **`13/40`** (`32.5%` trên 40 slots ở Day 5) | `STATE4_ROOT_CAUSE_BACKLOG.md` (Day 5) | Tổng số câu đạt **Joint content + grounding PASS (`G4-13`)** trên 40 slots; target chính thức là **`>= 32/40` (`>= 80%`)**. |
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
- Mở rộng `_CANONICAL_COMPLEXITY` cho `dijkstra` *(binary min-heap, trọng số không âm)*, `bellman_ford` *(danh sách cạnh/kề, `O(V * E)`)*, `hash_table` *(expected `O(1)` dưới giả định hàm băm đều & hệ số tải bị chặn, worst-case `O(n)`)*, `stack_push_pop` & `queue_enqueue_dequeue` *(`O(1)` trên danh sách liên kết/deque hoặc amortized `O(1)` trên mảng động)*.
- **Kiểm tra kiểu số nguyên nghiêm ngặt (`C54`):** Bổ sung `_require_int()` và `_require_int_seq()` để từ chối `float` và `bool` (không âm thầm ép `2.7 -> 2` hoặc `True -> 1` qua `int()`).
- Tích hợp vào `SUPPORTED_SOLVERS`, `verify_deterministic_problem()`, và `build_deterministic_questions()`.
- Bảo toàn truyền `pending` vào `build_deterministic_questions()` và siết điều kiện evidence cho Binary Search (`mid`/`index`/`chỉ số`/`chia đôi`/`giữa`) để không phá vỡ test hiện hữu.

### 2.2. Lọc trùng ý nghĩa & Chuẩn hóa Prompt (`backend/app/generation/quiz_generator.py`)
- Bổ sung `_options_semantically_overlapping(options)` (`C54`):
  - **Heuristic lexical overlap:** Tính Jaccard similarity trên tập từ đã chuẩn hóa (`len >= 4`, ngưỡng thực tế **`>= 0.85`** trong `quiz_generator.py`, đồng bộ lại từ ghi nhận sai `0.72` trước đó) để lọc nhanh các phương án diễn đạt gần trùng.
  - Bảo toàn ngoại lệ cho các biểu thức Big-O / số học phân biệt (`O(log n)` vs `O(n)` vs `O(n log n)` vs `O(1)`).
  - **Giới hạn rõ ràng:** Heuristic Jaccard `>= 0.85` chỉ bắt được phương án lặp từ cao; các phương án đồng nghĩa nhưng ít từ trùng (semantic paraphrase) vẫn phải dựa vào tầng `quiz.checker` (`unique_answer=True`) và đánh giá live (`G4-13`).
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
