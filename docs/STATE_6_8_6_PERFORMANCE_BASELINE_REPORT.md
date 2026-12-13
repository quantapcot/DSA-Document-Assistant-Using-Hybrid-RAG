# STATE 6.8.6 — PERFORMANCE BASELINE & BEFORE/AFTER REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Môi trường đo:** Local Windows 11, Python `3.11.9`, CPU, `0` live LLM calls (`tracemalloc` + `time.perf_counter`, warmup `1–2` lượt, lặp `5–30` lượt).  
**Lưu ý giới hạn phép đo:** Đây là độ trễ xử lý cục bộ offline (CPU/RAM/regex/BM25/packing); **không** đánh đồng độ trễ mocked provider với độ trễ live Groq API.

---

## 1. Baseline Profiling (`300`-Chunk Synthetic Corpus & `10`-Page PDF)

| Thành phần Pipeline | Cold Start | Warm P50 | Warm P95 | Peak Memory (`tracemalloc`) |
|---|---:|---:|---:|---:|
| `parse + clean_pages_with_audit` (`10p` PDF) | `36.33 ms` | `5.50 ms` | `5.89 ms` | `34.9 KB` |
| `chunk_text` (Recursive `512/100`) | `0.08 ms` | `0.26 ms` | `0.43 ms` | `16.0 KB` |
| `bm25_build` (`300` chunks, cache miss) | `89.94 ms` | `527.18 ms` | `533.88 ms` | `1,654.1 KB` |
| `bm25_search` (`top_k=60`, cache hit) | `0.45 ms` | `0.95 ms` | `1.19 ms` | `23.9 KB` |
| `rrf_fuse` (`60 -> 20`) | `0.04 ms` | `0.12 ms` | `0.13 ms` | `11.8 KB` |
| `context_pack` (`15 -> 2560` tok) | `1.56 ms` | `4.85 ms` | `5.28 ms` | `43.3 KB` |
| `concept_inventory` (`300` chunks, BEFORE) | `651.78 ms` | **`2,047.14 ms`** | **`2,077.11 ms`** | `1,739.6 KB` |
| `quiz_det_plan` | `0.61 ms` | `0.43 ms` | `0.51 ms` | `3.5 KB` |
| `roadmap_plan` (`60` chunks, BEFORE) | `10.41 ms` | `30.54 ms` | `36.57 ms` | `19.2 KB` |
| `estimate_tokens + schema` | `0.50 ms` | `4.39 ms` | `6.91 ms` | `32.2 KB` |

### Hotspot chính phát hiện được
- `study_concept_targets()` (`concept_inventory.py`) và `concept_targets()` (`intent_router.py`) chạy ~`150–250` lần `re.finditer()` riêng lẻ trên mỗi chunk, khiến Concept Inventory trên `300` chunks tốn `2,047 ms` và trên `6,366` chunks tốn `~18–23 giây`.
- `structured_rows()` (`rag_engine.py`) gọi lại `model.model_json_schema()` lặp lại trên mỗi lần gọi Quiz/Roadmap.

---

## 2. Tối ưu hóa đã Triển khai (Giữ nguyên 100% Retrieval Depth & Parameters)
- **Pre-compiled single alternation regex (`_STUDY_ALIAS_RE`, `_ROUTER_ALIAS_RE`):** Thay thế vòng lặp ~250 regex bằng 1 lần quét tuyến tính sắp xếp ưu tiên specific/longest-first; giữ nguyên `(?<!\w)` identifier guard và chất lượng trích xuất.
- **LRU schema cache (`_structured_rows_cached`):** Cache JSON Schema theo `(model, array_key)`.
- **Không thay đổi:** Recursive `512/100`, `multilingual-e5-small`, `BGE-reranker-v2-m3`, `pre_rrf_top_k=60`, `rrf_k=60`, `candidate_top_k=20`, `final_top_k=5`, `reranker_max_length=256`.

---

## 3. So sánh Before / After (Cùng Môi trường & Dataset)

| Benchmark | Before | After | Cải thiện | Parity / Quality Gate |
|---|---:|---:|---:|---|
| `concept_inventory` (`300` chunks, Cold) | `651.78 ms` | **`149.77 ms`** | **`-77.0%` (4.35x)** | Exact parity |
| `concept_inventory` (`300` chunks, P50) | `2,047.14 ms` | **`535.59 ms`** | **`-73.8%` (3.82x)** | Exact parity |
| `concept_inventory` (`300` chunks, P95) | `2,077.11 ms` | **`542.96 ms`** | **`-73.9%` (3.83x)** | Exact parity |
| **Full Frozen `6,366`-Chunk Concept Inventory** | `~18,000–23,000 ms` | **`3,286.3 ms`** | **`~5.5x–7.0x`** | **Recall = `78/80` (`97.50%`), `0` regression** |
| `roadmap_plan` (`60` chunks, P50 / P95) | `30.54 / 36.57 ms` | **`27.54 / 29.60 ms`** | **`-9.8% / -19.1%`** | `RM_02=5/5`, `RM_03=4/4` |
| `structured_rows` (warm P50 / P95) | `~0.56 ms` | **`0.00 / 0.00 ms`** | **Cache hit 100%** | Identical JSON Schema |
| Q40 Packed CER (`C55`) | `75.00%` (`max=2560`) | **`75.00%` (`max=2560`)** | Bảo toàn nguyên vẹn | **PASS (`>= 70%`)** |
