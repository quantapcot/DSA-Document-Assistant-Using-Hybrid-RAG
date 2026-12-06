# STATE 5 — BÁO CÁO TỔNG KẾT & BÀN GIAO FRONTEND

**Dự án:** `DSA-Document-Assistant-Using-Hybrid-RAG`  
**Nhánh làm việc:** `feat/state-5-frontend` (khởi tạo từ commit `6eb68d2eb098da427b1039c8ab2b823d2fff4ee4`)  
**Trạng thái:** Hoàn thành Frontend Web & Tích hợp Mock + Tích hợp Backend cục bộ (phi-LLM), sẵn sàng chuyển tiếp cho State 6+.

---

## 1. Phạm vi & Bảo vệ nhánh đóng băng

- **Các nhánh được bảo toàn nguyên trạng:**
  - `origin/main`: `ee1cb58f8ff75ae0342a391d791b51001881e8f7`
  - `origin/fix/state-2-live-resolution`: `23f96bea87c89ba6358a6efd32849e44ef9046d6`
  - `origin/feat/state-3-rag-optimization`: `2f32ff8bdf2d5d51c3d7e8cb9126a0161845e9de`
  - Gốc bàn giao State 5: `6eb68d2eb098da427b1039c8ab2b823d2fff4ee4`
- **Không sửa đổi:** `backend/`, `evaluation/`, các file ledger/đánh giá đóng băng, và giao diện Streamlit tham chiếu (`frontend/app.py`, `frontend/api_client.py`, `frontend/screens/`).
- **Lưu ý trạng thái working tree trước đó:** Trên cây thư mục kiểm tra ban đầu, các tệp dưới `data/corpus/` hiển thị trạng thái `D` (thiếu trên đĩa tại checkout) và **không bị tác động hay đưa vào commit State 5**. Các dữ liệu tạm sinh ra khi chạy thử nghiệm backend trong `data/runtime/` (đã nằm trong `.gitignore`) được dọn sạch trước khi bàn giao.

---

## 2. Kiến trúc & Công nghệ Frontend mới (`frontend/web/`)

Ứng dụng web học tập DSA cho sinh viên được xây dựng tại `frontend/web/` với cấu trúc mô-đun rõ ràng:

- **Stack chính (theo `frontend/web/package.json`):**
  - React `^19.1.0`, Vite `^6.2.5`, TypeScript `^5.8.2`
  - Tailwind CSS `^4.1.3` (`@tailwindcss/vite`), hỗ trợ chuyển đổi **Sáng / Tối** (mặc định giao diện Sáng)
  - Radix UI primitives (`@radix-ui/react-dialog`, `@radix-ui/react-dropdown-menu`, `@radix-ui/react-slot`, `@radix-ui/react-tabs`, `@radix-ui/react-tooltip`)
  - React Router DOM `^7.5.0`, TanStack Query `^5.71.0`
  - Markdown & Học thuật an toàn: `react-markdown`, `remark-gfm`, `remark-math`, `rehype-katex`, `rehype-highlight`, `rehype-sanitize`
  - Kiểm thử & Mock API: `msw` `^2.7.3`, `vitest` `^3.1.1`, `@testing-library/react` `^16.3.0`, `@playwright/test` `^1.51.1`

