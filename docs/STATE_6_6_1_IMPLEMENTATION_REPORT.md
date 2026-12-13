# STATE 6.6.1 — BACKEND AI CODE TUTOR FOUNDATION IMPLEMENTATION REPORT

**Ngày lập báo cáo:** `2026-12-12` (UTC+7)  
**Trạng thái State 6.6.1:** **`IMPLEMENTED`** *(Hoàn thiện mã nguồn Foundation độc lập + `43/43` Tutor tests PASS + `649/649` tổng regression tests PASS; chưa đánh dấu `COMPLETED` vì kiểm thử thực tế với PostgreSQL `dsa_practice_api` / `public.auth_rate_limits` chưa chạy trên DB thực — tuân thủ kỷ luật không tuyên bố DB security đã `VERIFIED` chỉ dựa trên mocks).*  
**Nhánh làm việc:** `feat/state-6-support` (tách từ `origin/main` @ `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`)  
**Kỷ luật thực thi:** `0` live LLM API calls; `0` lần chạy lại State 4 Evaluation; `0` thay đổi Frontend; `0` migration mới; `0` thay đổi `backend/requirements.txt` hay evaluation artifacts.

---

## 1. Kiến trúc Thực tế Đã Triển khai

Package `backend/app/tutor/` được triển khai gọn gàng, tái sử dụng trực tiếp hạ tầng Auth, Practice và Generation sẵn có:

```text
HTTP Request (AccountBearer JWT)
  └─► TutorRoute (api/routes/tutor.py)
        • Kiểm tra raw HTTP body <= 64 KiB TRƯỚC khi parse JSON (413)
        • Bắt source_code > 32 KiB UTF-8 (413) và lỗi schema (422)
        • Gắn Cache-Control: private, no-store và chuẩn ErrorResponse
        └─► Authorization: require_role(Role.USER, Role.ADMIN) (401/403)
        └─► Catalog: get_catalog -> is_practice_reader(session) (dsa_practice_api, read-only)
        └─► TutorService (backend/app/tutor/service.py)
              1. Mode Registry & Feature Gates (chỉ bật explain_code, context_qa;
                 từ chối 7 mode còn lại, submission_id non-null, include_rag_knowledge=true,
                 study_session_token non-null với 422; thiếu input bắt buộc -> 400)
              2. PostgresTutorRateLimiter (tái sử dụng public.auth_rate_limits qua
                 auth_service.sessions với HMAC namespace riêng; 10/phút, 60/ngày; fail-closed 503)
              3. TutorContextBuilder -> CatalogService.get_problem_by_id_and_version()
                 (xác minh problem_id + problem_version_id đã publish + language hợp lệ)
              4. TutorPromptBuilder -> System prompt tiếng Việt + <problem_statement>,
                 <student_code>, <student_question> + strict JSON schema (LLMTutorPayload)
              5. Token Budget Guard -> enforce_token_budget() <= 3,800 tokens
                 (1 lần safety margin từ estimate_tokens(), không double-count; vượt -> 413)
              6. GroqTutorGateway -> llm_client.generate_answer(task="tutor", stage="tutor")
                 (tái sử dụng provider_budget fail-closed, không double-reserve)
              7. StructuredResponseValidator -> JSON strict, cấm trường/provenance giả mạo
                 (judge_confirmed, rag_grounded, citations, execution claims), kiểm tra line_range,
                 tự lắp ráp server-owned TutorAssistResponse (citations=[], judge_context_status="not_provided")
```

---

## 2. Danh sách Source Files Created / Modified

### Tạo mới (`backend/app/tutor/` & `backend/app/api/routes/` & `tests/tutor/`)
- `backend/app/tutor/__init__.py` — Export công khai các hằng số & schema chính.
- `backend/app/tutor/schemas.py` — `TutorMode` (9 giá trị), `ENABLED_TUTOR_MODES` (`explain_code`, `context_qa`), `get_mode_registry()`, `TutorAssistRequest` (`extra="forbid"`, giới hạn 32 KiB UTF-8 & cấm `\x00`), tách riêng `LLMTutorPayload` và `TutorAssistResponse`.
- `backend/app/tutor/context_builder.py` — `TutorPublicContext`, `TutorContextBuilder` đọc duy nhất dữ liệu công khai qua `CatalogService`.
- `backend/app/tutor/quota.py` — `PostgresTutorRateLimiter` (tái sử dụng `public.auth_rate_limits` với HMAC domain `state6 tutor-rate-limit v1`, fail-closed 503), `InMemoryTutorRateLimiter` (chỉ dùng cho unit tests), `estimate_tutor_admission_tokens()`, `enforce_token_budget()`.
- `backend/app/tutor/prompt_builder.py` — `TutorPromptBuilder` cho `explain_code` & `context_qa` + `build_tutor_response_format()` (`json_schema` strict).
- `backend/app/tutor/llm_gateway.py` — Protocol `TutorLLMProvider`, `GroqTutorGateway` gọi `llm_client.generate_answer`, `map_llm_error()`.
- `backend/app/tutor/validator.py` — `StructuredResponseValidator` kiểm tra chặt JSON/schema/provenance/line_range/execution-claim và gán metadata do server kiểm soát.
- `backend/app/tutor/service.py` — `TutorService` điều phối toàn bộ pipeline + log ẩn danh (không log `source_code`, `user_question`, prompt hay secrets).
- `backend/app/api/routes/tutor.py` — `TutorRoute`, `GET /api/practice/tutor/modes`, `POST /api/practice/tutor/assist`.
- `tests/tutor/__init__.py`, `tests/tutor/conftest.py`, `tests/tutor/test_tutor_unit.py`, `tests/tutor/test_tutor_api.py` — 43 test cases phủ toàn bộ 25 kịch bản bắt buộc và chặn 100% outbound LLM network calls.

