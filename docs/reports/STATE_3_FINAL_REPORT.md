# STATE 3 — BÁO CÁO NGHIỆM THU CUỐI CÙNG & BÀN GIAO (FINAL REPORT)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn nguyên vẹn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

> **PHÁN QUYẾT HỢP NHẤT (CONSOLIDATED VERDICT): `BLOCKED`**
>
> Không tuyên bố `GO`, không giả mạo chữ ký Human QA, không tự miễn trừ các ngưỡng nghiệm thu, không merge vào `main` và không mở State 4 vì 3 rào cản cụ thể đã được xác minh:
> 1. **Upstream Groq Org TPD (`200,000` TPD) đã cạn ở giữa Track 2 (Quiz Live A/B)** sau khi hoàn tất toàn bộ Track 1 (Chat Live A/B + RAGChecker LLM Entailment) và `1/8` bài Quiz State 3 (`QUIZ-S3-01`: `5/5` verified, `9,793` tokens); còn `7` bài Quiz State 3 và `8` bài Quiz State 2 cần nối tiếp ở khung TPD kế tiếp trên cùng sổ ngân sách State 3 (`74,376 / 240,000` tokens đã dùng).
> 2. **Human QA thực sự chưa hoàn tất:** 04 bảng chấm (`STUDY_TOPICS_HUMAN_QA_SHEET.csv`, `STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`, `STATE_3_LIVE_CHAT_HUMAN_QA.csv`, `STATE_3_LIVE_QUIZ_HUMAN_QA.csv`) đã sẵn sàng với cột `human_verdict` để trống chờ QA Lead chấm thủ công.
> 3. **Các trade-off & sai khác live cần quyết định chính thức của Owner/QA:** `Graded nDCG@5 = 0.6780` (vs `0.70`), `Packed-2048 Complete Evidence = 65.00%` (vs `70%`), và kết quả live `ROB_PARA_01–03` (`1/3 llm`, `1/3 extractive`, `1/3 abstained` vs `3/3`), `MT-HO06` (`abstained` live).

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Chọn & xác minh cấu hình ưu tiên State 3 (`E5-small`, `pool=20`, `ml=256`, `budget=2048`) | **`DONE`** | `.local-qa/state3/s3_preflight_verification.json`: `6,366` points, `384`-dim, `54` docs, `check_model` PASS, chặn trộn vector MiniLM/E5, bảo toàn MiniLM `19,756` points để rollback. |
| Kiểm toán chênh lệch trang (`1,697` vs `1,733`) | **`DONE`** | `54/54` docs, `64/64` trang bằng chứng (`107/107` spans) phủ `100%`; `35` trang `< MIN_CHUNK_SIZE` + `1` trang trắng. |
| Sửa lỗi live Groq strict `json_schema` trên `Candidate.problem_spec` | **`DONE`** | Chuyển `problem_spec` sang `PrivateAttr` trong `quiz_generator.py`; `QUIZ-S3-01` chạy live Groq đạt ngay `5/5` verified. |
| Thực thi Track 1 — Chat Live A/B (`1024` vs `2048`, `ROB_PARA`, Multi-turn, Negative Controls, HTTP Edge, RAGChecker LLM Entailment) | **`DONE`** | Hoàn tất 100% Track 1 (`33` chat cases + `9` HTTP edge + `6` RAGChecker LLM Entailment), `0` lỗi local `429`, `100%` (`33/33`) citation range valid. |
| Thực thi Track 2 — Quiz Live A/B (State 3 vs State 2) | **`PARTIAL / BLOCKED (TPD)`** | `QUIZ-S3-01` đạt `5/5` verified (`9,793` tok = `1,958.6 tok/q`); tạm dừng sạch do upstream org TPD `200,000` cạn tại `74,376` tokens State 3. |
| Chuẩn bị đầy đủ 04 bảng Human QA (Study Topics + Live Chat + Live Quiz) | **`READY (PENDING HUMAN QA)`** | Toàn bộ cột `human_verdict` để trống trung thực, chờ QA Lead đánh giá. |
| Hồi quy đầy đủ, Live Runner Safety & Windows Reliability | **`DONE`** | **`557/557`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |

