# Báo cáo State 6 — Tích hợp React vào Docker Compose

Ngày kiểm thử 08/12/2026. Nhánh `feat/state-6-authentication`, điểm bắt đầu `dfd716e44f05a874715117fc36fe14e3200c6591`. Branch giữ ancestry của `main` tại `a80542ce6fbde0e14692e6ef025835accc46c243`, bao gồm PR #23 và các commit Authentication ở State 6 trước đợt tích hợp này.

## Phạm vi tích hợp

- `frontend` dùng Node 22 để build từ lockfile. Nginx Alpine phục vụ React, SPA fallback và các endpoint FastAPI trên cùng origin `http://localhost:8080`. Trình duyệt giữ refresh token trong cookie HttpOnly. Auth và ứng dụng đọc chung cấu hình base URL.
- FastAPI, Qdrant và PostgreSQL chạy nội bộ. Nginx giữ header ứng dụng và thay forwarded headers từ client. Uvicorn chỉ chấp nhận IP của Nginx. Origin loopback, SameSite và kiểm tra CSRF tiếp tục áp dụng cho Auth local. Chế độ production yêu cầu HTTPS, Secure cookie và SMTP có TLS cùng credentials như trước.
- `streamlit` dùng Dockerfile và `.dockerignore` của frontend legacy qua profile `legacy`. Compose giữ Qdrant 1.20.3, optional env files, Qdrant dependency constraint, backend healthcheck `start_period: 300s`, background warmup và khóa tải embedding/reranker. Compose cũng giữ dependency PostgreSQL → `auth-migrate` → backend/worker, persistent volumes và file Compose Auth dev.
- Hai lỗi tích hợp được phát hiện trong kiểm thử. IP gateway cấp động trùng với IP tĩnh Nginx, nên pool cấp phát đã chuyển sang dải riêng. npm tạo lại `mockServiceWorker.js` khi cài phụ thuộc, nên Docker build loại tệp khỏi `dist`. Smoke Roadmap cũng được sửa để kiểm tra hành vi API trả `not_configured` khi thiếu cấu hình Groq.

## Kết quả kiểm thử

Docker Desktop Engine 29.9.3 và Docker Compose v5.7.0. Backend regression dùng PostgreSQL 16 trong container riêng. Các bài browser chạy Chromium bằng Playwright 1.65.2.

| Kiểm tra | Kết quả |
| --- | --- |
| `docker compose config --quiet`, cấu hình profile `legacy`, cấu hình `docker-compose.auth-dev.yml` | **PASS.** Cấu hình mặc định dùng port 8080 loopback. FastAPI, PostgreSQL và Qdrant dùng mạng Docker nội bộ. |
| `python tests/auth/docker_smoke.py --full-backend --with-frontend` | **PASS.** Build React/Nginx, backend và Streamlit. PostgreSQL, Qdrant, FastAPI, Mailpit, Nginx và Streamlit khởi động. Alembic hoàn thành trước backend/worker. Mailpit nhận email từ outbox thật. Hai model warmup thành công. Runtime Nginx qua `nginx -t` và kiểm tra image chỉ phục vụ bundle đã build. |
| `python tests/auth/docker_smoke.py` | **PASS.** PostgreSQL, Mailpit, Auth outbox và Alembic hoạt động qua Compose Auth dev riêng. |
| React/Auth qua Nginx | **PASS, 2 bài Playwright.** Đăng ký, gửi lại email, mở link Mailpit, xác minh, login, reload multi-tab, đổi mật khẩu, logout, login lại, forgot/reset và logout mọi thiết bị. Smoke HTTP xác nhận refresh rotation và từ chối cả Origin lạ lẫn thiếu CSRF header. |
| Study API qua Nginx | **PASS.** Guest Session, upload PDF và lập chỉ mục Qdrant, ngưỡng upload (15 MiB file, 16 MiB body), Study Session isolation, Chat trích dẫn tài liệu, Study Topics và hợp đồng `not_configured` của Quiz/Roadmap. |
| `python tests/auth/docker_proxy_smoke.py` | **PASS.** Upstream test xác nhận method, query, JSON body, cookie/`Set-Cookie`, Authorization, Origin, CSRF, content type và response headers đi qua Nginx. Forwarded headers giả lập được thay. Hai SSE event đến theo từng đợt từ upstream test. |
| Restart backend, frontend, PostgreSQL và Qdrant | **PASS.** React/API hồi phục, tài khoản đăng nhập lại được, Study PDF và citations còn. So sánh path, kích thước và mtime của các model blobs sau warmup lần hai cho kết quả giống nhau. |
| `python -m pytest -q -rs tests` | **PASS, 620 bài.** 585 bài State 1–5 và 35 bài Auth, bao gồm migration trên PostgreSQL test, SMTP và cấu hình `docker-local`. |
| `npm run lint`, `npm test`, `npm run test:e2e -- --workers=2` | **PASS.** TypeScript check, 41 Vitest và 15 Playwright UI regression dùng MSW trên desktop, tablet, mobile. |
| Groq live cho Chat, Quiz và Roadmap | **BLOCKED.** Cấu hình local để `GROQ_TOKENS_PER_MINUTE=0` với quota bypass tắt. Runtime hiện có chặn live calls trong trường hợp này. Chưa có hạn mức được xác minh cho lần chạy này. |

Compose smoke dùng project, test account, database, runtime volume và cache riêng. Test chỉ dừng container test, giữ named volumes. Ba tệp untracked có từ đầu được kiểm tra SHA-256 và giữ nguyên. Vite vẫn cảnh báo chunk trên 500 kB và Pytest có cảnh báo deprecation. Các suite nêu trên vẫn hoàn thành.

## Commit triển khai

- `9c988cd` — React/Nginx, Compose, hai API client và cấu hình Auth local.
- `015c44a` — Smoke test full stack, Playwright qua Nginx, CSRF, SSE và persistence.
- `5eafc22` — Loại MSW worker do npm tạo khỏi runtime image và xác minh nội dung image.

## Tệp thay đổi

| Nhóm | Tệp |
| --- | --- |
| Compose và môi trường | `docker-compose.yml`, `.env.example`, `backend/app/auth/config.py` |
| React gateway | `frontend/web/Dockerfile`, `frontend/web/.dockerignore`, `frontend/web/nginx/default.conf`, `frontend/web/nginx/backend-proxy.conf` |
| API client | `frontend/web/src/api/config.ts`, `frontend/web/src/api/client.ts`, `frontend/web/src/auth/api.ts` |
| Kiểm thử | `tests/auth/docker-compose.full-smoke.yml`, `tests/auth/docker_smoke.py`, `tests/auth/docker_proxy_smoke.py`, `tests/auth/test_configuration.py`, `frontend/web/playwright.config.ts`, `frontend/web/e2e/auth.real.spec.ts` |
| Tài liệu | `README.md`, `docs/STATE_6_REACT_DOCKER_ARCHITECTURE.md`, `docs/STATE_6_LOCAL_DOCKER_GUIDE.md`, `docs/STATE_6_1_AUTH_SETUP.md`, `docs/STATE_6_1_FRONTEND_AUTH_INTEGRATION.md`, báo cáo này |

Xem sơ đồ service, các biến cấu hình, lệnh khởi động và quy trình bảo toàn volume trong [kiến trúc Docker](../STATE_6_REACT_DOCKER_ARCHITECTURE.md) và [hướng dẫn chạy local](../STATE_6_LOCAL_DOCKER_GUIDE.md).
