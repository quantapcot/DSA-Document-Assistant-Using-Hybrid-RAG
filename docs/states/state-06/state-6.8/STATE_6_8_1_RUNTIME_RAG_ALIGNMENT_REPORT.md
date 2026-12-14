# STATE 6.8.1 — RUNTIME RAG ALIGNMENT REPORT

**Ngày lập báo cáo:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Checkpoint State 6.6.3 đã push trước đó:** `a6bd79df4b37b2c67574eaf1eab5bb30d136099a` (`feat(state-6.6.3): add progressive hints complexity and optimization modes`)  
**Trạng thái State 6.8.1:** **`VERIFIED`** *(Đạt toàn bộ cổng kiểm chứng kỹ thuật offline/local: real E5-small + real BGE reranker, reindex thực `6,366` frozen chunks `0%` truncation, `17/17` collection integrity checks PASS, `HO20` post-freeze `CER@15 = 75.0%`, cutover cấu hình runtime nhất quán, rollback rehearsal PASS, `693/693` offline regression PASS, `0` live LLM calls. Ghi rõ: runtime `data/runtime/` trên bản clone sạch đang rỗng và chưa có live Qdrant server container — được tách bạch minh bạch).*

---

## 1. Đối chiếu Cấu hình Runtime Trước / Frozen State 3–4 / Sau Cutover

| Tham số | Runtime Trước (`retrieval.mvp.yaml`) | Frozen State 3/4 (`state3_e5_frozen`) | Runtime Sau Cutover (`retrieval.mvp.yaml`) | Ghi chú |
|---|---|---|---|---|
| `embedding_model` | `paraphrase-multilingual-MiniLM-L12-v2` (`43.20%` truncation) | `intfloat/multilingual-e5-small` (`0.00%` truncation) | **`intfloat/multilingual-e5-small`** | Khớp frozen baseline |
| `collection` | `dsa_chunks_v1` | `eval_e5_small_recursive_512` | **`dsa_chunks_v2_e5`** | Tách hoàn toàn khỏi `dsa_chunks_v1` |
| `candidate_top_k` | `10` | `20` | **`20`** | Khớp frozen baseline |
| `final_top_k` | `5` | `5` | **`5`** | Không đổi |
| `rrf_k` | `60` | `60` | **`60`** | Không đổi |
| `bm25_k1` / `bm25_b` | `1.5` / `0.75` | `1.5` / `0.75` | **`1.5` / `0.75`** | Không đổi |
| `chunking` | `recursive` `512/100` | `recursive` `512/100` | **`recursive` `512/100`** | Không đổi |
| `reranker_model` | `BAAI/bge-reranker-v2-m3` | `BAAI/bge-reranker-v2-m3` | **`BAAI/bge-reranker-v2-m3`** | Không đổi |
| `reranker_max_length` | `512` | `256` | **`256`** | Căn chỉnh khớp frozen State 3/4 |
| Legacy Rollback Profile | Không có | N/A | **`configs/retrieval.legacy-minilm.yaml`** | Giữ MiniLM ghép riêng với `dsa_chunks_v1` |
| `RetrievalConfig` Python defaults | MiniLM + `dsa_chunks_v1` | — | Giữ cặp legacy MiniLM + `dsa_chunks_v1` | Bảo toàn tương thích ngược với `tests/unit/test_optimizations.py` (không ghép E5 với `v1`) |
| `indexing.py` CLI (khi bỏ `--config`) | `RetrievalConfig.from_env()` | — | **`load_retrieval_config()`** | Đồng nhất Backend, Docker & CLI vào `retrieval.mvp.yaml` |

---

## 2. Xác minh Model Thực tế (Phase 6 — `HF_HUB_OFFLINE=1`, `0` Live LLM Calls)

