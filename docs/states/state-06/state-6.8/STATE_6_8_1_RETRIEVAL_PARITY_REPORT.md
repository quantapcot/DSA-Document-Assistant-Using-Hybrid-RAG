# STATE 6.8.1 — RETRIEVAL PARITY AUDIT & CORRECTION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support` *(chưa commit — chờ Project Owner review)*  
**Mục tiêu:** Đối chiếu và khôi phục độ tương đương (parity) giữa runtime `RetrievalEngine` và cấu hình đóng băng State 4 `S3_FROZEN_CANDIDATE` trên `benchmark_40_v3.jsonl` (`0` HO20 tuning, `0` live LLM calls).

---

## 1. Đối chiếu Định nghĩa Chỉ số (Phase 2)
- **Dataset:** `evaluation/state4/datasets/benchmark_40_v3.jsonl` (`40` queries; `0` queries có beyond-source KU; `38/40` fully resolved; `2` queries có `4` cặp `PENDING`: `Q025`, `Q037`).
- **Authoritative Human Judgments:** `confirmed_retrieval_judgments.jsonl` (`2,219` cặp human-confirmed; `4` PENDING).
- **Authoritative Evaluator:** `evaluation/state4/recalc_task3_and_task6_confirmed.py` (`_extract_retrievable_ku_requirements`, `_complete_evidence`, `_graded_ndcg_at_k`, `_mrr_and_recall`).
- **Frozen Output Provenance:** `task3_cache/s3_frozen_rr.json` (từ `evaluation/state4/run_task3_core_rag_offline.py` commit `2f32ff8bdf`).
- **Không có sai lệch định nghĩa CER:** Cả hai phép đo đều dùng cùng `_complete_evidence` trên `retrievable KU` (`CER@15 retrievable == CER@15 all KU = 77.5%` vì `queries_with_beyond_source_ku == []` trên `benchmark_40_v3.jsonl`).

---

## 2. Kết quả Đối chiếu 40 Queries (Phase 3)

| Nhóm chuyển đổi (Frozen → Runtime trước sửa) | Số lượng | Danh sách Query IDs |
|---|---:|---|
| **`PASS -> PASS`** | `28` | `Q001, Q003, Q004, Q005, Q006, Q007, Q008, Q009, Q010, Q012, Q016, Q017, Q019, Q021, Q023, Q024, Q025, Q027, Q028, Q030, Q031, Q032, Q033, Q035, Q036, Q038, Q039, Q040` |
| **`PASS -> FAIL` (Regression)** | **`3`** | **`Q002, Q015, Q018`** |
| **`FAIL -> PASS`** | `0` | *(không có)* |
| **`FAIL -> FAIL`** | `9` | `Q011, Q013, Q014, Q020, Q022, Q026, Q029, Q034, Q037` |

- `avg_top15_overlap` (Frozen vs Runtime trước sửa): **`12.25 / 15.0`**
- `avg_top15_overlap` (Frozen vs Runtime sau sửa): **`15.00 / 15.0`** (**100% bit-for-bit parity trên toàn bộ 40 × 15 = 600 vị trí!**)

---

## 3. Truy vết Root Cause Từng Giai đoạn (Phase 4)

So sánh `evaluation/state4/run_task3_core_rag_offline.py` (dòng 429, 439, 444, 494) với `backend/app/retrieval/hybrid_search.py` (dòng 346–360):
- **Frozen State 4 (`S3_FROZEN_CANDIDATE`):** BM25 lấy `top_k=60`, Dense E5 lấy `limit=60`, trộn bằng `rrf_fuse(..., k=60)`, sau đó đưa đúng **`pool=20`** vào `BGE-reranker-v2-m3` (`max_length=256`).
- **Runtime `RetrievalEngine` trước sửa:** Dùng chung `candidate_k = max(top_k, config.candidate_top_k) = 20` cho cả BM25, Dense và RRF → mọi chunk nằm ở hạng `#21–#60` của BM25 hoặc Dense đều bị loại **trước khi RRF kịp cộng điểm giao thoa**.

Bằng chứng truy vết 3 câu bị regression:
| Query | Missing KU | Chunk ID | Rank BM25 (60) | Rank Dense (60) | Rank RRF (60→20) | Rank BGE Frozen | Nguyên nhân rớt trước sửa |
|---|---|---|---|---|---|---|---|
| **`Q002`** | `KU1` | `e2340caceb766e186b7c0063` | `#47` | `#58` | `#20` | **`#6`** | Ngoài top-20 ở cả BM25 và Dense → bị cắt trước RRF |
| **`Q015`** | `KU2` | `87bfa5a46bf6b5648acca452` | `#23` | `#24` | `#16` | **`#12`** | Ngoài top-20 ở cả BM25 và Dense → bị cắt trước RRF |
| **`Q018`** | `KU2` | `0c6df419f140f8240858479c` | `#39` | `#18` | `#16` | **`#15`** | Rớt khỏi BM25 top-20 → mất điểm RRF giao thoa |

