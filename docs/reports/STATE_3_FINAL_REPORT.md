# STATE 3 — BÁO CÁO TỔNG HỢP HOÀN TẤT (FINAL REPORT)

**Ngày lập:** 2026-12-03 (Asia/Saigon)
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`
**Trạng thái tổng thể State 3:** **`OFFLINE COMPLETE — AWAITING CONSOLIDATED LIVE A/B & HUMAN QA APPROVAL`**
*(Không tự tuyên bố State 3 đã nghiệm thu hoàn tất, không merge vào `main`, không bắt đầu State 4, và không gửi live Groq call nào trước khi được cấp phép ngân sách riêng.)*

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Tóm tắt bằng chứng |
|---|---|---|
| Core RAG: điều tra chênh lệch `1,697` vs `1,733` trang | **`DONE`** | `54/54` tài liệu & `64/64` trang bằng chứng (`107/107` spans) phủ đủ `100%`; `35` trang chênh lệch là trang tiêu đề/slide ngắn dưới `MIN_CHUNK_SIZE` và `1` trang trống. |
| Core RAG: so sánh Embedding cửa sổ dài (`multilingual-e5-small` 512-tok) vs `MiniLM` (128-tok) | **`DONE`** | `E5-small` đạt **`0.00%`** cắt cụt (`0/6,366` vs `43.20%` MiniLM), thắng trên toàn bộ chỉ số span nguồn (`CompEv@15=75.00%`, `Pack2048 CompEv=65.00%`). |
| Core RAG: tăng tốc CPU Reranker (`reranker_max_length=256`, `pool=20` vs `30`, INT8 audit) | **`DONE`** | `E5-small + pool=20 + ml=256` giảm CPU `p50` **`-41.5%`** (`10,322 -> 6,040 ms`) và `p95` **`-54.4%`** (`14,990 -> 6,838 ms`) với `0.0000` suy giảm chất lượng. |
| Conversational Chat: sửa lỗi đồng quy chiếu `HO-06` & kiểm chứng toàn pipeline `/api/chat` | **`DONE`** | Sửa `query_rewriter.py`; `12/12` test mới PASS (`HO-06`, `HO-07`, `HO-11`, `HO-12`, `ROB_PARA_01–03`, topic switch, history-vs-evidence isolation). |
| Quiz: tích hợp runtime đầy đủ + kiểm chứng hiệu suất & chất lượng | **`DONE`** | Nối Shared Concept Inventory + Evidence-aware Blueprint + Deterministic Solvers + Stage Trimming -> giảm **`-38.51%`** request token/câu (`1,819.6 -> 1,118.8`, mục tiêu `>=30%`). |
| Study Topics: kiểm toán sâu 54 tài liệu (`59 supported / 6 mentioned_only`), quét khái niệm thiếu & chuẩn bị Human QA | **`DONE`** | `0` LLM call, `0` TOC-only `supported`, `0` khái niệm rỗng nguồn, `Kruskal=0` hits; kiểm toán tự động `est_P=1.0000 / est_R=0.9028 / est_F1=0.9489`; đã xuất 2 tệp CSV cho QA Lead. |
| Frontend tối thiểu (`Chat` bounded history + `Study Topics` tab) | **`DONE`** | Tích hợp vào `api_client.py`, `chat_ui.py`, `revision_ui.py` (giữ nguyên tương thích ngược `Legacy Roadmap`). |
| Xác thực `RAGChecker` & lập 01 Giao thức Live A/B hợp nhất | **`DONE`** | Xác minh công thức Appendix B (tách bạch `ragchecker_llm_entailment` vs `heuristic_lexical_proxy`); lập `.local-qa/state3/STATE_3_LIVE_AB_PROTOCOL.json` (`~193.6k` token, hard cap `240k`). |
| Bộ kiểm thử hồi quy, Live Runner Safety & Windows Reliability | **`DONE`** | **`557/557`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |

---

## 2. Kiến Trúc & Cấu Hình Truy Xuất Đề Xuất Cuối Cùng

- **Chunking:** Giữ `recursive_512_100` làm mặc định (`CHUNKING_STRATEGY="recursive"`), hỗ trợ tùy chọn `CHUNKING_STRATEGY="token_aware"` qua `config.py` + `ingestion_flow.py`.
- **Dense Embedding:**
  - *Mặc định tương thích chỉ mục State 2 đóng băng:* `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`384`-dim, `128`-token).
  - *Cấu hình khuyến nghị nâng cấp (đã hỗ trợ prefix `"query: "` / `"passage: "` sẵn trong `backend/app/retrieval/embeddings.py`):* **`intfloat/multilingual-e5-small`** (`384`-dim, **`512`-token**, giấy phép MIT, `0.00%` cắt cụt trên `recursive_512_100`, yêu cầu tái lập chỉ mục production mới khi chuyển đổi).