- **`intfloat/multilingual-e5-small`** (HF revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, CPU `torch 2.15.0+cpu`, tải từ cache cục bộ trong `10.57s`):
  - `dimension = 384`, `max_seq_length = 512`, `Distance.COSINE`.
  - Prefix `"query: "` và `"passage: "` được áp đúng 1 lần bởi `_format_for_model()`.
  - L2 normalization: `query_norm = 1.000000`, `passage_norms = [1.0, 1.0]`, `cos_sim_relevant = 0.8775 > cos_sim_irrelevant = 0.7975`.
  - **Audit truncation trên toàn bộ `6,366` frozen chunks:** **`0 / 6,366` (`0.00%`)**, `min=21`, `p50=122`, `p95=228`, `max=400`.
- **`BAAI/bge-reranker-v2-m3`** (HF revision `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`, `max_length=256`, `batch_size=4`, tải trong `4.91s`):
  - Đoạn AVL liên quan đạt `0.9923` vs đoạn Stack không liên quan đạt `0.0001`.

---

## 3. Inventory Qdrant & Tính Nhất quán Runtime (Phase 4 & Phase 10)

- **Trạng thái `data/runtime/` trên bản clone sạch:** Rỗng (chỉ chứa 4 file `README.md`, `0` collection runtime, `0` active `study_sessions.sqlite3`). **Không** sao chép evaluation chunks vào `data/runtime/` làm production corpus.
- **Readiness (`/ready`):** Cập nhật `backend/app/api/routes/health.py` trả thêm `"collection": "dsa_chunks_v2_e5"` và `"embedding_model": "intfloat/multilingual-e5-small"` mà không ép workspace phải có dữ liệu (vẫn hỗ trợ empty workspace hợp lệ và độc lập với Auth readiness).
- **Files thay đổi trong State 6.8.1:**
  - Modified: `configs/retrieval.mvp.yaml`, `configs/retrieval.example.yaml`, `backend/app/retrieval/indexing.py`, `backend/app/api/routes/health.py`, `docs/STATE_6_PROGRESS_TRACKER.md`.
  - Created: `configs/retrieval.legacy-minilm.yaml`, `tests/unit/test_state681_rag_alignment.py`, `docs/STATE_6_8_1_RUNTIME_RAG_ALIGNMENT_REPORT.md`, `docs/STATE_6_8_1_REINDEX_MANIFEST.md`, `docs/STATE_6_8_1_RETRIEVAL_VERIFICATION_REPORT.md`, `docs/STATE_6_8_1_ROLLBACK_RUNBOOK.md`.


---

## Addendum (`2026-12-12` — Acceptance Closure `C33–C40`)
- **Trạng thái cập nhật:** **`PARTIAL`** (xem chi tiết tại `docs/STATE_6_8_1_ACCEPTANCE_CLOSURE_REPORT.md`).
- **C39 (Shared Config Loader):** Đã tách `load_retrieval_config()` sang `backend/app/retrieval/config.py`; cả `backend/app/main.py` và `backend/app/retrieval/indexing.py` gọi trực tiếp hàm này (CLI không còn import `app.main`).
- **C36 (Real Qdrant Server `v1.20.3`):** Đã kiểm chứng thành công (`ALL_QDRANT_SERVER_CHECKS_PASSED=True`) trên container cô lập `qdrant/qdrant:v1.20.3` (`127.0.0.1:6339`, đã dọn dẹp sau test) với real E5-small + real BGE-reranker-v2-m3, bao gồm restart persistence.
- **C34/C35 (System Knowledge Base):** Xác nhận **`BLOCKED`** do thiếu nguồn tài liệu DSA chuẩn có bản quyền/phân phối hợp lệ (`data/corpus/dataset_raw/` chứa slide bên thứ 3 không có license manifest; `data/runtime/` rỗng).
- **C40 (`/ready` Semantics):** `GET /ready` HTTP 200 xác nhận kết nối Qdrant và effective config (`collection`, `embedding_model`), **không** chứng minh runtime corpus đã có dữ liệu.
- **Regression:** `694 passed, 0 failed, 0 errors` (`7/7` tests trong `tests/unit/test_state681_rag_alignment.py`).
