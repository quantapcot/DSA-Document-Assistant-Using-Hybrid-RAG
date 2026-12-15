# Chạy và demo State 6.5 trên máy local

Workspace gọi FastAPI trên loopback. FastAPI dùng Account JWT và PostgreSQL queue (`6a04`). Worker dùng DSN riêng và gọi Judge0 CE 1.13.1 qua tunnel SSH host-only. Các profile MVP là Python 3 (`python3`, runtime 71) và C++17 (`cpp17`, runtime 54) — tương ứng 16 language profiles cho 8 bài Golden. Dùng nhánh `feat/state-6-coding-workspace`, VM riêng cho Judge0 và database thử hoặc database local đã được chủ dữ liệu cho phép. [Implementation plan](STATE_6_5_IMPLEMENTATION_PLAN.md)

## 1. Chuẩn bị

1. Cài dependencies Python 3.11+ (venv hoặc Conda như `dsa-rag` với `backend/requirements.txt`) và Node 22 (`frontend/web`, `npm.cmd ci`) theo [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md). Cấu hình Auth, SMTP và Qdrant theo cách chạy local của nhóm. Khởi động PostgreSQL và SMTP nếu dùng luồng đăng ký email. Launcher quản lý backend, frontend và Execution Worker. PostgreSQL, Mailpit và Qdrant riêng đã có tiếp tục do chủ stack quản lý. Có thể dùng Qdrant memory cho demo cô lập phù hợp.
2. Trên database đã chọn, dùng tài khoản Migration/Content chạy Alembic đến `6a04`, kiểm tra `alembic check`, bảo đảm `practice` và `practice_execution` thuộc owner Content, rồi áp dụng `practice_grants.sql` sau đó `execution_grants.sql` bằng `psql` với đúng ba login runtime tách biệt (`dsa_practice_api`, `dsa_practice_execution_api`, `dsa_practice_worker`). Dùng DSN PostgreSQL trực tiếp hoặc session pooling cho Worker (không dùng transaction pooling vì heartbeat dựa trên PostgreSQL session). Catalog có thể dùng fixture tổng hợp hoặc 8 bài Golden (16 language profiles hoạt động). Thực hiện cấp quyền theo [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md#thiết-lập-database-practice), [báo cáo 6.5.2](STATE_6_5_2_IMPLEMENTATION_REPORT.md) và [báo cáo 6.5.5](STATE_6_5_5_IMPLEMENTATION_REPORT.md).
3. Chuẩn bị VM theo [Judge0 Setup](STATE_6_5_JUDGE0_SETUP.md). Dùng Ubuntu 22.04 amd64, 4 vCPU / 4 GiB RAM (đã qualification với ~3,8 GiB khả dụng trong guest), cgroup v1, adapter quản trị NAT có SSH forward chỉ ở Windows loopback, toàn bộ adapter khác tắt. Mặc định script dùng VM `dsa-judge0-ubuntu22`, adapter host-only `VirtualBox Host-Only Ethernet Adapter`, host `192.168.56.1`, guest thử `192.168.56.247`, admin SSH local `12222`. Guest runner cố định subnet/interface đã kiểm thử, cần đối chiếu trước khi dùng trên máy khác.
4. Dùng hai SSH key khác nhau cho admin và Worker. Ghim host key từ console của guest vào known_hosts. Tạo hai token Judge0 riêng cho auth và cleanup, mỗi token 64 ký tự hex. Giữ khóa riêng và token ngoài Git trong thư mục chỉ tài khoản vận hành đọc được. Guest chỉ cần khóa công khai của Worker và hai token Judge0.

## 2. Cài runner trên Ubuntu VM

Copy ba file trong `scripts/state65/guest/` vào thư mục tạm trên guest bằng SSH quản trị hiện có. Tạo file tạm `credentials` bằng trình nhập secrets cục bộ. Dòng 1 là public key Ed25519 của Worker với comment `dsa-worker-qualification`. Dòng 2 là token Judge0 auth, dòng 3 là token cleanup. Owner kiểm tra quyền 0600 và chuyển file sang thư mục root bằng lệnh dưới. Không đưa nội dung vào command line hoặc báo cáo.

```bash
sudo install -d -m 0700 /etc/dsa-judge0-local
sudo install -m 0700 run-judge0.sh /etc/dsa-judge0-local/run-judge0.sh
sudo install -m 0600 qualification.compose.yaml tunnel-proxy.py credentials /etc/dsa-judge0-local/
```

Sau khi xác nhận đã cài, dọn bản credential tạm theo quy trình quản lý secrets của bạn. Runner dùng project Compose riêng, registry digest đã ghim và `--pull never`. Các tài nguyên Judge0 ở RAM như đợt qualification. Worker SSH listener chỉ cho phép local forwarding đến API guest. App database và repo không được mount vào VM.

Để giữ cấu hình qua reboot, cài thêm unit `scripts/state65/guest/dsa-judge0-local.service` từ bản sao trên guest:

```bash
sudo install -m 0644 dsa-judge0-local.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable dsa-judge0-local.service
```

Unit dùng file `/etc/dsa-judge0-local/credentials` do root sở hữu với mode 0600. Giữ file này giữa các lần chạy. Unit chờ launcher ngắt cáp NAT và áp dụng cách ly trước khi khởi động Judge0.

## 3. Startup và demo

Launcher có thể nạp cấu hình của tài khoản Windows từ `%LOCALAPPDATA%\DSA\state65-local\secrets\settings.json`. File là JSON object có tên biến làm key và chuỗi làm giá trị. Giới hạn ACL của thư mục secrets cho tài khoản chạy launcher. Giữ hai private key và `known_hosts` trong thư mục này. Biến non-Docker đã cấp tường minh cho phiên PowerShell có ưu tiên cao hơn; riêng các giá trị chỉ dùng trong Docker kế thừa từ shell hoặc `.env` (như `@postgres:5432`, `AUTH_SMTP_HOST=mailpit`, `QDRANT_URL=http://qdrant:...`, `ENV=docker-local`) sẽ tự động được ghi đè bằng cấu hình native trong `settings.json`, và launcher sẽ báo lỗi sớm nếu bất kỳ DSN cơ sở dữ liệu native nào vẫn trỏ tới `postgres:5432` thay vì `127.0.0.1:55432`. Có thể chọn file khác bằng `-CredentialsFile`. Các biến DSN Auth/SMTP bổ sung vẫn theo Member Quick Start.

| Biến | Giá trị |
| --- | --- |
| `AUTH_DATABASE_URL` | Login Auth cho database đã chuẩn bị |
| `PRACTICE_API_DATABASE_URL` | Login Catalog API |
| `PRACTICE_EXECUTION_API_DATABASE_URL` | Login Execution API |
| `PRACTICE_EXECUTION_WORKER_DATABASE_URL` | Login Worker |
| `PRACTICE_EXECUTION_WORKER_ROLE` | Tên login Worker |
| `PRACTICE_LOCAL_GUEST_ADMIN_KEY` | Đường dẫn SSH private key quản trị |
| `PRACTICE_LOCAL_WORKER_KEY` | Đường dẫn SSH private key Worker |
| `PRACTICE_LOCAL_KNOWN_HOSTS` | File host key đã ghim |
| `PRACTICE_JUDGE0_AUTH_TOKEN`, `PRACTICE_JUDGE0_DELETE_TOKEN` | Hai token dùng trong runner trên guest |
| `PRACTICE_LOCAL_PYTHON` | Đường dẫn Python của môi trường local dùng khi bỏ qua `-Python` |

Backend và frontend mặc định dùng `127.0.0.1:8000` và `127.0.0.1:5173`. Cấu hình `AUTH_APP_URL` và `AUTH_CORS_ORIGINS` phù hợp với URL web. Cấp runtime dir riêng khi dùng database thử. Các tiến trình và log của launcher được ghi dưới `%LOCALAPPDATA%\DSA\state65-local` theo mặc định. Có thể chọn `-StateDirectory` khác trong thư mục riêng.

```powershell
.\start-local.ps1 -Python <duong-dan-python-cua-env>
# Ví dụ với Conda dsa-rag:
# .\start-local.ps1 -Python C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe
```

Với file cấu hình đã lưu và unit guest đã enable, khởi động Docker Desktop và PostgreSQL local rồi chạy `.\start-local.ps1`. Launcher khởi động VM headless, kiểm tra SSH/Docker/cgroup và chờ unit guest. Nếu dùng setup cũ, mã thoát 2 báo cần khởi động runner qua console. Chạy lệnh sau trong VM rồi chạy lại launcher.

```bash
sudo systemd-run --unit=dsa-judge0-local --property=KillMode=mixed --property=TimeoutStopSec=45s --property=After=docker.service /etc/dsa-judge0-local/run-judge0.sh
```

Lệnh PowerShell chỉ chuyển adapter khi marker root trên guest đã sẵn sàng. Sau đó script xác minh host-only, kiểm tra cổng trực tiếp bị chặn, mở tunnel, xác thực runtime và credential cleanup rồi khởi động các tiến trình local. Có thể dùng `-JudgeOnly` để vận hành tunnel cho test độc lập. Dùng `-AdoptRunningVm` chỉ khi muốn launcher nhận quản lý VM đang chạy NAT và đồng ý để stop tắt VM đó. Mặc định script chỉ nhận VM powered off hoặc phiên đã được ghi ownership.

Trên trình duyệt (`http://127.0.0.1:5173`), đăng nhập tài khoản thử đã kích hoạt, chọn bài tổng hợp (hoặc bài trong catalog) và ngôn ngữ Python 3 hoặc C++17. Nút **Run** / **Submit** chỉ được bật khi `GET /api/practice/execution-capabilities` trả `ready: true` (`PRACTICE_EXECUTION_ENABLED=true` và Worker heartbeat trong PostgreSQL còn hạn 25 giây). Chạy Run, kiểm tra ví dụ công khai, nộp Submit và mở **Lịch sử nộp**. Với execution tắt, chạy backend/frontend theo Quick Start và giữ `PRACTICE_EXECUTION_ENABLED=false`; Workspace sẽ hiển thị trạng thái chưa khả dụng.

## 4. Shutdown

Đợi các job thử đang chạy về trạng thái terminal và đợi cleanup trước khi tắt phiên demo. Dừng bằng cùng `-StateDirectory` đã dùng khi start.

```powershell
.\stop-local.ps1
```

Script ngừng ingress trước, đợi backend và Worker thoát qua stop marker, đóng đúng tunnel được quản lý rồi gửi ACPI shutdown cho VM. Unit guest dọn project Judge0. Sau khi xác nhận Powered Off, script trả adapter về NAT quản trị. Volume PostgreSQL của app được giữ nguyên. Nếu timeout, giữ trạng thái ownership để xử lý rồi chạy lại. Trường hợp POST mơ hồ vẫn giữ quarantine theo runbook, chỉ owner xác nhận drain sau khi đã đối soát Judge0.

## 5. Troubleshooting và nghiệm thu

- VM mất SSH khi NAT đang bật. Xem console VBoxManage và log. Nếu gặp NMI/watchdog hoặc RCU stall, dùng quy trình phục hồi an toàn trong 6.5.1. Không lặp hard reset theo script.
- Unit guest chưa sẵn sàng. Dùng `sudo journalctl -u dsa-judge0-local --no-pager` ở console. Kiểm tra image đã pin, cgroup, marker, host-only adapter và firewall. Giữ NAT ngắt trong suốt lúc chạy Judge0.
- Run/Submit tắt dù web tải được. Kiểm tra feature flag, login DB, migration, quyền column profile và Worker heartbeat. `/ready` của FastAPI chỉ là một phần kiểm tra. Capability xác thực của account mới là tín hiệu frontend.
- Khi có Docker Desktop / Docker engine trên host kiểm thử, nếu `docker` chưa nằm trong PATH toàn hệ thống, thêm tạm trong phiên PowerShell hiện tại (`$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"`), rồi chạy từ root `python tests/auth/docker_smoke.py --full-backend --with-frontend`. Script tự tạo project, database và volumes kiểm thử riêng, không tác động dữ liệu đồ án. Lưu ý: `docker-compose.yml` của ứng dụng chưa bao gồm Execution Worker hay Judge0 VM, nên smoke Full Docker xác minh Auth, migration `6a04`, Qdrant, FastAPI backend, React/Nginx frontend và Streamlit legacy, còn full execution stack chạy bằng launcher `start-local.ps1` và VM riêng. Kết quả này độc lập với Docker Compose của Judge0 bên trong Ubuntu VM.
- Chạy benchmark bằng `python scripts/state65/benchmark-synthetic.py` khi tunnel riêng đã sẵn sàng. Script lấy số public case và quota của tám profile từ manifest công khai và tự sinh source/input. Kết quả đo sức chứa tổng hợp, không đo độ khó hoặc tải thuật toán của Golden thật.
- Playwright live dùng fixture PostgreSQL riêng. Theo [State 6.5.7](STATE_6_5_7_IMPLEMENTATION_REPORT.md) để chọn lệnh và đọc giới hạn đã biết.