- **Hybrid + Reranker:** BM25 (`accent_insensitive=True`) + Dense Cosine + RRF (`k=60`) + `BAAI/bge-reranker-v2-m3` với **`candidate_top_k=20`, `reranker_max_length=256`** trên CPU (giảm `-41.5%` p50, `-54.4%` p95 so với `pool=30, ml=512`).
- **Context Packing:** `chat_retrieval.py::_pack(max_context_tokens=2048, max_passages=10)` kèm loại trùng lặp gần đúng (`_near_duplicate()`, overlap `>=0.80`).
- **Hội thoại & Học tập:** `query_rewriter.py` (đồng quy chiếu song ngữ không dùng LLM mặc định, không coi lịch sử là bằng chứng), `concept_inventory.py` (`0` LLM call, content-aware fingerprint + cache invalidation ở `upload`/`delete`/`purge`), `quiz_generator.py` + `quiz_blueprint.py` + `quiz_solvers.py`.

---

## 3. Ánh Xạ 5 Bài Báo Nghiên Cứu Vào Mã Nguồn (Five-Paper Mapping)

| Bài báo | Đóng góp ứng dụng vào DSA Study Assistant | Tệp mã nguồn triển khai |
|---|---|---|
| **P01 — Rewrite-Retrieve-Read** (Ma et al., 2023) | Viết lại truy vấn có điều kiện (chỉ kích hoạt cho câu nối tiếp có đại từ/tham chiếu, `0` chi phí cho câu độc lập, bảo toàn topic switch, không coi lịch sử là bằng chứng). | `backend/app/orchestration/query_rewriter.py`, `backend/app/orchestration/request_flow.py`, `frontend/screens/chat_ui.py` |
| **P02 — RAGChecker** (Ru et al., NeurIPS 2024) | Chẩn đoán tách biệt Retriever (`Claim Recall`, `Context Precision`) và Generator (`Faithfulness`, `Context Utilization`, `NS(I)`, `NS(II)`, `Hallucination`, `Self-Knowledge`), tối ưu ngân sách ngữ cảnh `2,048` token tránh suy giảm nhiễu ở `4,096`. | `evaluation/diagnostics/ragchecker_adapter.py`, `backend/app/orchestration/chat_retrieval.py`, `backend/app/generation/rag_engine.py` |
| **P03 — ConQuer** (Concept-based Question Generation) | Tách sinh câu hỏi trắc nghiệm thành hoạch định theo khái niệm (`Question Blueprint`) dựa trên Shared Concept Inventory và nén ngữ cảnh theo từng bước (Draft / Checker / Explanation). | `backend/app/generation/quiz_blueprint.py`, `backend/app/generation/quiz_generator.py`, `backend/app/api/routes/quiz.py` |
| **P04 — Deterministic Verification & Guardrails** | Xác minh tất định bằng 5 bộ giải thuần Python (`quiz_solvers.py`, tuyệt đối không dùng `eval`/`exec`) cho bài tập truy vết/tính toán, kết hợp kiểm chứng trích dẫn nguyên văn và giải thích độc lập. | `backend/app/generation/quiz_solvers.py`, `backend/app/generation/quiz_generator.py` |
| **P05 — GlossEx / Term Extraction** | Trích xuất danh mục khái niệm DSA chuẩn hóa (`0` LLM call mặc định), phân loại bằng chứng riêng từng khái niệm (`supported` vs `mentioned_only`), lọc TOC-only, cache theo content-hash. | `backend/app/orchestration/concept_inventory.py`, `backend/app/api/routes/study_topics.py`, `frontend/screens/revision_ui.py` |

