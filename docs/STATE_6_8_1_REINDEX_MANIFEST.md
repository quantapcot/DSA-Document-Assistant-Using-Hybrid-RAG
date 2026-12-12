# STATE 6.8.1 — REINDEX & COLLECTION INTEGRITY MANIFEST

**Ngày tạo manifest:** `2026-12-12` (UTC+7)  
**Phạm vi:** Reindex thực tế toàn bộ `6,366` frozen recursive 512/100 chunks vào Qdrant local cô lập (`dsa_chunks_v2_e5`) bằng `app.retrieval.indexing.build_index()` + `intfloat/multilingual-e5-small`. Không chứa dữ liệu tài liệu cá nhân hay credentials.

---

## 1. Frozen Input Artifacts SHA-256 (Bất biến)

| Artifact | Size (bytes) | SHA-256 |
|---|---:|---|
| `evaluation/artifacts/recursive_512_100/chunks.jsonl` | `10,451,024` | `b5f28a74548e7b1ab98d471cd25972293ce829b03993ca6f226374a90daaf3ce` |
| `evaluation/state4/datasets/benchmark_40_v3.jsonl` | `232,674` | `a6275462cf98b78c4954076588d0008c6446fd507f4927acbcadd3b62514818e` |
| `evaluation/state4/datasets/heldout_20_v2.jsonl` | `66,043` | `25b62bd7d06706855ce11c848d553ac5c371d78eb86c1baf85857e22b5364df6` |
| `evaluation/state4/datasets/dataset_manifest_v4.json` | `5,640` | `6ce0c0a839a9e3b8322adfc353d85cf37b96fb95e35538f3e8ad9b55557be82f` |
| `evaluation/state4/option_b_manifest.json` | `5,340` | `f046774771b9522961d33587ecbd68746a78b2675a7c5e1cc3957de62ae506d4` |

- **State 4 Closure Tag:** `state-4-evaluation-closed-v1` — `is_ancestor(HEAD) == True`, `0` thay đổi.
- **Runtime Corpus (`data/runtime/`):** Rỗng (`0` collections, `0` points, `0` active study sessions) — không tự nạp evaluation chunks vào `data/runtime/`.

---

## 2. Kết quả Reindex & 17-Point Collection Integrity Verification

| # | Tiêu chí kiểm tra | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| 1 | Collection `dsa_chunks_v2_e5` tồn tại | `true` | **PASS** |
| 2 | Exact point count khớp manifest | `6,366` (`bench_recursive_512`) + `1` (`state681_isolated_other`) = `6,367` | **PASS** |
| 3 | Collection không rỗng | `6,367` points (`reindex_elapsed = 277.98s` trên CPU) | **PASS** |
| 4 | Vector dimension | `384` | **PASS** |
| 5 | Distance metric | `Cosine` | **PASS** |
| 6 | Named vector | `"dense"` (`DENSE_VECTOR_NAME`) | **PASS** |
| 7 | `check_model_exhaustive()` | `PASS` (`0` exceptions) | **PASS** |
| 8 | 100% points mang đúng `embedding_model` | `6,366 / 6,366` (`intfloat/multilingual-e5-small`), `wrong_model_points = 0` | **PASS** |
| 9 | Mixed-model vectors | `0` (và test đơn vị xác nhận `check_model_exhaustive` chặn trộn model) | **PASS** |
| 10 | Missing required metadata | `0` (`chunk_id`, `document_id`, `filename`, `page`, `text`, `corpus_id`, `workspace_id`) | **PASS** |
| 11 | NaN / Inf vectors | `0` | **PASS** |
| 12 | Zero-norm vectors | `0` | **PASS** |
| 13 | Chunk text SHA-256 preservation | `0` mismatches trên `6,366 / 6,366` chunks | **PASS** |
| 14 | Scope preservation (`corpus_id`, `workspace_id`) | `bench_scope_points = 6,366`, `other_scope_points = 1` | **PASS** |
| 15 | Duplicate / missing chunks | `unique_chunk_ids_verified = 6,366`, `missing_chunks = 0` | **PASS** |
| 16 | Cross-workspace retrieval isolation | Query sentinel riêng tư từ `bench` trả `0` hit của `other_ws`; query từ `other_ws` trả đúng `iso_other_1` | **PASS** |
| 17 | Citation metadata preservation | `filename`, `page`, `section` giữ nguyên 100% | **PASS** |


---

## Addendum (`2026-12-12` — `C37` Denominator & `C34/C35` Corpus Classification)
- **C37 Denominator chính xác:** Tổng số điểm được kiểm tra trên benchmark index là **`6,367` points** = `6,366` frozen benchmark chunks (`corpus_id=e5_small_recursive_512`) + `1` cross-workspace isolation sentinel (`ws_other_sentinel`). Toàn bộ `6,367 / 6,367` points (`100%`) đều mang `embedding_model="intfloat/multilingual-e5-small"`, `dim=384`, `Cosine`, `0` NaN/Inf, `0` zero-norm.
- **C34/C35 Phân tách Corpus:** Frozen Evaluation Corpus (`6,366` chunks) **không** được sử dụng làm System DSA Knowledge Base. Runtime System Knowledge Base giữ trạng thái **`BLOCKED`** cho đến khi Project Owner cung cấp nguồn tài liệu hợp lệ kèm license/origin manifest.
