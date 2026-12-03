# STATE 3 — BÁO CÁO NGHIỆM THU CUỐI CÙNG & BÀN GIAO (FINAL REPORT)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn nguyên vẹn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

> **PHÁN QUYẾT HỢP NHẤT (CONSOLIDATED VERDICT): `BLOCKED`**
>
> Toàn bộ mã nguồn tối ưu, 4 bản sửa lỗi live xác nhận (`ROB_PARA_01`, `MT-HO06`, `HO-10`, `HTTP-03`), schema chặt `ProblemSpec` tương thích Groq strict `json_schema` và bộ kiểm thử hồi quy (`561/561`, `16/16`, `10/10`) đã hoàn tất sạch. Tuy nhiên, không tuyên bố `GO` và không giả mạo chữ ký/miễn trừ ngưỡng vì 3 rào cản cụ thể còn lại:
> 1. **Upstream Groq Org TPD (`200,000` TPD/ngày) đã cạn** tại `74,376` tokens State 3 (giữ nguyên sổ `.local-qa/state3/state3_live_budget_ledger.json`), chặn hoàn tất `7` bài Quiz State 3, `8` bài Quiz State 2 và `3` ca Chat tái xác minh live (`ROB_PARA_01`, `MT-HO06`, `HO-10`).
> 2. **Cần điều chỉnh duy nhất trần số lượt gọi (không tăng trần token):** Ngân sách còn lại (`165,624` tokens) **đủ** cho phần live còn lại (`~114.5k–159.5k` tokens), nhưng số lượt gọi còn lại (`45` calls) thiếu so với ước tính **`48–63` calls** -> đề xuất **giữ nguyên trần `240,000` tokens** và **nâng trần provider calls từ `140` -> `165` (`+25` calls)**.
> 3. **Human QA thực sự chưa có chữ ký QA Lead:** 04 tệp CSV sẵn sàng với cột `human_verdict` để trống, cùng phê duyệt chính thức của Owner/QA cho trade-off `Graded nDCG@5 (0.6780)` / `Packed-2048 (65%)`.

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Cấu hình ưu tiên State 3 (`E5-small`, `recursive_512_100`, `pool=20`, `ml=256`, `budget=2048`) | **`DONE`** | `.local-qa/state3/s3_preflight_verification.json`: `6,366` points, `384`-dim, `54` docs, `check_model` PASS, chặn trộn vector MiniLM/E5, bảo toàn MiniLM `19,756` points để rollback. |
| Sửa 4 lỗi live xác nhận (`ROB_PARA_01`, `MT-HO06`, `HO-10`, `HTTP-03`) không hardcode | **`DONE (OFFLINE VERIFIED)`** | Sửa `contracts.py`, `rag_engine.py`, `chat_retrieval.py`; xác minh bằng trace thực tế trên chỉ mục E5 + `5` test hồi quy mới trong `test_state3_chat_coreference.py`. |
| Khôi phục xác minh tất định (`ProblemSpec`) qua Groq strict `json_schema` | **`DONE`** | Định nghĩa `ProblemSpec(BaseModel, extra="forbid")` dùng `edges: list[list[str]] | None`; `structured_rows(Candidate, "questions")` giữ nguyên `problem_spec` với `0` trường `additionalProperties: true`. |
| Track 1 — Chat Live A/B (`1024` vs `2048`, `ROB_PARA`, Multi-turn, Negative Controls, HTTP Edge, RAGChecker LLM Entailment) | **`DONE (3 CA CHỜ REVALIDATE)`** | Hoàn tất `33` chat cases + `9` HTTP edge + `6` RAGChecker LLM Entailment, `0` lỗi local `429`, `100%` (`33/33`) citation range valid; `3` ca (`ROB_PARA_01`, `MT-HO06`, `HO-10`) cần tái xác minh live sau sửa lỗi. |
| Track 2 — Quiz Live A/B (State 3 vs State 2) | **`BLOCKED (UPSTREAM TPD)`** | `QUIZ-S3-01` đạt `5/5` verified (`9,793` tok = `1,958.6 tok/q`); còn `7` State 3 + `8` State 2 chờ Groq org TPD reset. |
| Human QA (04 tệp CSV hiện có) | **`PENDING HUMAN QA`** | Cột `human_verdict` để trống trung thực, không giả mạo nhận xét hay chữ ký. |
| Bộ kiểm thử hồi quy, Live Runner Safety & Windows Reliability | **`DONE`** | **`561/561`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |

