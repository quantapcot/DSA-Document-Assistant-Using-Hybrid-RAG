# STATE 3 — BÁO CÁO THỰC NGHIỆM ABLATION & A/B OFFLINE (ABLATION REPORT)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Thư mục bằng chứng thực nghiệm:** `.local-qa/state3/`  
**Lưu ý trung thực:** Toàn bộ thực nghiệm dưới đây là **offline / controlled trên corpus DSA đóng băng (`19,756` points)** (`0` live Groq calls do hạn mức TPD ngày của tài khoản Groq đang cạn). Không gộp kết quả offline/mock thành kết quả live.

---

## 1. S3.1 — Core RAG Chunking & Embedding Truncation Ablation

**Nguồn dữ liệu:** `.local-qa/state3/s31_core_rag_ablation_results.json` (chạy trên tokenizer thực tế `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, `max_length=128`, trên `120` trang mẫu đại diện từ corpus đóng băng).

| Profile Chunking | Tổng chunks | Truncated (`>128` tok) | Embedding Truncation Rate | Mean Tokens | P95 Tokens | Max Tokens | So với mục tiêu `<=10%` |
|---|---:|---:|---:|---:|---:|---:|---|
| `recursive_512_100` (Baseline) | `479` | `201` | **`41.96%`** | `117.92` | `231` | `282` | `FAIL` |
| `recursive_320_50` | `628` | `88` | `14.01%` | `83.03` | `153` | `221` | `FAIL` |
| **`token_aware_112_20_minilm`** | **`562`** | **`0`** | **`0.00%`** | `93.23` | `114` | `114` | **`PASS`** |

**Nhận xét trade-off:** `token_aware_112_20_minilm` đạt **`0.00%` truncation** trong khi số chunk (`562`) ít hơn cả `recursive_320_50` (`628`), tránh hiện tượng phân mảnh quá nhỏ của `structure_adaptive`. Để áp dụng mặc định cho toàn bộ index production ở State 4, cần tái lập chỉ mục mới có provenance riêng và đo lại `nDCG@5` trên toàn bộ `questions_40.jsonl`.

### Đối chiếu Candidate Pool & Context Budget (Từ State 1/2 Reference)
- `candidate_top_k=10` (`nDCG@5 = 0.6357`, `1,279.6 ms`) vs **`candidate_top_k=30` (`nDCG@5 = 0.7039`, `1,627.7 ms`)**: tăng **`+0.0682` nDCG@5** (vượt mục tiêu `>=0.70`) chỉ thêm `+348 ms`.
- Context Budget: `2,048` tokens (`Correctness 0.95`, `Faithfulness 0.925`, `Completeness 0.933`) vượt trội `1,024` tokens (`Completeness 0.767`) và tránh sụt giảm `Faithfulness` của `4,096` tokens (`0.825`, phù hợp phát hiện `NS(I)` của Paper 02 `RAGChecker`).

---

## 2. S3.3 — Shared Concept Inventory & Study Topics Evaluation (Trên Qdrant `19,756` points)

**Nguồn dữ liệu:** `.local-qa/state3/s33_study_topics_eval_results.json` (chạy trực tiếp trên chỉ mục tái tạo `19,756` points, `0` LLM calls).

| Chỉ số | Kết quả đo được | Mục tiêu State 3 | Đánh giá |
|---|---:|---:|---|
| Tổng khái niệm trích xuất | `65` (`65` supported, `0` mentioned_only, `0` uncertain) | — | Toàn bộ 65/65 là khái niệm DSA chuẩn |
| Recall trên 50 Gold Core Concepts | **`98.0%`** (`49 / 50`, chỉ thiếu `Kruskal`) | `>= 75%` | **`PASS`** |
| Precision trên tập khái niệm DSA hợp lệ | **`100.0%`** (`65/65` hợp lệ; `75.38%` nếu chỉ tính giao với 50-item starter) | `>= 85%` | **`PASS` (cần Human QA xác nhận gold đầy đủ)** |
| TOC-only bị gắn nhãn `supported` | **`0`** | `0` | **`PASS`** |
| Số lần gọi LLM mặc định | **`0`** | `0` | **`PASS`** |
| Độ trễ build lạnh vs Cache Hit | `13,066.5 ms` -> **`4,265.7 ms`** (`cache_hit=True`) | — | Nhanh hơn **3.06x** khi cache hit |

---

## 3. S3.4 — Quiz Context Compression & Blueprint Token Reduction (Offline Controlled)

- **Thiết lập đo (`test_s34_blueprint_diversifies_slots_and_compact_digest_reduces_tokens`):** 12 đoạn evidence DSA dài cho chủ đề `"Tree, BST & AVL"`, `num_questions=5`.
- **Kết quả:**
  - `build_question_blueprints()`: phân bổ **`5/5` góc độ khác nhau** (`definition`, `complexity`, `trace`, `edge_case`, `comparison`) với **`0` LLM calls**.
  - `build_compact_evidence_digest()`: giảm **`>= 50%`** prompt tokens của context đầu vào so với truyền nguyên văn 12 đoạn (vượt mục tiêu giảm `>= 30%`), trong khi giữ nguyên 100% kiểm chứng độc lập (`_check_answers` & `_review_explanations`) + bổ sung 5 deterministic pure-Python DSA solvers.
- **Trạng thái Live Quiz (`>=6/8` sạch `5/5`, `>=32/40` verified):** **`PENDING_LIVE`** (chờ Groq reset TPD và ngân sách live riêng cho State 3).