---

## 4. Bản sửa Tối thiểu (Phase 5)
- **File sửa:** `backend/app/retrieval/hybrid_search.py` (`RetrievalEngine.retrieve()`):
  - Khôi phục chiều sâu ứng viên trước RRF: `pre_rrf_k = max(candidate_k, self.config.rrf_k)` (`= 60`) khi `method in {"hybrid_rrf", "hybrid_rerank"}`.
  - Giữ nguyên tuyệt đối `candidate_top_k = 20` (số ứng viên đưa vào BGE reranker không đổi → `0` chi phí rerank phát sinh), `final_top_k = 5`, `rrf_k = 60`, `reranker_max_length = 256`, `Recursive 512/100`, `intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`.
- **Regression test tất định:** `tests/unit/test_state681_rag_alignment.py::test_hybrid_pre_rrf_pool_parity_rescues_dual_rank_23_24_chunk_and_caps_rerank_at_20` (**PASS**).

---

## 5. Kết quả Q40 Before / After (Phase 6)

| Chỉ số (Q40 v3 — Confirmed Human Judgments) | State 4 Frozen `S3_FROZEN_CANDIDATE` | Runtime Trước sửa | Runtime Sau sửa | Cổng nghiệm thu |
|---|---:|---:|---:|---|
| `graded_ndcg@5 (pending_as_0)` | `0.7129` | `0.7074` | **`0.7129`** | `G4-04 >= 0.70` → **PASS** |
| `graded_ndcg@5 (pending_as_3)` | `0.7062` | `0.7002` | **`0.7062`** | **PASS** |
| `graded_ndcg@5 (resolved_only, 38/40)` | `0.7084` | `0.7014` | **`0.7084`** | **PASS** |
| `mrr@15 (grade >= 2)` | `0.9279` | `0.9271` | **`0.9279`** | Exact Parity (`0.0000`) |
| `recall@5 (grade >= 2)` | `0.5286` | `0.5348` | **`0.5286`** | Exact Parity (`0.0000`) |
| `recall@15 (grade >= 2)` | `0.7657` | `0.7548` | **`0.7657`** | Exact Parity (`0.0000`) |
| `complete_evidence_recall@15` | `77.5%` | `70.0%` | **`77.5%`** | `G4-05 >= 75.0%` → **PASS** |
| Embedding truncation (`6,366` chunks) | `0.00%` | `0.00%` | **`0.00%`** | **PASS** |


---

## Addendum (`2026-12-12` — Review Corrections `C41–C44`, `C48`)
- **C41 (Explicit `pre_rrf_top_k`):** Tách hoàn toàn chiều sâu ứng viên trước RRF khỏi hằng số `rrf_k`: thêm `pre_rrf_top_k: int | None = None` vào `backend/app/retrieval/config.py`, đặt tường minh `pre_rrf_top_k: 60` trong `configs/retrieval.mvp.yaml` và `configs/retrieval.example.yaml`, giữ `pre_rrf_top_k: None` cho `configs/retrieval.legacy-minilm.yaml` (không làm thay đổi hành vi legacy). `backend/app/retrieval/hybrid_search.py` dùng `max(candidate_k, self.config.pre_rrf_top_k)` cho `hybrid_rrf` / `hybrid_rerank` (giữ nguyên rerank pool `20`, `final_top_k = 5`, `rrf_k = 60`, `reranker_max_length = 256`).
- **C42 (Phân biệt Set Overlap vs Exact Ordered Sequence Equality):** Xác minh trên kết quả đã lưu của cả `40` queries (`0` lần chạy lại):
  - **Top-15 set equality:** **`40 / 40`** queries (`avg_top15_overlap = 15.0 / 15.0`).
  - **Exact ordered chunk-ID sequence equality (`frozen_top15 == pool60_top15`):** **`40 / 40`** queries (`0` sai lệch thứ tự trên toàn bộ `600` vị trí).
- **C43 (Holdout Evidence):** Ghi nhận rõ `HO20 CER@15 = 75.0%` là **historical post-freeze evidence** đo trước bản sửa parity `pre_rrf_top_k=60`; không chạy lại và không dùng HO20 để tuning.
- **C44 (Retrieval Regression):** Bổ sung `test_c44_retrieval_modes_legacy_profile_and_top_k_boundaries` trong `tests/unit/test_state681_rag_alignment.py` (`9/9` PASS) bao phủ pure BM25, pure Dense, Hybrid RRF, Hybrid Rerank, legacy MiniLM profile (`pre_rrf_top_k=None`), và `top_k < / > candidate_top_k`.
- **C48 (Tag Provenance):** `state-4-evaluation-closed-v1` là annotated tag (`type=tag`): tag object SHA = `fae16795cd8d2ee055957f52eae158e8a1d19fb4`, peeled target commit SHA (`^{commit}`) = `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` (đã xác minh `merge-base --is-ancestor` = `0`).
