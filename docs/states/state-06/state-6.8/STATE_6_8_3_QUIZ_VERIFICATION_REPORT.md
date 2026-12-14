# STATE 6.8.3 — QUIZ VERIFICATION REPORT (OFFLINE SCOPE)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái nghiệm thu:** `PARTIAL` (`OFFLINE VERIFIED`; Live `G4-12`, `G4-13`, `QZ_08` = `NOT VERIFIED`)  
**Số lần gọi Live LLM:** `0`  

---

## 1. Kết quả kiểm thử Unit Test State 6.8.3

Tệp kiểm thử: `tests/unit/test_state683_quiz_quality.py` (`6/6 PASS`, `0.97s`):

| Test Case | Mục tiêu kiểm chứng | Kết quả |
|---|---|---|
| `test_deterministic_solvers_stack_queue_binary_search_insertion_sort_and_complexity` | `solve_stack_ops`, `solve_queue_ops`, `solve_binary_search_trace`, `solve_insertion_sort_pass`, `verify_deterministic_problem` | **PASS** |
| `test_build_deterministic_questions_covers_stack_binary_search_and_sorting` | Sinh câu hỏi tất định có quote/citation hợp lệ từ evidence tổng hợp cho Stack, Binary Search, Insertion Sort | **PASS** |
| `test_semantic_option_overlap_and_candidate_validation_rejects_bad_rows` | `_options_semantically_overlapping` loại trùng ý nghĩa nhưng giữ các biểu thức Big-O phân biệt; `_candidates` loại citations vượt nguồn & index sai | **PASS** |
| `test_quiz_bounded_repair_keeps_valid_slots_and_reports_partial_set` | Giữ lại slot 1 đã đạt khi slot 2 fail quote-check, pass 2 chỉ repair `[2]`, trả `requested_count=2`, `generated_count=1`, `generation_error="invalid_output"` | **PASS** |
| `test_provider_resilience_duration_header_parsing_and_quota_classification` | `_parse_duration_seconds` (`12s`, `1m5s`, `500ms`), `_retry_after` từ `x-ratelimit-reset-tokens`, `classify_error` phân biệt `quota_exceeded` / `rate_limit` / `provider_unavailable` | **PASS** |
| `test_quiz_abstention_timeout_and_hidden_source_rejection` | Evidence rỗng trả `abstained` (`generated_count=0`); `_HIDDEN_REFERENCE` loại câu hỏi lộ nguồn `"Theo tài liệu"`; `LLMError("timeout")` trả `generation_mode="unavailable"`, `generation_error="timeout"` | **PASS** |

---

## 2. Kết quả kiểm thử tương thích & Regression Quiz hiện có

`tests/unit/test_generation_fixes.py` + `tests/unit/test_state3_chat_coreference.py` + `tests/unit/test_state683_quiz_quality.py`: **`39/39 PASS` (`4.65s`)**, bảo toàn toàn bộ hành vi `/api/quiz`, slot allocation và abstention hiện hữu.

Full offline regression (`tests/unit`, `tests/integration`, `tests/practice/test_schemas.py`, `tests/tutor`, `tests/test_state4_*.py`, loại trừ `tests/tutor/test_tutor_postgres.py`): **`721 passed, 0 failed, 0 errors` (`31.78s`)**.

---

## 3. Hạng mục chưa xác minh (Ngoài phạm vi Offline)

| Gate / Chỉ số | Target | Trạng thái hiện tại | Ghi chú |
|---|---|---|---|
| **G4-12** (Quiz 5-question yield & groundedness) | `>= 80%` | **`NOT VERIFIED`** | Chờ chạy `docs/STATE_6_8_3_LIVE_EVALUATION_PLAN.md` |
| **G4-13** (Joint content + grounding PASS) | `>= 80%` | **`NOT VERIFIED`** | Chờ chạy `docs/STATE_6_8_3_LIVE_EVALUATION_PLAN.md` |
| **QZ_08** (Broad-topic coverage) | Pass không lỗi nguồn | **`NOT VERIFIED`** | Chờ đánh giá live có ngân sách |
