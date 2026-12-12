# STATE 6.6.2A — STATIC CODE ANALYSIS (`debug_assistance` & `code_review`) IMPLEMENTATION REPORT

**Ngày lập báo cáo:** `2026-12-12` (UTC+7)  
**Trạng thái State 6.6.2A:** **`VERIFIED`** *(Hoàn tất triển khai phân tích tĩnh độc lập với Judge, `58/58` Tutor tests gồm `4` real PostgreSQL tests PASS, toàn bộ regression suite PASS với `0` regressions, `0` live LLM calls).*  
**Trạng thái State 6.6.2B (Real Judge Integration):** **`BLOCKED`** *(State 6.5 vẫn `HANDOVER PENDING` trên GitHub).*  
**Trạng thái State 6.6.2 tổng thể:** **`PARTIAL`** *(chưa thể `COMPLETED` khi `6.6.2B` chưa hoàn thành).*  
**Nhánh làm việc:** `feat/state-6-support` (trên nền Checkpoint B `5de7dd05c3116f02be68dc54bdf4e8f8b0f1b7d4`; chưa commit/push phần 6.6.2A chờ Project Owner review).

---

## 1. Kiến trúc State 6.6.2A & Ranh giới Tạm thời với State 6.5 (Judge)

- **Chế độ mới kích hoạt (`2`):**
  1. `debug_assistance` — Phân tích tĩnh nghi vấn lỗi cú pháp, lỗi logic, điều kiện dừng, off-by-one, edge cases, index boundaries, integer overflow (`int` 32-bit vs `long long`), recursion base cases và các lỗi thường gặp Python/C++.
  2. `code_review` — Đánh giá mã nguồn có cấu trúc: Tổng quan mã nguồn, Điểm hợp lý, Vấn đề cần lưu ý, Nghi vấn lỗi, Vị trí dòng code liên quan (`line_range`), Gợi ý cải thiện và Các bước tự kiểm tra (`next_steps`).
- **Phân tích cú pháp tĩnh an toàn (không thực thi code):**
  - Với Python (`python3`) trong `debug_assistance`/`code_review`: `_safe_python_syntax_note()` dùng `ast.parse()` (chỉ phân tích cây cú pháp, **không** `eval`/`exec`/`compile`/subprocess) để cung cấp gợi ý dòng lỗi cú pháp tĩnh `<static_syntax_hint>` nếu có.
  - Với C++ (`cpp17`/`cpp20`/`cpp23`): **không** gọi `g++`, compiler hay shell từ Tutor.
- **Ranh giới Judge tạm thời (chuẩn bị cho State 6.6.2B):**
  - Định nghĩa interface tối thiểu `JudgeResultProvider` và dataclass chỉ đọc `SanitizedJudgeContext` trong `backend/app/tutor/context_builder.py` (không tạo DB model, bảng submission hay migration).
  - Vì State 6.5 chưa có trên GitHub: `submission_id` non-null tiếp tục bị từ chối bằng `422 judge_integration_unavailable`; `judge_context_status="not_provided"` do server tạo; cấm hoàn toàn `judge_confirmed`, `rag_grounded`, `citations` và mọi tuyên bố đã chạy/biên dịch thành công.

---

## 2. Danh sách Files Created / Modified trong State 6.6.2A & PG Closure

- **Created:**
  - `tests/tutor/test_tutor_postgres.py` — 4 kiểm thử Real PostgreSQL 16 (minute/day atomicity, 8-thread multi-connection concurrency, unreachable DB fail-closed, end-to-end synthetic problem + least-privilege `dsa_practice_api`).
  - `tests/tutor/test_tutor_662a.py` — 13 kiểm thử State 6.6.2A (`debug_assistance` Python/C++, `code_review` Python/C++, empty source `400`, zero subprocess/execution, fabricated compile/execution claims, `submission_id` `422`, C16 token measurements, C17 deadline/timeout).
  - `docs/STATE_6_6_1_POSTGRES_VERIFICATION_REPORT.md`
  - `docs/STATE_6_6_2A_IMPLEMENTATION_REPORT.md`
- **Modified:**
  - `backend/app/tutor/schemas.py` — Cập nhật `ENABLED_TUTOR_MODES` thành đúng 4 modes (`explain_code`, `context_qa`, `debug_assistance`, `code_review`), giữ 5 modes còn lại `enabled=False`.
  - `backend/app/tutor/context_builder.py` — Thêm `SanitizedJudgeContext`, `JudgeResultProvider`, `_safe_python_syntax_note()`.
  - `backend/app/tutor/prompt_builder.py` — Thêm prompt templates tiếng Việt cho `debug_assistance`, `code_review` và khối `<static_syntax_hint>`.
  - `backend/app/tutor/validator.py` — Mở rộng `_EXECUTION_CLAIM_RE` chặn thêm tuyên bố biên dịch thành công / vượt qua tất cả testcase giả mạo.
  - `backend/app/tutor/service.py` — Bắt buộc `source_code` không rỗng cho `debug_assistance` & `code_review` (`400`), thêm tham số tùy chọn `judge_provider: JudgeResultProvider | None = None`.
  - `tests/tutor/test_tutor_unit.py`, `tests/tutor/test_tutor_api.py` — Cập nhật kỳ vọng 4-mode registry (giữ nguyên backward compatibility 100% cho `explain_code` & `context_qa`).
  - `docs/STATE_6_6_IMPLEMENTATION_PLAN.md`, `docs/STATE_6_6_TUTOR_API_CONTRACT.md`, `docs/STATE_6_PROGRESS_TRACKER.md`.

---

## 3. Đo lường Thực nghiệm Ngân sách Token (`C16`) & Deadline/Timeout (`C17`)

