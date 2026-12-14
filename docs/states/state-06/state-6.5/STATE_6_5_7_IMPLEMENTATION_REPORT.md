# State 6.5.7 — Integration Testing & Final Acceptance

Ngày nghiệm thu 13/12/2026. Branch `feat/state-6-coding-workspace` và HEAD `bf84a34`. Kiểm thử toàn bộ thay đổi local State 6.5 trên worktree Coding Workspace.

**Local MVP trực tiếp — PASS. Full Docker ứng dụng — PASS. Nghiệm thu kỹ thuật State 6.5.7 (Local MVP + Full Docker ứng dụng) — PASS. Production readiness — CHƯA XÁC NHẬN (NOT CONFIRMED).** Đã xác minh React → FastAPI → PostgreSQL `6a04` → Execution Worker → Judge0 CE 1.13.1 thật cho Python 3 và C++17 qua launcher local, đồng thời đã đóng blocker Full Docker bằng `docker_smoke.py --full-backend --with-frontend` và xác minh migration `6a04` + role grants trên Docker PostgreSQL 16 cô lập. `docker-compose.yml` của ứng dụng không bao gồm Execution Worker hay Judge0 VM. Production readiness vẫn chưa được xác nhận.

## 1. Các thay đổi trong 6.5.7

- `frontend/web/e2e/vite.setup.ts` sở hữu tiến trình Node chạy Vite và chờ teardown có giới hạn thời gian. `playwright.config.ts` bật setup này khi Playwright tự chạy Vite. Với URL web ngoài, môi trường kiểm thử tiếp tục quản lý quy trình startup và shutdown. Lượt chạy qua wrapper npm từng để lại tiến trình. Gọi Node trực tiếp trong `webServer` vẫn để lại Vite trên Windows trong một lượt kiểm tra. Sau khi chuyển ownership sang global setup, toàn bộ suite mock kết thúc tự nhiên.
- `start-local.ps1`, `stop-local.ps1` và `scripts/state65/local-common.ps1` quản lý VM, tunnel và các process theo worktree, UUID và thời điểm tạo PID. Start dừng trước bước chuyển mạng nếu cần sudo trên console. Stop dừng các process đã sở hữu và xác minh VM Powered Off trước khi trả adapter về NAT.
- `scripts/state65/local-service.py` chạy Backend/Worker với stop marker và kiểm tra heartbeat của Worker trong PostgreSQL. Ba file trong `scripts/state65/guest/` thiết lập phiên Judge0 riêng, áp dụng firewall, giới hạn SSH forwarding và dùng Compose với image đã ghim.
- `tests/auth/test_local_launcher.py` kiểm tra khả năng chạy lại start/stop trên Windows. `scripts/state65/benchmark-synthetic.py` chạy tải tổng hợp tương ứng tám profile Golden. [Hướng dẫn vận hành local](STATE_6_5_LOCAL_RUNBOOK.md)
- Đồng bộ `docs/STATE_6_MEMBER_QUICKSTART.md` và `docs/STATE_6_5_LOCAL_RUNBOOK.md` theo nhánh `feat/state-6-coding-workspace`, migration `6a04`, 16 language profiles (Python 3 và C++17), trạng thái Run/Submit phụ thuộc execution readiness, hướng dẫn môi trường Python (`venv`/Conda `dsa-rag`) và giới hạn phạm vi Docker Compose.

## 2. Kết quả kiểm thử

