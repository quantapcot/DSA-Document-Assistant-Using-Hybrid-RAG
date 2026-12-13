# STATE 6.6 — TOKEN BUDGET OPTIMIZATION REPORT (`C18`)

**Ngày lập báo cáo:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Mục tiêu:** Giảm fixed prompt/schema/completion overhead tối thiểu `≥ 20%` và nâng tỷ lệ admission cho các bài làm DSA thực tế **mà KHÔNG tăng trần `TUTOR_MAX_ADMISSION_TOKENS = 3800`**, không làm suy yếu `provider_budget.py`, không âm thầm cắt `source_code`, và `0` live LLM calls.

---

## 1. Quyết định về Tokenizer (`C26` — `DEFERRED`)

- Kiểm tra môi trường `.venv`: `tiktoken` **chưa được cài đặt** (`find_spec("tiktoken") is None`).
- **Trạng thái so sánh tokenizer (`C26`):** Chỉ bộ đếm cấu trúc (`provider_budget.estimate_tokens`) được benchmark thực tế; **so sánh trực tiếp với `tiktoken` (`o200k_base`) là `DEFERRED`** (chưa đo trực tiếp, không tuyên bố đã so sánh hai tokenizer).
- **Quyết định kỹ thuật:** **KHÔNG bổ sung `tiktoken` vào `backend/requirements.txt`** ở giai đoạn này và **KHÔNG thay đổi** `backend/app/generation/provider_budget.py` nhằm tránh rủi ro tải BPE vocab qua mạng trong môi trường Docker offline/air-gapped và giữ nguyên 0 hồi quy cho Chat, Quiz, Roadmap.

---

## 2. Các Tối ưu Đã Triển khai (`backend/app/tutor/`)

1. **Rút gọn System Prompt & Mode Instructions (`prompt_builder.py`):**
   - `_BASE_SYSTEM_PROMPT`: **`600` → `276` tokens (`-54.0%`)** — bảo toàn 100% phân cấp chỉ thị, ranh giới `<student_code>`/`<student_question>` không tin cậy, cấm execution/compile/Judge verdict claims, cấm tự tạo citations, phong cách sư phạm tiếng Việt và JSON strict.
   - Rút gọn định dạng `<problem_statement>` loại bỏ tiêu đề lặp dài dòng.
   - JSON Schema (`build_tutor_response_format()`, `853` tokens) giữ nguyên 100% ràng buộc kiểu, `required`, `additionalProperties: false` và tương đương hoàn toàn với `LLMTutorPayload`.
2. **Ngân sách Completion theo Chế độ (`schemas.py: resolve_completion_budget`):**
   - **Cùng một giá trị `completion_budget`** được dùng cho cả `enforce_token_budget()` lẫn `llm_provider.generate(max_tokens=completion_budget)` (không double-reserve, không double safety margin):
     - `progressive_hints` L1: **`512`** · L2: **`768`** · L3: **`1024`**
     - `explain_code`, `context_qa`, `algorithm_explanation`, `complexity_analysis`: **`1024`**
     - `debug_assistance`, `code_review`, `optimization_suggestions`: **`1280`**
     - Luôn bị chặn trần bởi `min(budget, settings.TUTOR_MAX_COMPLETION_TOKENS)`.

---

## 3. So sánh Benchmark Trước & Sau (Trần giữ nguyên `3,800` tokens)

