# Authentication trên React/Vite

React chạy với `VITE_USE_MOCK_API=false`. Bản Docker dùng URL tương đối qua Nginx và cùng origin. Vite development có thể dùng `VITE_API_BASE_URL` trỏ tới FastAPI local. Đặt origin React trong `AUTH_CORS_ORIGINS` và `AUTH_APP_URL`. Khi dùng Vite trực tiếp với cookie SameSite, dùng cùng hostname `127.0.0.1` hoặc `localhost` ở cả hai origin. [Cấu hình Docker local](STATE_6_LOCAL_DOCKER_GUIDE.md).

| Route | Hành vi |
| --- | --- |
| `/login` | Đăng nhập và gửi lại email xác minh. Sau login mở tài khoản. |
| `/register` | Đăng ký bằng email và mật khẩu 15–128 ký tự. Hiển thị thông báo 202 chung. |
| `/verify-email` | Đọc challenge từ URL fragment, xóa fragment và xác minh bằng mật khẩu hiện tại. |
| `/forgot-password` | Gửi yêu cầu khôi phục và hiển thị thông báo 202 chung. |
| `/reset-password` | Đọc và xóa fragment, đặt mật khẩu mới, yêu cầu đăng nhập lại. |
| `/account` | Hiển thị email, vai trò, trạng thái, đổi mật khẩu và đăng xuất. |

`frontend/web/src/auth/api.ts` tích hợp 11 endpoint và kiểm tra dữ liệu trả về. Các thao tác cookie gửi `credentials: "include"` và `X-CSRF-Protection: 1`. Token refresh do browser quản lý trong cookie HttpOnly. `AuthStore` giữ JWT trong bộ nhớ, hội thoại và workspace tiếp tục do `SessionContext` cùng `StudyWorkspaceStore` quản lý.

- Provider bootstrap bằng refresh. Các trạng thái là loading, authenticated, anonymous và unavailable.
- Một promise refresh được dùng chung trong mỗi tab. Web Locks tuần tự hoá các thao tác cookie giữa các tab cùng origin. BroadcastChannel báo đăng nhập hoặc đăng xuất bằng tên sự kiện. Token và mật khẩu chỉ đi tới API cần chúng.
- Request bảo vệ dùng JWT trong bộ nhớ, refresh trước khi dùng token đã hết hạn hoặc thử lại một lần khi gặp 401. Khi refresh lỗi, Auth state bị xoá. Thế hệ request đổi khi có thao tác logout, nên phản hồi cũ không thể khôi phục account state.
- Account Authentication cần Web Locks trên HTTPS hoặc loopback. Trình duyệt thiếu Web Locks chuyển Auth sang unavailable để tránh xoay refresh song song. Các route học tập vẫn dùng được với vai trò khách.
- Form 202 dùng thông báo trung tính, 204 có body rỗng, các lỗi được ánh xạ sang tiếng Việt và 429 hiển thị thời gian chờ theo `Retry-After`.
- API học tập tiếp tục dùng Study Bearer. Login, logout và đổi mật khẩu giữ nguyên workspace ẩn danh. Trang Auth vẫn mở được khi phiên học chưa tạo hoặc đã xóa.

`npm run test:e2e` mặc định chạy luồng học tập MSW trên desktop, tablet và mobile. `E2E_WEB_URL` chạy suite Auth thật qua gateway đang phục vụ React đã build. `E2E_MAIL_URL` trỏ vào Mailpit. Lệnh tích hợp từ thư mục gốc là `python tests/auth/docker_smoke.py --full-backend --with-frontend`. Lệnh dựng project test riêng gồm Nginx, backend, PostgreSQL, Qdrant, worker email và Mailpit. Khi phát triển, `E2E_BACKEND_URL` vẫn hỗ trợ Vite test proxy.

Chi tiết HTTP và vận hành nằm trong [API contract](STATE_6_1_AUTH_API_CONTRACT.md) và [hướng dẫn setup](STATE_6_1_AUTH_SETUP.md).