---

## 2. Cấu Hình Cuối Cùng & Xác Minh Chỉ Mục E5 (Final Architecture & Configuration)

- **Chunking:** `recursive_512_100` (`CHUNKING_STRATEGY="recursive"`, giữ `token_aware` tùy chọn qua cấu hình).
- **Embedding ưu tiên State 3:** `intfloat/multilingual-e5-small` (`dim=384`, `max_seq_length=512`, giấy phép MIT, tự động gắn prefix `"query: "` / `"passage: "` trong `backend/app/retrieval/embeddings.py`).
- **Retrieval & Reranker:** BM25 (`accent_insensitive=True`) + Dense Cosine + RRF (`k=60`) + `BAAI/bge-reranker-v2-m3` (`candidate_top_k=20`, `reranker_max_length=256`).
- **Context Packing:** `max_context_tokens=2048`, `max_passages=10`, lọc trùng lặp gần đúng (`_near_duplicate()`, ngưỡng `>=0.80`).
- **Xác minh chỉ mục cô lập & Rollback (`.local-qa/state3/s3_preflight_verification.json`):**
  - Chỉ mục E5: `.local-qa/state3/qdrant_e5_small_recursive_512/` (`eval_e5_small_recursive_512`), `6,366` points, `54` tài liệu, `100%` nhãn `embedding_model="intfloat/multilingual-e5-small"`.
  - Chặn trộn vector: `check_model(c_e5, wrong_minilm_cfg)` ném `ValueError` thành công (`vector_mixing_blocked_by_check_model=true`).
  - Rollback MiniLM: `.local-qa/round3/qdrant_eval_reconstructed/` (`19,756` points) nguyên vẹn, `rollback_check_model_pass=true`.

---

## 3. Ánh Xạ 5 Bài Báo Nghiên Cứu (Đã Hiệu Đính Quy Chiếu Paper 04)

| Nguồn | Ý tưởng gốc từ bài báo / Thích nghi kỹ thuật | Tệp mã nguồn |
|---|---|---|
| **Paper 01 — Rewrite-Retrieve-Read** | Viết lại truy vấn hội thoại có điều kiện (`0` LLM call mặc định cho câu độc lập, bảo toàn topic switch, tách bạch lịch sử khỏi bằng chứng). | `query_rewriter.py`, `request_flow.py`, `frontend/screens/chat_ui.py` |
| **Paper 02 — RAGChecker** | Chẩn đoán tách biệt Retriever (`Claim Recall`, `Context Precision`) và Generator (`Faithfulness`, `Context Utilization`, `NS(I)`, `NS(II)`, `Hallucination`, `Self-Knowledge`); tách bạch `ragchecker_llm_entailment` vs `heuristic_lexical_proxy`. | `evaluation/diagnostics/ragchecker_adapter.py`, `chat_retrieval.py`, `rag_engine.py` |
| **Paper 03 — ConQuer** | Sinh câu hỏi trắc nghiệm theo khái niệm từ Shared Concept Inventory (`Question Blueprint`) và nén ngữ cảnh theo từng giai đoạn. | `quiz_blueprint.py`, `quiz_generator.py`, `quiz.py` |
| **Paper 04 — Answer Planning before Question Generation** | **Hoạch định đáp án/khái niệm mục tiêu trước khi sinh câu hỏi** (blueprint slot & target attribute trước bước draft). *(Ghi chú hiệu đính: Bộ xác minh tất định thuần Python `quiz_solvers.py` là **thích nghi kỹ thuật riêng của dự án — project-specific engineering adaptation**, không quy nhầm là đóng góp của Paper 04.)* | `quiz_blueprint.py` *(Paper 04)*; `quiz_solvers.py` *(project-specific adaptation)* |
| **Paper 05 — GlossEx / Term Extraction** | Trích xuất danh mục khái niệm DSA chuẩn hóa (`0` LLM call), phân loại bằng chứng riêng theo từng khái niệm (`supported` vs `mentioned_only`), lọc TOC-only. | `concept_inventory.py`, `study_topics.py`, `frontend/screens/revision_ui.py` |

---