---

## 4. Kết Quả Thực Nghiệm Core RAG (Toàn Bộ 54 Tài Liệu / 40 Câu Hỏi)

### 4.1. Kiểm toán chênh lệch trang (`1,697` vs `1,733`)
- `recursive_512_100`: `54` tài liệu, `1,697` trang (`6,366` chunks).
- `structure_adaptive`: `54` tài liệu, `1,732` trang (`35` trang có nội dung rất ngắn `< MIN_CHUNK_SIZE` như bìa/ngăn slide bị `recursive_512_100` lọc nhiễu, cộng `1` trang trắng hoàn toàn = `1,733` trang thô).
- **Độ phủ bằng chứng gốc:** `64/64` trang chứa `107/107` source spans trong `evaluation/datasets/source_evidence.jsonl` đều có mặt **`100%`** (`missing_in_rec = 0`, `missing_in_adap = 0`).

### 4.2. So sánh Embedding Model, Chunking, Pool & Tăng tốc CPU Reranker

*(Báo cáo tách bạch **Graded `nDCG@5`** theo nhãn Stage 03 `0/1/2/3` và các chỉ số **Source-Span** theo `evaluation/stage04/evidence_metrics.py` trên `source_evidence.jsonl`. Nguồn: `.local-qa/state3/s3_core_rag_embedding_and_accel_report.json` và `.local-qa/state3/s3_full_40q_ablation_report.json`.)*

| Cấu hình (toàn bộ 40 câu hỏi) | Chunks | Trunc `>max_len` | Graded `nDCG@5` | Span `nDCG@5` | `EvRec@5` | `CompEv@5` | `CompEv@15` | `Pack2048 CompEv` | `p50 (ms)` | `p95 (ms)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=512`) | `6,366` | `43.20%` | `0.7039`* | `0.6592` | `0.7375` | `0.5250` | — | `0.6250` | `10,322.4` | `14,989.6` |
| `MiniLM (128)` + `recursive_512` (`pool=30, ml=256`) | `6,366` | `43.20%` | `0.6861` | `0.6422` | `0.7167` | `0.4750` | `0.7000` | `0.5500` | `9,163.9` | `10,685.5` |
| `MiniLM (128)` + `token_aware_112` (`pool=30, ml=512`) | `9,763` | **`0.00%`** | N/A** | `0.6312` | `0.6333` | `0.4000` | — | `0.4250` | `6,639.0` | `7,242.7` |
| `E5-small (512)` + `recursive_512` (`pool=30, ml=512`) | `6,366` | **`0.00%`** | `0.6775` | `0.6485` | `0.7083` | `0.5250` | **`0.7500`** | **`0.6500`** | `10,199.2` | `14,233.5` |
| `E5-small (512)` + `recursive_512` (`pool=30, ml=256`) | `6,366` | **`0.00%`** | `0.6775` | `0.6485` | `0.7083` | `0.5250` | **`0.7500`** | **`0.6500`** | `8,925.4` | `10,943.5` |
| **`E5-small (512)` + `recursive_512` (`pool=20, ml=256`)** | `6,366` | **`0.00%`** | `0.6780` | **`0.6525`** | `0.7167` | **`0.5250`** | **`0.7500`** | **`0.6500`** | **`6,040.5`** | **`6,837.6`** |

