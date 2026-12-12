# STATE 6.8.3 — TARGETED LIVE QUIZ EVALUATION PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `PLAN READY — NOT EXECUTED` (`0` live calls trong State 6.8.3)  
**Mục tiêu:** Đánh giá `G4-12`, `G4-13` và `QZ_08` sau khi có phê duyệt ngân sách live LLM.

---

## 1. Tập đánh giá & Đối chiếu Baseline

| Tập đánh giá / Gate (`C56`) | Số lượng / Denominator | Baseline State 4 (Authoritative) | Target Chính thức (State 4 Matrix) |
|---|---|---|---|
| **G4-12 — Clean Complete 5-Question Sets** (`BST`, `AVL`, `QuickSort`, `MergeSort`, `Stack & Queue`, `Hash Table`, `Binary Search`, `Dijkstra`) | `8` sets × `5` câu | `1/8` clean `5/5` sets (`1/4` ở Day 3) | **`>= 6/8` (`>= 75%`)** clean complete sets đạt QA |
| **G4-13 — Joint Content + Grounding PASS** | `40` question slots | `13/40` (`32.5%`) Day 5; `9/15` (`60.0%`) Day 3 partial | **`>= 32/40` (`>= 80%`)** joint PASS; `0` duplicate/simultaneously valid options (`#03`, `#28`) |
| **QZ_08 — Broad Topic Regression** | `1`–`2` runs (`5` câu/run) | `0/5` (`0%`) | Không fail toàn bộ do lỗi quote/citation hoặc thiếu precondition |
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
