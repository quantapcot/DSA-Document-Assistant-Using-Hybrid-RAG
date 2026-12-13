# State 6.5.4 – Judging Engine

13/12/2026 · `feat/state-6-coding-workspace` · nền `bf84a34`

## Phạm vi

**PASS cho Judging Engine trên PostgreSQL riêng và Judge0 thật với dữ liệu tổng hợp.**

Worker mặc định dùng Judging Engine cho các job Python 3 và C++17. Chế độ qualification một case từ 6.5.3 vẫn là tùy chọn rõ ràng. Không có HTTP Execution API hoặc thay đổi frontend trong phase này. Giữ nguyên Alembic 6a04 và các hàm giao dịch của Execution Queue.

## Kiến trúc và file

| File | Thay đổi |
| --- | --- |
| `backend/app/practice/judging.py` | Đọc version đã ghim, lên thứ tự case, so khớp output, phân loại verdict, tổng hợp kết quả và tiếp tục từ checkpoint. |
| `backend/app/practice/output_checker.py` | Cung cấp hai checker dùng chung cho engine và seed. |
| `backend/app/practice/seed_validation.py` | Dùng checker tokens dùng chung, giữ ngữ nghĩa `bytes.split()` của Golden. |
| `backend/app/practice/execution_worker.py` | Chạy engine mặc định. Mỗi case có intent riêng. Khi khôi phục, poll token đã commit của case đang dở rồi tiếp tục theo thứ tự. |
| `backend/app/practice/judge0.py` | Chọn riêng stdout và metrics khi poll. Giới hạn output được đo trên stdout đã giải mã. |
| `backend/alembic/execution_grants.sql` | Cho Worker đọc riêng hai cột `version_id` và `language` để xác nhận profile của version đã ghim. |
| `tests/auth/test_judging_engine.py` | Kiểm tra checker, verdict, trạng thái, fail-fast, recovery nhiều case, cleanup và privacy. |

Worker đọc profile, checker, CPU limit và memory limit từ problem version của queue record. Tất cả truy vấn catalog chọn cột tường minh. Khi catalog publish một version mới, job đã enqueue vẫn sử dụng dữ liệu phiên bản cũ. Login Worker chỉ dùng các quyền đọc catalog được cấp và không đọc starter hoặc reference source. Chạy lại `execution_grants.sql` bằng chủ schema sau `practice_grants.sql` để bổ sung quyền cột, không cần migration mới.

- **Run** đọc và chạy mọi public case theo position. Verdict chung là verdict lỗi đầu tiên theo thứ tự, hoặc AC khi tất cả case đạt. Worker vẫn chạy các public case tiếp theo khi gặp lỗi bài làm, kể cả WA, CE, RE hoặc TLE. Lỗi hạ tầng đưa execution về failed. Projection 6a04 chỉ mở chi tiết case của execution completed.
- **Submit** chạy public trước, sau đó hidden. Mỗi nhóm sắp theo position. Checkpoint được lưu trước khi chạy case tiếp theo. Submit dừng ở verdict khác AC đầu tiên, kể cả khi đang phục hồi checkpoint.
- **Recovery** bỏ qua case đã hoàn thành, tiếp tục poll token đã lưu và bắt đầu intent mới cho case tiếp theo. Nếu POST chưa được xác nhận, không gửi lại. Fencing, deadline, quarantine và retry cleanup dùng hợp đồng 6.5.2–6.5.3. Hạ tầng giữ deadline 3 phút cho toàn execution.
- **Input** luôn là stdin của case trong version đã ghim. MVP không nhận custom stdin hay chọn subset.

## Checker, verdict và privacy

Checker `tokens` dùng `bytes.split()`, bỏ khác biệt về whitespace ASCII giữa các token. Checker `exact` so từng byte với expected output UTF-8, bao gồm newline cuối và CRLF. Output trống là hợp lệ khi kỳ vọng cũng trống hoặc chỉ gồm whitespace với checker `tokens`. Chuẩn hóa hiển thị chỉ áp dụng sau khi chấm. Public stdout bỏ ký tự điều khiển, thay byte UTF-8 lỗi và giới hạn ở 64 KiB.

