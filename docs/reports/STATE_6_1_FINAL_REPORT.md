# State 6.1 – Authentication

## Bàn giao

- Nhánh `feat/state-6-authentication`, base `fd2d3eea88baa11ae8fd124d71dac332f6385fa4` từ `origin/main`. Công việc được commit cục bộ. Frontend giữ ở revision của base.
- Backend hoàn thành đủ 11 endpoint account. [API contract](../STATE_6_1_AUTH_API_CONTRACT.md) có schema, headers, mã lỗi và ví dụ. OpenAPI được sinh từ router và Pydantic models.
- [Setup và vận hành](../STATE_6_1_AUTH_SETUP.md) mô tả PostgreSQL/Alembic, Compose, Mailpit, SMTP production, CLI quản trị, backup, restore và rollback. [Hướng dẫn React/Vite](../STATE_6_1_FRONTEND_AUTH_INTEGRATION.md) mô tả account state, cookie, CSRF và việc giữ Study Session hiện tại.
- Lịch sử cục bộ gồm audit `542f03e`, database/migration `234a256`, Authentication Core `f8f492f`, authorization/security `47b437b` và commit kiểm thử/tài liệu đi kèm báo cáo này.

## Kiến trúc và schema

FastAPI gắn account router tại `/api/auth`. Lifespan kiểm tra migration và quản lý connection pool Auth. Các luồng học tập dùng router, scope và Retrieval Engine hiện có. Auth có app factory để chạy suite và smoke mà không khởi động embedding, reranker hoặc Groq.

| Bảng PostgreSQL | Nội dung |
| --- | --- |
| `auth_users` | UUID, email đã chuẩn hóa có unique constraint, Argon2id hash, role, status, verified/created/updated timestamps. |
| `auth_sessions` | UUID phiên, FK user, thời gian tạo/hết hạn/thu hồi. Một phiên là một chuỗi refresh rotation. |
| `auth_refresh_tokens` | SHA-256 hash, FK session, thời gian phát hành và dấu mốc đã dùng. Hash đã dùng giữ tới khi hết phiên để phát hiện replay. |
| `auth_email_tokens` | SHA-256 hash, FK user, mục đích verify/reset và thời hạn. Transaction tiêu thụ các token cùng mục đích sau khi hoàn tất. |
| `auth_rate_limits` | HMAC bucket key và cửa sổ thời gian, với upsert nguyên tử và commit độc lập để tính cả yêu cầu thất bại. |

Revision Alembic `6a01` tạo các bảng, constraints và indexes. PostgreSQL dùng named volume. Cạnh tranh khi đăng ký được xử lý bằng unique constraint và `ON CONFLICT`. Các thao tác đổi trạng thái account, session và challenge lấy khoá hàng của user theo cùng thứ tự.

## Chức năng và kiểm soát bảo mật

- `register`, `verify-email`, `resend-verification` dùng email/password, verify qua token 24 giờ và password account. `forgot-password`, `reset-password`, `change-password` dùng reset token 30 phút hoặc password hiện tại. Các luồng tiếp nhận email dùng phản hồi 202 đồng nhất và gửi SMTP sau commit.
- `login`, `refresh`, `logout`, `logout-all`, `me` dùng JWT HS256 15 phút và opaque refresh có hạn tối đa 7 ngày. JWT kiểm tra signature, type, issuer, audience, thời gian và session DB. Refresh replay thu hồi phiên tương ứng, còn logout-all, reset, đổi password và khoá account thu hồi tất cả phiên của user.
- `get_current_user` và `require_role` kiểm tra quyền phía Backend. CLI tạo admin pending qua terminal, từ chối trùng email và yêu cầu xác minh email. Lock/unlock và prune cũng có CLI.
- Cookie host-only HttpOnly giới hạn trong `/api/auth`, Secure ở production, SameSite cấu hình theo deployment. Thao tác cookie yêu cầu Origin trong allowlist và header CSRF. Auth validation giới hạn body JSON ở 8192 byte và trả mã lỗi đã lọc. Audit events dùng tên sự kiện và UUID nội bộ, không ghi email, password hoặc raw token.
- Production chặn config thiếu secret, DB, CORS HTTPS, secure cookie hoặc SMTP TLS credentials. Study scope xác minh Study Bearer cũ hoặc `X-Study-Session-Token`. Workspace/corpus được đối chiếu với lease trước khi truy cập.

