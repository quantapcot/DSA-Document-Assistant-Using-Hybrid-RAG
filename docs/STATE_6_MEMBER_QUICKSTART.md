# State 6 — Member Quick Start

Hướng dẫn này dành cho nhánh `feat/state-6-coding-practice` trên Windows PowerShell. Dùng **Local Development Mode** để phát triển hàng ngày. Chế độ này chạy PostgreSQL và Mailpit trong Docker, còn FastAPI, email worker và React/Vite chạy trực tiếp trên Windows. Dùng **Full Docker Mode** khi cần kiểm tra React/Nginx và các service trong cùng mạng Compose.

## A. Công cụ cần cài

| Công cụ | Kiểm tra |
| --- | --- |
| Git | `git --version` |
| Python 3.11 và Python Launcher | `py -3.11 --version` |
| Node.js 22 và npm | `node --version`, `npm.cmd --version` |
| Docker Desktop ở chế độ Linux containers, Compose v2.24 trở lên | `docker version`, `docker compose version` |
| GNU C++ có hỗ trợ C++17/20/23, chỉ cần nếu seed Golden | `g++ --version` hoặc `& 'C:/msys64/ucrt64/bin/g++.exe' --version` |

Mở Docker Desktop trước khi chạy Compose. Lần đầu cần mạng để tải packages, Docker images và các model Hugging Face.

## B. Clone và cài dependencies

```powershell
git clone https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git
Set-Location DSA-Document-Assistant-Using-Hybrid-RAG
git switch feat/state-6-coding-practice
git branch --show-current

py -3.11 -m venv .venv
. ./.venv/Scripts/Activate.ps1
python --version
python -m pip install -r backend/requirements.txt

Push-Location frontend/web
npm.cmd ci
Pop-Location
```

Nếu PowerShell chặn script kích hoạt, trong từng lệnh Python dùng `& ./.venv/Scripts/python.exe` từ gốc repository. Không cần Conda hay tên environment cố định. Mỗi terminal Python mới cần kích hoạt lại môi trường hoặc gọi trực tiếp executable này.

## C. Cấu hình môi trường

Từ gốc repo, tạo tệp local và mở bằng editor. Các biến minh họa dưới đây phải được điền trước khi chạy. Giữ lại các giá trị hiện có nếu dùng database đã khởi tạo.

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
notepad.exe .env
```

| Biến | Windows trực tiếp | Full Docker |
| --- | --- | --- |
| `AUTH_POSTGRES_PASSWORD` | Mật khẩu của login khởi tạo PostgreSQL, đặt trong `.env` gốc | Cùng cách cấu hình, dùng mật khẩu của volume full stack |
| `AUTH_DATABASE_URL` | `postgresql+psycopg://dsa_auth:<db-password-url-encoded>@127.0.0.1:55432/dsa_auth` | `postgresql+psycopg://dsa_auth:<db-password-url-encoded>@postgres:5432/dsa_auth` |
| `AUTH_SECRET_KEY` | Khóa JWT ngẫu nhiên 32 byte, 64 ký tự hex | Cùng định dạng |
| `AUTH_EMAIL_OUTBOX_KEY` | Khóa Fernet dùng chung giữa FastAPI và email worker | Cùng định dạng và dùng chung giữa hai service |
| `AUTH_APP_URL` | `http://127.0.0.1:5173` | `http://localhost:8080` |
| `AUTH_CORS_ORIGINS` | `["http://127.0.0.1:5173"]` | `["http://localhost:8080","http://127.0.0.1:8080"]` |
| `AUTH_SMTP_HOST` / `AUTH_SMTP_PORT` | `127.0.0.1` / `1025` | `mailpit` / `1025` |
| `PRACTICE_API_DATABASE_URL` | `postgresql+psycopg://dsa_practice_api:<api-password-url-encoded>@127.0.0.1:55432/dsa_auth` | `postgresql+psycopg://dsa_practice_api:<api-password-url-encoded>@postgres:5432/dsa_auth` |

