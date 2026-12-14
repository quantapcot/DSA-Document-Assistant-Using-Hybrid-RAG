# State 6.5.2 – Database Schema & Execution Queue

Ngày 13/12/2026 · `feat/state-6-coding-workspace` · nền `bf84a34` · thay đổi local

## Phạm vi và kết quả

**PASS cho tầng lưu trữ và hàng đợi trên PostgreSQL 16.16.** Chưa bật thực thi. Chưa có Judge0 adapter, tiến trình Worker, bộ chấm, HTTP endpoint hoặc thay đổi nút Run/Submit. State 6.5.3 chờ duyệt.

Đã đọc [plan](STATE_6_5_IMPLEMENTATION_PLAN.md), [qualification](STATE_6_5_1_IMPLEMENTATION_REPORT.md) và rà soát 15 file thay đổi cùng ba tài liệu local của 6.5.1. Phần trước lọc profile tại catalog, seed và Workspace. Revision mới chỉ chấp nhận `python3` và `cpp17` cho job mới. Giữ nguyên bản ghi C++20/C++23 đã publish, draft cũ và bộ Golden. Không thay đổi VM, Docker, migration cũ hay database ứng dụng.

## Thành phần

| File | Trách nhiệm |
| --- | --- |
| `backend/alembic/versions/6a04_execution.py` | Tạo schema riêng sau 6a03, hai slot bền vững và nạp ba file SQL đi kèm. Từ chối downgrade khi còn job hoặc nghĩa vụ cleanup. |
| `backend/app/practice/execution_schema_v1.py` | Snapshot SQLAlchemy Core của 7 bảng, FK, check và index. Giữ nguyên snapshot này khi tạo revision sau. |
| `backend/alembic/env.py` | Đăng ký metadata và đưa schema mới vào Alembic check. |
| `backend/alembic/versions/6a04_admission.sql` | Admission, replay, chi tiết theo owner và lịch sử Submit phân trang. |
| `backend/alembic/versions/6a04_queue.sql` | Claim, lease, fencing, timeout, kết thúc, retention và số liệu vận hành. |
| `backend/alembic/versions/6a04_dispatch.sql` | Intent, token, checkpoint theo case, cleanup có retry và đối soát thủ công. |
| `backend/alembic/execution_grants.sql` | Phân quyền hàm cho các login riêng. |
| `backend/app/practice/execution_queue.py` | ExecutionStore và ExecutionQueue. Mỗi lời gọi hoàn tất transaction trước khi trả kết quả. |
| `backend/app/auth/database.py` | Cho phép Auth/catalog tiếp tục dùng 6a03 khi head là 6a04. |
| `tests/auth/test_practice_migrations.py` | Fixture thêm login riêng và quyền REFERENCES trên ID. So sánh metadata ở head vì 6a03 không còn là head. |
| `tests/auth/test_execution_queue.py` | 11 ca PostgreSQL thật, gồm tranh chấp giữa nhiều kết nối và kiểm thử quyền qua login. |

## Hợp đồng giao dịch

- `execution_jobs` giữ một snapshot source tối đa 65.536 byte và SHA-256 của payload. Cặp account/key là duy nhất. Cùng key và payload trả lại UUID cũ trước khi áp giới hạn, khác payload trả lỗi. Khóa dài 1–256 byte. Khóa chia sẻ trên problem giữ phiên bản hiện hành khi nhận job. FK ghép kiểm tra problem/version và version/language.
- `submissions` tạo cùng giao dịch cho Submit. Lịch sử theo account/problem sắp xếp giảm theo (accepted_at, id), mặc định 20, giới hạn 100. Run không xuất hiện trong lịch sử. `execution_results` tách verdict khỏi queued, running, completed và failed. Tập verdict gồm AC, WA, CE, RE, TLE, MLE, OLE, RESOURCE_LIMIT, INTERNAL_ERROR. Phân loại từ bằng chứng runtime thuộc bước chấm sau.
- Admission bắt buộc READ COMMITTED, dùng advisory lock trong transaction để đếm chính xác tối đa 32 job chờ. Đếm 10 yêu cầu mới trong 60 giây trượt từ index trên các job đã nhận, tránh lưu trùng dữ liệu rate limit. Unique index một job active/account bao gồm quarantine. Slot tiếp tục giữ reservation khi Run hết hạn mà POST chưa được đối soát.
- Claim khóa job và slot bằng FOR UPDATE SKIP LOCKED. Ưu tiên phục hồi rồi chọn job chờ cũ nhất chưa khóa. Hai slot toàn hệ thống. Hết 5 phút chờ hoặc 3 phút từ lần claim đầu thì fail. Lease 30 giây, gia hạn tối đa tới deadline. Mỗi lần nhận lại tăng generation. Worker tương lai phải gọi heartbeat mỗi 10 giây, ngừng ghi khi mất lease và gọi maintain định kỳ kể cả khi rảnh.
- Ghi intent trước POST, commit token trước poll. Không gửi lại POST chưa rõ kết quả. Khi mất lease, job chưa dispatch được nhận lại, job có token tiếp tục poll, case đã hoàn tất có checkpoint để tránh gửi trùng. POST không rõ kết quả giữ slot và tài khoản sau khi báo failed. Token muộn chỉ phục vụ xóa. Giá trị false của record_token vẫn phải được commit.
- `take_cleanup` giữ lượt xóa 30 giây. Chỉ gọi `confirm_deleted` sau khi xác nhận xóa hoặc 404, đúng số lần thử. Nếu không có token, chủ schema chỉ dùng `confirm_drained` sau khi đã xác minh judge riêng hoàn toàn trống. Không có cơ chế tự mở khóa theo thời gian cho POST không rõ kết quả.
- Lỗi phát hiện và đã sửa trong vòng test đầu là việc đọc job_id sau khi xóa liên kết slot khiến account còn bị khóa sau cleanup. Bản cuối giữ ID trước khi giải phóng và chỉ mở khóa khi đúng intent đang chiếm slot. Đã kiểm tra thêm trường hợp xóa intent cũ trong khi một intent khác của cùng job vẫn bị cách ly.

