# Retrieval Configurations (`configs/`)

Các file cấu hình YAML được nạp bởi `backend/app/retrieval/config.py:load_retrieval_config()` theo thứ tự ưu tiên:
1. `RETRIEVAL_CONFIG_PATH` (nếu được đặt trong môi trường — Docker trỏ tới `/app/configs/retrieval.mvp.yaml`).
2. `configs/retrieval.mvp.yaml` — cấu hình chính thức: `intfloat/multilingual-e5-small` (`dsa_chunks_v2_e5`), `BAAI/bge-reranker-v2-m3`, `pre_rrf_top_k=60`, `candidate_top_k=20`, `final_top_k=5`.
3. `configs/retrieval.example.yaml` — mẫu fallback CPU an toàn (không kích hoạt reranker mặc định).
4. `configs/retrieval.legacy-minilm.yaml` — cấu hình đối chứng/rollback lịch sử (`paraphrase-multilingual-MiniLM-L12-v2`, `dsa_chunks_v1`).

**Không lưu secrets trong thư mục này.** Biến môi trường bí mật và runtime được cấu hình qua `.env` (mẫu tại `.env.example`).