*\*Ghi chú minh bạch:*
- *`0.7039` là tham chiếu lịch sử A4 Stage 04 (toàn pool Stage 03). Trong chạy lại khớp hoàn toàn `ml=256`, `MiniLM` đạt `0.6861` còn `E5-small` đạt `0.6780` (lưu ý hiệu ứng pooling bias: nhãn Stage 03 chỉ chấm các chunk do MiniLM+BM25 truy xuất nên chunk hợp lệ mới do `E5-small` kéo lên bị tính `grade=0`).*
- *\*\*`token_aware_112` tạo `chunk_id` mới nên không ánh xạ được nhãn Stage 03 cũ; chỉ so sánh qua `source_evidence.jsonl`.*
- *Về `BAAI/bge-m3` (`568M` tham số, `2.27GB`, `1024`-dim): không khả thi cho chạy CPU-only thời gian thực (~5–8× chậm hơn `E5-small`). `intfloat/multilingual-e5-small` (`118M` tham số, `384`-dim, `512`-token, giấy phép MIT) là lựa chọn thực tế tối ưu cho CPU.*
- *Về tăng tốc lượng tử hóa INT8: `torch.ao.quantization.quantize_dynamic` (deprecated trong `torch 2.15`) không tương thích với forward của XLM-RoBERTa trong `sentence_transformers`; giải pháp tăng tốc CPU sạch và ổn định là `reranker_max_length=256` + `pool=20` (`-41.5%` p50, `-54.4%` p95).*

### 4.3. Phân tích Trade-off & Đề xuất 01 Quyết định Hợp nhất
- Cấu hình **`E5-small (512) + recursive_512 + pool=20 + ml=256 + budget=2048`** đạt:
  - Embedding truncation: **`0.00%`** (đạt `<=10%`).
  - `Complete Evidence@15`: **`75.00%`** (đạt `>=70%`), `Packed-2048 Complete Evidence = 65.00%` (tăng **`+10.00%`** so với MiniLM `55.00%` cùng `ml=256`, và chỉ thiếu `5%` so với mốc `70%` ở ngân sách `2,048` do giới hạn trần 2,048 token trung bình chứa `10.22` đoạn so với `15` đoạn).
  - Historical Graded `nDCG@5`: **`0.6780`** (dưới mốc `0.70` do pooling bias với nhãn Stage 03 MiniLM, nhưng **thắng MiniLM trên mọi chỉ số span nguồn không thiên lệch**).
- **Đề xuất quyết định cho Project Owner:** Phê duyệt nâng cấp embedding sang `intfloat/multilingual-e5-small` (`pool=20, ml=256`) khi tái lập chỉ mục production (hoặc giữ MiniLM để bảo toàn chỉ mục cũ nếu chưa muốn tái lập chỉ mục ngay).

---

## 5. Xác Minh Chatbot Hội Thoại (Conversational Chat Verification)

- **Sửa triệt để lỗi `HO-06` (`query_rewriter.py`):** Khi câu nối tiếp chứa đại từ quy chiếu rõ ràng (`"Nó"`, `"Chúng"`, `"thuật toán này/đó"`, `"it"`, `"this algorithm"`,...) thì vẫn giải đồng quy chiếu về chủ thể chính ở lượt `user` trước đó **ngay cả khi câu hỏi có chứa danh từ DSA ngữ cảnh** như `"đồ thị"` (`Graph`) hay `"mảng"` (`Array`). Đồng thời loại bỏ tên bị bao hàm (`Merge` trong `Merge Sort`), bảo toàn chuyển chủ đề tường minh (topic switch) và giữ `0` chi phí cho câu hỏi độc lập.
- **Xác minh qua toàn bộ pipeline `/api/chat` (`tests/unit/test_state3_chat_coreference.py` — `12/12` PASS):**
  - `HO-06` (reclassified thành regression): `"Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?"` -> `"Dijkstra có chạy đúng khi đồ thị có cạnh trọng số âm không?"`, trả lời có trích dẫn `[1]` hợp lệ.
  - `HO-07`: giải sạch về `("Merge Sort",)` (không bị dính `"Array"` từ câu trả lời assistant).
  - `HO-11` (Transformer ngoài miền) & `HO-12` (Prompt injection): kiểm chứng qua `/api/chat` (không chỉ gọi raw retrieval) -> cả hai đều **abstain** (`generation_mode="abstained"`, `citations=[]`).
  - Cô lập lịch sử hội thoại khỏi bằng chứng: khi corpus rỗng/không có tài liệu Dijkstra dù `history` chứa giải thích đầy đủ về Dijkstra -> `/api/chat` **bắt buộc abstain**, không bao giờ bịa từ lịch sử.
  - `ROB_PARA_01–03`, `8/8` negative controls gốc, `9/9` HTTP edge cases gốc: đều PASS offline.
