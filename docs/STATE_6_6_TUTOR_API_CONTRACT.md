# STATE 6.6 — AI CODE TUTOR API CONTRACT

**Trạng thái tài liệu:** `SYNCED WITH OPENAPI — STATE 6.6.3 (8/9 MODES ENABLED)`
**Cập nhật lần cuối:** `2026-12-12` (UTC+7 — Addendum `C24` đồng bộ 8 modes & completion budgets)
**Nhánh làm việc:** `feat/state-6-support` (tách từ `origin/main` @ `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`)  
**Phạm vi:** Hợp đồng API Backend ↔ Frontend cho AI Code Tutor (`State 6.6.1` – `6.6.6`). **Không** tạo migration hay mã nguồn triển khai trong State 6.6.0.  
**Trạng thái tích hợp State 6.5 (Judge):** **`PROVISIONAL (HANDOVER PENDING)`** — mã nguồn State 6.5 chưa có trên GitHub (`origin/main` chỉ mới đến PR #29 / State 6.3.6; State 6.4 mới ở nhánh `origin/feat/state-6-coding-workspace` @ `bf84a34d58`).

---

## 1. Nguyên tắc thiết kế & Ranh giới tin cậy (Trust Boundaries)

1. **Judge là nguồn chân lý duy nhất cho verdict (`Single Source of Truth`):**
   - AI Code Tutor **không bao giờ** tự chấm bài, không tự thay đổi verdict, và không được phép tuyên bố mã nguồn đã `accepted` thay cho Judge.
   - Mọi chẩn đoán lỗi phải tách biệt rõ hai nhãn nguồn:
     - `judge_confirmed`: Lỗi được xác nhận trực tiếp từ kết quả Judge đã xác thực phía backend (`PROVISIONAL` chờ State 6.5).
     - `ai_inferred`: Giả thuyết lỗi logic/biên/độ phức tạp do AI suy luận từ mã nguồn tĩnh và đề bài công khai.
2. **Không tin tưởng danh tính hay verdict do client tự khai báo:**
   - `user_id` và `role` **chỉ** lấy từ Account Access JWT qua `Depends(require_role(Role.USER, Role.ADMIN))` (`backend/app/auth/dependencies.py`). Mọi trường `user_id` trong body bị từ chối (`extra="forbid"`).
   - Nội dung đề bài (`title`, `description_md`, `input_md`, `output_md`, `constraints_md`, `examples`, `cpu_limit_ms`, `memory_limit_kib`, `topics`) **bắt buộc** do backend truy xuất từ `CatalogService` qua role đặc quyền tối thiểu `dsa_practice_api` (`is_practice_reader(session)`), **không** nhận từ client để tránh giả mạo đề bài / prompt injection.
   - Kết quả Judge (`verdict`, `compilation_error`, `public_testcases`, `runtime_ms`, `memory_kib`) khi có `submission_id` **bắt buộc** do backend truy xuất từ bảng submissions của State 6.5 và xác minh quyền sở hữu `submission.user_id == principal.user.id` (`PROVISIONAL`).
   - Dữ liệu nhạy cảm **tuyệt đối không** đi vào Tutor Context hoặc LLM prompt: `practice.practice_test_cases` (hidden), `practice.practice_version_languages.reference_source`, mật khẩu DB, secrets, hay thông tin tài khoản khác.
3. **Gọi AI theo yêu cầu tường minh (`Explicit Opt-in`):**
   - Chỉ gọi LLM khi người dùng bấm hành động Tutor trên UI. Không tự động gọi AI sau mỗi lần gõ code, Run hay Submit.
4. **Hợp đồng lỗi & bảo mật đồng nhất với Practice API:**
   - Kế thừa cơ chế `PracticeRoute` (`backend/app/api/routes/practice.py`): header `Cache-Control: private, no-store`, cấu trúc lỗi `{"detail": {"code": "...", "message": "..."}}` (`app.auth.schemas.ErrorResponse`).

---

## 2. Phân tách Dữ liệu Client vs Backend (Data Provenance Matrix)

| Dữ liệu | Nguồn hợp lệ | Có nhận từ Client? | Xác thực phía Backend |
|---|---|---|---|
| `user_id`, `role`, `session_id` | Account Access JWT (`Authorization: Bearer`) | **KHÔNG** | `require_role(Role.USER, Role.ADMIN)` |
| `problem_id` hoặc `problem_slug`, `problem_version_id` | Client gửi định danh | **CÓ** | Kiểm tra tồn tại & `published_at IS NOT NULL` qua `CatalogService` (`dsa_practice_api`) |
| Đề bài, ràng buộc, giới hạn CPU/RAM, public examples | PostgreSQL `practice.*` (`dsa_practice_api`) | **KHÔNG** (bỏ qua nếu client cố gửi) | Đọc trực tiếp từ DB theo `problem_version_id` |
| `language` | Client gửi (`SupportedLanguage`) | **CÓ** | Kiểm tra nằm trong `['python3', 'cpp17', 'cpp20', 'cpp23']` và tồn tại cho `problem_version_id` |
| `source_code` | Client gửi (snapshot từ `WorkspaceHandle.getTutorContext()`) | **CÓ** | Giới hạn độ dài `<= 32,768` bytes, kiểm tra null bytes `\x00`, bao bọc bằng delimiter chống injection |
| `mode` (`TutorMode`), `hint_level` (`1..3`), `user_question` | Client gửi | **CÓ** | Strict enum + độ dài `user_question <= 1,000` ký tự |
| `submission_id` (`PROVISIONAL`) | Client gửi UUID tùy chọn | **CÓ** | Backend truy xuất submission từ DB State 6.5, bắt buộc `submission.user_id == current_user.id` và khớp `problem_version_id` |
| `judge_context` (verdict, compile error, public case outputs) | Backend `JudgeResultAdapter` (`PROVISIONAL`) | **KHÔNG** (không tin verdict từ client) | Đọc từ DB State 6.5 & sanitize (loại bỏ mọi metadata hidden testcase, cắt gọn stderr/stdout) |
| Kiến thức DSA bổ trợ (`citations`) | Backend `HybridRAGAdapter` (Qdrant + BM25 + BGE) | **KHÔNG** | Truy xuất từ corpus hệ thống / workspace hợp lệ; chỉ giữ chunk đạt ngưỡng grounding |
| Hidden testcases & `reference_source` | **CẤM TRUY CẬP** | **KHÔNG** | Bị chặn ở tầng DB role (`dsa_practice_api` không có quyền `SELECT`) và kiểm tra runtime `is_practice_reader()` |

> **Lưu ý tương thích với State 6.4 (`WorkspaceHandle.getTutorContext()`):**  
> Trên nhánh `origin/feat/state-6-coding-workspace` (`bf84a34d58`), `getTutorContext()` trả về `TutorWorkspaceContext` gồm `{ problemId, problemVersionId, language, sourceCode, problem, executionResult? }`. Frontend Tutor Client (`State 6.6.5`) **chỉ trích xuất** `{ problem_id, problem_version_id, language, source_code, submission_id: executionResult?.id }` gửi lên Backend — **không** gửi lại `problem` hay tin cậy `executionResult.verdict` phía server.

---

## 3. Endpoints

### 3.1. `POST /api/practice/tutor/assist` (Core Tutor Endpoint — State 6.6.3)

*(Lưu ý `C13`/`C24` — Đồng bộ OpenAPI thực tế: hiện tại ở State 6.6.3, **8/9 modes đang bật** gồm `explain_code`, `context_qa`, `debug_assistance`, `code_review`, `progressive_hints`, `algorithm_explanation`, `complexity_analysis`, `optimization_suggestions`; duy nhất `dsa_knowledge` giữ `disabled` (`422 tutor_mode_not_available`) chờ State 6.6.4. `submission_id` non-null trả `422 judge_integration_unavailable`; `include_rag_knowledge=true` trả `422 rag_integration_unavailable`; `study_session_token` non-null trả `422 study_session_not_supported`; `meets_problem_limits` luôn do server ép `null` khi chưa có Judge.)*

Thực thi một lượt hỗ trợ AI Code Tutor có cấu trúc cho bài tập đang mở.

- **Auth:** `AccountBearer` JWT (`Role.USER`, `Role.ADMIN`)
- **Headers phản hồi:** `Cache-Control: private, no-store`, `X-Request-Id`
- **Timeout cấu hình dự kiến (`Settings`):**
  - `LLM_TUTOR_TIMEOUT = 45` giây (per LLM call)
  - `TUTOR_REQUEST_TIMEOUT = 90` giây (toàn bộ request bao gồm RAG + LLM)
- **Rate Limit & Quota:**
  - Per-user DB rate limit (tái sử dụng pattern `auth_rate_limits` hoặc bảng riêng): tối đa `10` requests/phút, `60` requests/ngày cho mỗi `user_id` (có thể cấu hình qua env).
  - Global Groq admission qua `provider_budget.acquire(...)` (`backend/app/generation/provider_budget.py`, fail-closed khi `GROQ_TOKENS_PER_MINUTE <= 0`).

### 3.2. `GET /api/practice/tutor/modes` (Metadata Endpoint — State 6.6.1)

Trả về danh sách các `TutorMode` được hỗ trợ, mô tả tiếng Việt, trạng thái kích hoạt (`rag_enabled`, `judge_integration_status: "provisional" | "active"`), và giới hạn kích thước đầu vào để Frontend hiển thị động mà không hardcode.

### 3.3. `GET /api/practice/tutor/history` *(DEFERRED — Phối hợp State 6.7)*

> **Chưa triển khai trong State 6.6.0–6.6.6** nếu State 6.7 chưa chốt schema Learning History hợp nhất. Xem Mục 8 để biết phương án phối hợp tránh trùng lặp bảng DB với State 6.7.

---

## 4. Request Schema (`TutorAssistRequest`)

Tất cả model request sử dụng `ConfigDict(extra="forbid")`.

```json
{
  "problem_id": "550e8400-e29b-41d4-a716-446655440000",
  "problem_version_id": "660e8400-e29b-41d4-a716-446655440001",
  "language": "cpp17",
  "source_code": "#include <bits/stdc++.h>\nusing namespace std;\nint main() { ... }",
  "mode": "debug_assistance",
  "hint_level": 1,
  "user_question": "Tại sao vòng lặp while của mình bị vượt giới hạn thời gian ở mảng lớn?",
  "submission_id": null,
  "include_rag_knowledge": false,
  "study_session_token": null
}
```

### 4.1. Chi tiết các trường Request

| Trường | Kiểu | Bắt buộc | Ràng buộc & Ý nghĩa |
|---|---|---|---|
| `problem_id` | `UUID` | Có | ID bài tập từ `practice.practice_problems` |
| `problem_version_id` | `UUID` | Có | ID phiên bản bài tập đã publish (`practice_problem_versions.id`), phải khớp `problem_id` |
| `language` | `SupportedLanguage` | Có | Enum: `"python3" \| "cpp17" \| "cpp20" \| "cpp23"` (khớp `backend/app/practice/schemas.py`) |
| `source_code` | `str` | Có* | Mã nguồn hiện tại trong editor (`<= 32,768` bytes, không chứa `\x00`). *Cho phép chuỗi rỗng chỉ với các mode thuần lý thuyết như `algorithm_explanation`, `dsa_knowledge`, `context_qa`.* |
| `mode` | `TutorMode` | Có | Một trong 9 giá trị enum (xem Mục 4.2) |
| `hint_level` | `int` (`1..3`) | Tùy chọn | Mặc định `1`. Chỉ có hiệu lực với `mode="progressive_hints"` (và tùy chọn cho `debug_assistance`): `1` = Gợi ý hướng tiếp cận / khái niệm, `2` = Gợi ý cấu trúc thuật toán / bước xử lý, `3` = Gợi ý chi tiết / mã giả từng phần (không đưa toàn bộ lời giải hoàn chỉnh). |
| `user_question` | `str \| null` | Tùy chọn* | Câu hỏi cụ thể của học viên (`<= 1,000` ký tự, strip whitespace, không `\x00`). *Bắt buộc khi `mode="context_qa"` hoặc `mode="dsa_knowledge"`.* |
| `submission_id` | `UUID \| null` | Tùy chọn | **`[PROVISIONAL — State 6.5 / C04]`** ID bài nộp/lần chạy để backend tự nạp `SanitizedJudgeContext`. Trong State 6.6.1: `submission_id=null` được phép; nếu client gửi `submission_id` non-null, backend **từ chối có kiểm soát** bằng `422 judge_integration_unavailable` (không giả lập Judge verdict). `judge_context_status` luôn do Backend tự sinh. |
| `include_rag_knowledge` | `bool` | Tùy chọn | Mặc định `false` trong State 6.6.1 (chưa tích hợp RAG). Nếu client gửi `include_rag_knowledge=true` trong State 6.6.1, backend **từ chối tường minh** bằng `422 rag_integration_unavailable` (không âm thầm bỏ qua). Trong State 6.6.4+, mặc định `true` cho `dsa_knowledge`, `algorithm_explanation`, `context_qa`. |
| `study_session_token` | `str \| null` | Tùy chọn | **`[DEFERRED — State 6.7 / C03]`** Chưa được phép sử dụng trong State 6.6.1 vì Study Session ẩn danh chưa có account ownership. Nếu client gửi giá trị non-null, backend trả `422 study_session_not_supported`. |

### 4.2. Enum `TutorMode` (9 chế độ chính thức)

| Giá trị `TutorMode` | Tên hiển thị (VI) | Yêu cầu `source_code` | Dùng Judge Context | Dùng Hybrid RAG |
|---|---|---|---|---|
| `explain_code` | Giải thích mã nguồn | Bắt buộc (non-empty) | Tùy chọn | Tùy chọn |
| `debug_assistance` | Hỗ trợ gỡ lỗi | Bắt buộc (non-empty) | Khuyến nghị (`PROVISIONAL`) | Tùy chọn |
| `progressive_hints` | Gợi ý từng bước | Tùy chọn | Tùy chọn | Tùy chọn |
| `algorithm_explanation` | Giải thích thuật toán | Tùy chọn | Không bắt buộc | Khuyến nghị |
| `complexity_analysis` | Phân tích độ phức tạp | Bắt buộc (non-empty) | Tùy chọn | Tùy chọn |
| `code_review` | Đánh giá mã nguồn | Bắt buộc (non-empty) | Tùy chọn | Không bắt buộc |
| `optimization_suggestions` | Đề xuất tối ưu | Bắt buộc (non-empty) | Khuyến nghị (`PROVISIONAL`) | Khuyến nghị |
| `dsa_knowledge` | Kiến thức DSA (Hybrid RAG) | Tùy chọn | Không | **Bắt buộc** |
| `context_qa` | Hỏi đáp theo ngữ cảnh | Tùy chọn | Tùy chọn | Khuyến nghị |

---

## 5. Sanitized Judge Context (`[PROVISIONAL — State 6.5]`)

`JudgeResultAdapter` chuyển đổi bản ghi submission từ State 6.5 thành đối tượng nội bộ chỉ đọc trước khi đưa vào `PromptBuilder` (tuyệt đối không có thông tin hidden testcase):

```json
{
  "submission_id": "770e8400-e29b-41d4-a716-446655440002",
  "kind": "submit",
  "status": "completed",
  "verdict": "time_limit_exceeded",
  "runtime_ms": 2001,
  "memory_kib": 18432,
  "compilation_error": null,
  "public_testcase_summary": [
    {
      "position": 1,
      "verdict": "accepted",
      "stdout_excerpt": "0 1",
      "stderr_excerpt": null,
      "runtime_ms": 12,
      "memory_kib": 4096
    }
  ],
  "hidden_cases_note": "Failed on hidden testcases (details intentionally withheld)"
}
```

**Quy tắc làm sạch bắt buộc (Sanitization Rules):**
- `compilation_error`: chỉ lấy tối đa `1,500` ký tự, loại bỏ đường dẫn hệ thống/container (ví dụ `/sandbox/tmp/...` → `<source>`).
- `stdout_excerpt` / `stderr_excerpt`: **chỉ** cho phép với `visibility == 'public'` (khớp `PublicTestcaseResult` trong `practiceWorkspace.ts`), tối đa `500` ký tự mỗi trường.
- **Cấm tuyệt đối:** `stdin`, `expected_stdout`, `actual_stdout`, `stderr`, hoặc chỉ số cụ thể của bất kỳ hidden testcase nào.

---

## 6. Response Schema (`TutorAssistResponse`) — Phân biệt Current vs Future (`C13`)

Tất cả model response sử dụng `ConfigDict(extra="forbid")`.

### 6.0. Current Implementation Example (State 6.6.2A — Đã đồng bộ OpenAPI thực tế)

```json
{
  "request_id": "tutor_01a2b3c4d5e6f789",
  "problem_id": "550e8400-e29b-41d4-a716-446655440000",
  "problem_version_id": "660e8400-e29b-41d4-a716-446655440001",
  "language": "cpp17",
  "mode": "debug_assistance",
  "hint_level": 1,
  "generation_mode": "llm",
  "generation_error": null,
  "judge_context_status": "not_provided",
  "summary": "Phát hiện nghi vấn vòng lặp vượt biên chỉ số và nguy cơ tràn số 32-bit theo ràng buộc đề bài.",
  "sections": [
    {
      "title": "Nghi vấn lỗi logic và trường hợp biên",
      "content_md": "Vòng lặp `for (int i = 0; i <= n; ++i)` truy cập `a[n]` vượt ngoài kích thước vector `n`.",
      "source_basis": "ai_inferred"
    }
  ],
  "diagnostics": [
    {
      "category": "logic",
      "severity": "high",
      "source": "ai_inferred",
      "line_range": [8, 10],
      "message": "Điều kiện `i <= n` gây nguy cơ out-of-bounds tại `i == n`.",
      "suggestion": "Đổi điều kiện dừng thành `i < n` và kiểm tra lại với ví dụ công khai."
    }
  ],
  "complexity": {
    "time_complexity": "O(n)",
    "space_complexity": "O(n)",
    "meets_problem_limits": null,
    "confidence": "medium",
    "reasoning": "Suy luận tĩnh dựa trên một vòng lặp duyệt mảng độ dài n."
  },
  "next_steps": [
    "Sửa điều kiện biên `i < n` và thử chạy tay với ví dụ công khai.",
    "Kiểm tra kiểu dữ liệu `long long` nếu tổng hai phần tử có thể vượt 2×10^9."
  ],
  "citations": [],
  "disclaimer": "Nhận định này do AI Code Tutor suy luận từ mã nguồn hiện tại và đề bài công khai; kết quả chấm bài chính thức luôn thuộc về hệ thống Judge."
}
```

### 6.0b. Future Contract Example (State 6.6.2B / 6.6.4 — Khi tích hợp Judge & Hybrid RAG)

```json
{
  "request_id": "req_01J...",
  "problem_id": "550e8400-e29b-41d4-a716-446655440000",
  "problem_version_id": "660e8400-e29b-41d4-a716-446655440001",
  "language": "cpp17",
  "mode": "debug_assistance",
  "hint_level": 1,
  "generation_mode": "llm",
  "generation_error": null,
  "judge_context_status": "not_provided",
  "summary": "Vòng lặp lồng nhau hiện tại duyệt tất cả các cặp phần tử khiến độ phức tạp đạt O(n²), vượt quá giới hạn 2000ms khi n = 10^5.",
  "sections": [
    {
      "title": "Phân tích nguyên nhân",
      "content_md": "Ở hai vòng `for` lồng nhau (dòng 12–18), với mỗi phần tử `i` bạn duyệt lại toàn bộ `j > i`...",
      "source_basis": "ai_inferred"
    }
  ],
  "diagnostics": [
    {
      "category": "performance",
      "severity": "high",
      "source": "ai_inferred",
      "line_range": [12, 18],
      "message": "Vòng lặp lồng nhau O(n²) vượt giới hạn n ≤ 10^5 trong đề bài.",
      "suggestion": "Thử dùng bảng băm (unordered_map) để tra cứu phần bù trong O(1) trung bình."
    }
  ],
  "complexity": {
    "time_complexity": "O(n²)",
    "space_complexity": "O(1)",
    "meets_problem_limits": false,
    "confidence": "medium",
    "reasoning": "Dựa trên 2 vòng lặp lồng nhau phụ thuộc n, ước tính ~5×10^9 phép toán khi n = 10^5."
  },
  "next_steps": [
    "Xem lại cấu trúc dữ liệu Hash Table để giảm thời gian tìm kiếm phần bù từ O(n) xuống O(1) [1].",
    "Thử viết lại vòng lặp đơn và chạy thử với các testcase mẫu công khai."
  ],
  "citations": [
    {
      "label": 1,
      "filename": "DSA_Hash_Table.pdf",
      "page": 14,
      "section": "Bảng băm và độ phức tạp tra cứu",
      "snippet": "Trong trường hợp trung bình, thao tác tìm kiếm và chèn trên bảng băm có độ phức tạp O(1)..."
    }
  ],
  "disclaimer": "Nhận định này do AI Code Tutor suy luận từ mã nguồn hiện tại; kết quả chấm bài chính thức luôn thuộc về hệ thống Judge."
}
```

### 6.1. Chi tiết các trường Response

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `request_id` | `str` | Trace ID đồng bộ với `ObservabilityMiddleware` |
| `generation_mode` | `"llm" \| "rag_extractive_fallback" \| "abstained" \| "unavailable"` | Minh bạch trạng thái sinh câu trả lời (tương tự `RAGResponse.generation_mode`) |
| `generation_error` | `str \| null` | Mã lỗi nội bộ nếu có fallback (`timeout`, `rate_limit`, `quota_exceeded`, `invalid_output`, `not_configured`) |
| `judge_context_status` | `"verified_from_submission" \| "not_provided" \| "unavailable_pending_judge"` | Báo rõ trạng thái Judge context (`verified_from_submission` chỉ kích hoạt sau State 6.5) |
| `summary` | `str` | Tóm tắt ngắn gọn tiếng Việt (`<= 600` ký tự) |
| `sections` | `list[TutorSection]` | Các mục giải thích có cấu trúc (`title`, `content_md`, `source_basis`: `"judge_confirmed" \| "ai_inferred" \| "rag_grounded" \| "problem_statement"`). **[C05]:** Provenance do Backend kiểm soát — trong State 6.6.1 chỉ cho phép `ai_inferred` và `problem_statement`, từ chối/cấm `judge_confirmed` và `rag_grounded`. |
| `diagnostics` | `list[TutorDiagnostic]` | Danh sách chẩn đoán lỗi/nhận xét code (`category`: `"compilation" \| "runtime" \| "logic" \| "edge_case" \| "performance" \| "style"`, `severity`: `"high" \| "medium" \| "low"`, `source`: `"judge_confirmed" \| "ai_inferred"`, `line_range`: `[start, end] \| null`, `message`, `suggestion`). **[C05]:** Trong State 6.6.1 chỉ cho phép `source="ai_inferred"`; `line_range` phải nằm trong số dòng thực của `source_code`. |
| `complexity` | `ComplexityEstimate \| null` | Ước lượng Big-O (`time_complexity`, `space_complexity`, `meets_problem_limits`: `bool \| null`, `confidence`: `"high" \| "medium" \| "low"`, `reasoning`) |
| `next_steps` | `list[str]` | 1–4 bước gợi ý hành động tiếp theo cho học viên |
| `citations` | `list[Citation]` | **[C10]:** Luôn do Backend xây dựng từ evidence thực tế, không tin metadata từ LLM. Trong State 6.6.1 luôn rỗng `[]`; trong State 6.6.4+ tái sử dụng `Citation` từ `backend/app/schemas/contracts.py` qua `cited_labels()` / `has_invalid_citations()`. |
| `disclaimer` | `str` | Khuyến cáo bắt buộc khẳng định Judge là nguồn verdict chính thức |

---

## 7. Error Responses Contract

Sử dụng chuẩn `ErrorResponse` (`{"detail": {"code": str, "message": str}}`):

| HTTP Status | `detail.code` | Khi nào xảy ra | Hành vi phía Frontend |
|---|---|---|---|
| `400` | `invalid_tutor_mode_input` | Thiếu `source_code` ở mode bắt buộc code hoặc thiếu `user_question` ở `context_qa` | Hiển thị hướng dẫn nhập đúng ngữ cảnh |
| `401` | `invalid_access` | Thiếu hoặc hết hạn Account Access JWT | Chuyển hướng/nhắc đăng nhập lại |
| `403` | `forbidden` / `submission_forbidden` | Role không hợp lệ hoặc `submission_id` không thuộc về `current_user.id` | Báo lỗi quyền truy cập (không tiết lộ submission có tồn tại hay không — trả `404` hoặc `403` thống nhất không rò rỉ existence) |
| `404` | `problem_not_found` / `submission_not_found` | Bài tập/phiên bản chưa publish hoặc submission không tồn tại / không thuộc người dùng | Báo không tìm thấy tài nguyên |
| `413` | `payload_too_large` | `source_code > 32,768` bytes hoặc tổng request quá giới hạn | Nhắc rút gọn mã nguồn |
| `422` | `invalid_input` / `tutor_mode_not_available` / `judge_integration_unavailable` / `rag_integration_unavailable` / `study_session_not_supported` | Sai kiểu dữ liệu, `extra` fields bị cấm, `hint_level` ngoài `1..3`, ký tự null `\x00`, mode chưa bật ở 6.6.1, hoặc gửi `submission_id`/`include_rag_knowledge=true`/`study_session_token` khi chưa hỗ trợ | Hiển thị lỗi validation hoặc trạng thái tính năng chưa kích hoạt |
| `429` | `tutor_rate_limited` | Vượt hạn mức per-user hoặc Groq TPM/RPM (kèm header `Retry-After`) | Hiển thị đếm ngược `Retry-After` |
| `503` | `tutor_unavailable` / `practice_unavailable` / `llm_not_configured` | Practice DB lỗi, `is_practice_reader` fail, hoặc chưa cấu hình `GROQ_API_KEY`/`GROQ_TOKENS_PER_MINUTE` | Hiển thị trạng thái dịch vụ tạm không khả dụng |
| `504` | `tutor_timeout` | Vượt `TUTOR_REQUEST_TIMEOUT` | Cho phép người dùng thử lại |

---

## 8. Phối hợp Lưu trữ Tutor History với State 6.7 (Learning Integration)

Để tránh tạo bảng trùng lặp hoặc phân mảnh schema giữa **State 6.6 (AI Code Tutor)** và **State 6.7 (Learning Integration)**:
- **Trong State 6.6.1 – 6.6.6 (MVP):** AI Code Tutor hoạt động **stateless** ở tầng DB (không tạo bảng mới trong State 6.6.0; lịch sử phiên hiện tại giữ trên client state của trang `/practice/:slug` gắn theo `(accountId, problemId, versionId)` và tự xóa khi đổi tài khoản).
- **Thiết kế điểm nối sẵn cho State 6.7:** Đề xuất mô hình bảng chung `learning.tutor_interactions` (hoặc `practice.practice_tutor_interactions` nếu thuộc schema practice, thống nhất tại State 6.7.0) gồm các cột tối thiểu:
  - `id` (UUID PK), `user_id` (FK → `public.auth_users.id`, `ON DELETE CASCADE`), `problem_id`, `problem_version_id`, `submission_id` (nullable FK → submissions State 6.5), `language`, `mode`, `hint_level`, `source_code_sha256` (hash thay vì lưu trùng raw code lớn nếu đã có submission), `request_summary`, `response_json` (JSONB đã sanitize), `prompt_tokens`, `completion_tokens`, `created_at`.
- **Nguyên tắc phân quyền DB:** `dsa_practice_api` vẫn giữ quyền **read-only** trên catalog; nếu lưu Tutor History ở State 6.7, sử dụng kết nối/role riêng cho dữ liệu người dùng (`auth`/`learning`), tuyệt đối không cấp quyền `INSERT/UPDATE` lên các bảng catalog của `practice`.


---

## Addendum (`2026-12-12` — State 6.6.4A Gated RAG Contract)
- **Runtime mặc định (State 6.6.4A — feature flag OFF):** Không thay đổi hành vi public API so với State 6.6.3 (`8/9` modes enabled; `dsa_knowledge` trả `422 tutor_mode_not_available`; `include_rag_knowledge=true` trả `422 rag_integration_unavailable`; `citations=[]`).
- **Gated Foundation Schema Extensions (chỉ kích hoạt trong isolated test config / State 6.6.4B):**
  - `TutorAssistResponse.generation_mode`: hỗ trợ `"llm"` và `"abstained"` (khi required RAG `dsa_knowledge` không có bằng chứng hợp lệ hoặc vượt trần `3,800` tokens; trả `citations=[]` và `0` LLM calls).
  - `TutorSection.source_basis`: mở rộng server-owned `ServerProvenance = Literal["ai_inferred", "problem_statement", "rag_grounded"]` (LLM output schema vẫn cấm tự khai `rag_grounded`; chỉ backend gắn sau khi `CitationValidator` xác minh nhãn trích dẫn `[1]..[k]` hợp lệ).
  - Lỗi truy xuất fail-closed: `503 tutor_retrieval_unavailable` / `504 tutor_timeout`.
