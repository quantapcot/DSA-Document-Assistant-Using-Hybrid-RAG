# STATE 6.8.3 — TARGETED LIVE QUIZ EVALUATION PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `PLAN READY — NOT EXECUTED` (`0` live calls trong State 6.8.3)  
**Mục tiêu:** Đánh giá `G4-12`, `G4-13` và `QZ_08` sau khi có phê duyệt ngân sách live LLM.

---

## 1. Tập đánh giá & Đối chiếu Baseline

| Tập đánh giá | Số lượng | Baseline State 4 | Target State 6.8.3 |
|---|---|---|---|
| **G4-12 / G4-13 Core Topics** (`BST`, `AVL`, `QuickSort`, `MergeSort`, `Stack & Queue`, `Hash Table`, `Binary Search`, `Dijkstra`) | `8` runs × `5` câu = `40` slots | `1/8` clean `5/5` sets; `9/15` (`58.33%`) partial; `13/40` joint PASS | **Yield `>= 80%`**, **Joint PASS `>= 80%`**, `0` đáp án trùng |
| **QZ_08 Broad Topic** | `1`–`2` runs | `0/5` (`0%`) | Không fail do lỗi quote/citation |
| **Regression Spot Check** (`HO20` / `S3` sample) | `2`–`3` runs | — | Xác nhận không hồi quy abstention |

---

## 2. Ngân sách & Điều tiết Groq TPM/RPM

- **Ước lượng số lần gọi API:** ~`12`–`18` quiz runs (~`60`–`90` LLM stage calls, ~`90k`–`140k` tokens tổng cộng tùy số lượt repair).
- **Concurrency:** `1` (tuần tự tuyệt đối để tránh tranh chấp TPM rolling window).
- **Admission & Header-Driven Pacing:**
  - Tính tổng token reservation thực tế trước mỗi call (input prompt + evidence + schema + max completion).
  - Đọc `x-ratelimit-remaining-tokens`, `x-ratelimit-reset-tokens` (`_parse_duration_seconds`), `retry-after` để nghỉ đúng thời gian reset thay vì dùng sleep cố định.
- **Điều kiện dừng bắt buộc (Stop Conditions):**
  1. Gặp `quota_exceeded` (TPD/daily limit): dừng ngay, lưu checkpoint.
  2. `2` lần lỗi transient `provider_unavailable` liên tiếp sau retry: tạm dừng phiên.
- **Checkpoint / Resume:** Lưu kết quả từng topic theo `topic_id` vào file JSON trung gian để resume mà không chạy lại các topic đã hoàn tất.

---

## 3. Rubric Chấm Điểm

Mỗi câu hỏi trong set được chấm theo 4 tiêu chí nhị phân (`PASS`/`FAIL`):
1. **Academic Correctness:** Đáp án đúng chính xác theo lý thuyết DSA và điều kiện tiên quyết.
2. **Option Uniqueness:** 4 phương án loại trừ lẫn nhau, không có 2 phương án đồng thời đúng.
3. **Evidence Grounding:** Trích dẫn (`evidence`) tồn tại thực tế và hỗ trợ nội dung giải thích.
4. **Deterministic Consistency:** Nếu có `problem_spec`, kết quả khớp 100% với `quiz_solvers.py`.
