# STATE 5 — ISSUE LOG (NHẬT KÝ VẤN ĐỀ & TÍCH HỢP FRONTEND)

**Nhánh làm việc:** `feat/state-5-frontend` (khởi điểm từ `6eb68d2eb098da427b1039c8ab2b823d2fff4ee4`)  
**Phạm vi ghi nhận:** Các lỗi giao tiếp API tham chiếu, vấn đề tích hợp Frontend/Môi trường và giới hạn Backend quan sát được trong State 5 (không chỉnh sửa `backend/` hay `evaluation/`).

---

## 1. Lỗi trong Frontend tham chiếu cũ (`frontend/` Streamlit — giữ nguyên theo phạm vi)

### ISSUE-S5-01: `frontend/api_client.py` gửi sai trường `topic` tới `POST /api/study-topics`
- **Mức độ:** Cao (chặn luồng Study Topics trên Streamlit tham chiếu)
- **Tệp & vị trí ảnh hưởng:** `frontend/api_client.py::get_study_topics()` (dòng 127)
- **Endpoint bị ảnh hưởng:** `POST /api/study-topics`
- **Hiện tượng & tái hiện:**
  1. Hàm `get_study_topics()` trong Streamlit client gửi payload chứa khóa `"topic"`.
  2. Theo schema đóng băng `StudyTopicsRequest` (xác nhận qua OpenAPI của `backend/app/main.py` với `additionalProperties: false` / `extra="forbid"`), endpoint chỉ chấp nhận `topic_filter`, `include_mentioned_only`, `workspace_id`, `corpus_id`.
  3. Gửi `{"topic": "BFS"}` trực tiếp tới `POST /api/study-topics` trên backend thật trả về **HTTP `422 Unprocessable Entity`**.
- **Cách xử lý trong State 5:**
  - Giao diện React mới (`frontend/web/src/api/client.ts`) gửi đúng `topic_filter` và `include_mentioned_only`; bộ mock MSW (`frontend/web/src/mocks/handlers.ts`) và kiểm thử Vitest (`src/test/study-topics.test.tsx`) cũng kiểm tra nghiêm ngặt việc trả `422` nếu gửi nhầm khóa `topic`.
  - **Không sửa `backend/`** để nới lỏng `extra="forbid"`; giữ nguyên Streamlit làm bản tham chiếu.
- **Đề xuất khắc phục (khi bảo trì bản Streamlit ở State 6+):** Đổi khóa payload trong `frontend/api_client.py::get_study_topics()` thành `topic_filter` và bổ sung `include_mentioned_only`.

### ISSUE-S5-02: Màn hình Ôn tập Streamlit cũ (`frontend/screens/revision_ui.py`) không điều hướng sang Quiz với chủ đề sẵn có
- **Mức độ:** Trung bình
- **Endpoint / thành phần liên quan:** `/api/revision` vs `/api/study-topics` -> `/api/quiz`
- **Hiện tượng:** Bản Streamlit cũ không dùng `POST /api/study-topics` làm màn hình ôn tập chính và không chuyển trực tiếp khái niệm đã lọc sang Quiz / AI Chat kèm phân loại `supported` / `mentioned_only` / `uncertain`.
- **Cách xử lý trong State 5:** React UI (`frontend/web/src/pages/StudyTopicsPage.tsx`) lấy Study Topics làm màn hình chính, giữ Legacy Roadmap (`POST /api/roadmap` / `/api/revision`) ở tab phụ, và cung cấp thao tác nhanh **Hỏi AI** (`/chat`) và **Tạo Quiz** (`/quiz`).

---

## 2. Vấn đề tích hợp & môi trường được phát hiện và đã xử lý trong `frontend/web/`

### ISSUE-S5-03: React `<StrictMode>` gọi trùng `POST /api/sessions` và gây toast `401` giả khi khởi tạo phiên
- **Hiện tượng:** Trong môi trường dev có `<StrictMode>`, effect khởi tạo chạy hai lần có thể tạo hai phiên liên tiếp và làm request cũ báo `401`.
- **Khắc phục:** Áp dụng single-flight `runSingleFlightBootstrap()` và cờ kiểm soát bootstrap cùng bộ đếm `sessionEpoch` trong `frontend/web/src/session/SessionContext.tsx` để cô lập hoàn toàn các request chậm thuộc phiên cũ. Đã xác nhận `POST /api/sessions` tạo phiên sạch trong kiểm thử Vitest, Playwright và khi nối trực tiếp FastAPI Backend (`127.0.0.1:8001`).