- **Cấu trúc tệp chính trong `frontend/web/src/`:**
  - `types/api.ts`: Kiểu dữ liệu đối chiếu trực tiếp với `backend/app/schemas/contracts.py` và OpenAPI thực tế.
  - `api/client.ts`: `DsaApiClient` gắn `Authorization: Bearer <token>`, tự đồng bộ `study_request_timeouts` từ `GET /health` (`chat: 90s`, `quiz: 240s`, `revision: 240s` + biên vận chuyển), tách tiến trình truyền tệp XHR khỏi pha lập chỉ mục server, hỗ trợ `AbortSignal` không tuyên bố sai việc hủy tác vụ phía backend.
  - `api/validation.ts` & `api/errors.ts`: Kiểm tra giới hạn đầu vào (Chat `<= 2000` ký tự, `sanitizeChatHistory` tối đa `6` lượt / `500` ký tự/lượt / chỉ `user` và `assistant` / bỏ qua tin lỗi; Topic `1..150` ký tự; Quiz `1..5` câu; tệp `.pdf`/`.docx` rỗng/quá 15 MB) và ánh xạ HTTP `400/401/403/404/413/422/429/500/503/504` cùng các mã `generation_error`.
  - `session/SessionContext.tsx`: Khởi tạo phiên ẩn danh single-flight, kiểm tra hết hạn định kỳ, tự động phục hồi khi `401`, phân biệt `HTTP 200` vs `HTTP 202` khi xóa phiên, dọn cache TanStack Query và chống race condition qua `sessionEpoch`.
  - `components/ui/` & `components/shared/`: Bộ thành phần tái sử dụng (`AppShell`, `BackendStatusBadge`, `SessionStatusBar`, `CitationList`, `GenerationModeBanner`, `EvidenceStatusPill`, `MarkdownContent`, `ConfirmDialog`, `Toaster`, `Skeleton`, `EmptyAndError`, `Button`, `Card`, `Input`, `Badge`, `Tabs`, `DropdownMenu`).
  - `pages/`:
    1. `OverviewPage.tsx` (`/`): Tóm tắt trạng thái kết nối, phiên ẩn danh, tài liệu hiện có (không bịa đặt số liệu phân tích cá nhân hóa).
    2. `DocumentsPage.tsx` (`/documents`): Kéo-thả/chọn `.pdf`/`.docx`, hiển thị tiến trình upload tách biệt xử lý server, bảng siêu dữ liệu, làm mới & xóa có xác nhận.
    3. `ChatPage.tsx` (`/chat`): Hỏi đáp đa lượt phân biệt rõ `llm`, `extractive`, `abstained`, `unavailable`, hiển thị `confidence_score` đúng ngữ nghĩa, trích dẫn nguồn, KaTeX, code highlight có nút sao chép, nút dừng chờ frontend.
    4. `QuizPage.tsx` (`/quiz`): Thiết lập chủ đề/số câu `1..5`, ẩn `correct_index` và giải thích trước khi nộp, chấm điểm theo chỉ số 0-based trên tổng số câu thực tế (kể cả partial `3/5` hoặc rỗng `0/N`), xem lại lời giải & bằng chứng.
    5. `StudyTopicsPage.tsx` (`/study-topics`): Giao diện ôn tập chính qua `POST /api/study-topics` (`topic_filter`, `include_mentioned_only`), lọc theo trạng thái bằng chứng (`supported`, `mentioned_only`, `uncertain`), nhóm theo `category`, thao tác nhanh **Hỏi AI** & **Tạo Quiz**, cùng tab phụ cho Legacy Roadmap (`POST /api/roadmap`).
  - `mocks/`: `fixtures.ts`, `state.ts`, `handlers.ts`, `browser.ts`, `server.ts` và `public/mockServiceWorker.js`.

---

## 3. Hướng dẫn cài đặt, cấu hình `.env` & Khởi chạy

### Yêu cầu môi trường đã kiểm chứng trên máy phát triển
- **Node.js LTS:** `v26.14.0` (`npm 11.21.3`)
- **Python virtualenv (cho Real Backend / Pytest / Streamlit):** `.venv` tại thư mục gốc repository (`Python 3.13.2`)

### Chế độ A — Mock API (`VITE_USE_MOCK_API=true`, mặc định không cần Backend / Groq)
1. Cài dependencies và tạo `.env`:
   ```powershell
   cd frontend/web
   npm.cmd install
   Copy-Item .env.example .env
   ```
2. Đảm bảo `frontend/web/.env` chứa:
   ```env
   VITE_USE_MOCK_API=true
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
3. Khởi chạy Vite dev server:
   ```powershell
   npm.cmd run dev
   ```
   Mở `http://127.0.0.1:5173/`.

### Chế độ B — Kết nối Real FastAPI Backend (Không cần `GROQ_API_KEY` cho các luồng phi-LLM)
1. Tại thư mục gốc repository, chạy Backend (nếu cổng `8000` bận, đổi sang `--port 8001` và cập nhật `VITE_API_BASE_URL` tương ứng):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
   *(Lần đầu khởi động đã tải sẵn hai mô hình `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` và `BAAI/bge-reranker-v2-m3` về cache HuggingFace cục bộ.)*
2. Cập nhật `frontend/web/.env`:
   ```env
   VITE_USE_MOCK_API=false
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
3. Chạy `npm.cmd run dev` trong `frontend/web/` và mở `http://127.0.0.1:5173/`.
4. **Cảnh báo bảo mật:** Tuyệt đối không đặt `GROQ_API_KEY` hoặc token nhạy cảm vào `frontend/web/.env` hay bất kỳ biến `VITE_*` nào.

---

## 4. Kết quả kiểm thử & Tách bạch trạng thái nghiệm thu

### A. Nghiệm thu trên Mock API Mode (Hoàn thành — Đã kiểm chứng trực tiếp sau lần sửa mã cuối cùng)
| Hạng mục | Lệnh chạy | Kết quả quan sát |
|---|---|---|
| Build & TypeScript | `npm.cmd run build` (`tsc -b && vite build`) | **Đạt:** 0 lỗi biên dịch, đóng gói xong trong `5.60s` (`✓ 2469 modules transformed`) |
| Unit & Component Tests | `npm.cmd run test` (`vitest run`) | **Đạt:** **6/6** tệp test, **26/26** ca kiểm thử passed trong `11.37s` |
| Browser Responsive E2E | `npm.cmd run test:e2e` (`playwright test`) | **Đạt:** **15/15** ca kiểm thử passed trong `14.2s` trên `desktop` (`1366x860`), `tablet` (`768x1024`), `mobile` (`390x844`) |

