# Hướng dẫn cài đặt và chạy hệ thống

Tài liệu này mô tả cách cài đặt và chạy toàn bộ hệ thống **DSA Document Assistant Using Hybrid RAG (MVP V2)** trên máy local hoặc qua Docker Compose.

## Yêu cầu môi trường

- **Python 3.11.x** (để dùng chuẩn `asyncio.timeout`, `pydantic v2`, `torch`, `sentence-transformers`).
- **Groq API Key** (đặt trong `backend/.env` — tuyệt đối **không** điền vào `backend/.env.example` hoặc đưa lên Git).
- **Docker & Docker Compose** (nếu chạy trọn bộ 3 containers: Qdrant, Backend, Frontend).

## Cách 1: Chạy trực tiếp trên máy local (PowerShell)

Từ thư mục gốc của repository:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

Mở `backend/.env` và điền khóa thật cho `GROQ_API_KEY=...` (mặc định dùng `GROQ_BASE_URL=https://api.groq.com/openai/v1` và `GROQ_MODEL=openai/gpt-oss-120b`).

Chạy **2 terminal riêng** tại thư mục gốc:

1. **Terminal 1 — Backend (FastAPI + Qdrant local + Hybrid Retrieval):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
2. **Terminal 2 — Frontend (Streamlit):**
```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

Hoặc dùng VS Code Tasks đã cấu hình sẵn tại `.vscode/tasks.json` (*Run Both (Backend + Frontend)*).

- Giao diện người dùng: `http://127.0.0.1:8501`
- Tài liệu OpenAPI (Swagger): `http://127.0.0.1:8000/docs`
- Kiểm tra sức khỏe hệ thống: `http://127.0.0.1:8000/health` và `/ready`

## Cách 2: Chạy bằng Docker Compose (3 containers)

`docker-compose.yml` khởi chạy đồng thời 3 dịch vụ:
1. `qdrant` (`qdrant/qdrant:v1.9.2`, cổng `6333` / `6334` bind `127.0.0.1`, volume `qdrant_data`)
2. `backend` (`./backend/Dockerfile`, chạy 1 worker Uvicorn kết nối `QDRANT_MODE=server`, `QDRANT_URL=http://qdrant:6333`, nạp `configs/retrieval.mvp.yaml`, mount `./data/runtime:/app/data/runtime`)
3. `frontend` (`./frontend/Dockerfile`, cổng `8501`, kết nối `BACKEND_URL=http://backend:8000`)

Đảm bảo đã có `backend/.env` chứa `GROQ_API_KEY`, sau đó chạy từ thư mục gốc:

```powershell
docker compose up --build
```

Dừng hệ thống:
```powershell
docker compose down      # giữ lại volume qdrant_data
docker compose down -v   # xóa cả volume dữ liệu Qdrant
```

> [!NOTE]
> `backend/Dockerfile` cài đặt PyTorch bản CPU-only để giảm dung lượng image. Khi chạy Docker lần đầu, backend cần thời gian tải weights của `paraphrase-multilingual-MiniLM-L12-v2` và `BAAI/bge-reranker-v2-m3` (`start_period: 180s`).

## Chạy kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pip install pytest -r evaluation/requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

- Toàn bộ `tests/unit/` và `tests/integration/` dùng provider/client giả lập nên chạy offline không cần `GROQ_API_KEY`.
- Để kiểm tra kết nối Groq thật trên Chat, Quiz và Roadmap:
```powershell
.\.venv\Scripts\python.exe tests/smoke_groq.py
```
(Script trả mã thoát `77` nếu thiếu `GROQ_API_KEY`.)