| Kiểm tra | Môi trường | Kết quả |
| --- | --- | --- |
| Toàn bộ backend | PostgreSQL 16.16 riêng, mock provider ở các ca mặc định | **721 passed**, 0 failed, 0 skipped, 7 live deselected để chạy riêng, 174,59 giây. Có 242 cảnh báo dependency hiện hữu. |
| Vitest | Frontend mock | **71 passed** trong 9 file, 0 failed, 0 skipped. |
| TypeScript lint | Frontend | **PASS**, exit 0. |
| Production build | TypeScript và Vite | **PASS**, exit 0. Vite cảnh báo chunk Monaco lớn. |
| Playwright mock | Edge, desktop, tablet và mobile | **18 passed**, 0 failed, 0 skipped. Lượt cuối kết thúc tự nhiên sau khi runner dọn Vite. |
| Live provider, HTTP và browser | PostgreSQL riêng, host-only SSH, Judge0 CE 1.13.1 | **7 passed**, 0 failed, 0 skipped, 53 deselected trong lượt chỉ chọn live, 87,56 giây. Ca Playwright stack thật bên trong pytest **1 passed** trong 39,3 giây. |
| Launcher | Windows PowerShell, guest runner, PostgreSQL riêng | **1 passed** trong 47,11 giây. Start hai lần giữ cùng session và web trả 200 cùng readiness thật. Stop xác nhận Powered Off và NAT. Lượt stop thứ hai xác nhận không còn ownership. |
| Benchmark | Judge0 thật, dữ liệu tổng hợp | **16 lượt profile/ngôn ngữ, 176 submissions đạt**, đối soát provider trả **0 submission** sau cleanup. |
| Full Docker ứng dụng | Docker Desktop 4.99.0, Engine 29.9.3, Compose v5.7.0 (`desktop-linux`), project cô lập `dsa-auth-smoke-a540a5731e` | **PASS** (exit 0, 4 phút 18 giây). `auth-migrate` nâng lên `6a04`, toàn bộ 7 service healthy (`postgres`, `qdrant`, `mailpit`, `auth-email-worker`, `backend`, `frontend`, `streamlit`). Đạt Auth/CSRF/Mailpit, Nginx gateway/SPA/cache, Playwright container (**2 passed, 1 skipped**, 8,1 giây), model warmup, PDF ingestion/RAG/upload limits và restart persistence. |
| Docker `6a04` migration & role grants | Container PostgreSQL 16 riêng + image backend smoke vừa build | **PASS** (exit 0). `alembic upgrade head`, `alembic current` (`6a04 (head)`), `alembic check` (`No new upgrade operations detected`), chuyển ownership `practice` + `practice_execution` sang `dsa_practice_content`, áp dụng `practice_grants.sql` rồi `execution_grants.sql`, xác nhận `slots = 2` và phân quyền least-privilege cho Worker. Đã xóa toàn bộ container/network/volume/image của project smoke, bảo toàn nguyên vẹn stack Docker hiện hữu. |

Backend regression chạy Auth, Practice Catalog và Execution cùng các suite khác trong repo. Database fixtures áp dụng migration `6a01 → 6a04`, kiểm tra round trip `6a03 ↔ 6a04`, giữ dữ liệu Auth, metadata, grants và các login tách vai trò. Các ca PostgreSQL thật bao phủ idempotency, một job active/account, capacity 32 job chờ, 10 yêu cầu mới/phút/account, queue timeout, grading deadline, lease, fencing, tranh chấp, rollback, retention và quarantine. Live tests kiểm tra hai runtime, hai slots, recovery qua token, POST timeout, late token, polling, cleanup retry và graceful shutdown.

Browser thật chạy Python Run AC, Python Submit WA, C++17 Run AC và C++17 Submit AC. Readiness thay đổi khi Worker tham gia, polling đưa về verdict cuối và history ghi đúng hai Submit của owner. Account khác thấy history rỗng và nhận 404 ở execution detail. Payload ra browser chỉ có case công khai và metrics tổng hợp từ public cases.

### Lệnh tái kiểm thử

Chạy backend với dependencies đã cài, DSN PostgreSQL riêng trong `AUTH_TEST_POSTGRES_URL` và `PRACTICE_TEST_PSQL` trỏ tới psql. Private Golden bundle có thể được dùng riêng cho regression seed local. Chỉ đặt biến về bundle ở phiên cần regression seed và giữ file ngoài repo. Live tests tự tạo synthetic fixtures.

```powershell
$env:PYTHONPATH = "$(Resolve-Path backend);$PWD"
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$entry = "import pytest,sys; from app.core.config import Settings; from app.auth.config import AuthSettings; Settings.model_config['env_file']=None; AuthSettings.model_config['env_file']=None; sys.exit(pytest.main(sys.argv[1:]))"
python -c $entry -q --tb=short -p no:cacheprovider tests -k 'not live_worker and not live_judging and not live_execution_http and not live_workspace_browser and not live_local_launcher'

Push-Location frontend/web
npm.cmd test
npm.cmd run lint
npm.cmd run build
$env:PLAYWRIGHT_CHANNEL = 'msedge'
npm.cmd run test:e2e
Pop-Location
```

Bộ lọc đã được bổ sung `not live_local_launcher` để tách ca mới khỏi lượt regression mặc định. Lượt 721 pass diễn ra trước khi thêm test launcher. Tạo tunnel đã qualification và cấp biến live theo [runbook Judge0](STATE_6_5_JUDGE0_SETUP.md) trước khi chạy các lệnh sau. Launcher test sử dụng session test đã sở hữu VM, sau đó shutdown VM đó.

