# State 6.0 – Preparation

## Nguồn code và Git

- Nhánh làm việc `feat/state-6-authentication`, tạo sau khi `main` fast-forward từ `0a0eefa` theo `git pull --ff-only origin main`.
- Base SHA `fd2d3eea88baa11ae8fd124d71dac332f6385fa4`. Khi tạo nhánh, `HEAD` và `origin/main` cùng trỏ đến SHA này.
- Nhánh ban đầu `fix/state-2-backend`, SHA `53690fc54b6144da59fe06b1aaec358cf2f3244e`. Git chỉ báo ba tệp untracked và chúng vẫn có mặt sau khi chuyển nhánh. Hai thư mục pytest cũ trong `data/runtime/` bị giới hạn quyền đọc.

## Kiến trúc hiện tại trên main

| Thành phần | Điểm vào và hành vi |
| --- | --- |
| FastAPI | `backend/app/main.py` gắn router health, chat, quiz, revision, study topics, upload, documents và sessions. Lifespan khởi tạo retrieval, warmup model và chạy sweeper. `app/core/config.py` đọc biến môi trường và các tệp `.env` theo thứ tự cấu hình. |
| Chat | `POST /api/chat` dùng `ChatRequest`/`RAGResponse`, intent routing, query rewriting, retrieval và generation, với fallback theo luồng hiện có. |
| Upload và tài liệu | `POST /api/upload` nhận multipart. List/delete tài liệu dùng Qdrant filters theo scope. Upload thay thế và xoá dùng kho tệp runtime và scope mutation lock. |
| Quiz | `POST /api/quiz` dùng `QuizRequest`/`QuizResponse`, chọn concept và evidence, sau đó tạo và xác minh câu hỏi. |
| Study Topics và Roadmap | `POST /api/study-topics` lấy concept inventory theo scope. `POST /api/roadmap` dựng lộ trình dựa trên inventory và evidence. `POST /api/revision` là alias deprecated. Các contract Pydantic nằm trong `app/schemas/`. |
| Hybrid RAG | `app/retrieval/` dùng Qdrant, BM25 và reranker. `app/orchestration/` chuẩn bị intent, scope và evidence. `app/generation/` tích hợp Groq và quản lý quota. Readiness hiện có kiểm tra Qdrant. |
| Phiên học | `SessionRegistry` lưu lease và SHA-256 của opaque token trong SQLite. `POST /api/sessions` tạo scope `session-…` trong corpus `study-sessions`. TTL mặc định 8 giờ. Xoá/expiry đánh dấu lease trước khi dọn tệp, Qdrant và cache. |
| Scope | `resolve_scope` xác thực Study Bearer rồi đối chiếu mọi workspace/corpus trong body, query hoặc header. Các scope legacy không có token chỉ dùng trong development/test, với scope session vẫn luôn yêu cầu token. |
| Docker | Compose có Qdrant volume, backend chạy một worker để phù hợp với cơ chế khoá scope hiện tại, bind mount runtime/config và frontend Streamlit. Chưa có PostgreSQL, migration framework hoặc delivery SMTP trong backend. |
| React/Vite | `frontend/web/src/api/client.ts` dùng `VITE_API_BASE_URL`, Study Bearer cho API học tập và cho upload qua XHR. `SessionContext.tsx` giữ lease trong sessionStorage và bootstrap lại khi hết hạn. `/health` cung cấp timeout và `/ready` báo readiness. |

## Quyết định State 6.1

- Giữ các router FastAPI hiện có và gắn riêng `/api/auth`. PostgreSQL/Alembic quản lý identity, session, token hash và bộ đếm giới hạn tốc độ. Qdrant tiếp tục phục vụ retrieval.
- Access JWT HS256 có TTL 15 phút, kiểm tra issuer, audience, type, session và trạng thái account trong DB. Refresh opaque có thời hạn tối đa 7 ngày tính từ login, xoay qua cookie HttpOnly. Replay thu hồi cả phiên trong transaction.
- Email verification và recovery dùng token một lần, lưu hash, gửi qua SMTP ngoài transaction. Đăng ký, gửi lại và forgot trả thông báo 202 đồng nhất.
- Tách các credential bằng router và header. API học tiếp nhận `X-Study-Session-Token` và Study Bearer cũ. Account JWT không cấp quyền truy cập workspace. State 6.2/6.7 quản lý liên kết dữ liệu học tập.
- CORS baseline dùng wildcard với credentials. State 6 thay bằng allowlist và yêu cầu Origin cùng header CSRF trên route thao tác cookie. Production phải cấu hình HTTPS, secret, DB và SMTP có TLS.
- Auth có thể kiểm thử qua một FastAPI app dùng cùng router/lifespan và không khởi động RAG. Production vẫn dùng `app.main:app`.

## Baseline

`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `ENV=test`. Chạy bằng Python 3.13 trong `.venv/state2`.

| Lệnh | Kết quả |
| --- | --- |
| `python -m pytest -q --basetemp=.venv/state6-baseline` | BLOCKED khi collect hai thư mục `data/runtime/pytest_*_tmp` có ACL cũ. |
| `python -m pytest -q tests --basetemp=.venv/state6-baseline-tests` | PASS, 585 passed, 241 warnings, 27,90 giây. Warnings đến từ fitz và API pathlib deprecated. |
| Docker baseline | BLOCKED tại bước audit. Docker CLI chưa có trong PATH và engine đang dừng. Kết quả xác minh Docker sau triển khai nằm trong [báo cáo State 6.1](STATE_6_1_FINAL_REPORT.md). |
| Groq live | Ngoài baseline offline. Suite dùng luồng offline hoặc mock provider ở các test hiện có. |
