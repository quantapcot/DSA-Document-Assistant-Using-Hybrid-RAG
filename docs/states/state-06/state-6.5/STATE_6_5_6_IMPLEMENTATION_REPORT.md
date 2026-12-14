# State 6.5.6 – Workspace Execution

13/12/2026 · `feat/state-6-coding-workspace` · HEAD `bf84a34`

**PASS cho Workspace 6.5.6 với API mô phỏng và stack Judge0 thật.**

## Checkpoint

Tiếp tục sau State 6.5.5. Đã đọc implementation plan, báo cáo và checkpoint. Đã kiểm tra Git status, diff và staging. Code và tài liệu 6.5.1–6.5.5 tiếp tục nằm trong worktree hiện tại. Các bước đã nghiệm thu được giữ làm bằng chứng cho frontend, gồm 721 test backend và 6 test Judge0 thật của State 6.5.5.

## Thay đổi

- Workspace hiển thị tính khả dụng từ Execution Capabilities và chỉ bật Run/Submit cho profile được hỗ trợ. Python 3 và C++17 là hai profile MVP.
- Client gửi đúng bốn trường từ snapshot tại lúc bấm nút, dùng Account JWT, `Idempotency-Key` và `no-store`. Retry khi chưa xác nhận POST dùng lại cùng key và snapshot. Nếu đã có ID, retry tiếp tục GET. Bản nháp vẫn nằm trên thiết bị khi người dùng gõ hoặc đổi ngôn ngữ.
- Polling bám account, problem, version, language và execution ID. Khi rời scope, frontend ngừng theo dõi và bỏ phản hồi cũ. Job đã nhận vẫn thuộc Worker. Kết quả theo dõi không được khôi phục qua reload. Lịch sử Submit có phân trang theo account và problem.
- UI chỉ hiển thị verdict, metrics và stdout public bằng văn bản. Parser chọn các trường allowlist, Workspace đối chiếu position với ví dụ public. Tutor handle chỉ gắn kết quả đã lọc khi snapshot yêu cầu vẫn khớp source, problem/version và language. Chưa nối Tutor API.
- Thay đổi chính nằm trong `frontend/web/src/api/practice.ts`, `practiceExecutionParsing.ts`, Workspace toolbar/results, `useWorkspaceExecution.ts`, `types/practiceWorkspace.ts` và các test Practice. Không thêm dependency hoặc đổi migration, API và sandbox.

## Kiểm thử

| Kiểm tra | Kết quả |
| --- | --- |
| `npm.cmd test` | 71 passed, 9 file. Có ca retry idempotent, bỏ phản hồi muộn khi đổi ngôn ngữ, phân trang và lọc snapshot Tutor. |
| `npm.cmd run lint` | PASS. |
| `npm.cmd run build` | PASS. Vite vẫn cảnh báo kích thước chunk Monaco. |
| `node node_modules/@playwright/test/cli.js test --workers=1 --grep 'Coding Practice'` với `PLAYWRIGHT_CHANNEL=msedge` | 3 passed trên desktop, tablet và mobile với API mô phỏng. Lượt đầu không ổn định khi đổi ngôn ngữ ngay sau reload. Lượt chạy lại đợi Monaco render trước thao tác và đạt cả ba ca. Runner thoát mã 0 sau khi dừng tiến trình Vite thử nghiệm bị kẹt teardown. |
| `python -m pytest -q -s --tb=short -p no:cacheprovider tests/auth/test_workspace_browser.py` | 1 ca pytest và 1 ca Playwright Edge đạt, 42,95 giây tổng. React/Monaco, FastAPI loopback, PostgreSQL 16.16 riêng, Execution Worker và Judge0 CE 1.13.1 qua host-only. |

## Hạ tầng và tiếp tục

- Trước lần reset đã được duyệt, lưu `VBox.log` và các bản xoay vòng, cấu hình VM và ảnh console RCU stall trong thư mục local `.venv/state656-live/` của repository chính. Sau đúng một `VBoxManage controlvm reset`, Ubuntu 22.04.5 boot ở 4 vCPU, kernel 5.15.0-208. Root ext4 trên /dev/sda2 mount đọc/ghi và log boot kiểm tra không có lỗi ext4. SSH/Docker active, Docker 29.10.2, Compose v5.8.1, RAM khoảng 3,8 GiB, disk còn 26 GiB và cgroup v1 có CPU, memory, pids.
- Duy trì 4 vCPU trong lượt test. Log VirtualBox cho thấy host dùng NEM, chưa có đủ bằng chứng để quy nguyên nhân RCU stall cho NEM. Nếu lỗi lặp lại, lưu log và dùng quy trình phục hồi đã ghi ở 6.5.1 với 1 vCPU tạm thời khi VM đã dừng an toàn. Đối chiếu boot log và trả lại cấu hình mục tiêu trước khi kiểm thử tải.
- Dùng runner `run-state656.sh` từ runbook hiện có. Đối chiếu digest Judge0, PostgreSQL và Redis đã pin từ stdout runner. Ngắt NAT trước khi khởi động stack, chỉ dùng adapter host-only, firewall của guest và SSH tunnel có host key ghim. Kiểm tra cổng quản trị và API trực tiếp bị chặn, yêu cầu thiếu auth nhận 401, sandbox egress bị chặn và credential xóa tách khỏi credential chạy job.
- Browser ghi nhận readiness false khi chưa có Worker rồi chuyển ready. Bốn job gồm Run Python AC, Submit Python WA ở hidden case, Run C++17 AC và Submit C++17 AC. Polling kết thúc đúng verdict. Cả bốn kết quả chỉ trả hai public case, aggregate metrics bằng max của public cases. Lịch sử có đúng hai Submit của chủ tài khoản. Tài khoản thứ hai thấy lịch sử rỗng và nhận 404 khi đọc các execution của tài khoản đầu. DB test áp dụng lại quyền theo fixture chuẩn với hai cột profile của 6.5.4. Tất cả source và testcase đều tổng hợp.
- Hai lượt đầu phát hiện vấn đề trong test harness. Locator đổi sang phần editor Monaco hiển thị vì EditContext dùng vùng nhập ẩn. So sánh snapshot đưa CRLF và LF về cùng dạng ở phía assertion, giữ nguyên source mà frontend gửi. Lượt chạy cuối đạt cả bốn execution. Đã dọn một submission tổng hợp còn sót từ lượt thử trước và xác nhận Judge0 còn 0 submission.
- Test chạy lại bằng `tests/auth/test_workspace_browser.py` và `frontend/web/e2e/workspace-execution.real.spec.ts` với `PRACTICE_TEST_JUDGE0=1`, `PLAYWRIGHT_CHANNEL=msedge`, cấu hình PostgreSQL test và Judge0 tunnel như báo cáo 6.5.5. Fixture chỉ đưa thông tin đăng nhập của hai tài khoản tổng hợp đến Playwright. Worker/DB secrets không được truyền vào browser.

- Sau kiểm thử, đã dừng PostgreSQL loopback riêng, Worker, bốn container Judge0 thử và mạng Compose. Đã đóng SSH tunnel và xóa khóa/token tạm của phiên. VM vẫn chạy ở 4 vCPU trên NAT quản trị ban đầu. Xác minh SSH, Docker và không còn listener thử trên cổng 2222/2358. Lưu log VM sau reset và log runner trong `.venv/state656-live/`.

Giữ các thay đổi local để review. Chưa thực hiện vòng nghiệm thu tích hợp State 6.5.7.
