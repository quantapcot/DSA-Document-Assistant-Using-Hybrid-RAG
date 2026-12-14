# State 6.5.5 – Backend Execution APIs

13/12/2026 · `feat/state-6-coding-workspace` · nền `bf84a34`

**PASS cho Backend Execution APIs trên PostgreSQL riêng và Judge0 thật với fixture tổng hợp.**

## Phạm vi và kiến trúc

Các endpoint được gắn vào FastAPI dưới `/api/practice`. Account JWT được xác minh bằng Auth dependency hiện có, bao gồm trạng thái user và session. Execution API lấy owner ID từ principal đã xác minh. Login PostgreSQL của Execution API khác login Auth, Catalog API và Worker. API dùng các hàm `enqueue`, `read_execution` và `history` của 6a04. Authorization và giới hạn admission vẫn được PostgreSQL thực thi.

| Endpoint | Hành vi |
| --- | --- |
| `GET /api/practice/execution-capabilities` | Trả `ready` và danh sách profile MVP `python3`, `cpp17`. Khi feature bị tắt hoặc backend chưa đủ điều kiện, trả `ready: false`. |
| `POST /api/practice/run`, `POST /api/practice/submit` | Nhận bốn trường `problemId`, `problemVersionId`, `language`, `sourceCode` và một header `Idempotency-Key`. Trả HTTP 202, `id`, `status` và `Location`. Replay trả cùng ID cùng trạng thái hiện tại. |
| `GET /api/practice/executions/{id}` | Đọc trạng thái, verdict, thời điểm nhận và kết quả public cho chủ sở hữu. ID thiếu, Run hết hạn và ID của account khác dùng cùng phản hồi 404. |
| `GET /api/practice/submissions` | Lịch sử Submit lọc theo `problemId` và account, mới nhất trước. Keyset gồm thời điểm nhận và UUID. Trả `nextCursor` nếu còn trang. `pageSize` mặc định 20, tối đa 50. |

Các verdict HTTP dùng tên dài cho Workspace, gồm `accepted`, `wrong_answer`, `compilation_error`, `runtime_error`, `time_limit_exceeded`, `memory_limit_exceeded`, `output_limit_exceeded`, `resource_limit_exceeded` và `internal_error`. Rule NZEC của Worker giữ nguyên. Các phản hồi có `Cache-Control: private, no-store`. Status và history vẫn có thể đọc khi feature flag tắt nếu kết nối Execution API khả dụng.

Body tối đa 512 KiB, kiểm tra cả Content-Length và số byte thực đọc. Source là UTF-8 dài 1–65.536 byte, từ chối NUL. Idempotency key là một header 1–256 ký tự ASCII hiển thị, không chứa dấu phẩy. Schema từ chối field bổ sung, gồm account ID, custom stdin, subset, compiler flags, giới hạn và runtime ID. HTTP 422 dành cho input sai, 413 cho body vượt giới hạn, 409 cho version/profile không còn được cung cấp, active job hoặc key xung đột, 429 cho rate limit hoặc queue đầy, 503 cho execution không khả dụng. Log chỉ dùng thông báo cố định hoặc tên loại lỗi.

## Readiness và vận hành

