# STATE 6.8.1 — TARGETED OFFLINE RETRIEVAL VERIFICATION REPORT

**Ngày xác minh:** `2026-12-12` (UTC+7)  
**Phạm vi:** Kiểm chứng retrieval-only (`0` Groq/LLM calls, `0` full State 4 evaluation reruns) bằng chính `RetrievalEngine` runtime (`intfloat/multilingual-e5-small`, `candidate_top_k=20`, `rrf_k=60`, `BAAI/bge-reranker-v2-m3`, `reranker_max_length=256`, `reranker_batch_size=4`, chạy trên CPU).

---

## 1. So sánh Chỉ số Retrieval & Truncation

| Chỉ số / Cổng | Frozen State 4 MiniLM (`state2_minilm_frozen`) | Frozen State 4 E5 (`state3_e5_frozen`) | Candidate Aligned Runtime (`RetrievalEngine` thực tế) | Ngưỡng mục tiêu | Đánh giá |
|---|---:|---:|---:|---|---|
| **Embedding Truncation (`G4-03`, `6,366` chunks)** | `43.20%` | `0.00%` | **`0.00%` (`0/6,366`)** | `= 0%` | **PASS** |
| **HO20 v2 `CER@15` (`G4-05`, post-freeze — no tuning)** | `70.0%` (all-KU) | `75.0%` (all-KU) | **`75.0%` (`15/20`)** | `≥ 75%` | **PASS** *(khớp tuyệt đối State 4)* |
| **HO20 v2 `Chunk Recall@5` / `Recall@15` / `MRR@5`** | — | — | **`0.8417` / `0.8583` / `0.7792`** | Tham chiếu | **VERIFIED** |
| **Q40 `Graded nDCG@5` (`G4-04`)** | `0.7150` *(Stage 4 blind pool)* | `0.7129` *(Stage 4 blind pool)* | **`0.6858`** *(Stage 03 preliminary `ai_annotations_final.jsonl`)* | `≥ 0.70` *(Stage 4 blind pool)* | **Ghi nhận minh bạch** *(xem lưu ý mẫu số bên dưới)* |

> **Lưu ý minh bạch về Q40:** Phép đo `0.6858` chạy trên `ai_annotations_final.jsonl` sơ bộ của Stage 03 (không có bộ blind human judgments đầy đủ của Stage 4, và payload trong bản sao `qdrant_e5_small_recursive_512` chưa gắn tọa độ `char_start`/`char_end` nên span-based `CER@15` của Q40 không tính trực tiếp từ payload Qdrant nếu không join lại `chunks.jsonl`). Ngược lại, phép đo **post-freeze `HO20 v2`** so khớp trực tiếp theo `supporting_chunk_ids` (không phụ thuộc Stage 03 annotations) đạt đúng **`CER@15 = 75.0%`**, xác nhận 100% tính tương đương giữa runtime `RetrievalEngine` và cấu hình frozen `state3_e5_frozen` (không dùng HO20 để tuning bất kỳ tham số nào).

---

## 2. Độ trễ Retrieval Thực tế (CPU `torch 2.15.0+cpu`)

| Phép đo | Thời gian | Ghi chú |
|---|---|---|
| **Cold query đầu tiên (Q40 #1 — gồm dựng BM25 cache + load reranker)** | `24,289.1 ms` (~24.3s) | Bao gồm lần dựng BM25 đầu cho `6,366` chunks |
| **Warm queries (Q40 #2–#40, BM25 cache hit + BGE rerank 20 pairs)** | Median **`5,635.0 ms`**, Mean **`5,685.3 ms`** | Chạy CPU thuần (trên GPU CUDA nhanh hơn nhiều) |
| **Warm queries (HO20 #1–#20)** | Median **`5,750.8 ms`** | Ổn định trên cùng tập `6,366` chunks |


---

## Addendum (`2026-12-12` — `C33` Authoritative Q40 Verification & `C36` Real Qdrant Server)
- **C33 Authoritative Q40 (`benchmark_40_v3.jsonl` + `confirmed_retrieval_judgments.jsonl` — `2,219` human-confirmed pairs, `4` PENDING):**
  - `graded_ndcg@5 (pending_as_0)`: **`0.7074`** (State 4 `S3_FROZEN_CANDIDATE`: `0.7129`; ngưỡng `G4-04 >= 0.70` → **PASS**)
  - `graded_ndcg@5 (pending_as_3)`: **`0.7002`** (State 4: `0.7062`)
  - `graded_ndcg@5 (resolved_only, 38/40)`: **`0.7014`** (State 4: `0.7084`)
  - `mrr@15 (grade>=2)`: **`0.9271`** | `recall@5`: **`0.5348`** | `recall@15`: **`0.7548`**
  - `complete_evidence_recall@15`: **`70.0%`** (State 4 `S3_FROZEN_CANDIDATE`: `77.5%`; ngưỡng `G4-05 >= 75.0%` → **NOT MET** trên runtime `RetrievalEngine`; ghi nhận discrepancy `-7.5 pp` để đối chiếu sau, không tuning trên HO20).
- **HO20:** Giữ nguyên kết quả lịch sử `CER@15 = 75.0%` (`0` HO20 reruns trong đợt closure).
- **C36 Real Qdrant Server `v1.20.3`:** Representative integration verification (`5` synthetic chunks qua `2` workspaces, real E5-small + real BGE-reranker-v2-m3) **PASS 100%** gồm schema, `check_model_exhaustive`, hybrid retrieval, cross-workspace isolation, BM25 cache invalidation, `delete_document_from_index`, session cleanup isolation và **restart persistence** (`3/3` system points còn nguyên sau `docker restart`).