| Fixture Benchmark | Ngôn ngữ | Lines | Bytes | Before Total (`comp=1500`) | Before Admit | After `comp` | After Total | Savings | Headroom | After Admit |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| `0-line QA` (tiếng Việt) | `python3` | `0L` | `0B` | `3,382 / 3,800` | PASS | `1024` | **`2,460 / 3,800`** | **`-922 (-27.3%)`** | `+1,340` | **PASS** |
| `short py` (`explain_code`) | `python3` | `5L` | `163B` | `3,441 / 3,800` | PASS | `1024` | **`2,509 / 3,800`** | **`-932 (-27.1%)`** | `+1,291` | **PASS** |
| `short py` (`debug_assistance`) | `python3` | `5L` | `163B` | `3,636 / 3,800` | PASS | `1280` | **`2,794 / 3,800`** | **`-842 (-23.2%)`** | `+1,006` | **PASS** |
| `30L cpp17 rec+VN` (`debug_assistance`) | `cpp17` | `31L` | `1,123B` | `4,172 / 3,800` | **FAIL** | `1280` | **`3,330 / 3,800`** | **`-842 (-20.2%)`** | `+470` | **PASS** |
| `60L py VN` (`code_review`) | `python3` | `59L` | `3,274B` | `4,975 / 3,800` | FAIL | `1280` | `4,187 / 3,800` | `-788 (-15.8%)` | `-387` | FAIL (`413` fail-closed) |
| `100L cpp20` (`code_review`) | `cpp20` | `100L` | `3,224B` | `5,084 / 3,800` | FAIL | `1280` | `4,296 / 3,800` | `-788 (-15.5%)` | `-496` | FAIL (`413` fail-closed) |
| `hint L1` (0L) | `python3` | `0L` | `0B` | — | — | `512` | **`1,914 / 3,800`** | — | `+1,886` | **PASS** |
| `hint L2` (5L) | `python3` | `5L` | `163B` | — | — | `768` | **`2,246 / 3,800`** | — | `+1,554` | **PASS** |
| `hint L3` (31L) | `cpp17` | `31L` | `1,123B` | — | — | `1024` | **`3,051 / 3,800`** | — | `+749` | **PASS** |
| `algorithm_explanation` (0L) | `cpp23` | `0L` | `0B` | — | — | `1024` | **`2,444 / 3,800`** | — | `+1,356` | **PASS** |
| `complexity_analysis` (31L) | `cpp17` | `31L` | `1,123B` | — | — | `1024` | **`3,084 / 3,800`** | — | `+716` | **PASS** |
| `optimization_suggestions` (31L) | `cpp17` | `31L` | `1,123B` | — | — | `1280` | **`3,342 / 3,800`** | — | `+458` | **PASS** |
| **Synthetic Future Judge+RAG (`+1,500B`)** | `python3` | `5L` | `+1,500B` | — | — | `1280` | **`3,577 / 3,800`** | — | `+223` | **PASS** |

---

## 4. Đánh giá Acceptance Gate, Phân tách `C27` & Rủi ro Completion Budget (`C29`)

- **Phân tách 5 thành phần overhead (`C27`):**
  1. Base system prompt: `600` → **`276` tokens (`-54.0%`)**
  2. Mode instruction: `155–373` → **`~65–130` tokens**
  3. JSON Schema overhead (`response_format`): giữ nguyên **`853` tokens** (không làm mất bất kỳ ràng buộc schema nào)
  4. Completion reservation: giảm từ phẳng `1,500` xuống theo mode **`512 / 768 / 1,024 / 1,280` tokens (`-14.7%` đến `-65.9%`)**
  5. Total admission trên **6 paired fixtures** (có baseline Before/After): giảm **`15.5% – 27.3%`**, tỷ lệ admission tăng từ **`3/6` (Before)** lên **`4/6` (After)** *(6 fixtures của các mode mới 6.6.3 không có baseline trước đó nên được báo cáo tách biệt, không gộp vào tỷ lệ Before/After)*.
- **Trade-off & Kế hoạch kiểm thử `C29` tại State 6.6.6:**
  - Với mã nguồn dài `60–100` dòng (`~3.2 KiB` nhiều comment tiếng Việt), bộ đếm cấu trúc ước lượng `4,187–4,296 > 3,800` và trả `413 token_budget_exceeded` (fail-closed, không cắt code).
  - **Rủi ro Completion Budget (`C29`):** Với `openai/gpt-oss-120b` (có tiêu thụ reasoning tokens trong `max_completion_tokens`), mức `512 / 768 / 1024 / 1280` cần được kiểm chứng thực tế tại **State 6.6.6** về: (a) tỷ lệ `truncated_json` (`finish_reason="length"`), (b) lượng reasoning tokens tiêu thụ thực tế, và (c) độ đầy đủ của JSON response tiếng Việt. Hiện tại live output quality ở trạng thái **`NOT VERIFIED` (`0` live calls)**.