---

## 2. Cấu Hình Cuối Cùng & Chỉ Mục E5 (Final Configuration)

- **Chunking:** `recursive_512_100` (`CHUNKING_STRATEGY="recursive"`, giữ `token_aware` tùy chọn qua cấu hình).
- **Embedding ưu tiên State 3:** `intfloat/multilingual-e5-small` (`dim=384`, `max_seq_length=512`, giấy phép MIT, tự động áp prefix `"query: "` / `"passage: "` trong `backend/app/retrieval/embeddings.py`).
- **Retrieval & Reranker:** BM25 (`accent_insensitive=True`) + Dense Cosine + RRF (`k=60`) + `BAAI/bge-reranker-v2-m3` (`candidate_top_k=20`, `reranker_max_length=256`).
- **Context Packing:** `max_context_tokens=2048`, `max_passages=10`, lọc trùng lặp gần đúng (`_near_duplicate()`, ngưỡng `>=0.80`).
- **Tính toàn vẹn & Rollback:** Chỉ mục E5 `.local-qa/state3/qdrant_e5_small_recursive_512/` (`6,366` points, `54` docs) tách biệt hoàn toàn với chỉ mục MiniLM đóng băng `.local-qa/round3/qdrant_eval_reconstructed/` (`19,756` points), `check_model` chặn hoàn toàn trộn vector MiniLM/E5.

---

## 3. Ánh Xạ 5 Bài Báo Nghiên Cứu (Đã Hiệu Đính Quy Chiếu Paper 04)

| Nguồn | Đóng góp nghiên cứu / Thích nghi kỹ thuật | Tệp mã nguồn |
|---|---|---|
| **Paper 01 — Rewrite-Retrieve-Read** | Viết lại truy vấn hội thoại có điều kiện (`0` LLM call cho câu độc lập, bảo toàn topic switch, tách bạch lịch sử khỏi bằng chứng). | `query_rewriter.py`, `request_flow.py`, `frontend/screens/chat_ui.py` |
| **Paper 02 — RAGChecker** | Chẩn đoán tách biệt Retriever & Generator; tách bạch `ragchecker_llm_entailment` vs `heuristic_lexical_proxy`. | `evaluation/diagnostics/ragchecker_adapter.py`, `chat_retrieval.py`, `rag_engine.py` |
| **Paper 03 — ConQuer** | Sinh câu hỏi trắc nghiệm theo khái niệm từ Shared Concept Inventory (`Question Blueprint`) và nén ngữ cảnh theo từng giai đoạn. | `quiz_blueprint.py`, `quiz_generator.py`, `quiz.py` |
| **Paper 04 — Answer Planning before Question Generation** | Hoạch định đáp án/khái niệm mục tiêu trước khi sinh câu hỏi. *(Bộ xác minh tất định thuần Python `quiz_solvers.py` là **thích nghi kỹ thuật riêng của dự án — project-specific engineering adaptation**.)* | `quiz_blueprint.py` *(Paper 04)*; `quiz_solvers.py` *(project-specific adaptation)* |
| **Paper 05 — GlossEx / Term Extraction** | Trích xuất danh mục khái niệm DSA chuẩn hóa (`0` LLM call), phân loại bằng chứng riêng từng khái niệm (`supported` vs `mentioned_only`), lọc TOC-only. | `concept_inventory.py`, `study_topics.py`, `frontend/screens/revision_ui.py` |

---

## 4. Kết Quả Thực Nghiệm Core RAG & Trade-off (54 Tài Liệu / 40 Câu Hỏi)