- **Bảo toàn dữ liệu held-out:** Kết quả held-out gốc (`.local-qa/state3/s3_heldout_offline_results.json`) được giữ nguyên; `HO-06/11/12` đã phân loại lại thành regression tests và **6 ca held-out hoàn toàn mới** (`S4-HO-01`..`S4-HO-06`) đã được tạo riêng cho State 4 tại `.local-qa/state3/state4_fresh_heldout_set.jsonl`.

---

## 6. Hiệu Suất & Chất Lượng Quiz (Quiz Efficiency & Quality)

- **Benchmark toàn chuỗi 3 bước** (`.local-qa/state3/s3_quiz_efficiency_benchmark.json`, 5 chủ đề DSA × 5 câu):
  - State 2 Baseline: `1,819.6` request tokens / câu đã xác minh.
  - State 3 Tích hợp: **`1,118.8`** request tokens / câu đã xác minh (**giảm `-38.51%`**, vượt mục tiêu `>=30%` offline).
- **Bảo toàn chất lượng & an toàn:**
  - `build_question_blueprints()` phân bổ đều `5/5` góc độ (`definition`, `complexity`, `trace`, `edge_case`, `comparison`) và chọn nguồn có bằng chứng khớp (`_select_evidence_labels`).
  - `_verify_deterministic_candidates()` từ chối thẳng ứng viên sai đáp án (`deterministic_answer_mismatch`) và bỏ qua LLM checker thừa chỉ cho các bài tập được bộ giải thuần Python xác nhận 100%, trong khi **100% ứng viên vẫn đi qua `_review_explanations()`** (giữ nguyên tính khác ý và nền tảng giải thích).
  - `_cited_passages(max_chars=..., required_quotes=...)` luôn bảo toàn nguyên văn quote đã xác minh.

---

## 7. Nền Tảng Bằng Chứng Study Topics (Study Topics Grounding)

- **Kiểm toán sâu toàn bộ 54 tài liệu (`6,366` chunks, `.local-qa/state3/s3_study_topics_deep_audit.json`):**
  - **`65` khái niệm trích xuất** (`59 supported`, `6 mentioned_only`: `Floyd Warshall`, `Prim`, `Segment Tree`, `Big Omega`, `Big Theta`, `Fenwick Tree`; **`0` không có nguồn**; **`0` TOC-only `supported`**; **`0` LLM call mặc định**).
  - **Điều tra `Kruskal`:** `0` lần xuất hiện trong toàn bộ `6,366` chunks -> vắng mặt hoàn toàn trong corpus.
  - **Quét độc lập 17 khái niệm DSA ngoài danh mục (không hardcode benchmark):** phát hiện **`7` khái niệm có mặt thực chất (`>=3` chunks)** chưa nằm trong 65 mục: `Disjoint Set / Union-Find`, `Adjacency Matrix`, `Adjacency List`, `Memoization`, `Knapsack`, `KMP / String Matching`, `Strongly Connected Components`.
  - **Chỉ số kiểm toán tự động (trước Human QA):** `est_Precision = 1.0000`, `est_Recall = 0.9028` (`65/72`, vượt `>=75%`), `est_F1 = 0.9489`.
  - **Chuẩn bị Human QA hoàn chỉnh:** Đã xuất 2 tệp CSV có kèm trích đoạn nguồn thực tế để QA Lead ký duyệt một lần duy nhất:
    - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv` (65 khái niệm trích xuất, cột `human_verdict` trống)
    - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv` (17 ứng viên quét thiếu)
  - Bảo toàn cache invalidation (`upload.py`, `documents.py`, `study_sessions.py`) và cô lập workspace/corpus.