- `PRACTICE_EXECUTION_ENABLED` mặc định false. API nhận `PRACTICE_EXECUTION_API_DATABASE_URL` và `PRACTICE_EXECUTION_WORKER_ROLE`. Cấp quyền theo `practice_grants.sql` và `execution_grants.sql` trên database thử. Script thứ hai chứa quyền đọc hai cột profile từ 6.5.4. Worker dùng DSN riêng `PRACTICE_EXECUTION_WORKER_DATABASE_URL`, role Worker và credentials của Judge0 trong process riêng.
- Worker chạy maintenance PostgreSQL rồi xác minh hai runtime Judge0 và quyền dùng credential cleanup qua `/authorize`. Một phiên PostgreSQL riêng dùng `application_name` chỉ mang mốc thời gian server, cập nhật mỗi 10 giây. API kiểm tra login Worker đã cấu hình, cùng database và độ mới tối đa 25 giây. Tín hiệu biến mất khi phiên đóng hoặc hết hạn. Tên phiên do login API tự đặt hoặc heartbeat từ database khác không mở admission. Chế độ qualification một case không phát readiness. Cơ chế này giữ nguyên Alembic 6a04. [PostgreSQL 16 monitoring](https://www.postgresql.org/docs/16/monitoring-stats.html) · [Judge0 CE authorization](https://ce.judge0.com/docs)
- Chạy bằng kết nối PostgreSQL trực tiếp hoặc pool giữ nguyên session. Transaction pooling không phù hợp với phiên phát heartbeat. Tín hiệu readiness chỉ kiểm tra độ sẵn sàng gần nhất. Một sự cố ngay sau heartbeat có thể được phát hiện ở phép thử tiếp theo hoặc khi hết hạn. Các giới hạn queue và cơ chế recovery vẫn áp dụng.
- Worker role là danh tính được tin cậy để phát heartbeat. API kiểm tra bảng quyền, tách khỏi Worker, và chỉ chọn các projection công khai. Hidden testcase, expected output, hidden metrics, source và Judge0 token không nằm trong schema đọc. Uvicorn access log bỏ execution ID và query của các endpoint mới. OpenAPI mô tả model và mã lỗi, không điền dữ liệu hoặc credential. CORS hỗ trợ header Idempotency-Key và cho client đọc Location.

## File thay đổi

| File | Trách nhiệm |
| --- | --- |
| `backend/app/api/routes/executions.py` | Router, JWT principal, giới hạn body, chuẩn hóa lỗi, projection, cursor và lọc Uvicorn access log. |
| `backend/app/practice/execution_http_schemas.py` | Model request/response và giới hạn byte. |
| `backend/app/practice/execution_api_database.py` | Lifespan cho DSN riêng, kiểm tra quyền trên PostgreSQL và admission có readiness gate. |
| `backend/app/practice/execution_readiness.py` | Tín hiệu Worker theo PostgreSQL session. |
| `backend/app/practice/execution_queue.py` | Dùng chung thao tác enqueue/read ở cấp transaction với 6a04. |
| `backend/app/practice/execution_worker.py`, `backend/app/practice/judge0.py` | Kiểm tra readiness của Worker, runtime và credential cleanup. |
| `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/auth/application.py` | Gắn router/lifespan, feature flag, DSN và CORS. |
| `tests/auth/test_execution_api.py` | HTTP contract, JWT, rate limit, DB grants, validation, keyset, privacy, Uvicorn loopback và Judge0 mock/live. |

## Kiểm thử

PostgreSQL 16.16 loopback là cụm kiểm thử riêng. Các fixture tạo database mới và áp dụng lại `execution_grants.sql` bằng login Content. Live API dùng TCP loopback qua Uvicorn, qua JWT thật của fixture, Execution API role, Worker role và Judge0 CE 1.13.1 trên SSH tunnel host-only. Mọi chương trình và testcase gửi đến Judge0 đều tổng hợp. Golden bundle chỉ được dùng khi chạy regression cục bộ.

| Lệnh | Kết quả |
| --- | --- |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth/test_execution_api.py -k 'not live'` | 14 passed, 1 live deselected, gồm stack HTTP thật với Judge0 mô phỏng. |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth/test_execution_api.py tests/auth/test_execution_worker.py tests/auth/test_judging_engine.py -k live` | 6 passed, 0 failed, 0 skipped trong 51,35 giây. Lượt HTTP full-stack xác nhận Run Python 3, Submit C++17, replay, status/result, ownership, history, cleanup và ready → chưa sẵn sàng sau khi Worker dừng. |
| Full backend dưới test profile bên dưới | 721 passed, 0 failed, 0 skipped, 6 ca live chạy riêng. Tổng thời gian 171,98 giây. Cảnh báo có sẵn từ fitz và pathlib. |

Lệnh chạy full backend dùng cùng cấu hình test đã cô lập từ 6.5.4. PYTHONPATH và AUTH_TEST_POSTGRES_URL trỏ vào môi trường thử, PRACTICE_TEST_PSQL và PRACTICE_GOLDEN_PRIVATE_BUNDLE trỏ tới tài nguyên thử cục bộ.

```powershell
$env:ENV = 'test'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$entry = "import pytest,sys; from app.core.config import Settings; from app.auth.config import AuthSettings; Settings.model_config['env_file']=None; AuthSettings.model_config['env_file']=None; sys.exit(pytest.main(sys.argv[1:]))"
python -c $entry -q --tb=short -p no:cacheprovider tests -k 'not live_worker and not live_judging and not live_execution_http'
```

Probe độc lập xác nhận sandbox bị chặn egress, auth chạy job nhận DELETE 403, credential cleanup xóa được fixture và kiểm tra lại 404. Judge0 xác nhận còn 0 submission tổng hợp trước teardown. Đã dừng và gỡ bốn container cùng mạng Compose của phiên thử, đóng tunnel, xóa khóa và token tạm, trả lại NAT quản trị rồi xác minh SSH và Docker hoạt động. PostgreSQL kiểm thử trên Windows đã dừng.

## Giới hạn và bàn giao

- Frontend Run/Submit thuộc State 6.5.6. Backend giữ feature flag mặc định tắt. Bản hiện tại chờ review.
- Uvicorn có lọc log cho endpoint execution. Gateway do môi trường vận hành quản lý cần giữ nguyên chính sách không log body/headers và không đặt credential hoặc source vào URL.
- Python 3.8.1 vẫn EOL. Judge0 CE đang dùng chưa cung cấp bằng chứng OOM đủ tin cậy theo từng submission. NZEC thiếu bằng chứng tiếp tục là RE.
- Git giữ các thay đổi local. Database dự án chưa được migrate.

## Checkpoint tạm dừng State 6.5

- Hoàn thành 6.5.1–6.5.5. Lượt regression cuối có 721 ca backend đạt và 6 ca Judge0 thật đạt với fixture tổng hợp.
- Code, script và tài liệu đang ở worktree feat/state-6-coding-workspace, HEAD bf84a34. Toàn bộ thay đổi được giữ local để review.
- Chưa bắt đầu 6.5.6. Khi tiếp tục, dùng cùng branch và worktree. Bước tiếp theo sau khi duyệt là nối Workspace với API Run/Submit của 6.5.5, rồi kiểm thử theo plan.
- Đã xác minh PostgreSQL thử nghiệm dừng, không thấy tiến trình Worker/tunnel thử nghiệm trên Windows và VM đã ở cấu hình NAT quản trị. Stack Judge0 đã dọn sau lượt kiểm thử 6.5.5.
- VirtualBox xác nhận VM dsa-judge0-ubuntu22 ở trạng thái Powered Off sau ACPI shutdown.