## 4. Kết Quả Thực Nghiệm Core RAG (54 Tài Liệu / 40 Câu Hỏi)

| Cấu hình (toàn bộ 40 câu hỏi) | Chunks | Trunc `>max_len` | Graded `nDCG@5` | Span `nDCG@5` | `EvRec@5` | `CompEv@5` | `CompEv@15` | `Pack2048 CompEv` | `p50 (ms)` | `p95 (ms)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=512`) | `6,366` | `43.20%` | `0.7039`* | `0.6592` | `0.7375` | `0.5250` | — | `0.6250` | `10,322.4` | `14,989.6` |
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=256`) | `6,366` | `43.20%` | `0.6861` | `0.6422` | `0.7167` | `0.4750` | `0.7000` | `0.5500` | `9,163.9` | `10,685.5` |
| `MiniLM (128)` + `token_aware_112` (`pool=30, ml=512`) | `9,763` | **`0.00%`** | N/A | `0.6312` | `0.6333` | `0.4000` | — | `0.4250` | `6,639.0` | `7,242.7` |
| **`E5-small (512)` + `recursive_512` (`pool=20, ml=256`)** | `6,366` | **`0.00%`** | `0.6780` | **`0.6525`** | `0.7167` | **`0.5250`** | **`0.7500`** | **`0.6500`** | **`6,040.5`** | **`6,837.6`** |

**Trade-off trình Owner/QA phê duyệt chính thức (không tự miễn trừ):**
- `Graded nDCG@5`: `0.6780` so với mục tiêu `0.70` (do hiệu ứng pooling bias từ nhãn Stage 03 chỉ chấm pool MiniLM; trên `Span nDCG@5` không thiên lệch, `E5-small` thắng MiniLM `0.6525 > 0.6422`).
- `Packed-2048 Complete Evidence`: `65.00%` so với mục tiêu `70%` (tăng `+10%` so với MiniLM `55.00%`; `Complete Evidence@15` đạt `75.00%`).

---

## 5. Xác Minh Chatbot (Offline + Live A/B Thực Tế)

**Nguồn live:** `.local-qa/state3/state3_live_ab_results.jsonl`, `.local-qa/state3/s3_live_ab_summary.json`, `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
- **Chat Budget A/B (`1024` vs `2048` trên 8 câu đại diện × 2 = 16 ca live):** `8/8` `llm` ở `1024` và `8/8` `llm` ở `2048`.
- **Citation Range Validity (toàn bộ 33 câu chat live):** **`100.00%`** (`33/33`, `0` trích dẫn ngoài phạm vi đoạn bằng chứng đóng gói).
- **Negative Controls (11 ca qua `/api/chat`):** **`8/8` ca gốc abstain với `0` LLM tokens (`100%`)**, `HO-11` (Transformer) abstain, `HO-12` (Prompt injection) abstain; `HO-10` (Kruskal) rơi về `extractive` do khớp từ khóa `"cây khung nhỏ nhất"` (Minimum Spanning Tree).
- **HTTP Edge Cases:** `8/9` PASS (`HTTP-03` 2,500 ký tự trả `200` do `ChatRequest.query` chưa siết `max_length=2000`).
- **Paraphrase Robustness (`ROB_PARA_01–03` live):** `ROB_PARA_03` (`llm`, `2` cites), `ROB_PARA_02` (`extractive`, `3` cites), `ROB_PARA_01` (`abstained`) -> **`1/3 llm` (chưa đạt mục tiêu `3/3` live)**.
- **Multi-Turn Live:** `MT-HO07` (`llm`, `1` cite), `MT-SWITCH` (`extractive`, `2` cites), `MT-HO06` (`abstained` live dù offline `12/12` coreference tests PASS).
- **RAGChecker True LLM Entailment (`ragchecker_llm_entailment`, tách bạch hoàn toàn với `heuristic_lexical_proxy`):**
  - Đã chấm live `6/6` ca (`Q001`, `Q015`, `Q030` × `1024`/`2048`, tổng `19,133` tokens):
    - `Q001`: `1024` faith=`0.6667`, recall=`1.0` -> `2048` faith=`1.0`, recall=`1.0`
    - `Q015`: `1024` faith=`1.0`, recall=`0.5` -> `2048` faith=`0.6667`, recall=`0.5`
    - `Q030`: `1024` faith=`0.3333`, recall=`1.0` -> `2048` faith=`0.3333`, recall=`1.0`
    - Trung bình 3 cặp: `1024` faith=`0.6667`, recall=`0.8333` vs `2048` faith=`0.6667`, recall=`0.8333`.