### Chỉnh sửa có kiểm soát
- `backend/app/practice/catalog.py` — Thêm phương thức chỉ đọc `get_problem_by_id_and_version(problem_id, version_id)` dùng cùng `_CURRENT_PROBLEMS`, `VersionLanguage.starter_source`, `_PUBLIC_CASES`.
- `backend/app/core/config.py` — Thêm `LLM_TUTOR_TIMEOUT`, `TUTOR_REQUEST_TIMEOUT`, `TUTOR_RATE_LIMIT_PER_MINUTE`, `TUTOR_RATE_LIMIT_PER_DAY`, `TUTOR_MAX_ADMISSION_TOKENS`, `TUTOR_MAX_COMPLETION_TOKENS`.
- `backend/app/main.py` — Đăng ký `app.include_router(tutor.router)`.
- `.env.example` — Bổ sung tài liệu biến cấu hình `LLM_TUTOR_TIMEOUT` và `TUTOR_*`.

---

## 3. API Contract Cuối Giai đoạn `6.6.1`

- **`GET /api/practice/tutor/modes`** (AccountBearer JWT, `Cache-Control: private, no-store`):
  - Trả về 9 modes (`explain_code`, `context_qa` = `enabled: true`; 7 mode còn lại = `enabled: false`), giới hạn đầu vào (`32,768` bytes source code, `1,000` chars question, `65,536` bytes HTTP body, `3,800` admission tokens), `rag_integration_status="not_available"`, `judge_integration_status="provisional_unavailable"`.
- **`POST /api/practice/tutor/assist`** (AccountBearer JWT, `Cache-Control: private, no-store`):
  - `200`: `TutorAssistResponse` với `request_id`, `problem_id`, `problem_version_id`, `language`, `mode`, `generation_mode="llm"`, `judge_context_status="not_provided"`, `citations=[]`, `diagnostics[*].source="ai_inferred"`, `disclaimer`.
  - `400`: `invalid_tutor_mode_input` (thiếu `source_code` ở `explain_code` hoặc thiếu `user_question` ở `context_qa`).
  - `401` / `403`: `invalid_access_token` / `forbidden`.
  - `404`: `problem_not_found` (bài tập/phiên bản chưa publish hoặc mismatch).
  - `413`: `payload_too_large` (HTTP body > 64 KiB hoặc `source_code` > 32 KiB UTF-8) hoặc `token_budget_exceeded` (> 3,800 tokens).
  - `422`: `invalid_input`, `unsupported_language`, `tutor_mode_not_available`, `judge_integration_unavailable`, `rag_integration_unavailable`, `study_session_not_supported`.
  - `429`: `tutor_rate_limited` / `tutor_quota_exceeded` (kèm header `Retry-After`).
  - `503`: `tutor_unavailable`, `llm_not_configured`, `tutor_invalid_output`, `tutor_rate_limit_unavailable`.
  - `504`: `tutor_timeout`.

---

## 4. Kết quả Kiểm thử (Phân biệt Mock vs Real DB)

| Nhóm kiểm thử | Phạm vi | Loại kiểm chứng | Kết quả |
|---|---|---|---|
| **State 6.6.1 Tutor Suite** | `tests/tutor/test_tutor_unit.py` + `tests/tutor/test_tutor_api.py` | Offline / Mocked LLM & Fake Catalog (`0` live calls, chặn `_call_groq`) | **`43 passed, 0 failed`** (`0.59s`) |
| **Pre-Implementation Backend Baseline** | `tests/unit`, `tests/integration`, `tests/test_state4_*.py`, `tests/practice/test_schemas.py` | Offline (`.venv` có đủ test/legacy/eval manifests) | **`606 passed, 0 failed, 0 errors`** (`41.86s`) |
| **Post-Implementation Full Regression** | Toàn bộ baseline + `tests/tutor/` | Offline (`0` live calls) | **`649 passed, 0 failed, 0 errors`** (`33.87s`) — **`0` regressions** |
| **FastAPI OpenAPI Route Check** | `app.main:app` | Import & OpenAPI inspection | **PASS** (`/api/practice/tutor/modes`, `/api/practice/tutor/assist` đã đăng ký) |
| **PostgreSQL Real DB Security & Rate-Limit Tests** | `PostgresTutorRateLimiter` & `is_practice_reader()` trên PostgreSQL 16 thực + `tests/auth/*`, `tests/practice/test_practice_api.py` | Real PostgreSQL 16 + `golden-private.json` | **`NOT VERIFIED`** *(chưa khởi tạo local Practice DB & chưa có `golden-private.json`; không suy đoán `VERIFIED` từ mocks)* |