| Cấu hình (toàn bộ 40 câu hỏi) | Chunks | Trunc `>max_len` | Graded `nDCG@5` | Span `nDCG@5` | `EvRec@5` | `CompEv@5` | `CompEv@15` | `Pack2048 CompEv` | `p50 (ms)` | `p95 (ms)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=512`) | `6,366` | `43.20%` | `0.7039`* | `0.6592` | `0.7375` | `0.5250` | — | `0.6250` | `10,322.4` | `14,989.6` |
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=256`) | `6,366` | `43.20%` | `0.6861` | `0.6422` | `0.7167` | `0.4750` | `0.7000` | `0.5500` | `9,163.9` | `10,685.5` |
| `MiniLM (128)` + `token_aware_112` (`pool=30, ml=512`) | `9,763` | **`0.00%`** | N/A | `0.6312` | `0.6333` | `0.4000` | — | `0.4250` | `6,639.0` | `7,242.7` |
| **`E5-small (512)` + `recursive_512` (`pool=20, ml=256`)** | `6,366` | **`0.00%`** | `0.6780` | **`0.6525`** | `0.7167` | **`0.5250`** | **`0.7500`** | **`0.6500`** | **`6,040.5`** | **`6,837.6`** |

**Trade-off trình Owner & QA phê duyệt chính thức (bảo lưu giá trị đo và mục tiêu gốc):**
- `Graded nDCG@5`: `0.6780` vs mục tiêu `0.70` (chịu pooling bias nhãn Stage 03 MiniLM; trên `Span nDCG@5` không thiên lệch, `E5-small` vượt MiniLM `0.6525 > 0.6422`).
- `Packed-2048 Complete Evidence`: `65.00%` vs mục tiêu `70%` (tăng `+10.00%` so với MiniLM `55.00%`; `Complete Evidence@15` đạt `75.00%`).

---

## 5. Xác Minh Chatbot & Xử Lý 4 Lỗi Live Xác Nhận

### 5.1. Đánh giá `ROB_PARA_02` theo độ đúng và tính có căn cứ (không chỉ theo `generation_mode`)
- Câu hỏi: *"Thuật toán chia mảng quanh phần tử chốt pivot có độ phức tạp trung bình bao nhiêu?"*
- Kết quả live (`extractive`, `3` trích dẫn): Trích đoạn `[1]` (`021_train_file_Vie.pdf:p33`, `score=0.807`) nêu trực tiếp và chính xác **Quick Sort — Trung bình: `O(n log n)`**, Tốt nhất `O(n log n)`, Xấu nhất `O(n^2)`. Về nội dung trả lời và căn cứ nguồn, câu trả lời **đúng sự thật và có căn cứ trực tiếp**, nhưng chế độ `extractive` kèm theo 2 đoạn nhiễu (`Merge Sort` `[2]` và `Linear Search` `[3]`).

### 5.2. Sửa nguyên nhân gốc 4 lỗi live (không hardcode câu hỏi benchmark)
1. **`HTTP-03` (`contracts.py`):** Bổ sung `max_length=2000` cho `ChatRequest.query` -> trả về `422 Unprocessable Entity` khi vượt 2,000 ký tự (test `test_http03_rejects_oversized_chat_query_with_422` PASS).
2. **`HO-10` Kruskal (`rag_engine.py`):** Khi LLM trả về `NO_EVIDENCE_MESSAGE` (`model_abstained=True`) và `coverage.missing` không rỗng ở truy vấn không phải so sánh (`intent != "comparison"`), trả thẳng `generation_mode="abstained"` (`citations=[]`) kèm thông báo thiếu chủ thể chính thay vì rơi sang `extractive` với các đoạn MST không chứa Kruskal (test `test_ho10_model_abstained_with_missing_primary_target_never_falls_back_to_extractive` PASS).
3. **`ROB_PARA_01` & `MT-HO06` (`chat_retrieval.py`):** Trên câu hỏi mô tả dài (`>=10` từ, không phải so sánh), khi mục tiêu đã có `>=1` đoạn khớp anchor nhưng mỏng (`<3` đoạn), giữ thêm tối đa `3 - len(accepted)` đoạn ngữ nghĩa cross-encoder độ tin cậy cao (`score >= 0.70`, không phải TOC, có khái niệm DSA) — không bao giờ mở khóa mục tiêu vắng mặt hoặc câu tra cứu ngắn.
   - Xác minh trace trên chỉ mục E5: `ROB_PARA_01` thu hồi được đúng đoạn phép quay tái cân bằng cây (`013_train_file_Vie.pdf:p22`, `score=0.868`); `MT-HO06` gán đúng đoạn ràng buộc trọng số không âm (`006_train_file_Vie.pdf:p40`, `score=0.897`) vào `Dijkstra`.
   - Cần tái xác minh live `3` ca (`ROB_PARA_01`, `MT-HO06`, `HO-10`) khi Groq TPD reset.

### 5.3. Kết quả Live Track 1 đã hoàn tất (không lặp lại)
- `1024` vs `2048`: `8/8` `llm` ở cả hai nhánh (`16/16`); Citation range validity: **`100.00%`** (`33/33`); Negative controls gốc: **`8/8` abstain (`0` tokens)**; `HO-11`/`HO-12` abstain.
- **RAGChecker True LLM Entailment (`ragchecker_llm_entailment`, tách bạch `heuristic_lexical_proxy`):** `6/6` ca live (`Q001`, `Q015`, `Q030` × `1024`/`2048`): trung bình `faithfulness = 0.6667`, `gt_recall = 0.8333` trên cả hai nhánh.

---

## 6. Quiz: Khôi Phục Xác Minh Tất Định Trên Groq Strict Schema & Hiệu Suất

- **Sửa lỗi `PrivateAttr`:** Thay `PrivateAttr` (vốn ẩn `problem_spec` khỏi Groq `json_schema` khiến `det=0` trên live) bằng Pydantic model chặt `ProblemSpec(BaseModel, extra="forbid")` trong `quiz_generator.py` với `edges: list[list[str]] | None` thay cho `dict` mở trong `quiz_solvers.py`. Đã kiểm chứng tự động (`test_candidate_problem_spec_strict_groq_json_schema_and_edges_solver`): `structured_rows(Candidate, "questions")` giữ `problem_spec`, `strict: True`, và **`0` trường `additionalProperties: True`**, bảo toàn đầy đủ xác minh solver tất định trên đường chạy live mà không gây HTTP 400.
- **Kết quả Offline & Live đã đo:**
  - Offline controlled (5 chủ đề × 5 câu): giảm **`-38.51%`** (`1,819.6 -> 1,118.8` tok/câu).
  - Live `QUIZ-S3-01 (Binary Search Tree)`: **`5/5` câu xác minh sạch** (`9,793` tokens = `1,958.6 tok/q`).
  - Còn `7` bài State 3 và `8` bài State 2 chờ nối tiếp khi Groq org TPD reset.

---

## 7. Study Topics & Trạng Thái Human QA

- **Kiểm toán 54 tài liệu (`6,366` chunks, `0` LLM calls):** `65` khái niệm (`59 supported`, `6 mentioned_only`, `0` rỗng nguồn, `0` TOC-only `supported`, `Kruskal=0` hits); quét độc lập phát hiện `7` khái niệm phụ trong corpus; kiểm toán tự động `est_P=1.0000`, `est_R=0.9028`, `est_F1=0.9489`.
- **04 tệp Human QA chờ QA Lead chấm thực sự (không giả mạo chữ ký):**
  - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`
  - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`
  - `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
  - `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`

