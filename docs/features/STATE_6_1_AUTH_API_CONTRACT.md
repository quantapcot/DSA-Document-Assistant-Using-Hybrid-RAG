# API Contract – State 6.1 Account Authentication

Base path `/api/auth`. Body dùng JSON với `Content-Type: application/json`. OpenAPI được phục vụ tại `/openapi.json`, giao diện Swagger tại `/docs`. Các phản hồi Auth có `Cache-Control: no-store`.

## Credentials

| Credential | Cách gửi | Chính sách |
| --- | --- | --- |
| Account access JWT | `Authorization: Bearer <access_token>` | TTL tối đa 900 giây. API đối chiếu session, trạng thái account và role từ PostgreSQL. |
| Account refresh | Cookie `dsa_refresh`, trình duyệt tự gửi qua `credentials: "include"` | Opaque, host-only, HttpOnly, Path `/api/auth`, Secure trong production. Phiên hết hạn sau tối đa 7 ngày kể từ login. Refresh xoay cookie trong cùng phiên. |
| Header chống CSRF | `X-CSRF-Protection: 1` và `Origin` của frontend được allowlist | Bắt buộc cho login, refresh, logout, logout-all và change-password. Browser tự đặt `Origin`. |
| Anonymous Study Session | `X-Study-Session-Token: <study-token>` hoặc Bearer legacy trên API học | Lease độc lập, tạo bằng `POST /api/sessions`. Account JWT có thể đi kèm header Study riêng. Hai Study tokens khác nhau trong cùng request bị từ chối. |

Đăng ký, đổi và đặt lại mật khẩu yêu cầu 15–128 ký tự Unicode. Chính sách này không yêu cầu chữ hoa, chữ số hay ký tự đặc biệt. Login, xác minh và nhập mật khẩu hiện tại tiếp tục chấp nhận mật khẩu đã tồn tại. Địa chỉ email được trim, chuẩn hóa Unicode domain sang ASCII bằng IDNA, lowercase và so unique theo giá trị đã chuẩn hóa. Local-part dùng ASCII. Trường ngoài schema bị từ chối.

## Endpoints và ví dụ

Token trong ví dụ là giá trị minh họa. Access token và profile mẫu nằm ngay dưới bảng. 204 có body rỗng.

| Endpoint | Xác thực | Ví dụ JSON request | Thành công | Lỗi riêng |
| --- | --- | --- | --- | --- |
| POST `/register` | Public | `{"email":"student@example.com","password":"correct horse battery staple"}` | 202, thông báo tiếp nhận | 429 `rate_limited` |
| POST `/verify-email` | Token email + password account | `{"token":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","password":"correct horse battery staple"}` | 204 | 400 `invalid_email_token`, 429 `rate_limited` |
| POST `/resend-verification` | Public | `{"email":"student@example.com"}` | 202, thông báo tiếp nhận | 429 `rate_limited` |
| POST `/login` | Email/password + CSRF | `{"email":"student@example.com","password":"correct horse battery staple"}` | 200, token/profile + Set-Cookie | 401 `invalid_credentials`, 403 `csrf_failed`, 429 `rate_limited` |
| POST `/refresh` | Refresh cookie + CSRF | Body rỗng | 200, token/profile + cookie mới | 401 `invalid_refresh_token` và xóa cookie, 403 `csrf_failed`, 429 `rate_limited` |
| POST `/logout` | CSRF, cookie nếu có | Body rỗng | 204 và xóa cookie, kể cả khi không còn phiên | 403 `csrf_failed` |
| POST `/logout-all` | Account JWT + CSRF | Body rỗng | 204, thu hồi toàn bộ session và xóa cookie | 401 `invalid_access_token`, 403 `csrf_failed` hoặc `forbidden` |
| GET `/me` | Account JWT | Body rỗng | 200, profile account | 401 `invalid_access_token`, 403 `forbidden` |
| POST `/forgot-password` | Public | `{"email":"student@example.com"}` | 202, thông báo tiếp nhận | 429 `rate_limited` |
| POST `/reset-password` | Token email | `{"token":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","new_password":"new saltwater horse battery"}` | 204, thu hồi toàn bộ session | 400 `invalid_email_token`, 429 `rate_limited` |
| POST `/change-password` | Account JWT + CSRF + password hiện tại | `{"current_password":"correct horse battery staple","new_password":"new saltwater horse battery"}` | 204, thu hồi toàn bộ session và xóa cookie | 400 `invalid_current_password`, 401 `invalid_access_token`, 403 `csrf_failed` hoặc `forbidden`, 429 `rate_limited` |

Các API nhận JSON có thể trả 413 `request_too_large` (giới hạn 8192 byte) hoặc 422 `invalid_input`. Mọi endpoint có thể trả 503 `auth_unavailable`. Với 429, dùng `Retry-After` tính bằng giây để điều khiển thời điểm thử lại.

### Phản hồi 202

Giống nhau cho register, resend và forgot, kể cả khi account trùng, vắng mặt hoặc không đủ điều kiện.

Khi có email đủ điều kiện, API ghi challenge và job đã mã hóa trong cùng transaction. HTTP 202 xác nhận đã xử lý yêu cầu ở API. Worker độc lập gửi SMTP sau khi transaction commit.

```json
{"message":"If the request can be processed, you will receive an email."}
```

### Phản hồi 200 cho login và refresh

```json
{
  "access_token": "<account-access-jwt>",
  "token_type": "Bearer",
  "expires_in": 900,
  "user": {
    "id": "11c23af9-00d1-4b95-8b61-a66128754ced",
    "email": "student@example.com",
    "role": "user",
    "status": "active",
    "verified_at": "2026-12-07T03:00:00Z",
    "created_at": "2026-12-07T02:55:00Z",
    "updated_at": "2026-12-07T03:00:00Z"
  }
}
```

`GET /me` trả chính object `user` ở trên. Hai role là `user` và `admin`. Trạng thái DB có `pending`, `active` và `locked`. Account đã xác thực có trạng thái `active`. Gần hết hạn phiên, `expires_in` có thể nhỏ hơn 900 giây.

### Phản hồi lỗi

```json
{"detail":{"code":"invalid_access_token","message":"A valid account access token is required."}}
```

## Vòng đời

- Verify email có TTL 24 giờ. Reset có TTL 30 phút. Khi một yêu cầu thành công, toàn bộ token còn lại cùng loại cho account đó hết hiệu lực. Verify yêu cầu đúng password để hạn chế kích hoạt account do người khác đăng ký trước bằng email của nạn nhân. Người sở hữu inbox có thể đặt lại password ở trạng thái pending rồi xác minh email.
- Refresh replay trả lỗi chung `invalid_refresh_token` và thu hồi cả phiên đã xuất token đó. Các session đăng nhập độc lập của cùng account vẫn hoạt động. Logout-all, reset, đổi password và khoá account thu hồi mọi phiên.
- Giới hạn mặc định theo cửa sổ 15 phút, dùng chung qua PostgreSQL. Register 30 mỗi IP và 5 mỗi email. Login 60 mỗi IP và 10 mỗi email. Resend và forgot mỗi API 30 mỗi IP và 3 mỗi email. Verify, reset và change mỗi API 30 mỗi IP. Refresh 240 mỗi IP. Kết quả đăng nhập sai vẫn được tính.