Judge0 status 3 được chấm lại tại worker để quyết định AC hoặc WA. Status 4 là WA, 5 là TLE, 6 là CE, 13 là INTERNAL_ERROR. Các runtime error và exec format error là RE nếu thiếu bằng chứng resource limit độc lập. NZEC mặc định là RE, kể cả khi số đo memory chạm giới hạn. Engine hỗ trợ MLE, OLE và RESOURCE_LIMIT khi có bằng chứng do adapter tin cậy tạo ra. Adapter CE hiện chỉ chứng minh OLE khi stdout thực nhận vượt 64 KiB. SIGXFSZ và lượng memory báo cáo đơn lẻ không chứng minh output overflow hoặc OOM. Các nhánh MLE và RESOURCE_LIMIT đã kiểm thử bằng bằng chứng có kiểu trong test, chưa có nguồn bằng chứng tương ứng từ bản Judge0 ghim. [Judge0 CE status và giới hạn](https://ce.judge0.com/docs)

Hidden stdout chỉ được so sánh trong bộ nhớ. Request poll hidden không hỏi time hoặc memory và bỏ qua metrics do provider trả thêm. Expected output không gửi sang Judge0. Worker lưu verdict case hidden trong checkpoint riêng. Projection và history chỉ nhận verdict tổng hợp và các metrics tổng hợp từ public case. Không lấy raw diagnostics, input, output, vị trí hidden case hoặc token từ bất kỳ projection nào. Ranh giới dữ liệu cho Tutor tiếp tục dùng kết quả đã lọc.

## Kiểm thử

Dùng Python 3.13 và PostgreSQL 16.16 loopback riêng. Các test live tạo catalog tổng hợp với hai public và hai hidden case, dùng worker login thật và tunnel SSH host-only của VM. Golden bundle chỉ dùng trong regression local. Không gửi private Golden data sang Judge0.

| Lệnh từ root worktree | Kết quả |
| --- | --- |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth/test_judging_engine.py -k 'not live'` | 33 passed, 2 live deselected |
| `python -m pytest -q --tb=short -p no:cacheprovider tests/auth/test_execution_worker.py tests/auth/test_judging_engine.py -k live` | 5 passed, 39 deselected, 40,68 giây |
| Suite backend đầy đủ với test profile bên dưới | 707 passed, 0 failed, 0 skipped, 5 ca live chạy riêng trong 148,18 giây. Cảnh báo có sẵn từ fitz và pathlib. |

Lượt đầu đọc cấu hình Auth từ dotenv của worktree và lỗi ở ca khởi động lại Study Session. Ca đó đạt khi tắt dotenv trong tiến trình test, rồi toàn suite được chạy lại với cùng cấu hình. Không sửa dotenv hoặc test Study Session. Các test Auth vẫn kết nối cụm riêng qua `AUTH_TEST_POSTGRES_URL`.

```powershell
$env:ENV = 'test'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$entry = "import pytest,sys; from app.core.config import Settings; from app.auth.config import AuthSettings; Settings.model_config['env_file']=None; AuthSettings.model_config['env_file']=None; sys.exit(pytest.main(sys.argv[1:]))"
python -c $entry -q --tb=short -p no:cacheprovider tests -k 'not live_worker and not live_judging'
```

Judge0 thật xác nhận AC cho Run Python và Submit C++17, WA tại hidden case và fail-fast, CE, NZEC thành RE, TLE và recovery nhiều case. Ca recovery chuyển lease sau khi đã hoàn tất một case và lưu token của case kế tiếp, rồi kiểm tra mỗi stdin chỉ được POST đúng một lần. Các test mock xác nhận public case chạy hết khi có verdict lỗi bài làm, giữ quarantine khi POST thứ hai timeout, loại dữ liệu hidden khỏi projection và logs, giữ đúng memory/CPU của version đã ghim và chỉ giải phóng slot sau xác nhận cleanup.

Probe độc lập xác nhận egress sandbox bị chặn, memory ceiling 262144 KiB, DELETE với credential thực thi trả 403 và credential cleanup xóa được fixture rồi xác nhận 404. Judge0 còn 0 submission tổng hợp trước teardown. Sau khi dừng runner bằng console, bốn container thử còn tồn tại nên đã dừng và gỡ đúng các container đó cùng mạng Compose thử. SSH quản trị và Docker hoạt động trên NAT đã khôi phục. Tunnel, khóa và listener thử đã đóng. Cụm PostgreSQL kiểm thử đã dừng.

## Giới hạn còn lại

- Bản CE ghim không xuất bằng chứng OOM đáng tin cậy cho từng submission. Các verdict MLE và RESOURCE_LIMIT vẫn cần nguồn bằng chứng tương ứng trước khi dùng trên bản chạy thật. Giữ RE cho NZEC thiếu bằng chứng. Python 3.8.1 vẫn EOL.
- Mỗi testcase dùng một submission Judge0. C++ có thể biên dịch lại theo case. Deadline 3 phút áp dụng toàn job và chưa có benchmark cho bộ Golden trên VM. Golden data riêng không thuộc đợt qualification này.
- Khi worker không lấy được token từ POST, operator tiếp tục dùng quy trình đối soát của 6.5.3. Trạng thái failed do hạ tầng hiện không xuất public case đang dở qua projection 6a04.
- HTTP Execution APIs thuộc State 6.5.5. Giữ các thay đổi local để review.