- Với volume mới, chạy lệnh tạo hex hai lần để lấy hai giá trị riêng cho mật khẩu PostgreSQL và khóa JWT. Tạo riêng khóa Fernet. Chỉ giữ kết quả trong cấu hình local, tránh chia sẻ terminal hoặc đưa vào Git.
- Với volume có sẵn, dùng lại mật khẩu của login PostgreSQL. Sửa `AUTH_POSTGRES_PASSWORD` trong tệp chỉ ảnh hưởng bước khởi tạo volume mới. Giữ khóa outbox đang dùng nếu còn job email chờ gửi.
- Giữ `ENV=development` cho Windows, `DSA_BACKEND_ENV=docker-local` cho full Docker, `AUTH_COOKIE_SECURE=false`, `AUTH_COOKIE_SAMESITE=lax`, `AUTH_SMTP_MODE=plain` và `AUTH_SMTP_FROM=no-reply@example.com` cho cả hai chế độ local.
- Dùng `.env` gốc cho các lệnh bên dưới. Nếu đã có `backend/.env` hoặc biến môi trường PowerShell, kiểm tra giá trị ghi đè khi chuyển chế độ. Settings ưu tiên biến môi trường tiến trình. Khi chạy từ gốc repo, dotenv `.env` theo thư mục hiện hành có ưu tiên cao nhất trong các tệp mà Settings đọc. Compose truyền `.env` rồi `backend/.env` vào container, và khối `environment` của Compose có thể ghi đè chúng.
- Giữ secret ngoài mọi biến `VITE_*`. Khi seed, chỉ cấp `AUTH_MIGRATION_DATABASE_URL` tạm thời cho CLI.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Local Development Mode

### Terminal 1 — PostgreSQL, Mailpit và migration

Từ gốc repo, với Docker Desktop đang chạy và Python environment đã kích hoạt:

```powershell
docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml up -d --wait
docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml ps
Test-NetConnection 127.0.0.1 -Port 55432

python -m alembic -c backend/alembic.ini upgrade head
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini heads
```

Chờ PostgreSQL báo healthy và `TcpTestSucceeded : True`. `current` phải khớp `heads` của checkout. Nhánh này dùng `6a03 (head)`. Mặc định, lệnh migration lấy kết nối từ `AUTH_DATABASE_URL` trừ khi tiến trình nhận `AUTH_MIGRATION_DATABASE_URL`. Dùng login quản trị local ở lần bootstrap, trước khi đặt kết nối Content cho seed.

### Thiết lập database Practice

Chỉ làm trên database local của mình hoặc database phát triển đã được cấp quyền. Với database dùng chung, nhờ quản trị viên tạo login, xác nhận owner và chạy grant script. Ba login độc lập gồm:

| Login | Mục đích |
| --- | --- |
| `dsa_practice_api` | Đọc catalog, starter code và testcase công khai qua view |
| `dsa_practice_worker` | Đọc testcase và execution limits theo grant script, dành cho worker ở giai đoạn sau |
| `dsa_practice_content` | Sở hữu schema và các đối tượng Practice, dùng để quản lý catalog và chạy seed |