```powershell
$env:PRACTICE_TEST_JUDGE0 = '1'
$env:PLAYWRIGHT_CHANNEL = 'msedge'
python -m pytest -q -s --tb=short -p no:cacheprovider tests/auth/test_execution_api.py tests/auth/test_execution_worker.py tests/auth/test_judging_engine.py tests/auth/test_workspace_browser.py -k live
python scripts/state65/benchmark-synthetic.py
$launcherTestTemp = Join-Path $env:TEMP ("dsa-launcher-pytest-" + [guid]::NewGuid().ToString("N"))
python -m pytest -q -s --tb=short -p no:cacheprovider --basetemp $launcherTestTemp tests/auth/test_local_launcher.py
```

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
python tests/auth/docker_smoke.py --full-backend --with-frontend
```

Với lệnh launcher phía trên, cấp `PRACTICE_TEST_LAUNCHER_STATE` trỏ tới đúng state directory của lượt `-JudgeOnly` trên VM test. Một lượt đầu bị lỗi ở fixture temp Windows do thư mục pytest mặc định không có quyền. Lượt xác minh dùng `--basetemp` riêng trong vùng thử và đạt.

## 3. Bảo mật và riêng tư

- PostgreSQL áp dụng role grants trên database thử. Execution API lấy owner từ Account JWT và đọc projection công khai. Catalog API không đọc bảng testcase gốc hoặc reference solutions. Worker dùng login riêng để đọc testcase và profile cần chấm, với quyền riêng cho cleanup. Test cover kiểm tra JWT revocation, ownership và trường cấm trong request, response và OpenAPI.
- Live xác minh guest ở host-only, các adapter khác tắt, cổng SSH quản trị và Judge0 trực tiếp từ host bị chặn, tunnel dùng key riêng và host key ghim. Judge0 trả 401 khi thiếu token. Credential chạy job nhận 403 khi DELETE. Credential cleanup riêng xóa fixture thành công và kiểm tra lại trả 404. Guest Compose dùng mạng internal, image đã ghim và không pull trong phiên chạy.
- Probe egress dùng listener có positive control từ host rồi ghi nhận sandbox không kết nối được. Live config xác minh ceiling 262144 KiB và network disabled. Dùng lại bằng chứng qualification 6.5.1 cho các controller CPU, wall time, memory, pids, output và filesystem của đúng image. Không đặt nhãn MLE/OLE từ NZEC thiếu bằng chứng. [Bằng chứng qualification](STATE_6_5_1_IMPLEMENTATION_REPORT.md)
- Kiểm tra public projection, logs hệ thống ứng dụng và Tutor snapshot. Tutor handle chỉ cung cấp public problem context, source hiện tại do UI chọn và kết quả terminal đã lọc khi snapshot còn khớp. Các case hidden, expected output, hidden metrics và Judge0 token không nằm trong payload public/Tutor. Tutor API thuộc State 6.6, giữ nguyên điểm tích hợp.

## 4. Benchmark và độ ổn định VM

Benchmark dùng số public example và quotas lấy từ manifest công khai cho hai ngôn ngữ, cộng tám case giả lập cho mỗi profile. 11 lượt chấm cho mỗi profile/ngôn ngữ chạy source và input tự sinh. Không gửi private Golden bundle, hidden testcase, reference solution hoặc submission người dùng đến VM. Thời gian dưới đây là wall clock của cả lô 11 lượt gồm polling và cleanup. Hai luồng chạy song song, mỗi ngôn ngữ một luồng.

| Profile | Python 3 | C++17 |
| --- | ---: | ---: |
| Two Sum | 10,71 s | 14,55 s |
| Binary Search | 10,38 s | 14,18 s |
| Valid Parentheses | 9,98 s | 13,88 s |
| Maximum Subarray | 9,51 s | 14,28 s |
| Binary Tree Inorder Traversal | 9,74 s | 15,11 s |
| Number of Islands | 11,10 s | 13,68 s |
| Coin Change | 11,12 s | 13,15 s |
| Merge Intervals | 9,73 s | 12,47 s |

Ba vòng ACPI shutdown và headless startup an toàn ở 4 vCPU. Mỗi vòng có boot ID riêng, SSH, Docker và controller cgroup v1 CPU/memory/pids đạt, RAM guest 3.911 MiB và filesystem ext4 root 49 GiB còn khoảng 26 GiB. SSH ở vòng đầu từng chậm banner và tự phục hồi trong cửa sổ chờ. Không tái diễn RCU stall/watchdog trong ba vòng.

| Vòng | Boot ID |
| --- | --- |
| 1 | `f0eac556-aa7f-4c71-9b3b-a1ca480f60dc` |
| 2 | `0e29eedc-479f-4295-8ee2-fcd5872e9ae9` |
| 3 | `831aaa72-3431-493b-bb4d-860e7ba2b7f1` |

Một lượt thiết lập host-only ban đầu cần chạy lại sau khi TCP 2222 khả dụng. Launcher hiện chờ tới 90 giây và hướng dẫn kiểm tra guest nếu hết thời gian. Sau đó phiên tunnel, test end-to-end và demo launcher đều đạt. VirtualBox log cũ có NEM fallback và RCU stall ở 6.5.6. Ba vòng này chưa đủ bằng chứng quy nguyên nhân hoặc bảo đảm ổn định dài hạn. Đã xác minh VirtualBox cuối phiên `poweroff`, NIC 1 NAT quản trị và NIC 2–8 tắt. PostgreSQL kiểm thử riêng đã dừng.

## 5. Hạng mục còn mở

1. **Full Docker ứng dụng — ĐÃ ĐÓNG (PASS).** Đã tìm thấy Docker CLI tại `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`, bổ sung tạm vào `PATH` của phiên PowerShell và chạy `python tests/auth/docker_smoke.py --full-backend --with-frontend` với project cô lập `dsa-auth-smoke-a540a5731e` (exit 0, 4m18s), kèm kiểm tra `alembic current`/`alembic check` (`6a04`) và `practice_grants.sql`/`execution_grants.sql` trên PostgreSQL 16 Docker riêng. **Lưu ý ranh giới kiến trúc:** `docker-compose.yml` của ứng dụng xác minh PostgreSQL `6a04`/Auth/Qdrant/Backend/Frontend/Streamlit legacy (với `PRACTICE_EXECUTION_ENABLED=false` mặc định) và **không** bao gồm Execution Worker hay Judge0 VM; luồng chạy code đầy đủ trên local tiếp tục chạy qua `start-local.ps1` và Ubuntu VM riêng. [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md)
2. Benchmark private Golden chờ phê duyệt riêng. Kết quả ở đây đo lô synthetic tương ứng tám profile, chưa có số liệu hiệu năng từ thuật toán và dữ liệu Golden thật.
3. **Production readiness chưa được xác nhận:** Python 3.8.1 của Judge0 đã EOL; Judge0 CE 1.13.1 và digest đã qualification chỉ được chốt cho demo local. Production cần đánh giá bản vá, threat model của runner và phương án cập nhật runtime. OOM/MLE và OLE vẫn cần tín hiệu đủ tin cậy. C++ biên dịch lại theo từng testcase. VM cần quan sát thêm khi sử dụng dài hạn, và chưa có kiểm thử vận hành Docker theo topology production có Execution Worker riêng. [Judge0 CE 1.13.1](https://github.com/judge0/judge0/releases/tag/v1.13.1) [Judge0 security advisories](https://github.com/judge0/judge0/security/advisories) [Vòng đời Python](https://devguide.python.org/versions/)
4. Launcher quản lý demo Coding Workspace, PostgreSQL/Mailpit/Qdrant là điều kiện do chủ stack quản lý. Lần chạy guest runner cần sudo trực tiếp theo runbook. Readiness launcher phụ thuộc cả FastAPI và heartbeat DB của Worker.

**Cleanup và security audit:** Đã xóa sạch file token tạm và hai file SSH tạm trong `$env:TEMP` (`dsa-state657-admin-once`, `dsa-state657-worker-once`) sau khi điều chỉnh quyền trên đúng hai file tạm đó. Hai file còn lại (`worker`, `worker.pub` trong `D:\Project\DSA-Document-Assistant-Using-Hybrid-RAG\.venv\state657-qualification`, nằm ngoài phạm vi Git) thuộc sở hữu `LAPTOP-IDALONO9\CodexSandboxOffline` (`worker` bị `Access is denied` ngay cả quyền đọc đối với user thường) nên cần PowerShell quyền Administrator nếu chủ máy muốn xóa thủ công; không thay đổi ACL diện rộng và không đụng khóa SSH quản trị đang sử dụng. Audit toàn bộ 70 file tracked/untracked trong worktree xác nhận không có secrets, private keys, tokens, credentials, `.env` hay private Golden bundle trong phạm vi Git. Tunnel đã đóng, phiên guest đã tắt (`poweroff`, NIC1 NAT, NIC2–8 none) và các volume/image của project Docker smoke đã được dọn sạch.

Đã rà soát thay đổi tracked và untracked từ `bf84a34` trước bàn giao. Git index giữ nguyên. Dữ liệu đồ án chính, Docker Desktop, images, VDI và volumes đã thiết lập được bảo toàn. Chưa commit, push hoặc merge.
