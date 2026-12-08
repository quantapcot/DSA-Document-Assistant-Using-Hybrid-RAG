# Báo cáo tích hợp Frontend Authentication State 6.1

## Phạm vi bàn giao

Nhánh `feat/state-6-authentication` bắt đầu từ `212d22c`. Lịch sử Docker PR #23 và Authentication được giữ. React 19/Vite hiện có sáu route tài khoản.

| Route | API sử dụng |
| --- | --- |
| `/login` | `login`, `resend-verification` |
| `/register` | `register` |
| `/verify-email` | `verify-email` |
| `/forgot-password` | `forgot-password` |
| `/reset-password` | `reset-password`, `logout` để xoá cookie hiện hành |
| `/account` | `me`, `change-password`, `logout`, `logout-all` |
| AuthProvider | `refresh` khi bootstrap và khi làm mới access token |

Auth API client kiểm tra request và response, xử lý 204 không parse body và hiển thị lỗi tiếng Việt gồm thời gian chờ 429. AuthStore giữ JWT trong bộ nhớ. Web Locks điều phối cookie operations giữa các tab, mỗi tab dùng chung refresh promise và BroadcastChannel chỉ truyền tên sự kiện. Auth routes nằm trong AppShell và có thể mở khi Study Session đã xóa hoặc không khởi tạo được. Khách vẫn có quyền dùng tính năng học tập hiện có.

## Backend và Docker

- Mật khẩu mới yêu cầu 15–128 ký tự ở cả hai tầng. Login và verify tiếp tục dùng được mật khẩu cũ. Kiểm thử biên bao gồm 14, 15, 128 và 129 ký tự.
- Migration `6a02` thêm bảng outbox. Challenge và job Fernet được commit cùng transaction. Worker độc lập claim bằng `SKIP LOCKED`, dùng lease 5 phút và gửi sau khi đóng transaction. Tối đa 5 lần xử lý, với backoff khi lỗi SMTP. Job hết hạn hoặc mất challenge chuyển dead. Một lần ngắt giữa SMTP acknowledgement và DB commit có thể tạo bản gửi trùng.
- Compose chính thêm `auth-email-worker` và giữ healthcheck, cache Hugging Face, Qdrant và startup flow từ PR #23. Smoke dev dùng PostgreSQL/Mailpit. CLI `outbox-status` cho số đếm theo trạng thái và tuổi job chờ. `prune` dọn bản ghi terminal cũ.

## Sáu lỗi Vitest trước khi sửa

`npm test` trên revision ban đầu tái hiện 20 PASS và 6 FAIL. Các assertion hành vi API, Study Session và evidence tiếp tục chạy.

| Test | Nguyên nhân và sửa |
| --- | --- |
| Chat hủy chờ | Assert dùng cụm “phía Backend”. Cập nhật theo thông báo “phía máy chủ”, giữ kiểm tra tác vụ có thể tiếp tục. |
| Documents upload | Nút đổi từ “Nạp vào hệ thống” sang “Tải lên”. Selector dùng nhãn mới, kiểm tra kết quả upload và xóa giữ nguyên. |
| Documents HTTP 202 | Thông báo dọn nền dùng “Máy chủ”. Assertion vẫn kiểm tra HTTP 202 và việc tiếp tục dọn. |
| Quiz không có câu hỏi | Tiêu đề mới bỏ số `0/5`. Kiểm tra tiêu đề mới, số câu đặt là 5 và không có lựa chọn đáp án nào. |
| Study Topics lọc | Nút đổi thành “Lọc”. Assertion payload `topic_filter`, phân nhóm và evidence giữ nguyên. |
| Study Topics mở Roadmap | Tên tab bỏ hậu tố `(Legacy Roadmap)`. Selector dùng nhãn tiếng Việt và vẫn kiểm tra các bước ôn tập. |

Playwright mock còn có kỳ vọng badge cũ “Mock API sẵn sàng” trên cả ba viewport. Cập nhật thành “Chế độ thử nghiệm” và giữ kiểm tra phiên, điều hướng, theme và độ rộng trang.

## Kết quả kiểm thử

| Lệnh / môi trường | Kết quả |
| --- | --- |
| `python -m pytest -q -rs tests` trên PostgreSQL 16.16 và SMTP capture thật | PASS, 619 bài gồm 585 bài State 1–5 và 34 bài Auth. |
| Compose chính và Compose development | PASS, `docker compose config --quiet`. |
| `python tests/auth/docker_smoke.py` | PASS, worker độc lập gửi email qua Mailpit và Auth smoke qua HTTP. |
| `python tests/auth/docker_smoke.py --full-backend --with-frontend` | PASS, backend và hai database sẵn sàng, model MiniLM và BGE warmup thật trên CPU. Playwright Auth thật 2 PASS gồm đăng ký, gửi lại email (HTTP 202), xác minh, đăng nhập, profile, reload hai tab, đổi mật khẩu, forgot/reset, logout mọi thiết bị, Study Session và mất kết nối ở trình duyệt mobile. |
| `npm run test:e2e -- --workers=2` | PASS, 15 bài Playwright MSW trên desktop, tablet và mobile. |
| `npm run lint`, `npm run build`, `npm test` | PASS, TypeScript app và tooling, Vite build và 41 bài Vitest gồm toàn bộ 26 bài cũ cùng 15 bài Auth. Vite báo cảnh báo kích thước bundle JavaScript. |
| SMTP production và HTTPS trên domain triển khai | BLOCKED, chưa có môi trường để xác nhận TLS, inbox production và chính sách cookie trên domain thật. |

Frontend test chạy trong Node/Playwright Docker với mã nguồn mount chỉ đọc. Python dùng môi trường kiểm thử có sẵn của repository. Dữ liệu email thử nghiệm chỉ đi vào Mailpit/SMTP capture.

Lần mở rộng Playwright phát hiện thao tác gửi lại chưa nhận được 202. Nút gửi lại được tách khỏi submit đăng nhập. Lần chạy sau đợi route đăng nhập sẵn sàng và xác nhận trực tiếp 202 từ endpoint.

Tài liệu phục vụ triển khai và vận hành nằm trong [API contract](../STATE_6_1_AUTH_API_CONTRACT.md), [setup](../STATE_6_1_AUTH_SETUP.md) và [hướng dẫn Frontend](../STATE_6_1_FRONTEND_AUTH_INTEGRATION.md).