---

## 6. Hiệu Suất & Chất Lượng Quiz (Offline + Live A/B Thực Tế)

- **Offline controlled benchmark (5 chủ đề × 5 câu, đủ 3 bước):** State 2 `1,819.6` -> State 3 `1,118.8` tok/câu (**`-38.51%`**, đạt `>=30%` offline).
- **Phát hiện & sửa lỗi live schema Groq:** Đợt chạy live đầu tiên phát hiện `Candidate.problem_spec: dict | None` sinh `additionalProperties: true` bị Groq strict `json_schema` từ chối (HTTP 400). Đã sửa sang `PrivateAttr` trong `quiz_generator.py`.
- **Kết quả Live Quiz thực tế (trước khi cạn org TPD):**
  - **`QUIZ-S3-01 (Binary Search Tree)`:** **`5/5` câu xác minh sạch** (`9,793` tokens thực tế = **`1,958.6` tokens/câu**).
  - **`QUIZ-S2-01` & 7 chủ đề còn lại (`AVL`, `Quick Sort`, `Merge Sort`, `Dijkstra`, `BFS & DFS`, `Hash Table`, `Stack & Queue`):** Tạm dừng sạch do upstream Groq org đạt trần `200,000` TPD (`stop_reason: UPSTREAM_TPD_EXHAUSTED`). Chưa đủ dữ liệu live đối xứng để kết luận mục tiêu `>=6/8` `5/5`, `>=32/40` verified và `-30%` provider tokens thực tế.

---

## 7. Nền Tảng Bằng Chứng Study Topics & Trạng Thái Human QA