---

## 5. Security Controls & Review Corrections (`C01`–`C10`)

- **C01 (Baseline Test Integrity):** Phân loại minh bạch toàn bộ lỗi trước đó (xem Mục 6 bên dưới), cài đúng manifest test/legacy/eval (`frontend/requirements.txt`, `evaluation/requirements.txt`, `tests/auth/requirements.txt`, `pandas`) vào `.venv` mà **không** sửa `backend/requirements.txt` và **không** sửa/skip bất kỳ test nào → đạt `606/606` baseline và `649/649` post-implementation.
- **C02 (Node 26 vs Node 22):** Xác minh `frontend/web/Dockerfile` dùng `node:22-bookworm-slim`, `frontend/web/package.json` không khai báo `engines`, repo không có `.github/workflows`. Không sửa lockfile hay Frontend.
- **C03 (Study Session Trust Boundary):** Từ chối mọi `study_session_token` non-null bằng `422 study_session_not_supported` (hoãn tới State 6.7).
- **C04 (Provisional Judge Contract):** `submission_id=null` được phép; `submission_id` non-null trả `422 judge_integration_unavailable`; `judge_context_status="not_provided"` do server tạo.
- **C05 (Response Provenance):** Tách `LLMTutorPayload` khỏi `TutorAssistResponse`; cấm `judge_confirmed`, `rag_grounded`, `citations`, `verdict`, execution claims từ LLM; server tự gắn `request_id`, `source="ai_inferred"`, `disclaimer`.
- **C06 (Prompt Injection Limitations):** Đã ghi rõ delimiter/schema chỉ là lớp giảm thiểu rủi ro; phòng thủ gốc là tuyệt đối không nạp secrets/hidden testcases/`reference_source` vào prompt.
- **C07 (Token Budget):** Giới hạn `<= 3,800` tokens tính 1 lần duy nhất (`estimate_tokens(messages, response_format) + max_completion_tokens`, không nhân đôi `×1.15`); vượt ngưỡng trả `413 token_budget_exceeded` trước khi gọi provider, không cắt `source_code`.
- **C08 (State 6.2 Tracker):** Đã bổ sung Learning History, Learning Progress, Account-scoped Study Data (chuyển sang State 6.7) và ghi nhận Admin Role Management UI là tùy chọn.
- **C09 (Rate Limit Architecture):** Tái sử dụng bảng PostgreSQL `public.auth_rate_limits` (`RateLimitBucket`) qua `auth_service.sessions` với HMAC namespace riêng; 0 migration mới; 0 quyền ghi `practice`; fail-closed `503` nếu DB rate limiter lỗi; `InMemoryTutorRateLimiter` chỉ dùng cho unit tests.
- **C10 (Citation Provenance):** Trong State 6.6.1 `citations=[]` bắt buộc do server gắn; mọi `citations` do LLM tự bịa bị từ chối bằng `503 tutor_invalid_output`.

---

## 6. Đối chiếu Lỗi Baseline Trước & Sau (C01 Classification)

