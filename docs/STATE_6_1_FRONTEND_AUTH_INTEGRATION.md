# Hướng dẫn tích hợp Authentication cho React/Vite

State 6.1 thêm Account API vào FastAPI hiện tại. Cấu hình `VITE_API_BASE_URL` theo API origin và thêm origin của React vào `AUTH_CORS_ORIGINS` ở Backend. Thiết lập `AUTH_APP_URL` trùng với frontend origin để email mở đúng màn hình. Máy chủ phục vụ React cần trả SPA entrypoint khi truy cập trực tiếp `/verify-email` và `/reset-password`.

## Tích hợp Auth client

Tạo Auth client riêng với `DsaApiClient` hiện tại để lỗi Account 401 chỉ ảnh hưởng trạng thái account. Giữ JWT trong bộ nhớ của Auth context/store. Browser quản lý refresh cookie theo Path `/api/auth`.

```ts
const apiBase = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const cookieOperations = new Set(["login", "refresh", "logout", "logout-all", "change-password"]);

async function authRequest(
  operation: string,
  options: { method: "GET" | "POST"; body?: unknown; accessToken?: string },
) {
  const usesCookie = cookieOperations.has(operation);
  const headers = new Headers();
  if (usesCookie) headers.set("X-CSRF-Protection", "1");
  if (options.accessToken) headers.set("Authorization", `Bearer ${options.accessToken}`);
  if (options.body !== undefined) headers.set("Content-Type", "application/json");

  const response = await fetch(`${apiBase.replace(/\/+$/, "")}/api/auth/${operation}`, {
    method: options.method,
    headers,
    credentials: usesCookie ? "include" : "omit",
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (response.status === 204) return { response, data: undefined };
  const data = await response.json();
  return { response, data };
}
```

Trên localhost, dùng cùng hostname (`127.0.0.1` hoặc `localhost`) cho React và API để cookies SameSite hoạt động. Production nên dùng HTTPS và cùng site, chẳng hạn `app.example.com` và `api.example.com`. Nếu triển khai khác site, cần `SameSite=None` cùng Secure và xác minh chính sách third-party cookies của trình duyệt mục tiêu.

## Luồng giao diện

| Luồng | Hành vi frontend |
| --- | --- |
| Đăng ký/resend | Gọi register/resend rồi báo người dùng kiểm tra inbox theo phản hồi 202 chung. |
| Xác minh | Tạo route `/verify-email`. Đọc token từ hash, đưa vào bộ nhớ, xoá hash khỏi thanh địa chỉ rồi yêu cầu password đăng ký. Gọi verify-email khi người dùng xác nhận. |
| Login | Gọi login với CSRF header và credentials như ví dụ. Lưu JWT/profile trả về trong bộ nhớ. Với 401 dùng thông báo chung và cung cấp luồng resend/recovery riêng. |
| Khôi phục sau reload | Gọi refresh một lần để đổi cookie và lấy lại JWT. Nếu refresh trả 401, chuyển sang anonymous account state. |
| Refresh đang chạy | Chia sẻ một promise cho bootstrap, timer và các request gặp 401. Điều phối giữa các tab cùng origin nếu người dùng có nhiều tab. Rotate song song với cùng cookie là replay và thu hồi session. Nếu mất phản hồi refresh, yêu cầu đăng nhập lại khi không xác định được cookie hiện hành. |
| Logout | Gọi logout để thu hồi phiên có cookie. Logout-all gửi thêm Account JWT để thu hồi phiên của account trên mọi thiết bị. Xoá JWT/profile khi đăng xuất. |
| Forgot/reset | Gọi forgot-password và hiển thị thông báo chung khi nhận 202. Tạo route `/reset-password`, lấy token từ hash, xóa khỏi URL rồi gửi với password mới. Reset thành công yêu cầu đăng nhập lại. |
| Change password | Gửi access JWT, CSRF header và cả hai password. Sau 204, xoá account state và yêu cầu đăng nhập lại. |

Ví dụ đọc token email trong route `/verify-email` hoặc `/reset-password`.

```ts
const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
```

Giữ token email trong state của form và loại bỏ sau khi xử lý. Loại bỏ credentials khỏi telemetry, analytics, lỗi phía khách và cache. Kiểm tra `detail.code` để hiển thị lỗi và dùng `Retry-After` cho phản hồi 429.

## Giữ contract API học tập

- `SessionContext.tsx` và `DsaApiClient` có thể tiếp tục dùng Study Bearer cũ cho danh sách/xóa tài liệu, upload, chat, quiz, study topics, roadmap và xóa phiên học. Khi cần gửi Account JWT và Study token trong cùng request, dùng `X-Study-Session-Token` cho token học và `Authorization` cho JWT account.
- Dùng Study `workspace_id` do `POST /api/sessions` cấp làm định danh trong UI. Backend lấy quyền truy cập từ Study token.
- Login/logout account và xóa Study Session là các thao tác độc lập. Permanent workspace, lịch sử, tiến độ và giao diện admin thuộc phạm vi bàn giao sau.

Chi tiết request, response và mã lỗi nằm trong [API contract](STATE_6_1_AUTH_API_CONTRACT.md).
