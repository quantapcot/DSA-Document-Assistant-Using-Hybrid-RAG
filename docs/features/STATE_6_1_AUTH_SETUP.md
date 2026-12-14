# Vận hành Authentication State 6.1

Để chạy Auth cùng FastAPI, email worker, React và Coding Practice, dùng [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md). Các bước dưới đây cũng hỗ trợ chạy riêng Auth API khi cần chẩn đoán.

## Phát triển local

1. Cài backend từ thư mục gốc bằng `python -m pip install -r backend/requirements.txt`. Nếu đã có `.env` hoặc `backend/.env`, bổ sung các biến mới vào bản hiện tại. Dùng các tệp `.env.example` làm mẫu.
2. Tạo hai secret ngẫu nhiên riêng bằng `python -c "import secrets; print(secrets.token_hex(32))"`. Dùng một secret cho `AUTH_POSTGRES_PASSWORD` trong `.env` gốc, secret kia cho `AUTH_SECRET_KEY` trong `backend/.env`. Tạo thêm khóa mã hóa độc lập bằng `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` và đặt vào `AUTH_EMAIL_OUTBOX_KEY`. API và worker dùng cùng khóa outbox.
3. Chạy `docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml up -d --wait`. PostgreSQL dùng volume `auth_dev_postgres_data`, được bind loopback tại cổng 55432. Mailpit nhận SMTP trên cổng 1025, giao diện xem thư tại `http://127.0.0.1:8025`.
4. Điền `AUTH_DATABASE_URL=postgresql+psycopg://dsa_auth:<password>@127.0.0.1:55432/dsa_auth` vào `backend/.env`. Percent-encode mật khẩu nếu chứa ký tự đặc biệt trong URL. Dùng `ENV=development`, `AUTH_COOKIE_SECURE=false`, `AUTH_SMTP_MODE=plain` và địa chỉ Mailpit theo mẫu khi chạy bằng HTTP trên loopback.
5. Chạy các lệnh sau từ thư mục gốc.

```powershell
python -m alembic -c backend/alembic.ini upgrade head
$env:PYTHONPATH = "$PWD/backend"
python -m uvicorn app.auth.application:create_auth_app --factory --host 127.0.0.1 --port 8000
```

App trên phục vụ Auth và OpenAPI tại `http://127.0.0.1:8000/docs`. Để khởi động đầy đủ các API học tập, chạy `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` với cấu hình Qdrant/RAG của dự án. Khi cả DB URL và JWT key để trống trong development/test, Auth trả `503` và các API học tập vẫn chạy theo cấu hình hiện có.

Trong terminal thứ hai tại thư mục gốc, chạy worker. Trong terminal thứ ba, chạy React tại địa chỉ đã cấu hình trong `AUTH_APP_URL`.

```powershell
$env:PYTHONPATH = "$PWD/backend"
python -m app.auth.email_worker
```

```powershell
cd frontend/web
npm ci
npm run dev
```

## Triển khai

- Compose chính chạy React/Nginx ở `localhost:8080` với `DSA_BACKEND_ENV=docker-local`. PostgreSQL dùng `postgres:5432` và volume `auth_postgres_data`. `auth-migrate` chạy xong trước khi worker và backend bắt đầu. Streamlit chạy qua profile `legacy`. [Cấu hình và vận hành Docker local](STATE_6_LOCAL_DOCKER_GUIDE.md).
- Compose đọc `.env` gốc rồi `backend/.env` cho backend, worker và migration. Cả hai tệp đều tùy chọn ở cấp Compose. Nếu bỏ các tệp, truyền cấu hình Auth và migration cho các service qua Compose override. Cache Hugging Face dùng volume `hf_cache`. Backend có thể phục vụ `/ready` khi hai database đã sẵn sàng và model đang được tải nền.
- Production cần `AUTH_SECRET_KEY`, PostgreSQL đã migrate, URL frontend HTTPS thuộc `AUTH_CORS_ORIGINS`, Secure cookie và SMTP có TLS cùng credentials. Backend kiểm tra phiên bản schema trong startup. `/ready` kiểm tra cả Qdrant và PostgreSQL khi Auth được cấu hình.
- Hạn chế quyền vào PostgreSQL và bảo vệ bản sao lưu bằng quyền truy cập và mã hoá phù hợp. Với PostgreSQL triển khai riêng, dùng role migration sở hữu schema và role runtime với quyền SELECT/INSERT/UPDATE/DELETE trên bảng auth, SELECT trên `alembic_version` và USAGE trên schema. Cung cấp `AUTH_MIGRATION_DATABASE_URL` cho tiến trình migration khi dùng role riêng. Bổ sung `sslmode=verify-full` cùng CA cho kết nối DB xuyên máy. Chỉ tin forwarded IP từ địa chỉ reverse proxy đã cấu hình ở Uvicorn hoặc ingress.
- Dùng `AUTH_SMTP_MODE=starttls` (thường cổng 587) hoặc `tls` (thường cổng 465), `AUTH_SMTP_USERNAME`, `AUTH_SMTP_PASSWORD` và sender được provider cho phép. `AUTH_APP_URL` là origin tin cậy của React/Vite. Kiểm tra cả bước SMTP nhận thư và mở liên kết tại email inbox kiểm thử trước khi đưa vào vận hành.
- API trả 202 khi xử lý đăng ký hoặc recovery. Transaction ghi token hash và job Fernet cùng lúc. Worker claim bằng `FOR UPDATE SKIP LOCKED` và lease 5 phút, sau đó gửi SMTP ngoài transaction. Job qua các trạng thái `pending`, `processing`, `sent` hoặc `dead`. Lỗi SMTP tự thử lại tối đa 5 lần theo các khoảng 30, 60, 120 và 240 giây trong thời hạn challenge.
- Khi worker dừng, job pending vẫn nằm trong PostgreSQL. Job processing được nhận lại sau khi lease hết. Worker xác minh challenge còn hiệu lực trước khi gửi. Gửi là at-least-once. Nếu SMTP đã nhận thư nhưng worker dừng trước khi cập nhật DB, người nhận có thể nhận hai bản của cùng liên kết.
- Theo dõi tuổi hàng đợi qua `outbox-status` và log `auth_outbox_dead`, `auth_email_delivery_failed`, `auth_email_accepted_by_smtp`. Nếu job đã dead, sửa cấu hình hoặc khôi phục worker rồi yêu cầu liên kết mới qua resend/forgot. Dùng lại khóa Fernet cũ khi khôi phục worker cho các job hiện hữu. Trong đợt đổi khóa, dừng nhận job mới, đợi các job đang chờ hoàn tất rồi đổi khóa đồng thời ở API và worker.
- Lên lịch chạy `python -m app.auth.cli prune` mỗi ngày bằng môi trường backend. Tác vụ xóa token email hết hạn, session hết hạn cùng refresh hashes, rate-limit buckets cũ hơn 24 giờ và các job terminal cũ hơn 7 ngày. Ciphertext của job terminal được xóa ngay khi chuyển trạng thái.

