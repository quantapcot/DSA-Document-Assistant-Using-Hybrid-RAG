# State 6.5.3 – Judge0 Adapter & Execution Worker

13/12/2026 · `feat/state-6-coding-workspace` · nền `bf84a34`

## Kết quả

**PASS trong phạm vi adapter, worker và qualification tổng hợp.** Phạm vi MVP vẫn là Python 3.8.1 qua runtime 71 và C++17 qua runtime 54 với GCC 9.2.0. Đợt này dùng Judge0 CE 1.13.1, PostgreSQL 16.16 riêng và các chương trình tổng hợp. Database ứng dụng, Golden data và migration 6.5.2 giữ nguyên.

## Kiến trúc và file

| File | Trách nhiệm |
| --- | --- |
| `backend/app/practice/judge0.py` | HTTP client Judge0 dùng loopback của SSH tunnel, runtime allowlist, POST một lần, poll bằng token và DELETE với credential riêng. |
| `backend/app/practice/execution_worker.py` | Tiến trình worker, tối đa hai task đang chạy, heartbeat, maintenance, cleanup, log health và shutdown. Processor qualification chỉ xử lý một public case trên version tổng hợp chỉ định và đối chiếu output hằng. |
| `tests/auth/test_execution_worker.py` | Kiểm thử worker bằng PostgreSQL thật với Judge0 mô phỏng hoặc thật. Các ca live cần bật rõ ràng và dùng tunnel riêng. |

