# Báo cáo chuyển đổi Qdrant local lên 1.20.3

## Cấu hình và bảo toàn dữ liệu

| Hạng mục | Trước | Sau |
| --- | --- | --- |
| Qdrant | Volume 1.9.2. Container 1.20.3 đã thoát với mã 101 khi đọc segment cũ có kiểu lưu trữ `on_disk`. | `qdrant/qdrant:v1.20.3` healthy trên volume mới. |
| Volume | `dsa-document-assistant-using-hybrid-rag_qdrant_data` | `dsa-document-assistant-using-hybrid-rag_qdrant_data_v1203` |
| Backend | `QDRANT_MODE=server`, `QDRANT_URL=http://qdrant:6333`, `configs/retrieval.mvp.yaml` | Giữ cấu hình kết nối, collection và Retrieval. |

Volume gốc và `dsa_qdrant_backup_20261208_230620` vẫn khớp checksum toàn bộ tệp với lần chuyển đổi. Đã thử đọc bản sao RAM của backup bằng image 1.9.2 và đếm chính xác **822 points**, đều thuộc `study-sessions`. Hai volume và image 1.9.2 vẫn được giữ. Lần thử này xác nhận có thể đọc dữ liệu lưu trữ bằng 1.9.2. Chưa có cơ chế khôi phục Study Session vào stack 1.20.3 và chưa nhập bất kỳ point nào trong số 822 points cũ. Volume mới hiện có **0 points `study-sessions`**. [Hướng dẫn nâng cấp Qdrant](https://qdrant.tech/documentation/upgrades/).

## Số tệp, document ID và chunks

`pipeline_report.json` đếm **54 tệp nguồn**. Đọc trực tiếp `chunks_all.jsonl` xác nhận **5.941 `chunk_id` duy nhất**, **54 `filename` duy nhất** và **41 `document_id` duy nhất**. Số chunks theo từng tên tệp khớp báo cáo pipeline cho cả 54 tệp. Pipeline tạo `document_id` từ tên tệp bỏ phần mở rộng, chuyển chữ thường và thay dấu cách bằng dấu gạch dưới. Vì vậy, 13 cặp PDF/DOCX cùng tên gốc dùng chung ID. Con số 41 trong báo cáo trước là số ID duy nhất. Cả 54 tệp đều có chunks trong index. [Báo cáo pipeline](../../data/corpus/dataset_clean/pipeline_report.json) · [Cách tạo document ID](../../backend/app/document_processing/metadata.py#L17).

## Reindex và kiểm thử

- Dùng `build_index()` hiện có với `data/corpus/dataset_clean/chunks_all.jsonl` ở chế độ chỉ đọc. Collection `dsa_chunks_v1`, scope `benchmark-v1` / `research`. Model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` tạo vector `dense`, 384 chiều, cosine.
- **PASS trong lần migration:** Index **5.941 chunks từ 54 tệp nguồn**, 0 lỗi. Đã đọc lại toàn bộ points và đối chiếu payload, metadata với JSONL chuẩn, đồng thời kiểm tra kích thước và giá trị vector.
- **PASS:** Qdrant `/readyz` và Backend [qua Nginx](http://localhost:8080/ready) trả HTTP 200. Hai model warmup thành công. Truy vấn `hybrid_rerank` và `hybrid_rrf` trả kết quả thực từ corpus chuẩn. Workspace khác trả rỗng và phiên khách bị từ chối khi yêu cầu truy cập scope benchmark.
- **PASS:** Chat trả kết quả extractive với ba trích dẫn. Quiz và Roadmap trả HTTP 200 và mã `not_configured` đúng hợp đồng khi thiếu cấu hình gọi Groq. 35 bài regression Retrieval, Chat, Quiz, Roadmap và Study Session pass với môi trường test cô lập.
- **PASS khi bàn giao cấu hình:** `docker compose config --quiet` chạy với override trong repo. Cấu hình sau khi hợp nhất trùng override local trước đây và khớp runtime, Auth, Mailpit của các service đang chạy. Cả Qdrant `/readyz` và Backend `/ready` trả HTTP 200. Container Qdrant gắn volume `_qdrant_data_v1203`. Exact count toàn collection và scope `benchmark-v1` / `research` đều là **5.941**. Kiểm tra chỉ đọc, giữ nguyên index hiện có.
- **BLOCKED:** Sinh nội dung Groq thật cho Chat, Quiz và Roadmap. Cấu hình local thiếu `GROQ_TOKENS_PER_MINUTE` dương và giữ nguyên cơ chế chặn gọi provider khi chưa có hạn mức.

## Vận hành với Compose override

Đặt `DSA_BACKEND_ENV=docker-local` và `AUTH_POSTGRES_PASSWORD` trong `.env` ở thư mục gốc. Đặt DSN PostgreSQL và các khóa Auth trong `.env` hoặc `backend/.env` theo hướng dẫn local. `docker-compose.yml` chọn Qdrant 1.20.3 và volume `qdrant_data_v1203`. Override trong Git đặt origin theo `WEB_PORT`, SMTP Mailpit và `SESSION_RUNTIME_DIR=/app/data/runtime/qdrant-v1203`, tương ứng `data/runtime/qdrant-v1203` trên host. Registry SQLite và tệp phiên cũ nằm ở runtime trước đó. [Cấu hình `.env`](../STATE_6_LOCAL_DOCKER_GUIDE.md#cấu-hình).

```powershell
docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml up -d --build --wait --wait-timeout 360
```

Trên máy đã migrate, giữ nguyên tên Compose project để dùng lại volume có 5.941 points. Trên máy mới, Compose tạo volume rỗng. Để có corpus chuẩn, dùng `build_index()` với JSONL ở trên và cấu hình kết nối `server` của Backend. [Tham chiếu indexing](../../backend/app/retrieval/README.md#indexing-api-reference).
