# B-01 — Qdrant Evaluation Index Recovery & Reconstruction Report

**Trạng thái:** `RECONSTRUCTED_PENDING_QA_EQUIVALENCE_APPROVAL`  
*(Chỉ mục tương đương đã được tái tạo cô lập từ 2 bộ frozen chunks gốc; KHÔNG gắn nhãn byte-identical với SQLite gốc và cần Independent QA xác nhận tương đương trước khi chạy live acceptance.)*

---

## 1. Nguồn & Quy trình tái tạo

- **Thư mục cô lập ngoài repository:** `D:\DSA-State2-QA-Round3\qdrant_eval_reconstructed\` *(không chạm `data/runtime/qdrant_local/` hay bất kỳ artifact nào trong repo)*
- **Pipeline tái tạo:** `evaluation/corpus/benchmark_builder.py::index_benchmark_corpora(qdrant_path=..., rebuild=True)` dùng cấu hình `configs/retrieval.mvp.yaml` nguyên bản.
- **Embedding Model:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384d)
- **Reranker Model (smoke parity):** `BAAI/bge-reranker-v2-m3` (`max_length=512`)
- **Collection:** `eval_dsa_chunks_v1` | **Workspace:** `evaluation`
- **Thời gian chạy:** `484.34s` (CPU PyTorch trong `.venv311`, Python `3.11.9`).

## 2. Xác minh toàn vẹn & Provenance

| Profile | Corpus ID | Chunks kỳ vọng | Indexed | Failed | LF-Normalized SHA-256 (`chunks.jsonl`) | Khớp Stage 02? |
|---|---|---:|---:|---:|---|---|
| `recursive_512_100` | `eval-recursive-512-v1` | `6.366` | `6.366` | `0` | `e39811da17d99201e4ad26f54c4a53614a087e76e3e0cb6d031a733862af0649` | **100% KHỚP** |
| `structure_adaptive` | `eval-structure-adaptive-v1` | `13.390` | `13.390` | `0` | `81c568275754e35d7323b1e51fc247b885abc873eef4c5caa5c1ec4daa0b5d63` | **100% KHỚP** |
| **Tổng cộng** | — | **`19.756`** | **`19.756`** | **`0`** | `cross_profile_overlap = 0` \| `model_check_exhaustive = PASSED` | **ĐẠT** |

## 3. Tệp lưu trữ cô lập & Smoke Retrieval Parity

- `collection/eval_dsa_chunks_v1/storage.sqlite`: `105.623.552` bytes (~`100,73 MiB`, tương đương ~`100,82 MiB` ở báo cáo Stage 02), SHA-256: `46ed9feddc5cbeea717261a0538e083106c2f2b815b320ae14f2be227616140b`.
- `meta.json`: `602` bytes, SHA-256: `336fd92adf909ec65cbec01284a178b1a62a38736b818a60af09707ba2a81825`.
- **Smoke Parity (`hybrid_rerank`, `pool=10`, `top_k=5`, 5 câu đầu `questions_40.jsonl`):** `5/5` câu trả đủ 5 hits, `scope_clean = true` trên mọi hit, `top_score` từ `0.4173` đến `0.9966`.
- **Sai khác cần ghi nhận (Deviations):**
  1. Tái tạo trên CPU PyTorch `2.15.0` / `qdrant-client 1.20.0` (so với RTX 5060 CUDA ở Stage 02) → có thể có sai số floating-point rất nhỏ ở lớp vector float32; không gọi là byte-identical.
  2. Chưa có bảng đối chiếu ranking đầy đủ trên 40 câu vì `retrieval_rankings.jsonl` thuộc 7 tệp vắng mặt ở `B-03`.
- **Manifest chi tiết:** `evidence/b01/index_manifest.json` (và bản đầy đủ tại `D:\DSA-State2-QA-Round3\evidence\index_manifest.json`).