## Kiểm thử

Chạy với Python 3.13, PostgreSQL 16.16 độc lập trên loopback, database mới cho mỗi bài PostgreSQL và SMTP capture qua socket. Dùng `ENV=test`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` và `AUTH_TEST_POSTGRES_URL` trỏ vào cluster test.

| Lệnh / hạng mục | Kết quả thực tế |
| --- | --- |
| `python -m pytest -q tests/auth/test_migrations.py` | PASS, 2. Database sạch, upgrade lại trên database có dữ liệu, kiểm tra schema và downgrade không xóa bảng nghiệp vụ có sẵn. |
| State 6 trong lần chạy cuối | PASS, 22 test. Bao gồm Argon2id, JWT, RBAC, race đăng ký, replay đồng thời, token invalid/expired, lock, CSRF, CORS, rate limit qua hai app instance, SMTP thật cục bộ, fail-closed, OpenAPI và Study compatibility. |
| `python -m pytest -q tests --ignore=tests/auth` | PASS, 585 test State 1–5. |
| `python -m pytest -q -rs tests` | PASS, 607 passed, 242 warnings, 88,01 giây. Lần chạy gộp đầu tiên có 4 FAIL vì biến môi trường test đặt Groq base URL khác giá trị được test cũ kiểm tra. Lần chạy cuối dùng URL mặc định, key test và chặn HTTP ra ngoài bằng proxy loopback. |
| `docker compose config --quiet` | PASS, Compose chính đọc được cấu hình với password test qua biến tiến trình. |
| `python tests/auth/docker_smoke.py` | PASS hai lần trên Docker Engine 29.9.3. Lần cuối build image backend, nâng schema tự động, gửi verification qua Mailpit, login, rotate refresh, đọc profile và logout qua HTTP. Compose dọn container, volume và image của project test sau khi xong. |
| SMTP production và trình duyệt HTTPS ở domain triển khai | BLOCKED. Chưa có cấu hình SMTP/HTTPS thật để xác minh TLS, inbox delivery và cookie policy của deployment. SMTP capture local đã nhận verification và recovery mail. |

Các bài kiểm thử sẵn có được giữ nguyên. Warnings hiện có đến từ fitz và API pathlib deprecated.

## Phạm vi tệp

| Khu vực | Tệp tạo/sửa |
| --- | --- |
| FastAPI | `backend/app/main.py`, `backend/app/api/routes/auth.py`, `backend/app/api/routes/health.py`, `backend/app/orchestration/study_sessions.py` |
| Auth package | `backend/app/auth/__init__.py`, `application.py`, `audit.py`, `cli.py`, `config.py`, `database.py`, `dependencies.py`, `errors.py`, `mail.py`, `models.py`, `rate_limit.py`, `schemas.py`, `security.py`, `service.py` |
| Migration | `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/6a01_auth_schema.py` |
| Config và Compose | `.env.example`, `backend/.env.example`, `backend/requirements.txt`, `docker-compose.yml`, `docker-compose.auth-dev.yml` |
| Kiểm thử | `tests/auth/conftest.py`, `requirements.txt`, `test_core.py`, `test_api.py`, `test_configuration.py`, `test_migrations.py`, `test_study_compatibility.py`, `docker-compose.smoke.yml`, `docker_smoke.py` |
| Tài liệu | `README.md`, `docs/reports/STATE_6_0_FINAL_REPORT.md`, `docs/reports/STATE_6_1_FINAL_REPORT.md`, `docs/STATE_6_1_AUTH_API_CONTRACT.md`, `docs/STATE_6_1_AUTH_SETUP.md`, `docs/STATE_6_1_FRONTEND_AUTH_INTEGRATION.md` |

## Việc còn lại trước khi phát hành

Frontend Team cần tích hợp các màn hình account và routes email, Auth state riêng với Study Context, CSRF headers và refresh single-flight. Cần xác minh luồng trên domain HTTPS và SMTP thật trước khi chấp nhận production. Biến môi trường thật và secret thuộc môi trường triển khai.

Ba tệp untracked có từ đầu nằm ngoài các commit State 6. Đó là `.vscode/settings.json`, `apply_mvp_v2_p0_fixes.py` và `docs/papers/final/02_RAGChecker_Supplemental.zip`. Push lên GitHub chờ yêu cầu tiếp theo.
