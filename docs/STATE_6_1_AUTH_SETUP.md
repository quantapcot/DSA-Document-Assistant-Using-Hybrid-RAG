# Vận hành Authentication State 6.1

## Phát triển local

1. Cài backend từ thư mục gốc bằng `python -m pip install -r backend/requirements.txt`. Nếu đã có `.env` hoặc `backend/.env`, bổ sung các biến mới vào bản hiện tại. Dùng các tệp `.env.example` làm mẫu.
2. Tạo hai secret ngẫu nhiên riêng bằng `python -c "import secrets; print(secrets.token_hex(32))"`. Dùng một secret cho `AUTH_POSTGRES_PASSWORD` trong `.env` gốc, và secret kia cho `AUTH_SECRET_KEY` trong `backend/.env`.
3. Chạy `docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml up -d --wait`. PostgreSQL dùng volume `auth_dev_postgres_data`, được bind loopback tại cổng 55432. Mailpit nhận SMTP trên cổng 1025, giao diện xem thư tại `http://127.0.0.1:8025`.
4. Điền `AUTH_DATABASE_URL=postgresql+psycopg://dsa_auth:<password>@127.0.0.1:55432/dsa_auth` vào `backend/.env`. Percent-encode mật khẩu nếu chứa ký tự đặc biệt trong URL. Dùng `ENV=development`, `AUTH_COOKIE_SECURE=false`, `AUTH_SMTP_MODE=plain` và địa chỉ Mailpit theo mẫu khi chạy bằng HTTP trên loopback.
5. Chạy các lệnh sau từ thư mục gốc.

```powershell
python -m alembic -c backend/alembic.ini upgrade head
$env:PYTHONPATH = "$PWD/backend"
python -m uvicorn app.auth.application:create_auth_app --factory --host 127.0.0.1 --port 8000
```

App trên phục vụ Auth và OpenAPI tại `http://127.0.0.1:8000/docs`. Để khởi động đầy đủ các API học tập, chạy `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` với cấu hình Qdrant/RAG của dự án. Khi cả DB URL và JWT key để trống trong development/test, Auth trả `503` và các API học tập vẫn chạy theo cấu hình hiện có.

## Triển khai

- Compose chính dùng PostgreSQL nội bộ tại `postgres:5432`, volume `auth_postgres_data`, và service `auth-migrate` hoàn tất trước khi backend khởi động. Cấu hình `AUTH_POSTGRES_PASSWORD` ở `.env` gốc và DSN phù hợp trong `backend/.env`. Sau khi đã điền cấu hình production, chạy `docker compose up -d --build backend`. Thêm service `frontend` nếu dùng Streamlit trong cùng Compose.
- Compose đọc `.env` gốc rồi `backend/.env` cho backend và migration. Cả hai tệp đều tùy chọn ở cấp Compose. Nếu bỏ các tệp, truyền cấu hình Auth và migration cho các service qua Compose override. Cache Hugging Face dùng volume `hf_cache`. Backend có thể phục vụ `/ready` khi hai database đã sẵn sàng và model đang được tải nền.
- Mặc định Compose khởi động backend trong production. `DSA_BACKEND_ENV=development` là tuỳ chọn riêng cho một deployment Compose local. Production cần `AUTH_SECRET_KEY`, PostgreSQL đã migrate, URL frontend HTTPS thuộc `AUTH_CORS_ORIGINS`, secure cookie, và SMTP có TLS cùng credentials. Backend kiểm tra phiên bản schema trong startup. `/ready` kiểm tra cả Qdrant và PostgreSQL khi Auth được cấu hình.
- Hạn chế quyền vào PostgreSQL và bảo vệ bản sao lưu bằng quyền truy cập và mã hoá phù hợp. Với PostgreSQL triển khai riêng, dùng role migration sở hữu schema và role runtime với quyền SELECT/INSERT/UPDATE/DELETE trên bảng auth, SELECT trên `alembic_version` và USAGE trên schema. Cung cấp `AUTH_MIGRATION_DATABASE_URL` cho tiến trình migration khi dùng role riêng. Bổ sung `sslmode=verify-full` cùng CA cho kết nối DB xuyên máy. Chỉ tin forwarded IP từ địa chỉ reverse proxy đã cấu hình ở Uvicorn hoặc ingress.
- Dùng `AUTH_SMTP_MODE=starttls` (thường cổng 587) hoặc `tls` (thường cổng 465), `AUTH_SMTP_USERNAME`, `AUTH_SMTP_PASSWORD` và sender được provider cho phép. `AUTH_APP_URL` là origin tin cậy của React/Vite. Kiểm tra cả bước SMTP nhận thư và mở liên kết tại email inbox kiểm thử trước khi đưa vào vận hành.
- API trả 202 khi tiếp nhận đăng ký hoặc recovery. Mail gửi sau khi commit, bằng tác vụ nền trong process. Nếu SMTP lỗi hoặc worker dừng trước khi gửi, yêu cầu resend/forgot sẽ tạo một liên kết mới. Theo dõi log `auth_email_delivery_failed` và `auth_email_accepted_by_smtp`. SMTP nhận thư và thư tới inbox là hai mốc vận hành riêng.
- Lên lịch chạy `python -m app.auth.cli prune` mỗi ngày bằng môi trường backend. Tác vụ xóa token email hết hạn, session hết hạn cùng refresh hashes và rate-limit buckets cũ hơn 24 giờ. Refresh đã dùng vẫn được giữ trong thời hạn phiên để phát hiện replay.