### ISSUE-S5-04: Xử lý HTTP `202` thân rỗng khi xóa phiên ẩn danh (`DELETE /api/sessions/current`)
- **Hiện tượng:** Backend có thể trả HTTP `200` (JSON) hoặc HTTP `202 Accepted` với thân phản hồi rỗng khi Qdrant xóa nền chưa hoàn tất ngay. Nếu client luôn gọi `response.json()`, thao tác xóa phiên ở trạng thái `202` sẽ phát sinh lỗi `invalid_json`.
- **Khắc phục:** `DsaApiClient` xử lý tách biệt `200` và `202` (thân rỗng hợp lệ), hiển thị thông báo tiếng Việt rõ ràng về trạng thái xóa nền và dọn cache TanStack Query + trạng thái Chat/Quiz cục bộ.

### ISSUE-S5-05: Tương thích Vitest/jsdom trên Node `v26.14.0` và PowerShell ExecutionPolicy trên Windows
- **Hiện tượng:**
  1. PowerShell mặc định chặn `npm.ps1` / `npx.ps1`; trên Windows môi trường kiểm thử cần gọi `npm.cmd` / `npx.cmd`.
  2. Trên Node `v26.14.0`, `jsdom` phát cảnh báo `--localstorage-file` và ghi đè `AbortController`/`FormData`/`File` không đồng nhất với MSW Node v2.
- **Khắc phục:** Tạo `frontend/web/src/test/vitest-jsdom-env.ts` và `frontend/web/src/test/setup.ts` để giữ nguyên Web API chuẩn của Node và polyfill bộ nhớ `localStorage`/`sessionStorage` trong test. Kết quả: **26/26** bài test Vitest chạy ổn định.

### ISSUE-S5-06: Trùng cổng mặc định `127.0.0.1:8000` khi kiểm thử cục bộ trên máy phát triển
- **Hiện tượng:** Khi chạy `uvicorn app.main:app --port 8000` để kiểm thử tích hợp không dùng Groq, hệ điều hành báo `[WinError 10048]` do tiến trình `python` khác đang giữ cổng `8000` ở trạng thái `Bound`.
- **Khắc phục & khuyến nghị:** Không thay đổi cấu hình mặc định trong repo; tài liệu `frontend/web/README.md` giữ mặc định `VITE_API_BASE_URL=http://127.0.0.1:8000`, đồng thời kiểm thử tích hợp thực tế đã chạy thông suốt qua cổng thay thế `http://127.0.0.1:8001` (CORS backend chấp nhận nguồn `http://127.0.0.1:5173`).

---

## 3. Giới hạn Backend đóng băng cần lưu ý ở các State sau (không sửa Backend trong State 5)

### ISSUE-S5-07: Hành vi Backend thật khi chưa cấu hình `GROQ_API_KEY` (Chờ nghiệm thu State 2/3 live)
- **Quan sát thực tế trên FastAPI (`http://127.0.0.1:8001`, không có `GROQ_API_KEY`):**
  - `POST /api/chat`: Trả HTTP `200` với `generation_mode: "extractive"`, `generation_error: "not_configured"`, `confidence_score: 0.8988` và trích dẫn tài liệu gốc.
  - `POST /api/quiz`: Trả HTTP `200` với `questions: []`, `generated_count: 0`, `generation_mode: "unavailable"`, `generation_error: "not_configured"` (khi chủ đề hợp lệ); trả HTTP `422` khi chủ đề trộn nhiều nhóm không liên quan (`"Binary Search Tree and Merge Sort"`).
  - `POST /api/study-topics`: Trích xuất hoàn toàn không cần LLM (`llm_calls: 0`), trích được `15` khái niệm (`14 supported`, `1 mentioned_only`, `0 uncertain`) từ PDF/DOCX mẫu.
- **Trạng thái nghiệm thu:** Luồng sinh câu trả lời/quiz bằng **LLM trực tiếp (`generation_mode="llm"`)** vẫn thuộc **nghiệm thu live chờ của State 2 / State 3** (State 5 không chạy lời gọi Groq trả phí/live để bảo vệ hạn mức và phạm vi State).