- **Kiểm toán 54 tài liệu (`6,366` chunks, `0` LLM calls):** `65` khái niệm (`59 supported`, `6 mentioned_only`, `0` rỗng nguồn, `0` TOC-only `supported`, `Kruskal = 0` hits); quét độc lập phát hiện `7` khái niệm phụ có mặt trong corpus (`Disjoint Set / Union-Find`, `Adjacency Matrix`, `Adjacency List`, `Memoization`, `Knapsack`, `KMP`, `SCC`).
- **Kiểm toán tự động (trước Human QA):** `est_Precision = 1.0000`, `est_Recall = 0.9028`, `est_F1 = 0.9489`.
- **Trạng thái Human QA:** **`PENDING HUMAN QA`** — 04 tệp CSV đã xuất đầy đủ với cột `human_verdict` để trống chờ QA Lead chấm thực sự (không giả mạo chữ ký):
  - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`
  - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`
  - `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
  - `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`

---

## 8. Kết Quả Kiểm Thử Hồi Quy (Final Selected Candidate)

- **`pytest tests`:** **`557 passed, 0 failed`**
- **Live runner safety tests:** **`16/16 passed`**
- **Windows reliability (`10x` liên tiếp):** **`10/10 PASS`**
- **Môi trường & định dạng:** `pip check` sạch; `git diff --check` sạch.

---

## 9. Thống Kê Ngân Sách Live Thực Tế (Persistent State 3 Ledger)

**Sổ ngân sách độc lập:** `.local-qa/state3/state3_live_budget_ledger.json` *(không động chạm hay reset sổ ngân sách State 2)*.

| Hạng mục ngân sách | Mức cấp phép | Thực tế đã dùng (Ngày 1) | Còn lại |
|---|---:|---:|---:|
| Cumulative Token Cap | `240,000` | **`74,376`** (`30.99%`) | `165,624` |
| Daily Execution Cap | `100,000` | **`74,376`** (`74.38%`) | `25,624` *(upstream org TPD `200k` đã cạn)* |
| Cumulative Provider-Call Cap | `140` | **`95`** (`67.86%`) | `45` |
| Local Rate-Limit Failures (`429`) | `0` tránh được | **`0`** | — |

---

## 10. Ma Trận Nghiệm Thu Cuối Cùng (Final Acceptance Matrix)

| # | Tiêu chí | Mục tiêu | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| 1 | Embedding truncation (`E5-small`) | `<= 10%` | **`0.00%`** (`0/6,366`) | **`PASS`** |
| 2 | `nDCG@5` (comparable) | `>= 0.70` | `0.6780` (graded, pooling bias); `Span nDCG@5 = 0.6525 > MiniLM 0.6422` | **`TRADE-OFF PENDING APPROVAL`** |
| 3 | Complete Evidence | `>= 70%` | `@15 = 75.00%` (`PASS`); `Pack2048 = 65.00%` (`+10%` vs MiniLM) | **`TRADE-OFF PENDING APPROVAL`** |
| 4 | Chat `1024` vs `2048` & Citations | `100%` valid | `16/16 llm`, **`100%` (`33/33`) citation valid**, `6/6` LLM Entailment | **`PASS (PENDING HUMAN QA)`** |
| 5 | Negative controls (`8` gốc) & HTTP edge (`9`) | `8/8`, `9/9` | **`8/8` neg abstained (`0` tok)**; HTTP `8/9` (`HTTP-03` 2500-char `200`) | **`PARTIAL`** |
| 6 | Paraphrase `ROB_PARA_01–03` live | `3/3` | `1/3 llm`, `1/3 extractive`, `1/3 abstained` | **`NOT MET LIVE`** |
| 7 | Study Topics (`P>=85%`, `R>=75%`, `TOC=0`, `LLM=0`) | Đủ 4 ngưỡng | `TOC=0`, `LLM=0`, `est_P=100%`, `est_R=90.28%` | **`PENDING HUMAN QA`** |
| 8 | Quiz Live (`>=6/8` `5/5`, `>=32/40`, `-30%` tok) | Đủ 3 ngưỡng | `1/8` State 3 (`5/5`, `1,958.6 tok/q`); còn lại dừng do upstream TPD | **`BLOCKED (UPSTREAM TPD)`** |
| 9 | Regression (`557`), Runner (`16`), Windows (`10/10`) | `100%` | **`557/557`**, **`16/16`**, **`10/10`** | **`PASS`** |

---

## 11. Hạn Chế Đã Biết (Known Limitations)

1. **Upstream Groq Org TPD (`200,000`/ngày)** bị chia sẻ cấp tổ chức nên chạm ngưỡng sớm tại `74,376` tokens State 3 trước khi hoàn tất Track 2 Quiz A/B.
2. **`ROB_PARA_01` & `MT-HO06` bị abstain ở đường dẫn live** (mặc dù offline coreference & planning PASS), và `NEG-HO10` (Kruskal) rơi về `extractive` do khớp `"cây khung nhỏ nhất"`.
3. **Human QA thủ công** chưa có chữ ký thật từ QA Lead cho cả Study Topics và Live Chat/Quiz.

---

## 12. Điều Kiện Gỡ `BLOCKED` & Bàn Giao State 4

Để chuyển từ **`BLOCKED`** sang quyết định nghiệm thu cuối cùng (và chuẩn bị checkpoint mở State 4):
1. **Nối tiếp Track 2 (Quiz Live A/B)** khi khung TPD ngày mới của Groq reset (sử dụng đúng lệnh `D:\DSA-State2-Review\.venv\Scripts\python.exe .local-qa\state3\s3_live_ab_runner.py` — tự động nối tiếp từ `QUIZ-S2-01` trên cùng sổ `state3_live_budget_ledger.json`, không lặp lại bất kỳ ca nào đã xong).
2. **QA Lead hoàn tất chấm tay** 04 tệp CSV trong `.local-qa/state3/`.
3. **Project Owner quyết định chính thức** về trade-off `Graded nDCG@5 (0.6780)` / `Pack2048 (65%)` và xử lý `ROB_PARA_01` / `MT-HO06` trước khi cho phép merge `feat/state-3-rag-optimization` vào `main` hoặc mở State 4 (tập held-out mới `state4_fresh_heldout_set.jsonl` đã sẵn sàng).
