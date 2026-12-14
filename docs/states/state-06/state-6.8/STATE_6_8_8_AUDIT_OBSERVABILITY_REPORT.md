# STATE 6.8.8 — AUDIT OBSERVABILITY REPORT (`P1-03`)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED (OFFLINE SCOPE)` — `0` live LLM calls  

---

## 1. Giải quyết `P1-03` (`NOT_PERSISTED` Verification & Solver Traces)
Trong State 4, `15/15` solver/LLM verification traces của Quiz và rejected candidates của Roadmap bị mất (`null`), gây khó khăn khi hậu kiểm chất lượng.

### Kiến trúc Opt-In (`backend/app/core/telemetry.py`)
- Mở rộng `StudyMetrics` với:
  - `audit_enabled: bool = False` (**mặc định tắt** để không lưu nội dung cá nhân hay tăng bộ nhớ ở runtime thông thường).
  - `request_id: str | None = None` (liên kết trace theo từng request/case).
  - `verification_traces: list[dict[str, Any]]`.
- `record_verification_trace(...)`: hàm ghi nhận cấu trúc (`stage`, `slot`/`topic_id`, `status`, `reason`, `solver_kind`, `solver_result`, `problem_spec`, `verdict`, `repair_attempt`), no-op hoàn toàn khi `audit_enabled=False`.
- `export_audit_bundle(metrics)`: xuất gói JSON đầy đủ gồm `request_id`, `deterministic_verified`, `provider_calls`, `provider_retries`, `content_retries`, `llm_ms`, `token_usage`, và `verification_traces`.

### Điểm gắn kết (`quiz_generator.py` & `revision_generator.py`)
- **Quiz:** ghi nhận `quiz.deterministic_template` (gồm `solver_kind`, `problem_spec`, `repair_attempt`), `quiz.candidate` (`accepted` / `rejected` kèm `reason`).
- **Roadmap:** ghi nhận `roadmap.draft` (`accepted` / `rejected` do `invalid_topic_sources`, `unsupported_excerpt`, `invalid_learning_text`) và `roadmap.review` (`approved` / `rejected` kèm `verdict = {on_topic, supported}`).

### Bảo mật & Quyền riêng tư
- Không ghi API keys, secrets, private Judge testcases, reference solutions hay raw user source code.
- Không làm thay đổi public HTTP API response contract của `/api/quiz` hay `/api/roadmap`.
- Không giả lập live verification traces (`0` live calls).