---

## 8. Kết Quả Kiểm Thử Hồi Quy (Final Selected Candidate)

- **`pytest tests`:** **`561 passed, 0 failed`** (`+4` bài test hồi quy mới cho `HTTP-03`, `HO-10`, `ROB_PARA_01` semantic retention, và Groq strict `ProblemSpec` + `edges` solver).
- **Live runner safety tests:** **`16/16 passed`**
- **Windows reliability (`10x` liên tiếp):** **`10/10 PASS`**
- **Môi trường & định dạng:** `pip check` sạch; `git diff --check` sạch.

---

## 9. Tính Toán Lại Ngân Sách Live A/B & Đề Xuất Điều Chỉnh Hợp Nhất Duy Nhất

**Sổ ngân sách State 3 hiện tại (bảo toàn nguyên vẹn):** `.local-qa/state3/state3_live_budget_ledger.json`
- Đã dùng: **`74,376 / 240,000` tokens** (`30.99%`) | **`95 / 140` provider calls** (`67.86%`) | **`0` local `429` failures**.
- Còn lại theo cấp phép hiện tại: **`165,624` tokens** | **`45` provider calls** | Daily cap `100,000` tokens | `1` worker.

| Phần việc Live A/B còn lại (khi Groq org TPD reset) | Số ca | Ước tính Calls | Ước tính Tokens |
|---|---:|---:|---:|
| Tái xác minh Chat có mục tiêu (`ROB_PARA_01`, `MT-HO06`, `HO-10`; `HTTP-03` = `0` tok) | `3` | `3` | `~4,500` |
| Quiz State 3 còn lại (`7` chủ đề × `5` câu, `3–4` calls/bài) | `7` | `21–28` | `~45,000–65,000` |
| Quiz State 2 đối chứng (`8` chủ đề × `5` câu, `3–4` calls/bài) | `8` | `24–32` | `~65,000–90,000` |
| **Tổng nhu cầu còn lại** | **`18`** | **`48–63`** | **`~114,500–159,500`** |
| **So với ngân sách còn lại (`165,624` tok / `45` calls)** | — | **Thiếu `3–18` calls** | **ĐỦ trong trần `240k` (qua 2 ngày `100k`/ngày)** |

