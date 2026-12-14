# STATE 6.8.7 — SUPPORTING FEATURES & UI/UX IMPLEMENTATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED (OFFLINE / MOCKED API SCOPE)` — `0` live LLM calls  

---

## 1. Kết quả Audit React Frontend (`frontend/web/src/`)
Đối chiếu toàn bộ các trang hiện có (`ChatPage.tsx`, `QuizPage.tsx`, `DocumentsPage.tsx`, `StudyTopicsPage.tsx`) với hợp đồng Backend đã mở rộng trong `6.8.2–6.8.6` (không chỉnh sửa các tệp Coding Workspace của State 6.4 như `PracticeProblemPage.tsx` để tránh xung đột):

| Luồng UI | Trạng thái trước 6.8.7 | Cải tiến thực hiện trong 6.8.7 |
|---|---|---|
| **Citations (`CitationList.tsx`, `types/api.ts`)** | `Citation.page` bắt buộc `number` và luôn in `· Trang {page}` | Cho phép `page: number \| null`; chỉ hiển thị `· Trang {page}` khi `typeof page === "number" && page > 0` (không hiện số trang giả cho tài liệu Markdown). Bảo toàn sparse `[label]`. |
| **Chat (`ChatPage.tsx`, `GenerationModeBanner.tsx`)** | Đã tách rõ `llm`, `extractive`, `abstained`, `unavailable`, `is_safe`, lịch sử `<= 6` lượt, hủy chờ | Tương thích đầy đủ với citation sparse labels, source-quality notes và abstention từ `6.8.2`/`6.8.6`; không bao giờ hiển thị `extractive` fallback như câu trả lời LLM đã xác minh. |
| **Quiz (`QuizPage.tsx`)** | Đã hỗ trợ `requested_count`, `generated_count`, partial sets, giải thích đáp án, citation, lỗi quota/timeout | Giữ sạch không thêm persistent quiz history (thuộc State 6.7); tương thích hoàn toàn với hợp đồng `6.8.3`. |
| **Document Management (`DocumentsPage.tsx`, `types/api.ts`)** | Chưa hiển thị các trường mới của `6.8.5` và chưa ẩn nút Xóa với System KB | Tích hợp `duplicate_content`, `replaced`, `document_sha256` (rút gọn 8 ký tự), `cleaning_audit` (số dòng nhiễu đã lọc), `source_quality_warning_count` (badge cảnh báo nguồn), `pending_file_cleanup` (toast cảnh báo dọn nền), và ẩn thao tác Xóa với scope System KB (`system_dsa_v1` / `system_dsa_knowledge`). Không lộ internal filesystem paths. |
| **Study Topics & Roadmap (`StudyTopicsPage.tsx`)** | Đã có 2 tab (`Chủ đề học tập` + `Lộ trình ôn tập` gọi `/api/roadmap`), nhưng `prerequisites` hiển thị raw IDs (`T1, T2`) | Giữ nguyên tab Roadmap tái sử dụng `/api/roadmap`; hiển thị tên chủ đề tiên quyết kèm ID (`Binary Search Tree (T2)`) thay vì raw ID, hiển thị đầy đủ `warnings` và `uncovered_topics` (coverage gaps). |

---

## 2. Kết quả Kiểm chứng Frontend
*Lưu ý minh bạch:* Các bài test Vitest sử dụng **MSW mock API** (`src/mocks/handlers.ts`), không gọi live LLM.
- **TypeScript (`npx tsc --noEmit`):** **PASS (`0` errors)**.
- **Vitest (`npm test -- --run`):** **`8/8` test files, `62/62` tests PASS** (`17.15s`) — gồm `auth.test.tsx`, `practice.test.tsx`, `chat.test.tsx`, `quiz.test.tsx`, `documents-and-session.test.tsx`, `study-topics.test.tsx`, `api-client.test.ts`, `validation.test.ts`.
- **Production Build (`npm run build` / `tsc -b && vite build`):** **PASS**.