## Quản trị

```powershell
docker compose exec backend python -m app.auth.cli bootstrap-admin
docker compose exec backend python -m app.auth.cli lock-account user@example.com
docker compose exec backend python -m app.auth.cli unlock-account user@example.com
docker compose exec backend python -m app.auth.cli prune
docker compose exec backend python -m app.auth.cli outbox-status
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

2. Thử restore vào database staging mới trước khi nâng cấp production. Chạy `python -m alembic -c backend/alembic.ini upgrade head`, đối chiếu `current` với `heads` của checkout và chạy smoke. Nhánh Coding Practice dùng `6a03`. Với Compose, chạy riêng migration bằng `docker compose run --rm auth-migrate` với cùng các file override và project name đang dùng. Downgrade từ `6a03` xuống `6a02` xóa catalog Practice. Downgrade tiếp xuống `6a01` cũng xóa Auth outbox. Cần sao lưu và thử restore trên staging trước khi thực hiện các bước này.
3. Để rollback ứng dụng khi schema còn tương thích, dừng phiên bản đang chạy và triển khai lại image đã xác minh. Giữ snapshot và database hiện tại. Khi rollback schema thực sự cần tháo State 6, dùng `python -m alembic -c backend/alembic.ini downgrade base` sau khi backup và xác minh trên staging. Lệnh này xoá toàn bộ bảng Auth cùng tài khoản và session. Lệnh tương ứng trong Compose là `docker compose run --rm auth-migrate alembic downgrade base`.
4. Để khôi phục dữ liệu, tạo database rỗng riêng rồi chạy `pg_restore --exit-on-error --no-owner --dbname=dsa_auth_restored auth-before-migration.dump`. Xác minh dữ liệu, grants, revision Alembic và khởi động với DSN mới. Sau restore snapshot Auth, thu hồi session và xóa email challenge còn lưu trước khi mở traffic để tránh khôi phục credential đã dùng hoặc đã thu hồi sau thời điểm backup. Ví dụ dùng SQL quản trị trong transaction.

```sql
BEGIN;
UPDATE auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL;
DELETE FROM auth_email_tokens;
UPDATE auth_email_outbox
SET state = 'dead', payload = NULL, lease_id = NULL, lease_until = NULL, last_error = 'database_restored', updated_at = now()
WHERE state IN ('pending', 'processing');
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
python tests/auth/docker_smoke.py --full-backend --with-frontend
```

Suite Auth hiển thị skip cho các ca PostgreSQL khi thiếu `AUTH_TEST_POSTGRES_URL`. Docker smoke dựng project test riêng, migrate trong container, chạy Auth qua HTTP, kiểm tra verification mail trong Mailpit, đăng nhập, refresh và logout. Lệnh dọn container test và giữ volume của project test đó.

Tùy chọn `--full-backend` dùng Compose chính và khởi động `app.main` cùng Nginx. Nó kiểm tra readiness, Study Session trên Qdrant và đợi embedding/reranker thực tải xong. Thêm `--with-frontend` để chạy Playwright với Nginx, profile Streamlit, API học tập và persistence qua restart. Smoke full stack cần đủ dung lượng đĩa, RAM và kết nối Hugging Face để tải model vào cache của project test.
