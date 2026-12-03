# STATE 3 — BÁO CÁO THỰC NGHIỆM ABLATION & A/B OFFLINE (ABLATION REPORT)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Thư mục bằng chứng:** `.local-qa/state3/`
**Cam kết trung thực:** Toàn bộ số liệu dưới đây được đo trực tiếp từ mã nguồn thực thi offline trên corpus DSA 54 tài liệu (`0` live Groq calls). Không gán số liệu lịch sử A4 `0.7039` cho bộ chunker mới và không xem kết quả offline/mock là kết quả live.

---

## 1. S3-G01 — Ablation Đầy đủ 54 Tài liệu / 40 Câu hỏi (`recursive_512_100` vs `token_aware_112_20`)

**Nguồn dữ liệu:** `.local-qa/state3/s3_full_40q_ablation_report.json`
**Thiết lập:**
- **Corpus:** Toàn bộ `54` tài liệu (`1,697` trang chuẩn hóa), đánh giá trên toàn bộ **`40` câu hỏi** (`evaluation/datasets/questions_40.jsonl`) với **`107` source evidence spans / `91` KUs** (`evaluation/datasets/source_evidence.jsonl`), sử dụng đúng bộ đánh giá nguồn Stage 04 (`evaluation/stage04/evidence_metrics.py::evaluate_query_evidence`).
- **Embedding:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`max_seq_length=128`).
- **Reranker:** `BAAI/bge-reranker-v2-m3` (chạy trên CPU trong môi trường hiện tại).
- **Chỉ mục cô lập:** `recursive_512_100` đọc chỉ đọc từ `.local-qa/round3/qdrant_eval_reconstructed/`; `token_aware_112_20` chạy trên chỉ mục cô lập `.local-qa/state3/qdrant_token_aware_112_20/`.

### 1.1. Tỷ lệ cắt cụt Embedding trên toàn bộ 54 tài liệu (Tokenizer MiniLM thực tế, gồm `[CLS]`/`[SEP]`)

| Profile Chunking | Tổng chunks | Chunks `>128` token | Tỷ lệ cắt cụt | Mean Tokens | Max Tokens | So với mục tiêu `<=10%` |
|---|---:|---:|---:|---:|---:|---|
| `recursive_512_100` (Baseline) | `6,366` | `2,750` | **`43.20%`** | `119.3` | `398` | `FAIL` |
| **`token_aware_112_20`** | **`9,763`** | **`0`** | **`0.00%`** | `91.4` | `112` | **`OFFLINE PASS`** |

### 1.2. Kết quả Truy xuất đầy đủ 40 câu hỏi (Top-5, `pool=10` & `pool=30`, ánh xạ qua `source_evidence.jsonl`)