- **Đề xuất cấp phép hợp nhất duy nhất:** **Giữ nguyên trần `240,000` tokens**, chỉ nâng **trần cumulative provider calls từ `140` -> `165` (`+25` calls)** để hoàn tất toàn bộ 18 ca còn lại sau khi Groq org TPD reset mà không bị cắt sớm bởi call cap.

---

## 10. Ma Trận Nghiệm Thu Cuối Cùng (Final Acceptance Matrix)

| # | Tiêu chí | Mục tiêu | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| 1 | Embedding truncation (`E5-small`) | `<= 10%` | **`0.00%`** (`0/6,366`) | **`PASS`** |
| 2 | `nDCG@5` (comparable) | `>= 0.70` | `0.6780` (graded, pooling bias); `Span nDCG@5 = 0.6525 > MiniLM 0.6422` | **`TRADE-OFF PENDING OWNER/QA`** |
| 3 | Complete Evidence | `>= 70%` | `@15 = 75.00%` (`PASS`); `Pack2048 = 65.00%` (`+10%` vs MiniLM) | **`TRADE-OFF PENDING OWNER/QA`** |
| 4 | Chat `1024` vs `2048`, Citations, Negative Controls (`8`), HTTP Edge (`9`) | `100%` | `16/16 llm`, **`100%` (`33/33`) citation valid**, **`8/8` neg abstained**, `HTTP-03` & `HO-10` đã sửa (`561/561` PASS) | **`PASS OFFLINE / 3 CA CHỜ REVALIDATE LIVE`** |
| 5 | Paraphrase `ROB_PARA_01–03` & `MT-HO06` | `3/3`, multi-turn | `ROB_PARA_02` đúng & có căn cứ (`O(n log n)`); `ROB_PARA_01` & `MT-HO06` đã sửa gốc retrieval, chờ tái xác minh live | **`FIXED OFFLINE / PENDING LIVE REVALIDATION`** |
| 6 | Study Topics (`P>=85%`, `R>=75%`, `TOC=0`, `LLM=0`) | Đủ 4 ngưỡng | `TOC=0`, `LLM=0`, `est_P=100%`, `est_R=90.28%` | **`PENDING HUMAN QA`** |
| 7 | Quiz Live (`>=6/8` `5/5`, `>=32/40`, `-30%` tok, deterministic solver) | Đủ 4 ngưỡng | `ProblemSpec` strict schema đã sửa; `1/8` State 3 (`5/5`, `1,958.6 tok/q`); còn `7` S3 + `8` S2 chờ TPD reset | **`BLOCKED (UPSTREAM TPD + CALL CAP)`** |
| 8 | Regression (`561`), Runner (`16`), Windows (`10/10`) | `100%` | **`561/561`**, **`16/16`**, **`10/10`**, `pip check` & `git diff --check` sạch | **`PASS`** |

---

## 11. Hạn Chế Đã Biết & 12. Điều Kiện Gỡ `BLOCKED` / Bàn Giao State 4

1. **Khi Groq org TPD (`200,000`/ngày) reset & phê duyệt `+25` provider calls (`140 -> 165`, giữ nguyên `240,000` tokens):** chạy nối tiếp `s3_live_ab_runner.py` cho `3` ca Chat tái xác minh (`ROB_PARA_01`, `MT-HO06`, `HO-10`) + `7` Quiz State 3 + `8` Quiz State 2 trên cùng sổ `state3_live_budget_ledger.json` (không lặp ca đã xong).
2. **QA Lead hoàn tất chấm tay** 04 tệp CSV trong `.local-qa/state3/`.
3. **Owner & QA phê duyệt chính thức** trade-off `Graded nDCG@5 (0.6780)` / `Pack2048 (65%)` trước khi chuyển phán quyết sang `GO`, cho phép merge `feat/state-3-rag-optimization` vào `main`, và mở State 4 (tập held-out mới `state4_fresh_heldout_set.jsonl` đã sẵn sàng; nhánh State 2 đóng băng `13377120f7fe059acd267fc7e89d14d2c937c243` và `main` `ee1cb58f8ff75ae0342a391d791b51001881e8f7` được bảo toàn nguyên vẹn).