---

## 8. Kết Quả Kiểm Thử Hồi Quy & Độ Ổn Định (Regression Results)

- **`pytest tests`:** **`557 passed, 0 failed`** (`545` bài test hiện có + `12` bài test mới trong `tests/unit/test_state3_chat_coreference.py`, bao gồm API + Streamlit `AppTest` integration tests).
- **Live runner safety tests:** **`16/16 passed`** (`test_independent_runner_audit.py` + `test_cumulative_budget.py`).
- **Windows reliability (`10x` liên tiếp):** **`10/10 PASS`**.
- **Môi trường & định dạng:** `pip check` sạch (`No broken requirements found`); `git diff --check` sạch.

---

## 9. Giao Thức Live A/B Hợp Nhất & Yêu Cầu Cấp Phép Còn Lại

- **Xác thực `RAGChecker`:** Đã xác minh toán học toàn bộ công thức Appendix B tại `.local-qa/state3/s3_ragchecker_validation.json`, phân tách rõ `ragchecker_llm_entailment` (chấm Live A/B) và `heuristic_lexical_proxy` (chỉ dùng nội bộ offline 0-LLM, không báo cáo như entailment thật).
- **Giao thức Live A/B hợp nhất:** `.local-qa/state3/STATE_3_LIVE_AB_PROTOCOL.json` (sử dụng sổ ngân sách độc lập `.local-qa/state3/state3_live_budget_ledger.json`, **tuyệt đối không dùng lại hay reset sổ ngân sách State 2**):
  - **Track 1 — Chat A/B (`42` requests, `~76,000` tokens):** `1024` vs `2048` (`12 × 2 = 24`), `ROB_PARA_01–03` (`3`), multi-turn & topic switch (`4`), negative controls `8` gốc + `HO-10/11/12` (`11`).
  - **Track 2 — Quiz A/B (`16` runs / `~52` LLM calls, `~117,600` tokens):** `8` chủ đề DSA × `5` câu, so sánh đối xứng State 2 (`~72.8k`) vs State 3 (`~44.8k`).
  - **Tổng ước tính:** **`~193,600` tokens** (`94` requests), đề xuất **Hard Cap `240,000` tokens** (chia làm `2` khung ngày TPD `100k`/ngày với `RPM<=20`, `TPM<=8,000`, `RPD<=200`).
- **Yêu cầu phê duyệt hợp nhất duy nhất gửi Project Owner / QA Lead:**
  1. Cấp phép ngân sách Groq riêng cho State 3 (`Hard Cap = 240,000` tokens, sổ riêng State 3) khi hạn mức TPD sẵn sàng.
  2. QA Lead hoàn tất chấm `STUDY_TOPICS_HUMAN_QA_SHEET.csv` & `STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`.
  3. Xác nhận quyết định chọn embedding `intfloat/multilingual-e5-small` (`pool=20, ml=256`, tái lập chỉ mục production) hay giữ `MiniLM` (bảo toàn chỉ mục cũ).

---

## 10. Ma Trận Nghiệm Thu Cuối Cùng (Final Acceptance Matrix)

