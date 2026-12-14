# State 6 — Kiến trúc React và Docker Compose

```mermaid
flowchart LR
    Browser[Trình duyệt] -->|localhost:8080| Nginx[frontend · Nginx + React]
    Nginx -->|gateway · HTTP 8000| API[backend · FastAPI]
    API -->|PostgreSQL| PG[(postgres · auth_postgres_data)]
    API -->|vectors| Q[(qdrant · qdrant_data_v1203)]
    API --- Cache[(hf_cache)]
    API --- Runtime[(data/runtime)]
    Migration[auth-migrate · Alembic] --> PG
    Migration -. schema sẵn sàng .-> API
    Migration -. schema sẵn sàng .-> Worker[auth-email-worker]
    Worker -->|Outbox| PG
    Worker -->|SMTP| Mailpit[mailpit]
    Browser -->|localhost:8025| Mailpit
    Browser -. localhost:8501 .-> Streamlit[streamlit · legacy]
    Streamlit -. HTTP 8000 nội bộ .-> API
```

| Service | Trách nhiệm |
| --- | --- |
| `frontend` | `node:22-bookworm-slim` cài theo `package-lock.json` rồi build React/Vite với `VITE_USE_MOCK_API=false`. Image chạy chứa Nginx Alpine và `dist` đã build. |
| `backend` | FastAPI phục vụ Auth, Study Session, Chat, Upload, Quiz, Study Topics và Roadmap. `/health` kiểm tra tiến trình. `/ready` kiểm tra Qdrant và kết nối Auth DB. Hai model xử lý nền, đồng bộ tải bằng khóa như PR #23. |
| `postgres`, `auth-migrate` | PostgreSQL giữ Auth và outbox. Alembic chạy sau khi PostgreSQL healthy. Backend và worker đợi migration hoàn tất. |
| `qdrant` | Qdrant 1.20.3 lưu vector. Backend đợi Qdrant healthy. |
| `auth-email-worker`, `mailpit` | Worker gửi email xác minh và khôi phục từ outbox qua SMTP nội bộ. Mailpit cung cấp inbox local để kiểm tra email. |
| `streamlit` | Giao diện fallback từ `frontend/Dockerfile`, chỉ bật qua profile `legacy`. Dùng Study Session Bearer với FastAPI nội bộ. |

## HTTP và trình duyệt

- `/api` và `/api/*`, `/health`, `/ready` được chuyển đến FastAPI qua DNS của Docker. `/nginx-health` kiểm tra Nginx. Nginx giữ HTTP method, URI và query, body, `Origin`, cookie, `Set-Cookie`, `Authorization`, `X-Study-Session-Token` và `X-CSRF-Protection`.
- React Router dùng `index.html` cho các route như `/login`, `/register` và `/account`. Entry dùng `Cache-Control: no-cache`. Các file có hash dưới `/assets/` dùng cache immutable một năm. Asset thiếu trả 404.
- API dùng `Cache-Control: no-store`. Nginx tắt request và response buffering. Thời gian đọc upstream 910 giây bao phủ mức tối đa 900 giây của API học tập. Backend hiện trả JSON cho các API học tập. Smoke riêng kiểm chứng gateway chuyển SSE ngay khi upstream phát sự kiện. [Nginx proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).
- FastAPI giữ giới hạn 15 MiB cho một PDF/DOCX. Nginx đặt giới hạn 16 MiB riêng cho request multipart sang `/api/upload`, gồm phần metadata và framing. Các route còn lại dùng giới hạn mặc định của Nginx.
- React và FastAPI dùng chung origin qua Nginx. Cookie refresh giữ `HttpOnly` và `Path=/api/auth`, dùng `SameSite=Lax` trong cấu hình mẫu. Backend vẫn bắt buộc origin chính xác và header CSRF cho các thao tác với cookie. Access token và Study Session token giữ các quy tắc riêng hiện có.

## Mạng và dữ liệu

- `frontend` và `backend` chia sẻ bridge `gateway`. Nginx thay `X-Forwarded-For` bằng IP socket và đặt lại `X-Forwarded-Proto`. Uvicorn chỉ tin địa chỉ Docker tĩnh của Nginx (`WEB_PROXY_IP`). Pool cấp phát động chừa địa chỉ này. Docker Desktop có thể hiện IP trung gian của host bridge cho lưu lượng local.
- Mạng mặc định nối FastAPI, worker, PostgreSQL, Qdrant và Mailpit. PostgreSQL, Qdrant, backend và SMTP trong Compose chính giao tiếp nội bộ. Cổng HTTP Nginx, inbox Mailpit và cổng Streamlit tùy chọn bind `127.0.0.1`.
- `ENV=docker-local` yêu cầu cấu hình Auth đầy đủ, origin loopback và giới hạn SMTP plain vào service `mailpit`. HTTPS, Secure cookie và SMTP có TLS cùng credentials vẫn bắt buộc trong `ENV=production`. Scope Study Session tiếp tục được kiểm tra trong cả hai môi trường.
- Compose giữ `auth_postgres_data`, `hf_cache` và mount `./data/runtime`. Qdrant 1.20.3 dùng volume riêng `qdrant_data_v1203`. Volume `qdrant_data` trước đây được giữ để lưu trữ dữ liệu cũ. Tệp `.env` root và `backend/.env` vẫn là tùy chọn của các service backend. [Hướng dẫn chạy và vận hành](STATE_6_LOCAL_DOCKER_GUIDE.md).