## Quản trị

```powershell
docker compose exec backend python -m app.auth.cli bootstrap-admin
docker compose exec backend python -m app.auth.cli lock-account user@example.com
docker compose exec backend python -m app.auth.cli unlock-account user@example.com
docker compose exec backend python -m app.auth.cli prune
```

Bootstrap hỏi email và password qua terminal, từ chối trùng email và tạo admin ở trạng thái `pending`. Admin xác minh email theo cùng API trước khi đăng nhập. Khoá account thu hồi tất cả phiên và email token hiện tại. Mở khoá phục hồi trạng thái theo lịch sử xác minh, người dùng phải đăng nhập lại.

## Migration, backup và rollback

1. Trước khi nâng cấp, tạm dừng backend nếu migration dự kiến làm thay đổi schema không tương thích. Sao lưu Auth DB bằng PostgreSQL client cùng major version, dùng cấu hình kết nối bảo mật hoặc password file.

```text
pg_dump --format=custom --file=auth-before-migration.dump --dbname=dsa_auth
pg_restore --list auth-before-migration.dump
```

Với Compose chính, gọi `pg_dump` từ container vì PostgreSQL nằm trên mạng nội bộ. Ví dụ dưới đây dùng DB/user mặc định và lưu bản sao ra thư mục backup bảo mật ngoài repository.

```powershell
docker compose exec -T postgres pg_dump --username=dsa_auth --dbname=dsa_auth --format=custom --file=/tmp/auth-before-migration.dump
docker compose cp postgres:/tmp/auth-before-migration.dump D:/secure-backups/auth-before-migration.dump
```

2. Thử restore vào database staging mới trước khi nâng cấp production. Chạy `python -m alembic -c backend/alembic.ini upgrade head`, kiểm tra `current` là `6a01` và chạy smoke. Với Compose chính, `docker compose run --rm auth-migrate` chạy riêng migration.
3. Để rollback ứng dụng khi schema còn tương thích, dừng phiên bản đang chạy và triển khai lại image đã xác minh. Giữ snapshot và database hiện tại. Khi rollback schema thực sự cần tháo State 6, dùng `python -m alembic -c backend/alembic.ini downgrade base` sau khi backup và xác minh trên staging. Lệnh này xoá toàn bộ bảng Auth cùng tài khoản và session. Lệnh tương ứng trong Compose là `docker compose run --rm auth-migrate alembic downgrade base`.
4. Để khôi phục dữ liệu, tạo database rỗng riêng rồi chạy `pg_restore --exit-on-error --no-owner --dbname=dsa_auth_restored auth-before-migration.dump`. Xác minh dữ liệu, grants, revision Alembic và khởi động với DSN mới. Sau restore snapshot Auth, thu hồi session và xóa email challenge còn lưu trước khi mở traffic để tránh khôi phục credential đã dùng hoặc đã thu hồi sau thời điểm backup. Ví dụ dùng SQL quản trị trong transaction.

```sql
BEGIN;
UPDATE auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL;
DELETE FROM auth_email_tokens;
COMMIT;
```

## Kiểm thử

`AUTH_TEST_POSTGRES_URL` trỏ đến database quản trị trong PostgreSQL test riêng. Role phải có CREATEDB và quyền xóa các database do chính role tạo. Suite tạo/xóa các database tên `state6_test_<uuid>`. SMTP capture trong test mở socket local và nhận thư bằng giao thức SMTP thật.

```powershell
python -m pip install -r tests/auth/requirements.txt
python -m pip install -r evaluation/requirements.txt
$env:ENV = "test"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:AUTH_TEST_POSTGRES_URL = "postgresql+psycopg://<test-user>:<test-password>@127.0.0.1:55432/postgres"
python -m pytest -q -rs tests/auth
python -m pytest -q tests --ignore=tests/auth
python tests/auth/docker_smoke.py
python tests/auth/docker_smoke.py --full-backend
```

Suite Auth hiển thị skip cho các ca PostgreSQL khi thiếu `AUTH_TEST_POSTGRES_URL`. Docker smoke dựng project test riêng, migrate trong container, chạy Auth qua HTTP, kiểm tra verification mail trong Mailpit, đăng nhập, refresh và logout. Lệnh tự dọn các container và volume của project test đó.

Tùy chọn `--full-backend` dùng Compose chính và khởi động `app.main`. Nó kiểm tra readiness, Study Session trên Qdrant và đợi embedding/reranker thực tải xong. Chế độ này cần đủ dung lượng đĩa, RAM và kết nối Hugging Face để tải model vào cache của project smoke.
