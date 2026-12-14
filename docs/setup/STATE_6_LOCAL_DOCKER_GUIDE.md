# Chạy State 6 bằng Docker local

Thành viên mới xem [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md) để chạy FastAPI và Vite trên Windows hoặc kiểm tra full Docker. Hướng dẫn này bổ sung các thao tác vận hành Compose.

## Cấu hình

Dùng Docker Engine cho Linux containers và Docker Compose v2.24 trở lên để hỗ trợ `env_file.required` và các override của smoke test. Lần chạy đầu cần mạng tải dependencies và model vào cache Hugging Face. Dùng cùng Compose project name của lần chạy trước để gắn đúng các volume hiện hữu. [Docker Compose environment files](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

1. Tạo `.env` từ `.env.example` nếu chưa có. Nếu đã có cấu hình, bổ sung giá trị mới vào tệp hiện tại. Compose nạp `.env` rồi `backend/.env` cho backend, worker và migration. Kiểm tra các giá trị ghi đè từ lần chạy development, nhất là DSN, `AUTH_APP_URL`, danh sách origin và SMTP.
2. Với DB mới, tạo mật khẩu PostgreSQL riêng. Điền `AUTH_POSTGRES_PASSWORD` và `AUTH_DATABASE_URL=postgresql+psycopg://dsa_auth:<password-đã-URL-encode>@postgres:5432/dsa_auth`. Với DB hiện hữu, dùng credentials của DB đó. `POSTGRES_PASSWORD` trong Compose được dùng khi khởi tạo volume DB mới.
3. Điền `AUTH_SECRET_KEY` và `AUTH_EMAIL_OUTBOX_KEY` từ hai lệnh dưới. Với DB đang có tài khoản, dùng lại hai khóa đã lưu. Đổi khóa Fernet khi đang có email pending có thể làm worker mất khả năng giải mã các job cũ.
4. Giữ `DSA_BACKEND_ENV=docker-local`, `AUTH_APP_URL=http://localhost:8080`, origin loopback đúng trong `AUTH_CORS_ORIGINS` và `AUTH_SMTP_HOST=mailpit` theo mẫu. Khi đổi `WEB_PORT`, cập nhật cả URL trong email và origin allowlist. Mở trình duyệt bằng đúng hostname của `AUTH_APP_URL` để cookie và Web Locks trên các tab dùng chung origin.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Khi cần gọi mô hình Groq, đặt `GROQ_API_KEY` và `GROQ_TOKENS_PER_MINUTE` theo hạn mức đã xác minh của model/tài khoản trong môi trường backend. Các biến `VITE_*` đi vào bundle công khai. Docker build đã đặt URL API tương đối và tắt MSW.

| Chế độ | Cấu hình |
| --- | --- |
| Docker local | Origin `http://localhost:8080`, PostgreSQL và SMTP qua DNS nội bộ, Mailpit UI trên `127.0.0.1:8025`. |
| Vite và FastAPI chạy trực tiếp | Vite dùng `http://127.0.0.1:8000` mặc định. Auth chạy với `ENV=development`, origin của Vite và dịch vụ từ `docker-compose.auth-dev.yml`. [Setup Authentication](STATE_6_1_AUTH_SETUP.md). |
| Production riêng | `ENV=production`, HTTPS origin, Secure cookie, SMTP TLS/STARTTLS có credentials và secret store. [Yêu cầu runtime Auth](STATE_6_1_AUTH_SETUP.md#triển-khai). |

## Build và khởi động

Với project đã chuyển Qdrant sang 1.20.3 và tách runtime Study Session, dùng `docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml up -d --build --wait --wait-timeout 360`. Dùng cùng hai tệp Compose khi chạy lại `up` để giữ `data/runtime/qdrant-v1203`. [Báo cáo chuyển đổi](reports/QDRANT_1_20_3_MIGRATION_REPORT.md).

```powershell
$composeFiles = @('-f', 'docker-compose.yml', '-f', 'docker-compose.qdrant-v1203.yml')
docker compose @composeFiles config --quiet
docker compose @composeFiles up -d --build --wait --wait-timeout 360
docker compose @composeFiles ps -a
```

Mở [React](http://localhost:8080) để dùng Auth và các chức năng học tập. `/ready` trên cùng origin kiểm tra các dependency. Lần tải model đầu, backend có thể đã ready trong lúc warmup còn chạy. Theo dõi `docker compose @composeFiles logs -f backend` cho tới khi thấy `Models preloaded (warmup) successfully.`.

Compose chạy migration. Chuẩn bị các login và grants riêng, cấu hình `PRACTICE_API_DATABASE_URL` dùng host `postgres:5432` và seed Golden vào database của chính stack này. [Thiết lập Practice cho Full Docker](STATE_6_MEMBER_QUICKSTART.md#full-docker-mode)

Đăng ký bằng React rồi mở [Mailpit](http://127.0.0.1:8025). Mở liên kết trong thư để xác minh email hoặc đặt lại mật khẩu. Mailpit là inbox local. SMTP được worker gọi trong mạng Compose. `AUTH_MAILPIT_UI_PORT` đổi cổng giao diện inbox khi cần.

Để chạy thêm Streamlit, dùng `docker compose @composeFiles --profile legacy up -d --build --wait`. Mở [Streamlit](http://localhost:8501). `LEGACY_PORT` đổi cổng host. Nếu nâng cấp một project đã chạy Streamlit mặc định, Compose cập nhật container service `frontend` sang Nginx khi chạy `up`. Sau đó profile `legacy` có thể mở lại cổng 8501.

## Migration, stop và restart

Compose tự chạy `auth-migrate` sau khi PostgreSQL healthy. Có thể theo dõi bằng `docker compose @composeFiles logs auth-migrate`. Sau khi sao lưu và khi cần chạy migration riêng, dùng `docker compose @composeFiles run --rm auth-migrate`. So sánh `docker compose @composeFiles exec backend alembic current` với `docker compose @composeFiles exec backend alembic heads`. Nhánh Coding Practice hiện dùng `6a03`. [Backup và rollback Auth](STATE_6_1_AUTH_SETUP.md#migration-backup-và-rollback)

```powershell
docker compose @composeFiles stop
docker compose @composeFiles up -d --wait --wait-timeout 360
docker compose @composeFiles restart backend
docker compose @composeFiles restart frontend
docker compose @composeFiles down
```

`stop` giữ container. `down` tháo container và network, giữ các named volume và bind mount. Thêm `--profile legacy` nếu muốn thao tác cùng Streamlit. Trước khi đổi project name, kiểm tra các volume hiện có bằng `docker volume ls`. Với migration hoặc thay đổi hạ tầng có rủi ro, sao lưu PostgreSQL, snapshot Qdrant và sao lưu `data/runtime` riêng. Giữ `hf_cache` để tái sử dụng model weights và giữ các khóa Auth ngoài bản sao lưu DB.

## Xử lý lỗi

| Triệu chứng | Kiểm tra |
| --- | --- |
| `frontend` chờ hoặc Nginx trả 502/503 | Kiểm tra `docker compose @composeFiles ps -a`, `docker compose @composeFiles logs auth-migrate backend qdrant postgres` và `/ready`. Sau khi thay Backend, cho Docker DNS và cache của Nginx cập nhật. |
| Trùng subnet Docker hoặc VPN | Chọn `WEB_PROXY_SUBNET` khác, đặt `WEB_PROXY_DYNAMIC_RANGE` bên trong subnet đó và dành `WEB_PROXY_IP` ngoài dynamic range. Chạy lại `docker compose @composeFiles config --quiet` rồi dùng các lệnh `down` và `up` ở trên để tạo lại network. |
| Login hoặc refresh trả CSRF 403 | Mở đúng URL loopback, kiểm tra `AUTH_CORS_ORIGINS` có đúng scheme, host và port. Kiểm tra `Origin` và `X-CSRF-Protection: 1`. Nếu đổi biến môi trường, dùng `docker compose @composeFiles up -d` để Compose cập nhật container. |
| Không có thư trong Mailpit | Kiểm tra `docker compose @composeFiles logs auth-email-worker mailpit` và `docker compose @composeFiles exec backend python -m app.auth.cli outbox-status`. Kiểm tra `AUTH_APP_URL` khi link trong inbox dẫn sai cổng. |
| Upload trả 413 | Kiểm tra file PDF/DOCX tối đa 15 MiB. Giới hạn tổng request multipart tại Nginx là 16 MiB. |
| Chat, Quiz hoặc Roadmap thông báo provider | Kiểm tra key và `GROQ_TOKENS_PER_MINUTE` trong môi trường backend. Kiểm tra log model warmup nếu tài liệu chưa lập chỉ mục được. |

## Kiểm thử cô lập

```powershell
python -m pip install -r tests/auth/requirements.txt
python tests/auth/docker_smoke.py --full-backend --with-frontend
docker build -t dsa-react-gateway:smoke frontend/web
python tests/auth/docker_proxy_smoke.py
```

Smoke Compose sinh tên project, credentials, cổng và volume test riêng. Playwright chạy trình duyệt qua Nginx serve bundle production. Smoke dừng container test và giữ các volume độc lập. Probe Nginx dùng upstream giả lập riêng để đo thời điểm từng sự kiện SSE. Có thể đặt `DOCKER_CLI` tới Docker CLI nếu lệnh `docker` chưa ở `PATH`.
