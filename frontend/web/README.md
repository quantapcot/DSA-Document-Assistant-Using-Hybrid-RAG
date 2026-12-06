# DSA Study Workspace — Web Frontend (State 5)

Giao diện web học tập môn **Cấu trúc Dữ liệu & Giải thuật (DSA)** xây dựng bằng **React + Vite + TypeScript + Tailwind CSS + React Router + TanStack Query + MSW**, kết nối tới FastAPI Hybrid RAG Backend.

> Giao diện Streamlit tham chiếu tại `frontend/` (`app.py`, `api_client.py`, `screens/`) vẫn được giữ nguyên để tương thích ngược và đối chiếu.

---

## 1. Yêu cầu môi trường

- **Node.js LTS** (đã kiểm thử trên `v26.14.0` / `npm 11.21.3`)
- *(Tùy chọn, chỉ khi chạy Real API Mode)*: Python + `.venv` để khởi chạy FastAPI Backend (`backend/app/main.py`) ở cổng `8000`.

---

## 2. Cài đặt & Chạy nhanh ở Chế độ Mock API (Không cần Backend / `GROQ_API_KEY`)

```powershell
cd frontend/web
npm.cmd install
Copy-Item .env.example .env
npm.cmd run dev
```

*(Lưu ý trên Windows PowerShell: nếu chính sách ExecutionPolicy chặn `npm.ps1`, dùng trực tiếp `npm.cmd` và `npx.cmd`.)*

Mặc định `.env.example` đặt:

```env
VITE_USE_MOCK_API=true
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Ở chế độ **Mock API (`VITE_USE_MOCK_API=true`)**, MSW (`public/mockServiceWorker.js`) mô phỏng toàn bộ hợp đồng API đóng băng (`POST /api/sessions`, `DELETE /api/sessions/current`, `GET/POST/DELETE /api/documents` & `/api/upload`, `POST /api/chat`, `POST /api/quiz`, `POST /api/study-topics`, `POST /api/roadmap`, `GET /health`, `GET /ready`) mà không cần Qdrant, mô hình ML cục bộ hay `GROQ_API_KEY`.

---

## 3. Chạy kết nối Real FastAPI Backend (Không cần `GROQ_API_KEY` cho luồng phi-LLM)

1. Khởi chạy FastAPI Backend từ thư mục gốc repository:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
2. Cập nhật `frontend/web/.env`:
   ```env
   VITE_USE_MOCK_API=false
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
3. Khởi chạy Vite dev server:
   ```powershell
   cd frontend/web
   npm.cmd run dev
   ```

> Lưu ý: Không bao giờ đặt `GROQ_API_KEY` vào `frontend/web/.env` hay bất kỳ biến `VITE_*` nào.

---

## 4. Build & Kiểm thử

```powershell
cd frontend/web

# Kiểm tra TypeScript và build production
npm.cmd run build

# Chạy Unit & Component tests (Vitest + Testing Library + MSW Node)
npm.cmd run test

# Cài trình duyệt Chromium cho Playwright (chỉ cần chạy lần đầu)
npx.cmd playwright install chromium

# Chạy Browser E2E tests trên Desktop (1366x860), Tablet (768x1024), Mobile (390x844)
npm.cmd run test:e2e
```

---

## 5. Kiến trúc thư mục `frontend/web/src/`

- `types/api.ts`: Kiểu TypeScript đối chiếu 1:1 với `backend/app/schemas/contracts.py` và các FastAPI routes.
- `api/`:
  - `client.ts`: `DsaApiClient` gắn `Authorization: Bearer <token>`, đồng bộ timeout từ `GET /health` (`chat: 90s`, `quiz: 240s`, `revision: 240s`, `upload: 300s` + biên vận chuyển), theo dõi tiến trình truyền file XHR tách biệt pha xử lý server, hỗ trợ `AbortSignal`.
  - `errors.ts`: Chuẩn hóa HTTP `400/401/403/404/413/422/429/500/503/504`, `invalid_json`, `network_error`, `generation_error`.
  - `validation.ts`: Kiểm tra query `<= 2000`, `sanitizeChatHistory` (`<= 6` tin, `<= 500` ký tự, chỉ `user`/`assistant`, loại tin lỗi), topic `1..150`, quiz `1..5`, tệp `.pdf`/`.docx` `<= 15 MB`.
- `session/`: `SessionContext.tsx` (single-flight bootstrap, kiểm tra hết hạn, xử lý HTTP 200 vs 202 khi xóa phiên, cô lập cache & state theo `sessionEpoch`), `StudyWorkspaceStore.tsx`, `ThemeContext.tsx`, `ToastContext.tsx`.
- `mocks/`: `fixtures.ts`, `state.ts`, `handlers.ts`, `browser.ts`, `server.ts`.
- `components/ui/` & `components/shared/`: Hệ thống component tái sử dụng (`AppShell`, `BackendStatusBadge`, `SessionStatusBar`, `CitationList`, `GenerationModeBanner`, `EvidenceStatusPill`, `MarkdownContent`, `ConfirmDialog`, `Toaster`, `Skeleton`, `EmptyAndError`).
- `pages/`: `OverviewPage`, `DocumentsPage`, `ChatPage`, `QuizPage`, `StudyTopicsPage`.