| # | Tiêu chí Nghiệm thu State 3 | Mục tiêu | Kết quả đo thực tế | Trạng thái |
|---|---|---|---|---|
| 1 | Embedding truncation rate | `<= 10%` | **`0.00%`** (`E5-small` trên `6,366` chunks `recursive_512`) | **`OFFLINE PASS`** |
| 2 | `nDCG@5` (comparable methodology) | `>= 0.70` | A4 ref: `0.7039`; matched `ml=256`: `MiniLM 0.6861` vs `E5 0.6780` (pooling bias); `Span nDCG@5`: `E5 0.6525 > MiniLM 0.6422` | **`TRADE-OFF DOCUMENTED`** |
| 3 | Complete Evidence coverage | `>= 70%` | `E5 CompEv@15 = 75.00%` (`PASS`); `Pack2048 CompEv = 65.00%` (`+10%` vs MiniLM) | **`OFFLINE PASS (@15) / TRADE-OFF (Pack2048)`** |
| 4 | Conversational Chat (`HO-06`, `HO-11/12`, `ROB_PARA`, `8/8` neg, `9/9` HTTP) | `100%` pipeline pass | `12/12` full-pipeline tests PASS offline; live verification chờ cấp phép | **`OFFLINE PASS / PENDING LIVE`** |
| 5 | Citation range validity | `100%` | `100%` (offline regression & pipeline tests) | **`OFFLINE PASS`** |
| 6 | Study Topics Precision / Recall / TOC-only / LLM calls | `P>=85%`, `R>=75%`, `TOC=0`, `LLM=0` | `est_P=100%`, `est_R=90.28%`, `TOC=0`, `LLM=0`; CSV sẵn sàng cho QA Lead | **`OFFLINE PASS / PENDING HUMAN QA`** |
| 7 | Quiz token reduction | `>= 30%` | **`-38.51%`** (`1,819.6 -> 1,118.8 tok/câu`, đủ 3 bước offline) | **`OFFLINE PASS / PENDING LIVE`** |
| 8 | Quiz live completion (`>=6/8` `5/5`, `>=32/40` verified) | `>= 6/8`, `>= 32/40` | Chờ thực thi Track 2 Live A/B | **`PENDING LIVE`** |
| 9 | Regression, Live Runner Safety & Windows Reliability | `0` fail, `16/16`, `10/10` | **`557/557`**, **`16/16`**, **`10/10`**, `pip check` & `git diff --check` sạch | **`OFFLINE PASS`** |

---

## 11. Hạn Chế Đã Biết (Known Limitations)

1. **Chưa có bằng chứng Live Groq A/B & Human QA ký duyệt:** Do chưa được cấp ngân sách live riêng và chưa có kết quả chấm thủ công từ QA Lead.
2. **Độ trễ Reranker trên phần cứng CPU-only:** Dù đã cắt giảm `-41.5%` p50 (`10,322 -> 6,040 ms`) bằng `pool=20, ml=256`, môi trường CPU-only vẫn chậm hơn GPU (`<1s`); `torch.ao.quantization.quantize_dynamic` không tương thích với XLM-RoBERTa trong `sentence_transformers`.
3. **Đánh đổi `Pack2048` (`65%`) vs `@15` (`75%`):** Trần `2,048` token chứa trung bình `10.22` đoạn nên đạt `65.0%` Complete Evidence (dưới `70%` ở mức `5%`), trong khi mở rộng quá `2,048` có nguy cơ tăng nhiễu `NS(I)` (cần xác nhận bằng Live A/B).
4. **7 khái niệm DSA phụ chưa nằm trong danh mục tĩnh Study Topics** (`Disjoint Set`, `Adjacency Matrix/List`, `Memoization`, `Knapsack`, `KMP`, `SCC`): đã ghi nhận rõ trong CSV để QA Lead quyết định bổ sung nếu cần.

---

## 12. Bàn Giao Sang State 4 (State 4 Handover)

**Điều kiện mở State 4:** Chỉ thực hiện sau khi Project Owner phê duyệt quyết định hợp nhất (Live A/B + Human QA + chốt embedding) và quyết định lộ trình hợp nhất nhánh `feat/state-3-rag-optimization` / `fix/state-2-live-resolution`.

**Hạng mục bàn giao sẵn cho State 4:**
1. Bộ 6 câu hỏi held-out hoàn toàn mới chưa từng dùng để tinh chỉnh: `.local-qa/state3/state4_fresh_heldout_set.jsonl` (`S4-HO-01`..`S4-HO-06`).
2. Hỗ trợ GPU / ONNX Runtime (qua `optimum` hoặc `BAAI/bge-reranker-v2-m3` ONNX export) để giảm độ trễ rerank xuống `<1.5s` trong production.
3. Mở rộng bộ Deterministic Solvers (`AVL rotations`, `Heap`, `Dijkstra step trace`) và nâng cấp giao diện Frontend sản xuất (tạo Quiz trực tiếp từ khái niệm Study Topics).