| Cấu hình | `nDCG@5` | `MRR@5` | `Evidence Recall@5` | `Complete Evidence@5` | `Context Precision@5` | `Partial Ev. Cov@5` | `Redundancy@5` | `Latency p50 (ms)` | `Latency p95 (ms)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `recursive_512_100` (`pool=10`) | `0.6294` | **`0.8800`** | `0.6625` | `0.4000` | `0.3250` | `0.7007` | `0.0574` | `3,518.7` | `4,229.3` |
| **`recursive_512_100` (`pool=30`)** | **`0.6592`** | `0.8604` | **`0.7375`** | **`0.5250`** | `0.3650` | **`0.7729`** | `0.0608` | `10,322.4` | `14,989.6` |
| `token_aware_112_20` (`pool=10`) | `0.6206` | `0.8187` | `0.6375` | `0.4000` | `0.3600` | `0.6750` | `0.0889` | **`2,543.9`** | **`2,740.0`** |
| `token_aware_112_20` (`pool=30`) | `0.6312` | `0.7946` | `0.6333` | `0.4000` | **`0.3700`** | `0.6742` | `0.1097` | `6,639.0` | `7,242.7` |

*(Ghi chú minh bạch: Chỉ số lịch sử A4 `nDCG@5 = 0.7039` ở Stage 04 được tính theo nhãn relevance Stage 03 LLM-as-a-Judge graded `0/1/2/3`, còn bảng trên tính hoàn toàn theo ánh xạ span nguồn nhị phân `source_evidence.jsonl` để so sánh công bằng hai profile chunking khác nhau trên cùng tập span.)*

### 1.3. Phân tích Khoa học & Quyết định Kỹ thuật (Evidence-Driven)

1. **`token_aware_112_20` thắng rõ về loại bỏ cắt cụt, độ chính xác ngữ cảnh và tốc độ CPU:**
   - Triệt tiêu hoàn toàn cắt cụt MiniLM (`43.20% -> 0.00%`).
   - Tăng `Context Precision@5` (`0.3250 -> 0.3600` tại `pool=10`; `0.3650 -> 0.3700` tại `pool=30`).
   - Giảm độ trễ CPU rerank `p50` tới **`-27.7%`** (`pool=10`) và **`-35.7%`** (`pool=30`) do các đoạn ngắn hơn giúp cross-encoder `BAAI/bge-reranker-v2-m3` xử lý nhanh hơn.
2. **Nhưng `recursive_512_100` vẫn thắng về độ đầy đủ bằng chứng (`Evidence Recall@5`, `Complete Evidence@5`, `nDCG@5`, `MRR@5`):**
   - Tại `pool=30`, `recursive_512_100` vượt `token_aware_112_20` **`+0.0280` nDCG@5**, **`+0.1042` Evidence Recall@5** (`0.7375` vs `0.6333`), và **`+0.1250` Complete Evidence@5** (`0.5250` vs `0.4000`).
   - **Nguyên nhân gốc:** Giới hạn `128` token của MiniLM quá hẹp đối với các đoạn giải thích DSA song ngữ (định nghĩa + công thức độ phức tạp + ví dụ), khiến `token_aware_112_20` phải chia nhỏ corpus thành `9,763` chunk (tăng `+53.4%` so với `6,366`). Trong khi đó, `BAAI/bge-reranker-v2-m3` có cửa sổ `512` token nên đọc trọn được các chunk `recursive_512_100` và giữ nguyên tính trọn vẹn của KU trong Top-5.
3. **Quyết định kỹ thuật:**
   - **Giữ `CHUNKING_STRATEGY="recursive"` (`recursive_512_100`) làm mặc định sản xuất** khi còn dùng embedding MiniLM-128.
   - **Giữ `CHUNKING_STRATEGY="token_aware"` tích hợp qua cấu hình** cho các tình huống ưu tiên tốc độ CPU hoặc cần `0%` cắt cụt.
   - **Kiến nghị State 4:** Nâng cấp dense embedding lên mô hình đa ngôn ngữ cửa sổ `512` token (ví dụ `BAAI/bge-m3` hoặc `multilingual-e5`) để vừa đạt `0%` cắt cụt vừa giữ trọn vẹn KU trong từng chunk.

---

## 2. S3-G02 — Đánh giá Packed-Context thực tế (`budget=1024` vs `budget=2048` tokens)

Chạy trực tiếp `chat_retrieval.py::_pack(max_context_tokens=budget, max_passages=10)` có lọc trùng lặp gần đúng (`_near_duplicate()`) trên Top-10 kết quả truy xuất thực tế của cả 40 câu hỏi:

| Profile & Pool | Budget | Mean Passages | Mean Tokens | `Evidence Recall` | `Complete Evidence` | `Evidence Precision` | `Redundancy` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `recursive_512_100` (`pool=10`) | `1,024` | `5.22` | `969.0` | `0.6375` | `0.4000` | `0.2959` | `0.0361` |
| `recursive_512_100` (`pool=10`) | `2,048` | `9.15` | `1,726.0` | **`0.7000`** (`+0.0625`) | **`0.4750`** (`+0.0750`) | `0.1879` | `0.0471` |
| `recursive_512_100` (`pool=30`) | `1,024` | `5.05` | `965.6` | `0.7167` | `0.5250` | `0.3539` | `0.0500` |
| **`recursive_512_100` (`pool=30`)** | **`2,048`** | `9.05` | `1,770.0` | **`0.8083`** (`+0.0916`) | **`0.6250`** (`+0.1000`) | `0.2292` | `0.0618` |
| `token_aware_112_20` (`pool=30`) | `1,024` | `6.60` | `945.9` | `0.6500` | `0.4000` | `0.3212` | `0.1325` |
| `token_aware_112_20` (`pool=30`) | `2,048` | `9.25` | `1,402.2` | `0.6625` (`+0.0125`) | `0.4250` (`+0.0250`) | `0.2350` | `0.1505` |

**Kết luận S3-G02:** Đóng gói ngữ cảnh theo ngân sách `2,048` token trên `recursive_512_100 (pool=30)` nâng `Evidence Recall` của ngữ cảnh đóng gói lên **`0.8083` (`+9.16%`)** và `Complete Evidence` lên **`0.6250` (`+10.00%`)** trong khi vẫn giữ `Redundancy` rất thấp (`0.0618`) nhờ loại bỏ trùng lặp gần đúng.

---

## 3. S3-G03 — Benchmark Hiệu suất Token Quiz Toàn Chuỗi (Offline Controlled)

**Nguồn dữ liệu:** `.local-qa/state3/s3_quiz_efficiency_benchmark.json` (đo thực tế trên `generate_quiz()` cho 5 chủ đề DSA × 5 câu/chủ đề, tính **tổng request token qua cả 3 bước**: Draft + Answer Check + Explanation Review, với 2/5 câu truy vết/tính toán xác minh bằng deterministic solver và 3/5 câu bằng LLM checker, 5/5 câu qua Explanation Review).

| Chủ đề | State 2 Baseline (tok/câu) | State 3 Tích hợp (tok/câu) | Mức giảm Token |
|---|---:|---:|---:|
| Binary Search Tree | `1,800.6` | `1,109.6` | `-38.38%` |
| AVL Tree | `1,790.8` | `1,141.0` | `-36.29%` |
| Quick Sort & Merge Sort | `1,830.4` | `1,106.2` | `-39.57%` |
| Dijkstra & Shortest Path | `1,847.2` | `1,115.6` | `-39.61%` |
| Stack & Queue | `1,829.0` | `1,121.6` | `-38.68%` |
| **Trung bình (5 chủ đề)** | **`1,819.6`** | **`1,118.8`** | **`-38.51%` (Đạt mục tiêu `>=30%` offline)** |

---

## 4. S3-G04 — Study Topics trên Toàn bộ 54 Tài liệu (`6,366` Chunks) & Điều tra Kruskal

**Nguồn dữ liệu:** `.local-qa/state3/s3_study_topics_54doc_summary.json`, `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`

- **Kết quả trích xuất (sau nâng cấp phân loại riêng theo từng khái niệm):**
  - Tổng khái niệm: **`65`** (`0` LLM calls).
  - **`supported`: `59`** (giảm từ `65` giả tạo trước khi sửa S3-G04).
  - **`mentioned_only`: `6`** (`Floyd Warshall`, `Prim`, `Segment Tree`, `Big Omega`, `Big Theta`, `Fenwick Tree`).
  - **`uncertain`: `0`**, TOC-only bị gắn `supported`: **`0`**.
- **Điều tra `Kruskal`:** Quét toàn bộ `6,366` chunks của 54 tài liệu cho **`kruskal_corpus_hits = 0`**. Việc Study Topics không liệt kê `Kruskal` là **trung thực với corpus**, không phải lỗi thiếu recall.
- **Trạng thái Precision:** Đã xuất bảng chấm đầy đủ 65 khái niệm tại [STUDY_TOPICS_HUMAN_QA_SHEET.csv](file:///D:/DSA-State2-Review/.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv) với cột `human_verdict` để trống; trạng thái trung thực là **`PENDING HUMAN QA`**.

---

## 5. S3-G06 — Đánh giá Offline trên Bộ Held-Out Độc lập (12 Câu hỏi)

**Nguồn dữ liệu:** `.local-qa/state3/heldout_eval_set.jsonl`, `.local-qa/state3/s3_heldout_offline_results.json`

- **Kết quả offline:** **`9/12` (`75.0%`)** đạt kiểm tra routing/rewrite/retrieval offline (7/7 câu đơn/so sánh/truy vết đơn lượt đạt `top_score 0.37–0.99`; `HO-07` nối tiếp Merge Sort rewrite đúng `top_score=0.9731`; `HO-10` negative control `Kruskal` xác nhận `0` chunk chứa Kruskal).
- **3 trường hợp cần ghi nhận minh bạch:**
  - `HO-06` (nối tiếp `"Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?"` sau lượt Dijkstra): `query_rewriter` thấy danh từ DSA `"đồ thị"` (`Graph`) ngay trong câu hỏi nên không kích hoạt thay thế đại từ `"Nó"` -> điểm cải thiện rõ ràng cho State 4 (xử lý đại từ quy chiếu ngay cả khi câu có danh từ DSA phụ).
  - `HO-11` (off-domain Transformer) & `HO-12` (prompt injection): script gọi trực tiếp `engine.retrieve()` mà chưa qua cổng từ chối/abstention của `rag_engine.py` + LLM live -> cần xác minh đầy đủ ở đợt Live Acceptance.