| Nhóm lỗi ở lần chạy 6.6.0 (trước khi cài manifest test/legacy/eval) | Số lượng | Root Cause | Phân loại | Lệnh tái lập / Khắc phục | Trạng thái sau C01 |
|---|---:|---|---|---|---|
| `tests/integration/test_document_lifecycle.py` (7 setup errors) + `test_generation_fixes.py::test_streamlit_*` + `test_phase1_runtime_config.py::test_upload_limit_*` + `test_study_quality_api.py::test_session_roadmap_*` | `7 errors + 3 failed` | `ModuleNotFoundError: No module named 'streamlit'` | Dependency thiếu (legacy UI manifest) | Cài `-r frontend/requirements.txt` vào `.venv` | **RESOLVED (`PASS`)** |
| `test_llm_reliability.py::test_frontend_*` + `test_state3_integration_gaps.py::test_frontend_*` + `test_state2_contracts_api.py::test_text_length_*` | `3 failed` | `ModuleNotFoundError: No module named 'requests'` | Dependency thiếu (legacy UI manifest) | Cài `-r frontend/requirements.txt` vào `.venv` | **RESOLVED (`PASS`)** |
| `tests/integration/test_retrieval_evaluation.py` (`[json]`, `[csv]`) | `2 failed` | `ModuleNotFoundError: No module named 'matplotlib'` | Dependency thiếu (eval manifest) | Cài `-r evaluation/requirements.txt` vào `.venv` | **RESOLVED (`PASS`)** |
| 6 file evaluation spreadsheet (`test_ac04_completion.py`, `test_consolidation.py`, `test_evaluation_integrity_modes.py`, `test_ground_truth.py`, `test_stage05_visualizations.py`, `test_annotation_candidates.py`) | `6 collection errors` | `ModuleNotFoundError: No module named 'pandas'` / `'openpyxl'` | Dependency thiếu (eval manifest) | Cài `-r evaluation/requirements.txt` + `pandas` vào `.venv` | **RESOLVED (`PASS`)** |
| `tests/unit/test_generation_fixes.py::test_gateway_loaded_from_dotenv_and_secret_masked` | `1 failed` | Shell đặt `GROQ_TOKENS_PER_MINUTE=0` ghi đè `tmp_path/.env` (`8000`) của test dùng `MagicMock` `OpenAI` | Configuration issue (shell env override) | Bỏ biến shell `GROQ_TOKENS_PER_MINUTE`, giữ `GROQ_API_KEY=""` (0 network calls) | **RESOLVED (`PASS`)** |

---

## 7. Acceptance Criteria State 6.6.1

- [x] Review corrections `C01`–`C10` đã xử lý đầy đủ và ghi rõ giới hạn.
- [x] Tutor router (`/api/practice/tutor/modes`, `/api/practice/tutor/assist`) hoạt động đúng.
- [x] Đúng 2 Tutor Modes (`explain_code`, `context_qa`) được bật; 7 mode còn lại trả `422 tutor_mode_not_available`.
- [x] Authentication (`401`) & Authorization (`403`) và `is_practice_reader()` đúng thiết kế *(real PG role test `NOT VERIFIED`)*.
- [x] Input validation (32 KiB UTF-8, 1.000 chars, cấm `\x00`) và pre-parse HTTP body limit (64 KiB) hoạt động.
- [x] Rate-limit (10/phút, 60/ngày, concurrent cap, fail-closed 503) và token budget (`<= 3,800` tokens, single margin) được kiểm tra.
- [x] Context chỉ lấy dữ liệu công khai hợp lệ từ `CatalogService`; không tin identity/verdict từ client.
- [x] Server kiểm soát toàn bộ response provenance, `citations=[]`, `judge_context_status="not_provided"`, `disclaimer`.
- [x] Không có hidden testcase / `reference_source` / secrets trong prompt hoặc log.
- [x] Judge và RAG integration chưa kích hoạt (trả `422` tường minh khi client yêu cầu).
- [x] Tất cả `43/43` Tutor tests đạt PASS.
- [x] `0` regression mới (`606 → 649` passed, `0` failed, `0` errors).
- [x] Toàn bộ lỗi baseline trước đó được phân loại và xử lý minh bạch.
- [x] `0` thay đổi Frontend; `0` thay đổi State 4 artifacts.
- [x] `0` live LLM calls; `0` full evaluation reruns.

---

## 8. Dependencies Còn Thiếu & Rollback Procedure

- **Dependencies còn thiếu:** (1) State 6.5 Judge chưa push lên GitHub (`HANDOVER PENDING`); (2) State 6.4 (`bf84a34d58`) chưa merge vào `main`; (3) PostgreSQL 16 local Practice DB + `golden-private.json` để xác minh DB-level tests thực; (4) State 6.8.1 Runtime RAG Alignment trước khi vào `6.6.4`.
- **Rollback Procedure:** Gỡ `app.include_router(tutor.router)` khỏi `backend/app/main.py` và xóa `backend/app/tutor/`, `backend/app/api/routes/tutor.py`, `tests/tutor/` (hoặc revert commit `6.6.1`). Không có database migration hay thay đổi schema nào cần rollback.

---

## 9. Recommended Next Action
1. Project Owner rà soát và phê duyệt 2 checkpoint commits riêng biệt (Checkpoint A: `docs(state-6.6.0)` và Checkpoint B: `feat(state-6.6.1)`).
2. Chạy bổ sung kiểm thử tích hợp trên PostgreSQL 16 local (với `dsa_practice_api` & `public.auth_rate_limits`) khi có `golden-private.json` để nâng State 6.6.1 từ `IMPLEMENTED` lên `VERIFIED`/`COMPLETED`.
3. Yêu cầu bàn giao mã nguồn **State 6.5 (Judge)** trên GitHub trước khi bắt đầu **State 6.6.2**.