## Quyền và privacy

- Dùng `practice_grants.sql` trước, sau đó chạy `execution_grants.sql` bằng chủ schema với psql -X -1 -v ON_ERROR_STOP=1 và ba biến `practice_api_role`, `practice_worker_role`, `execution_api_role`. Login runtime chuyên dụng không có membership. Script từ chối cả membership cho phép SET ROLE dù NOINHERIT. Role chạy migration cần CREATE trên database, quyền quản lý revision, quyền cần thiết trên catalog và REFERENCES (id) trên public.auth_users. Không cần SELECT Auth.
- Thu hồi quyền PUBLIC. Hàm SECURITY DEFINER cố định search_path. Catalog API giữ quyền cũ. Execution API chỉ được enqueue/read_execution/history. Worker dùng hàm queue, được đọc case qua quyền catalog hiện hành, không đọc Auth hoặc reference. Các login runtime không có SELECT bảng execution gốc.
- Account ID là đầu vào tin cậy từ backend. Khi thêm HTTP, phải lấy từ Account JWT đã xác minh. Login dịch vụ dùng chung không tự xác minh JWT và không cách ly được nếu chính dịch vụ truyền sai ID. Không mở DSN cho client. Các truy vấn khác owner hoặc Run hết hạn trả rỗng.
- Run chỉ dispatch public. FK ghép buộc kết quả public đúng version, visibility và position. `case_progress` nội bộ chỉ giữ vị trí, phạm vi, liên kết intent và verdict. Từ chối output hoặc metrics trên hidden case. Chỉ tổng hợp max runtime/memory của public cases. Không có trường diagnostic riêng tư trong projection. Worker sau này phải lọc output public và không log dữ liệu claim, token hay source. Engine yêu cầu hide_parameters và tắt echo.
- Run ẩn ngay sau 24 giờ từ lúc nhận, maintain xóa theo lô 500. Submit tồn tại tới khi hard-delete account. FK cascade xóa dữ liệu gắn tài khoản. Ledger tách khỏi job giữ khả năng xóa token mà không giữ source, account hay nội dung testcase.

## Kiểm thử

Cụm PostgreSQL 16.16 riêng chỉ nghe loopback. Mỗi fixture tạo database thử riêng. Áp dụng hai script quyền bằng psql với login Content, kiểm tra từ login API catalog, API execution và worker. Không dùng DSN database đồ án. Các lệnh sau giả định đã thiết lập PYTHONPATH, AUTH_TEST_POSTGRES_URL, PRACTICE_TEST_PSQL và PRACTICE_GOLDEN_PRIVATE_BUNDLE cho môi trường thử.

| Lệnh | Kết quả |
| --- | --- |
| `python -m alembic -c backend/alembic.ini upgrade 6a03:6a04 --sql` | Sinh SQL offline thành công |
| `python -m pytest -q --tb=short tests/auth/test_execution_queue.py -p no:cacheprovider` | 11 passed, 0 failed, 0 skipped |
| `python -m pytest -q --tb=short tests/auth tests/practice -p no:cacheprovider` | 83 passed (gồm 11 ca queue), 0 failed, 0 skipped trong 85,09 giây. Một cảnh báo deprecation có sẵn về PurePath.is_reserved trong debug_chunks.py. |
| `npm.cmd test` tại frontend/web | Vitest 68 passed, 9 file |
| `node node_modules/@playwright/test/cli.js test --workers=1 --grep 'Coding Practice'` tại frontend/web, PLAYWRIGHT_CHANNEL=msedge | Mock desktop, tablet, mobile 3 passed trong 11,8 giây. Lượt đầu hoàn tất sau khi dừng Vite thử bị treo lúc teardown. |

Kiểm tra upgrade, downgrade rỗng, re-upgrade, chặn downgrade có dữ liệu, Alembic check, bảo toàn Auth và profile lịch sử, rollback enqueue/claim, FIFO khi row bị khóa, tranh chấp khóa idempotency, số slot và queue, rate limit, account isolation, phân trang, deadline, stale fence, phục hồi có hoặc không có token, retry và retention. Dùng transaction của chủ database thử để dịch mốc thời gian. Các giao dịch và khóa đều chạy trên PostgreSQL thật. Không có polling thật hoặc request Judge0 trong phase này.

## Lưu ý triển khai sau review

1. Trước rollout, chuẩn bị bản Auth/catalog tương thích cả hai revision. Nếu cần rollback khi có dữ liệu, tắt execution và giữ schema 6a04. Downgrade chỉ dùng trên schema rỗng, không đặt đối tượng ngoài phạm vi vào schema này.
2. State 6.5.3 cần scheduler cho heartbeat, timeout, retention và cleanup, theo dõi tuổi job và cleanup lag. Khi Worker dừng lâu, việc xóa vật lý và xử lý timeout có thể chậm. Chưa có feature flag hoặc heartbeat chứng minh Worker đủ điều kiện nhận request.
3. State 6.5.4 chịu trách nhiệm thứ tự public rồi hidden, fail-fast, checker, xác thực verdict và bằng chứng resource limit. Không suy diễn NZEC thành MLE/OLE. Python 3.8.1 vẫn EOL theo qualification.
4. Kiểm thử Workspace ở đây dùng mock. Kiểm thử end-to-end thực thi thật cần adapter, Worker, API và UI ở các phase sau. Không dùng kết quả này để bật Run/Submit.