Mở `psql` bằng admin mặc định của database local. Với full Docker, dùng lệnh tương ứng [bên dưới](#full-docker-mode).

```powershell
docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml exec postgres psql -X -v ON_ERROR_STOP=1 -U dsa_auth -d dsa_auth
```

Xác nhận đang ở database dự kiến và migration đã hoàn tất:

```sql
SELECT current_database(), current_user,
       (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) AS is_superuser;
SELECT version_num FROM public.alembic_version;
SELECT pg_get_userbyid(nspowner) AS practice_owner
FROM pg_namespace WHERE nspname = 'practice';
SELECT rolname FROM pg_roles
WHERE rolname IN ('dsa_practice_api', 'dsa_practice_worker', 'dsa_practice_content');
```

Trên database local mới, truy vấn cuối chưa có dòng nào. Nếu một role đã tồn tại, kiểm tra quyền và owner trước khi tiếp tục. Chỉ chạy các câu `CREATE ROLE` cho role còn thiếu. Khối chuyển ownership bên dưới dùng admin PostgreSQL local và liệt kê đúng các đối tượng của `6a03`.

```sql
BEGIN;

CREATE ROLE dsa_practice_api LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
CREATE ROLE dsa_practice_worker LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
CREATE ROLE dsa_practice_content LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;

GRANT CONNECT ON DATABASE dsa_auth TO dsa_practice_api, dsa_practice_worker, dsa_practice_content;
GRANT USAGE ON SCHEMA public TO dsa_practice_content;
GRANT SELECT ON TABLE public.alembic_version TO dsa_practice_content;

ALTER SCHEMA practice OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_problems OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_problem_versions OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_topics OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_version_topics OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_version_languages OWNER TO dsa_practice_content;
ALTER TABLE practice.practice_test_cases OWNER TO dsa_practice_content;
ALTER VIEW practice.practice_public_test_cases OWNER TO dsa_practice_content;
ALTER FUNCTION practice.guard_problem_version() OWNER TO dsa_practice_content;
ALTER FUNCTION practice.guard_version_child() OWNER TO dsa_practice_content;
ALTER FUNCTION practice.guard_published_pointer() OWNER TO dsa_practice_content;

COMMIT;
```

Trong cùng phiên `psql`, đặt mật khẩu riêng cho các login mới bằng prompt ẩn rồi thoát:

```text
\password dsa_practice_api
\password dsa_practice_worker
\password dsa_practice_content
\q
```

Từ PowerShell ở gốc repo, chuyển sang Content role trong chính phiên chạy grant script. `--single-transaction` giữ tham số cấu hình và các grant trong cùng transaction. Kiểm tra exit code trước khi tiếp tục.

```powershell
Get-Content -Raw -LiteralPath 'backend/alembic/practice_grants.sql' |
    docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml exec -T postgres psql -X -v ON_ERROR_STOP=1 --single-transaction -U dsa_auth -d dsa_auth -v practice_api_role=dsa_practice_api -v practice_worker_role=dsa_practice_worker -c 'SET ROLE dsa_practice_content' -f -
if ($LASTEXITCODE -ne 0) { throw 'Practice grants failed' }
```

Điền `PRACTICE_API_DATABASE_URL` theo bảng cấu hình, với password của `dsa_practice_api` đã URL-encode. Backend sẽ từ chối login superuser `dsa_auth`, login Content và login Worker cho kết nối này. Giữ API và Worker tách khỏi mọi membership có thể kế thừa hoặc chuyển sang Content. [Thiết kế schema và role](STATE_6_3_1_PRACTICE_SCHEMA.md#database-roles) · [Grant script](../backend/alembic/practice_grants.sql)

### Seed 8 bài Golden

Xin `golden-private.json` từ người quản lý dự án qua kênh chia sẻ riêng. Lưu ngoài repo hoặc dưới `.venv` đã ignore. CLI đối chiếu SHA-256 với [manifest công khai](../backend/app/practice/seed_data/golden.json), vì vậy giữ nguyên bytes của file nhận được. Không commit, upload lên GitHub hoặc gửi trong log. [Báo cáo seed Golden](STATE_6_3_3_IMPLEMENTATION_REPORT.md#7-seeding-and-idempotency)

Từ gốc repo, với Python environment đã kích hoạt, nhập đường dẫn bundle, đường dẫn compiler và mật khẩu Content qua PowerShell. Dùng đường dẫn `g++.exe` thực tế trên máy. Nếu compiler đã ở PATH, có thể nhập `g++`.

```powershell
$bundle = (Resolve-Path -LiteralPath (Read-Host 'Đường dẫn Golden bundle')).Path
$cxx = Read-Host 'Đường dẫn g++.exe hoặc g++ nếu có trong PATH'
$contentPassword = Read-Host 'Mật khẩu dsa_practice_content' -AsSecureString
$previousMigrationUrl = $env:AUTH_MIGRATION_DATABASE_URL
$previousPythonPath = $env:PYTHONPATH

try {
    $encodedPassword = [Uri]::EscapeDataString(
        ([System.Net.NetworkCredential]::new('dsa_practice_content', $contentPassword)).Password
    )
    $env:PYTHONPATH = (Resolve-Path -LiteralPath 'backend').Path
    $env:AUTH_MIGRATION_DATABASE_URL = "postgresql+psycopg://dsa_practice_content:${encodedPassword}@127.0.0.1:55432/dsa_auth"

    python -m app.practice.seed --dry-run --private-bundle $bundle --cxx $cxx
    if ($LASTEXITCODE -ne 0) { throw 'Dry-run failed' }

    # Chỉ nhập APPLY khi tổng số và danh sách create/skip ở trên đúng.
    if ((Read-Host 'Nhập APPLY để seed database local này') -ceq 'APPLY') {
        python -m app.practice.seed --apply --private-bundle $bundle --cxx $cxx
        if ($LASTEXITCODE -ne 0) { throw 'Seed failed' }

        python -m app.practice.seed --dry-run --private-bundle $bundle --cxx $cxx
        if ($LASTEXITCODE -ne 0) { throw 'Final dry-run failed' }
    }
} finally {
    $env:AUTH_MIGRATION_DATABASE_URL = $previousMigrationUrl
    $env:PYTHONPATH = $previousPythonPath
    Remove-Variable encodedPassword -ErrorAction SilentlyContinue
    $contentPassword.Dispose()
}
```

Dry-run đầu phải báo `problems=8 languages=32 public=24 hidden=64`. Trên database rỗng, kết quả dự kiến là 8 dòng `create`. Dữ liệu đã có và khớp bundle được báo `skip`. Nếu có `conflict`, dừng và kiểm tra môi trường cùng dữ liệu đang tồn tại. Sau apply, dry-run cuối phải báo 8 dòng `skip`. Bước apply biên dịch và chạy kiểm tra reference nên thời gian thực hiện phụ thuộc máy. Giữ mật khẩu Content ngoài các file cấu hình dùng chung.

### Terminal 2 — Backend FastAPI

Từ gốc repo, kích hoạt Python environment nếu terminal mới:

```powershell
. ./.venv/Scripts/Activate.ps1
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Dùng một backend trên port 8000. App khởi tạo Auth, pool Practice riêng và Retrieval Engine. Cấu hình Windows mặc định dùng Qdrant nhúng với `qdrant_mode: local` trong [retrieval.mvp.yaml](../configs/retrieval.mvp.yaml). Nếu đã đặt `QDRANT_MODE=server` từ lần chạy khác, bỏ override đó khi dùng luồng này. Embedding và reranker có thể tải nền trong lần chạy đầu. `/ready` kiểm tra các dependency khởi động, còn API Practice và checklist bên dưới xác nhận catalog. Swagger ở <http://127.0.0.1:8000/docs>.

### Terminal 3 — Email worker

```powershell
. ./.venv/Scripts/Activate.ps1
$env:PYTHONPATH = "$PWD/backend"
python -m app.auth.email_worker
```

Backend ghi email xác minh vào bảng outbox. Tiến trình này đọc job, giải mã bằng khóa outbox chung và gửi thư qua Mailpit. Cần giữ worker chạy trong lúc đăng ký và xác minh tài khoản.

### Terminal 4 — Frontend

```powershell
Set-Location frontend/web
npm.cmd ci
npm.cmd run dev
```

Mở <http://127.0.0.1:5173>. Vite mặc định gọi <http://127.0.0.1:8000>. Nếu từng bật mock, bỏ `VITE_USE_MOCK_API=true` và kiểm tra `VITE_API_BASE_URL` trong cấu hình frontend hoặc biến môi trường, rồi khởi động lại Vite.

## Checklist nghiệm thu

1. PostgreSQL báo healthy và cổng 55432 thông.
2. Alembic `current` khớp `heads`, hiện là `6a03`.
3. Backend đã lắng nghe trên port 8000, Swagger mở được.
4. Email worker đang chạy.
5. Frontend mở được từ URL của chế độ đang dùng.
6. Đăng ký một tài khoản thử.
7. Mở Mailpit tại <http://127.0.0.1:8025> và tìm thư xác minh.
8. Mở link trong thư và đăng nhập.
9. Vào **Luyện Code**.
10. Xác nhận danh sách hiển thị 8 bài khi bỏ tất cả bộ lọc.
11. Tìm `binary`, sau đó thử lọc theo chủ đề và độ khó, kể cả kết hợp bộ lọc.
12. Mở trang chi tiết một bài.
13. Kiểm tra đề bài, input/output, constraints, ví dụ công khai và starter code.
14. Chuyển giữa Python 3, C++17, C++20 và C++23.

State 6.3 cung cấp catalog, seed, API đọc và giao diện tìm bài. State 6.4 mở trình soạn thảo Monaco ngay ở trang chi tiết. Run, Submit, Judge0 và execution worker thuộc State 6.5. Email worker trong hướng dẫn phục vụ Authentication.

### Kiểm tra Coding Workspace ở State 6.4

Chạy lại `npm.cmd ci` trong `frontend/web` sau khi checkout nhánh có State 6.4. Editor, grammar Python/C++ và Web Worker được bundle cùng frontend. Với database local đã có migration `6a03` và đủ 8 bài Golden, dùng lại các container Auth dev và bỏ qua phần thiết lập role, migration và seed.

1. Mở một bài Golden. Chọn C++17, sửa vài dòng, đổi sang Python 3 rồi quay lại. Mỗi ngôn ngữ phải giữ đúng draft của nó.
2. Refresh, chọn lại ngôn ngữ vừa viết và kiểm tra draft. Mở bài khác hoặc đăng nhập tài khoản khác để kiểm tra cách ly draft. Draft chỉ lưu trên trình duyệt hiện tại, theo tài khoản, bài tập, version và ngôn ngữ.
3. Mở **Khôi phục mã**, thử hủy trước và xác nhận sau. Lần xác nhận phải khôi phục starter code của ngôn ngữ đang mở.
4. Thử đổi theme, cỡ chữ, kéo hai thanh chia trên desktop và dùng phím mũi tên khi focus thanh chia. Kiểm tra giao diện xếp dọc trên màn hình hẹp. Phóng to editor rồi nhấn Escape để thu lại.
5. Kiểm tra **Testcase mẫu** hiển thị dữ liệu công khai, **Kết quả** báo chưa có lần thực thi. **Run** và **Submit** ở trạng thái không khả dụng.

## Full Docker Mode

Dừng các tiến trình và Compose local trước khi chuyển chế độ để tránh trùng cổng Mailpit. Điền giá trị ở cột **Full Docker** của bảng cấu hình. Hai chế độ dùng volume PostgreSQL riêng, nên tài khoản và Golden catalog trên database Windows local không xuất hiện sẵn trong stack Docker.

Từ gốc repo:

```powershell
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml up -d --build --wait --wait-timeout 360
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml ps -a
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml exec backend alembic current
```

| Service | Chức năng |
| --- | --- |
| `postgres` | PostgreSQL Auth và Practice trên mạng nội bộ |
| `qdrant` | Vector DB server, lưu trên volume `qdrant_data_v1203` |
| `auth-migrate` | Chạy Alembic upgrade head, dự kiến `Exited (0)` |
| `backend` | FastAPI, Auth, Practice và Hybrid RAG |
| `frontend` | React production qua Nginx, proxy API cùng origin |
| `auth-email-worker` | Gửi email từ Auth outbox |
| `mailpit` | SMTP nội bộ và UI inbox tại <http://127.0.0.1:8025> |

Mở <http://localhost:8080>. Backend trong Docker không publish cổng 8000 ra Windows. Full Docker tự chạy migration. Practice role, grants và Golden seed vẫn cần thực hiện riêng trên database của full stack.

Để tạo role và chuyển ownership, dùng khối SQL ở phần local qua `psql` của Compose này. Sau đó chạy grant script, thêm DSN Practice với host `postgres:5432` vào cấu hình, rồi chạy lại lệnh `up -d --wait --wait-timeout 360` với cùng hai tệp để backend nhận biến mới.

```powershell
$fullCompose = @('-f', 'docker-compose.yml', '-f', 'docker-compose.qdrant-v1203.yml')
docker compose @fullCompose exec postgres psql -X -v ON_ERROR_STOP=1 -U dsa_auth -d dsa_auth

Get-Content -Raw -LiteralPath 'backend/alembic/practice_grants.sql' |
    docker compose @fullCompose exec -T postgres psql -X -v ON_ERROR_STOP=1 --single-transaction -U dsa_auth -d dsa_auth -v practice_api_role=dsa_practice_api -v practice_worker_role=dsa_practice_worker -c 'SET ROLE dsa_practice_content' -f -
if ($LASTEXITCODE -ne 0) { throw 'Practice grants failed' }
```

Với full stack **local của mình** cần seed từ Windows, có thể publish tạm port PostgreSQL trên loopback bằng một override ngoài repo. Bước này có thể tái tạo container PostgreSQL và ngắt kết nối ngắn, dùng lại volume hiện có. Dùng cùng project name và thư mục gốc với lần `up` ban đầu. Chọn cổng trống, ví dụ 55433.

```powershell
if (Test-NetConnection 127.0.0.1 -Port 55433 -InformationLevel Quiet) {
    throw 'Port 55433 is already in use'
}
$seedOverride = Join-Path ([IO.Path]::GetTempPath()) ("dsa-practice-seed-" + [guid]::NewGuid() + ".yml")
@'
services:
  postgres:
    ports:
      - "127.0.0.1:55433:5432"
'@ | Set-Content -LiteralPath $seedOverride -Encoding ascii
docker compose @fullCompose -f $seedOverride up -d --no-deps --wait postgres
if ($LASTEXITCODE -ne 0) { throw 'Could not publish the temporary PostgreSQL port' }
docker compose @fullCompose -f $seedOverride port postgres 5432
```

Thực hiện khối seed Windows ở trên, đổi **chỉ cổng trong DSN tạm của Content** từ `55432` thành `55433`. Giữ DSN runtime của container dùng `postgres:5432`. Sau khi hoàn tất hoặc dừng seed, bỏ port tạm bằng cách áp lại Compose chính, xác nhận `docker compose port` không còn trả địa chỉ publish cho PostgreSQL rồi xóa file override tạm:

```powershell
docker compose @fullCompose up -d --no-deps --wait postgres
if ($LASTEXITCODE -ne 0) { throw 'Could not restore private PostgreSQL networking' }
docker compose @fullCompose port postgres 5432
Remove-Item -LiteralPath $seedOverride
docker compose @fullCompose up -d --wait --wait-timeout 360
```

Với stack dùng chung, yêu cầu quản trị viên seed qua kết nối quản trị PostgreSQL được cấp sẵn. [Docker Handoff](STATE_6_LOCAL_DOCKER_GUIDE.md)

## Dừng an toàn và xử lý lỗi

Ở chế độ Windows, nhấn `Ctrl+C` trong các terminal chạy frontend, backend và worker. Từ gốc repo, dùng lệnh `down` tương ứng với chế độ. Nếu lúc `up` đã đặt `-p`, giữ đúng project name khi `down`.

```powershell
# Local Development Mode
docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml down

# Full Docker Mode mặc định
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml down
```

Giữ `.env` và Hugging Face cache. Dùng `down` **không kèm `-v`** để giữ database volumes và `hf_cache`. Ở chế độ Windows, thư mục cache của Hugging Face nằm trên host. [Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/)

| Lỗi | Nguyên nhân thường gặp và cách kiểm tra |
| --- | --- |
| `failed to resolve host postgres` | FastAPI hoặc CLI đang chạy trên Windows với DSN Docker. Kiểm tra chế độ chạy và sửa host/port sang `127.0.0.1:55432` cho auth-dev. Host `postgres` dùng bên trong mạng Compose. |
| `Authentication database is unavailable` | Kiểm tra `docker compose ... ps`, `Test-NetConnection 127.0.0.1 -Port 55432` ở auth-dev và DSN của tiến trình. Mật khẩu trong file mới phải khớp login của volume hiện có. Khi dùng full Docker, xem log `postgres`, `auth-migrate` và `backend` với cùng hai tệp Compose. |
| `practice_unavailable` | Mở Network để xác nhận HTTP 503 và xem log backend. Kiểm tra DSN của login API, schema head và grants. `practice_database_role_rejected` nghĩa là login không qua kiểm tra quyền. HTTP 200 với danh sách rỗng nghĩa là truy vấn thành công và cần kiểm tra seed. |
| Port 8000 đã dùng | Chạy `Get-NetTCPConnection -State Listen -LocalPort 8000` để tìm PID rồi xem tiến trình bằng `Get-Process -Id <PID>`. Dừng backend cũ từ terminal của nó. Nếu đổi port chủ động, cập nhật API base của Vite và restart Vite. |
| Frontend không kết nối backend | Windows dùng `curl.exe -i http://127.0.0.1:8000/health`, full Docker dùng `curl.exe -i http://localhost:8080/ready`. Kiểm tra browser Network, API base và origin allowlist. Thiếu bearer token ở endpoint Practice sẽ trả 401 khi Auth hoạt động. |
| Không nhận email xác minh | Kiểm tra worker, Mailpit, SMTP host đúng chế độ và khóa outbox khớp backend. Xem inbox `127.0.0.1:8025` và log worker. Nếu link dẫn sai origin, sửa `AUTH_APP_URL`, khởi động lại tiến trình liên quan rồi yêu cầu gửi lại. |
| Database chưa đạt migration head | Đối chiếu `alembic current` và `alembic heads` theo đúng checkout, chế độ, database. Với Docker, kiểm tra log và exit code của `auth-migrate`. |
| Thiếu Practice role hoặc grants | Xác nhận schema owner là Content và ba login đã được tạo. Chạy lại grant script với đúng role và một transaction, giữ quyền đọc có giới hạn. Seed cần Content login, API dùng API login. |
| Không tìm thấy bundle hoặc SHA-256 không khớp | Chạy `Test-Path -LiteralPath $bundle -PathType Leaf`. Xin đúng file qua kênh riêng và giữ nguyên nội dung. `golden.json` công khai trong Git là manifest. |
| Hugging Face tải model chậm | Theo dõi log backend và chờ lần tải đầu. Kiểm tra mạng/proxy và dung lượng đĩa nếu lỗi lặp lại. Giữ cache host hoặc volume Docker `hf_cache`. |

Để tra cứu sâu hơn, xem [Vận hành Authentication](STATE_6_1_AUTH_SETUP.md) và [Docker Handoff](STATE_6_LOCAL_DOCKER_GUIDE.md).