### 3.1. Kết quả đo `C16` (giữ nguyên trần `3,800` tokens, KHÔNG tự tăng giới hạn)

Đo trực tiếp bằng `estimate_tutor_admission_tokens(messages, response_format, max_completion_tokens=1500)` trên fixture đề bài tiếng Việt (`two-sum`) + Python/C++:

| Thành phần / Kịch bản | Ngôn ngữ | `code_bytes` | Admission Tokens / `3,800` | Trạng thái |
|---|---|---:|---:|---|
| *Overhead: JSON Schema (`response_format`)* | — | — | `853` | Đã gồm 1× safety margin `×1.15` |
| *Overhead: `_BASE_SYSTEM_PROMPT`* | — | — | `600` | Đã gồm 1× safety margin |
| *Overhead: Mode Instruction (`explain` / `debug` / `review` / `qa`)* | — | — | `178 / 373 / 326 / 155` | Đã gồm 1× safety margin |
| *Overhead: `max_completion_tokens`* | — | — | `1,500` | Cố định |
| `explain_code` (fixture ngắn) | `python3` | `126` | **`3,482 / 3,800`** | **TRONG NGÂN SÁCH** |
| `debug_assistance` (fixture ngắn) | `cpp17` | `170` | **`3,725 / 3,800`** | **TRONG NGÂN SÁCH** |
| `context_qa` (không có code) | `cpp17` | `0` | **`3,449 / 3,800`** | **TRONG NGÂN SÁCH** |
| `code_review` (60 dòng tiếng Việt, dài) | `python3` | `3,703` | **`5,224 / 3,800`** | **BỊ CHẶN `413 token_budget_exceeded` (đúng fail-closed)** |

> **Phát hiện quan trọng từ `C16`:** Do `estimate_tokens()` khi không cài `tiktoken` đếm bảo thủ các dấu ngoặc/chuỗi JSON trong `response_format` (`853` tokens) cộng với `max_completion_tokens=1,500`, tổng overhead cố định là `~3,100–3,330` tokens, khiến headroom thực tế cho `source_code` trong trần `3,800` tokens hiện ở mức ~`300–500` tokens (~1–2 KB). **Theo kỷ luật `C16`, không tự tăng trần `3,800` tokens.** Đề xuất cho Project Owner xem xét ở State 6.6.3/6.6.6: (a) thêm `tiktoken` (`o200k_base`) để ước lượng chính xác hơn thay vì bộ đếm ký tự bảo thủ, hoặc (b) rút gọn prompt/completion budget xuống `1,024` tokens để tăng headroom cho mã nguồn dài hơn.

### 3.2. Xác minh Deadline & Provider Compatibility (`C17`)
- `test_c17_request_deadline_set_during_provider_call_and_reset_after` xác minh `request_deadline` ContextVar được thiết lập trước khi gọi `llm_provider.generate()`, ánh xạ `LLMError("timeout")` → `504 tutor_timeout`, và được reset sạch về `None` sau request.
- **Lưu ý minh bạch:** Tương thích thực tế với Groq `openai/gpt-oss-120b` (`json_schema` strict mode) hiện mới xác minh bằng **mocked provider** (`0` live calls); **live compatibility chưa xác minh** (chờ State 6.6.6 với ngân sách được phê duyệt riêng).

---

## 4. Kết quả Kiểm thử & Regression (Phase 9)

| Bộ kiểm thử | Baseline trước 6.6.2A | Sau 6.6.2A | Trạng thái |
|---|---:|---:|---|
| `tests/tutor/` (Unit + API + 6.6.2A + Real PG) | `43 passed` (offline) | **`58 passed`** (`54` offline/mock + `4` real PG) | **PASS (`0` failed)** |
| Real PostgreSQL Auth/Outbox/Practice (`tests/auth`, `test_practice_api.py`) | `NOT VERIFIED` (6.6.1) | **`47 passed, 6 skipped`** (`6` Golden-only `BLOCKED`) | **PASS (`0` failed)** |
| Full Offline Regression (`tests/unit`, `tests/integration`, `test_state4_*.py`, `test_schemas.py`, `tests/tutor` offline) | `649 passed` | **`660 passed, 0 failed, 0 errors`** | **PASS (`0` regressions)** |
| Live LLM API calls / State 4 Evaluation reruns | `0 / 0` | **`0 / 0`** | **COMPLIANT** |

> **Đối chiếu số lượng test (`C23`):** Từ `43` tests ở 6.6.1 → gỡ `2` parametrized cases (`debug_assistance`, `code_review`) khỏi `test_disabled_tutor_modes_return_422_and_never_call_provider` (do chuyển sang enabled) + bổ sung `17` tests mới (`4` trong `test_tutor_postgres.py` + `13` trong `test_tutor_662a.py`) = **`58` tests (`+15` net)**. Concurrency tests: `test_concurrent_rate_limiter_enforces_exact_cap` gửi `20` requests / `8` threads (limit `10/min` → `10` OK / `10` 429); `test_postgres_tutor_rate_limiter_concurrent_multi_connection_cap` gửi `16` requests / `8` threads (limit `5/min` → `5` OK / `11` 429).

---

## 5. Rollback Procedure & Next Action
- **Rollback:** Revert các thay đổi trên 5 file `backend/app/tutor/*.py` về Checkpoint B (`5de7dd05c3116f02be68dc54bdf4e8f8b0f1b7d4`) — không có migration DB nào bị ảnh hưởng.
- **Next Action:** Dừng tại đây chờ Project Owner review & duyệt commit checkpoint cho phần PostgreSQL Verification + State 6.6.2A. Không tự động chuyển sang `6.6.2B` (chờ State 6.5) hay `6.6.3`.