Adapter không theo redirect hoặc proxy môi trường. Credential đi trong header. POST dùng Base64 cho source/stdin, chỉ thêm `-std=c++17` cho C++17 và luôn yêu cầu tắt mạng. Request có giới hạn tổng 5 giây. Response tối đa 128 KiB, stdout giải mã tối đa 64 KiB. Poll hidden case chỉ yêu cầu status. Worker không lưu stdout từ processor tổng hợp. Không ghi log source, testcase, URL chứa token, credential, raw response hoặc exception từ driver. [Judge0 CE API](https://ce.judge0.com/docs)

Worker gọi `ExecutionQueue.claim` và ghi intent, rồi commit token trước khi poll. Một POST không được gửi lại khi trạng thái gửi chưa rõ. Nếu mất kết nối trong lúc GET, worker tiếp tục dùng cùng token trong deadline. Sau restart, một worker mới đọc token đã commit và dùng fence mới. Deadline 3 phút và lease 30 giây do PostgreSQL giữ. Worker gửi heartbeat mỗi 10 giây. Khi mất lease, các lần ghi bị fence chặn. Queue timeout 5 phút, retention và quarantine áp dụng qua các hàm 6a04.

Một luồng riêng chạy maintenance và lấy từng lượt cleanup. Nếu DELETE lỗi hoặc Judge0 chưa xử lý xong submission, ledger giữ lượt retry. Chỉ xác nhận cleanup khi Judge0 trả 200 với đúng token hoặc phản hồi 404 hợp lệ. Token đến sau khi mất lease được commit để cleanup. Nếu database mất kết nối trong lúc lưu token, worker thử lại giao dịch lưu token có tính idempotent trong tối đa 20 giây. Nếu mất token, hàng đợi giữ quarantine cho tới khi operator đối soát. Worker không có quyền gọi `confirm_drained`. [Judge0 CE API](https://ce.judge0.com/docs)

Worker dừng nhận việc khi nhận SIGINT/SIGTERM, lưu token từ POST đang chạy nếu lấy được và dừng GET ở checkpoint. Lease chưa xong hết hạn theo giao thức recovery. Health log có số job chờ, slot đang giữ, job chờ lâu nhất, heartbeat DB, thời điểm dispatch cần cleanup và số task local. Các giới hạn nghiệp vụ như rate limit và retention do 6a04 giữ.

## Hạ tầng VM

- SSH quản trị xác nhận Ubuntu 22.04.5 LTS, kernel `5.15.0-208-generic`, Docker Engine `29.10.2`, Compose `v5.8.1`, cgroup v1 có CPU, memory và pids.
- Test dùng một adapter host-only, ngắt NAT, không có default route IPv4/IPv6. Firewall guest giới hạn SSH dành cho worker. Judge0 dùng Docker network nội bộ. Dùng lại ba digest đã qualification trong [báo cáo 6.5.1](STATE_6_5_1_IMPLEMENTATION_REPORT.md).
- Tunnel kiểm tra host key ghim và dùng khóa riêng với local forwarding đến API loopback của guest. SSH thiếu khóa bị từ chối. Cổng 22 và 2358 không mở trực tiếp trên IP host-only. Auth đúng truy cập được runtimes, auth thiếu hoặc sai trả 401. Auth chạy job bị từ chối DELETE với 403. Credential cleanup xóa được submission và kiểm tra lại 404.
- Listener TCP tổng hợp trên host nhận được kết nối đối chứng. Chương trình chạy trong Judge0 bị chặn khi kết nối tới cùng listener. Config đang chạy có memory ceiling 262144 KiB và không cho phép bật network.
- Judge0 xác nhận còn 0 submission tổng hợp. Runner kết thúc với `HOSTONLY_DONE=0`, dừng bốn container thử và xóa mạng Compose thử. Đã đóng tunnel, xóa khóa và token thử, khôi phục NAT quản trị `127.0.0.1:12222` rồi xác minh lại SSH và Docker. PostgreSQL kiểm thử trên Windows đã dừng.

## Kiểm thử

Các lệnh Python dùng Python 3.13 và chạy ở root worktree. `AUTH_TEST_POSTGRES_URL` chỉ tới cụm loopback riêng. Fixture tự tạo database, catalog tổng hợp và login runtime riêng. Regression catalog dùng Golden bundle cục bộ đã được phê duyệt và không gửi dữ liệu đó tới Judge0. Test live chỉ gửi các chương trình tổng hợp.

| Lệnh | Kết quả |
| --- | --- |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth tests/practice -k 'not live_worker'` | 89 passed, 0 failed, 0 skipped, 3 live deselected trong 106,03 giây. Một cảnh báo deprecation có sẵn từ pathlib. |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth/test_execution_worker.py -k live` | 3 passed, 0 failed. Kiểm tra hai runtime, startup với đúng database login, recovery của token thật và cleanup token thật tới muộn. |
| Probe qua SSH tunnel đã xác thực | PASS cho khóa SSH, network isolation, memory ceiling, DELETE tách quyền và xác nhận 404. |

Test PostgreSQL với mock Judge0 có barrier xác nhận hai POST đồng thời, kiểm tra heartbeat sau 10 giây, dừng worker khi provider mất kết nối, phục hồi từ lease hết hạn, một POST khi reply timeout, xử lý token đến muộn và retry DELETE. Test Judge0 thật dùng lỗi kết nối và reply đến muộn được mô phỏng ở ranh giới adapter, sau khi tạo submission thật. Quyền DB, idempotency, timeout hàng đợi, retention và fencing còn được kiểm tra trong suite 6.5.2.

## Chạy qualification

Khởi động topology theo [Judge0 Setup](STATE_6_5_JUDGE0_SETUP.md). Đặt `PRACTICE_EXECUTION_WORKER_DATABASE_URL` bằng DSN của login worker trên database thử và đặt `PRACTICE_EXECUTION_WORKER_ROLE` bằng tên login. DSN dùng `postgresql+psycopg`. Áp dụng các quyền 6a04 bằng login chủ schema. Dùng `PRACTICE_JUDGE0_URL` trỏ tới loopback forward, `PRACTICE_JUDGE0_AUTH_TOKEN` cho chạy job và `PRACTICE_JUDGE0_DELETE_TOKEN` cho cleanup. Chỉ cấp các biến này cho tiến trình thử. Cấp `PRACTICE_TEST_JUDGE0=1` và `PRACTICE_TEST_JUDGE0_GUEST` khi chạy pytest live.

Để chạy entry point riêng từ thư mục backend trên database fixture, cấp UUID tổng hợp đã publish có public case vị trí 1 và dùng đúng source trong `QualificationProcessor.SOURCES`.

```powershell
python -m app.practice.execution_worker --synthetic-version <uuid-version-tong-hop>
```

## Giới hạn và rủi ro còn lại

- CLI hiện chỉ dành cho qualification có version và source tổng hợp được chỉ định rõ. Checkers, trình tự toàn bộ public/hidden và fail-fast của Submit thuộc 6.5.4. HTTP API và Workspace vẫn chưa kích hoạt thực thi.
- Kết quả ẩn chỉ đi qua hợp đồng nội bộ. NZEC được ánh xạ RE. Phân loại MLE/OLE cần bằng chứng đáng tin cậy cho lần chạy cụ thể. Python 3.8.1 vẫn EOL.
- Thời gian mất database vượt cửa sổ lưu token hoặc crash trong khoảng giữa POST và commit có thể cần operator đối soát. Nếu phải xác nhận drain, dừng đường gửi của worker cũ rồi xác minh Judge0 đã trống trước khi dùng quyền chủ schema.
- Judge0 CE dùng quyền authorize rộng cho DELETE. Adapter giữ credential này riêng khỏi create/poll và chỉ gửi trong DELETE. Cấu hình và quản lý credential trong môi trường chạy thật vẫn là điều kiện trước rollout. [Judge0 CE API](https://ce.judge0.com/docs)
- Health hiện được ghi log với dữ liệu vận hành tổng hợp. Readiness cho API và giao diện sẽ thuộc các bước tích hợp sau.

State 6.5.3 sẵn sàng để review. Thay đổi còn local. State 6.5.4 chờ duyệt.
