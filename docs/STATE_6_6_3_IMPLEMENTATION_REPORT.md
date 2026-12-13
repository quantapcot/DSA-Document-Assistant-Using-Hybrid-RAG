# STATE 6.6.3 — ALGORITHM HINTS, COMPLEXITY ANALYSIS & OPTIMIZATION SUGGESTIONS REPORT

**Ngày lập báo cáo:** `2026-12-12` (UTC+7)  
**Trạng thái State 6.6.3:** **`VERIFIED`** *(Phạm vi offline/mock pipeline + real PostgreSQL 16 verification đạt `100%` PASS; chất lượng sinh câu trả lời thực tế trên live Groq `openai/gpt-oss-120b` giữ **`NOT VERIFIED`** chờ State 6.6.6).*  
**Nhánh làm việc:** `feat/state-6-support`  
**Checkpoints đã push trước đó:**
- Checkpoint A (`docs(state-6.6.0)`): `1c6c4fcf8c072f79d847e9164659ee1fa174410f`
- Checkpoint B (`feat(state-6.6.1)`): `5de7dd05c3116f02be68dc54bdf4e8f8b0f1b7d4`
- Checkpoint C (`test(state-6.6.1)` real PG): `e1f50568468325c58cad53ca8c643425cb997178`
- Checkpoint D (`feat(state-6.6.2a)` static analysis): `d05a2395f416241c393b8cce34681bdd83f5476c`
*(Phần triển khai C18–C25 & State 6.6.3 hiện giữ trong working tree chờ Project Owner review trước khi commit/push.)*

---

## 1. Tổng hợp Xử lý Review Corrections `C18`–`C25`

| ID | Nội dung hiệu chỉnh | Trạng thái & Bằng chứng |
|---|---|---|
| **C18** | Token Budget Optimization (giữ trần `3,800`, không tăng giới hạn) | **DONE** — Rút gọn `_BASE_SYSTEM_PROMPT` (`600 → 276` tokens), áp dụng mode-specific completion budgets (`512/768/1024/1280`), giảm `23–27%` fixed overhead; xem [STATE_6_6_TOKEN_BUDGET_OPTIMIZATION_REPORT.md](STATE_6_6_TOKEN_BUDGET_OPTIMIZATION_REPORT.md). |
| **C19** | Python static parser resource/nesting guards | **DONE** — `_safe_python_syntax_note()` trong `context_builder.py` kiểm tra byte limit (`32 KiB`), số dòng (`<= 1,500`), độ sâu lồng ngoặc (`<= 64`) trước `ast.parse()`; bắt `(SyntaxError, RecursionError, MemoryError, ValueError, TypeError)`, `0` thực thi code. |
| **C20** | Mode-aware Anti-spoiler across ALL textual fields | **DONE** — `_violates_anti_spoiler()` trong `validator.py` quét toàn bộ `summary`, `sections`, `diagnostics`, `complexity.reasoning`, `next_steps` cho `progressive_hints` (L1/L2/L3) và `debug_assistance`; chặn cả fenced blocks lẫn code nội dòng ở L1 và chương trình hoàn chỉnh ở L2/L3. Ghi rõ đây là lớp phòng thủ heuristic, không khẳng định chống tuyệt đối mọi biến thể diễn giải lại. |
| **C21** | Complexity correctness (`meets_problem_limits=null`, no fake AC/TLE) | **DONE** — Server ép `complexity.meets_problem_limits = None` khi chưa có Judge (`judge_context_status="not_provided"`), hỗ trợ độ phức tạp đa biến (`O(V + E)`) và bất định (`Không đủ dữ kiện...`), chặn tuyên bố chắc chắn `Accepted`/`TLE`. |
| **C22** | Hardened response validation & malformed field types | **DONE** — Kiểm tra kiểu `list`/`dict` cho `sections`, `diagnostics`, `next_steps` trước khi duyệt; quét toàn bộ trường text cho execution/compilation/verdict claims; mọi output sai trả `503 tutor_invalid_output`. |
| **C23** | Test evidence reconciliation | **DONE** — Đối chiếu chính xác công thức số lượng tests ở 6.6.2A (`43 - 2 + 17 = 58`) và ở 6.6.3 (`58 - 4 + 31 = 85`: gỡ `4` cases khỏi `test_disabled_tutor_modes` khi bật thêm 4 modes, thêm `31` test cases mới trong `test_tutor_663.py`). |
| **C24** | Unified 8-mode registry & configurable limits | **DONE** — `get_mode_registry()` đọc `TUTOR_MAX_ADMISSION_TOKENS` & `TUTOR_MAX_COMPLETION_TOKENS` động từ `settings`, trả `completion_budget` theo từng mode, đồng nhất 100% giữa registry và `TutorService`. |
| **C25 / C28** | Full-pipeline deadline semantics | **DONE** — `TutorService.assist()` thiết lập `request_deadline` ngay từ đầu pipeline và kiểm tra `_check_deadline()` giữa các bước (**cooperative deadline checks**), đồng thời truyền thời gian còn lại xuống `LLM_TUTOR_TIMEOUT` (**dependency-specific timeout**). **Giới hạn minh bạch (`C28`):** Đây là cooperative checkpointing, không phải hard OS/thread preemption — không thể ngắt tức thì một truy vấn DB hoặc tiến trình inference đang blocking ở tầng C/network; sẽ được kiểm chứng thêm ở acceptance gate State 6.6.6. |

