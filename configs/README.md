# Cấu hình thuật toán và thí nghiệm

## Các file hiện có

- `retrieval.mvp.yaml`: **Cấu hình đang được Backend nạp mặc định** qua `load_retrieval_config()` trong `backend/app/main.py` (có thể chỉ định file khác qua biến môi trường `RETRIEVAL_CONFIG_PATH`, và override `QDRANT_MODE` / `QDRANT_URL` khi chạy Docker). Sử dụng `paraphrase-multilingual-MiniLM-L12-v2`, `BAAI/bge-reranker-v2-m3`, `candidate_top_k: 10`, `final_top_k: 5`, `rrf_k: 60`, `reranker_batch_size: 4`, `bm25_cache_ttl: 300`.
- `retrieval.example.yaml`: Cấu hình mẫu chạy CPU-only (không bật reranker) dùng để tham khảo hoặc test nhẹ.
- `generation.example.yaml`: File YAML **mẫu tham khảo** cho thông số sinh nội dung. Trong bản chạy thật hiện tại, cấu hình Groq LLM, timeout và ngân sách token của Generation được đọc từ biến môi trường qua `backend/app/core/config.py`.

Không lưu API key hoặc secret trong các file YAML tại đây.