### B. Kiểm thử hồi quy Python & Khả năng tương thích Streamlit tham chiếu (Hoàn thành)
| Hạng mục | Lệnh chạy | Kết quả quan sát |
|---|---|---|
| Bộ kiểm thử Python toàn repo | `.\.venv\Scripts\python.exe -m pytest -q` | **Đạt:** **562 passed**, 241 warnings trong `29.03s` (không có ca fail/skip) |
| Giao diện Streamlit tham chiếu | `streamlit run frontend/app.py --server.port 8501` (`BACKEND_URL=http://127.0.0.1:8001`) | **Khởi chạy ổn định:** `/_stcore/health` `200 ok`, `/` HTTP `200` |

### C. Kiểm thử tích hợp cục bộ với Real FastAPI Backend — Không dùng `GROQ_API_KEY` (Hoàn thành)
Thực hiện trên `uvicorn app.main:app` chạy ở `http://127.0.0.1:8001` với `GROQ_API_KEY` được gỡ bỏ hoàn toàn:
- **Kiểm tra hợp đồng OpenAPI (`app.openapi()` & `/openapi.json`):** Xác nhận đầy đủ 13 đường dẫn (`/`, `/health`, `/ready`, `/api/sessions`, `/api/sessions/current`, `/api/upload`, `/api/documents`, `/api/documents/{document_id}`, `/api/study-topics`, `/api/chat`, `/api/quiz`, `/api/revision`, `/api/roadmap`) và schema khớp với `frontend/web/src/types/api.ts`.
- **Kiểm tra HTTP trực tiếp (`verify_real_backend.py`):**
  - `/health` (`200`), `/ready` (`200`, `qdrant: "ready"`, `reranker_configured: true`), `OPTIONS /api/sessions` trả header CORS cho `http://127.0.0.1:5173`.
  - `POST /api/sessions` (`201`) -> `POST /api/upload` (`.txt` -> `400`, PDF rỗng -> `400`, PDF hợp lệ `200` với 3 chunks, DOCX hợp lệ `200` với 1 chunk) -> `GET /api/documents` (`200`, `total: 2`).
  - `POST /api/study-topics` (`200`, trích được `15` khái niệm với `14 supported`, `1 mentioned_only`, `0 uncertain`, `llm_calls: 0`; gửi khóa cũ `"topic"` -> `422`).
  - `POST /api/chat` (`200`, `generation_mode: "extractive"`, `generation_error: "not_configured"`, `confidence_score: 0.8988`, có trích dẫn; query `>2000` ký tự -> `422`).
  - `POST /api/quiz` (chủ đề ghép `"Binary Search Tree and Merge Sort"` -> `422`; chủ đề đơn `"Binary Search Tree"` -> `200`, `generated_count: 0`, `requested_count: 2`, `generation_mode: "unavailable"`, `generation_error: "not_configured"`).
  - `DELETE /api/documents/{id}` (`200`, xóa lần 2 -> `404`), `DELETE /api/sessions/current` (`200` -> request tiếp theo trả `401`).
- **Kiểm tra trình duyệt Chromium nối React Web App (`VITE_USE_MOCK_API=false`, `http://127.0.0.1:5173`) vào FastAPI (`http://127.0.0.1:8001`):**
  - Toàn bộ luồng từ Overview -> Upload PDF & DOCX thật -> Study Topics (`15` khái niệm) -> **Hỏi AI** (nhận kết quả `extractive` + trích dẫn) -> Quiz (`422` chủ đề ghép + `0/5` thông báo thiếu `GROQ_API_KEY`) -> Xóa DOCX -> Tạo phiên mới -> Xóa phiên hiện tại đều chạy thông suốt với **0 `pageErrors`**.

### D. Nghiệm thu Live LLM — CHƯA THỰC HIỆN (Pending State 2 / State 3 Live Acceptance)
- Các phản hồi `generation_mode="llm"` thực tế từ Groq trên Chat, Quiz sinh câu hỏi đầy đủ (`1..5` câu) và kiểm chứng end-to-end với mô hình ngôn ngữ lớn **chưa được kiểm thử trực tiếp** trong State 5 do quy tắc không tiêu tốn quota/không cấu hình `GROQ_API_KEY`, đồng thời chờ State 4 / State 6 khi kích hoạt key hợp lệ phía Backend.

---

## 5. Chỉ dẫn tiếp nối cho State 6+

1. Khi có `GROQ_API_KEY` phía Backend (State 4 / State 6), chạy kiểm thử nghiệm thu live để xác nhận `generation_mode="llm"` trên Chat (`POST /api/chat`), Quiz (`POST /api/quiz` có câu hỏi kiểm chứng + partial + giải thích) và Legacy Roadmap (`POST /api/roadmap`).
2. Nếu cần tiếp tục hỗ trợ giao diện Streamlit tham chiếu, cập nhật `frontend/api_client.py::get_study_topics()` dùng `topic_filter` thay cho `topic` (chi tiết xem [STATE_5_ISSUE_LOG.md](./STATE_5_ISSUE_LOG.md)).
3. Mở rộng các tính năng State 6 trên nền `frontend/web/src/pages/` và `frontend/web/src/session/` mà không phá vỡ cô lập phiên (`sessionEpoch`) và hợp đồng kiểm tra đầu vào.