---

## 2. 4 Chế độ Mới Đã Kích hoạt (Tổng `8/9` Modes Enabled)

1. **`progressive_hints` (L1/L2/L3):** `hint_level` strict int `1..3`, `source_code` tùy chọn, `user_question` tùy chọn, 1 lần gọi provider duy nhất cho mỗi request (budget `512 / 768 / 1024`), áp dụng anti-spoiler theo từng cấp độ.
2. **`algorithm_explanation`:** `source_code` tùy chọn, giải thích nguyên lý/CTDL/invariant/ví dụ/edge cases bằng AI tĩnh (chưa dùng RAG), cấm `rag_grounded` & fake citations (`budget=1024`).
3. **`complexity_analysis`:** `source_code` bắt buộc non-empty (`400`), phân tích Time & Auxiliary Space Complexity đa biến/đệ quy/bất định, ép `meets_problem_limits=None` khi không có Judge (`budget=1024`).
4. **`optimization_suggestions`:** `source_code` bắt buộc non-empty (`400`), phân tích nút thắt, thuật toán thay thế, đánh đổi Time/Space, rủi ro correctness, chặn tuyên bố chắc chắn `Accepted` (`budget=1280`).
- **Chế độ giữ `disabled` (`1/9`):** `dsa_knowledge` (trả `422 tutor_mode_not_available`, chờ State 6.6.4 sau khi hoàn tất `6.8.1`).

---

## 3. Kết quả Kiểm thử & Regression (Phase 9 & Phase 10)

| Nhóm kiểm thử | Kết quả thực tế | Ghi chú phân loại |
|---|---|---|
| **Offline Tutor Suite (`tests/tutor/` trừ PG)** | **`81 passed, 0 failed`** (`1.06s`) | Mock/offline: phủ 8 modes, C18–C25, anti-spoiler, complexity fixtures, malformed JSON, deadline, 0 outbound calls |
| **Real PostgreSQL 16 (Checkpoint trước `e1f5056` — `C32`)** | **`51 passed, 0 failed`** (`4` Tutor PG + `47` Auth/Outbox/Practice PG) | Đã chạy đầy đủ ở checkpoint `e1f5056` (không cộng trùng với lượt chạy lại 6.6.3 bên dưới) |
| **Real PostgreSQL 16 Re-run tại 6.6.3 (`C32`)** | **`4` Tutor PG + `4` Practice API PG (`8 passed, 1 skipped`)** | Chạy lại đúng nhóm chịu ảnh hưởng bởi thay đổi 6.6.3 trên PG16 cô lập; `1` skipped là Golden private bundle |
| **Tổng `tests/tutor/`** | **`85 passed, 0 failed`** | `81` offline + `4` real PG (`58 - 4 + 31 = 85`, `+27` net) |
| **Full Offline Regression Suite** | **`687 passed, 0 failed, 0 errors`** | `606` baseline + `81` offline Tutor (`0` regressions; bao gồm toàn bộ State 4 infra tests) |
| **Golden Private Bundle Tests** | **`6 BLOCKED`** | Thiếu `golden-private.json` (`5` seed + `1` Practice API) |
| **Live LLM Provider Quality (`C29`)** | **`NOT VERIFIED` (`0` calls)** | Dành cho State 6.6.6 (gồm kiểm thử `truncated_json`, reasoning tokens & completeness dưới budget `512–1280`) |

---

## 4. Safe Rollback Procedure (`C31`) & Next Action
- **Rollback an toàn theo Commit SHA (`C31`):** Sử dụng `git revert <state-6.6.3-commit-sha>` (hoặc khôi phục đích danh các file đã đổi trong `git diff --name-only d05a2395f4..HEAD`); **không** dùng `git checkout -- docs/` để tránh ghi đè tài liệu ngoài phạm vi. Không có migration DB hay thay đổi dependency.
- **Next Action:** Dừng tại đây chờ Project Owner review và phê duyệt 2 commit checkpoints (`perf(tutor)` và `feat(state-6.6.3)`). Không tự động chuyển sang `6.6.2B`, `6.6.4` hay `6.8.1`.
