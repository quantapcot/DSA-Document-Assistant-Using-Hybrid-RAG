# STATE 3 — BÁO CÁO NGHIỆM THU CUỐI CÙNG & BÀN GIAO (FINAL REPORT)

**Ngày cập nhật:** 2026-12-04 (Asia/Saigon)
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn nguyên vẹn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

> **PHÁN QUYẾT HỢP NHẤT CUỐI CÙNG (FINAL CONSOLIDATED VERDICT): `NO-GO`**
>
> Không phê duyệt merge State 3 vào `main` và không mở State 4. Dù **Core RAG (`E5-small`), Chatbot (`9/9` HTTP edge, `11/11` negative controls, `100%` citation validity, `3/3` paraphrases grounded), Study Topics (`0` LLM call, `0` TOC-only `supported`) và hồi quy (`561/561`, `16/16`, `10/10`)** đạt kết quả rất mạnh, **cổng nghiệm thu bắt buộc về hiệu suất Quiz trên môi trường live đã KHÔNG ĐẠT (FAIL) theo bằng chứng provider thực tế**:
> 1. **Quiz Live Token Efficiency FAIL (`+8.71%` tăng thay vì giảm `>= 30%`):** Trên 4 cặp chủ đề đối chứng hoàn chỉnh (`BST`, `AVL`, `Quick Sort`, `Merge Sort`), State 3 tiêu tốn **`3,394.1` tokens/câu đã xác minh** (`57,699` tok / `17` câu) so với State 2 **`3,122.2` tokens/câu** (`46,833` tok / `15` câu) — **tăng `+8.71%`** (kể cả cặp tốt nhất `QUIZ-01` trước khi thêm `ProblemSpec` cũng chỉ giảm `-22.68% < 30%`, còn 3 cặp có `ProblemSpec` tăng `+9.1%` đến `+31.0%`).
> 2. **Xác minh tất định live chưa kích hoạt (`deterministic_verified = 0`):** Groq strict `json_schema` chấp nhận 100% schema chặt `ProblemSpec` (`0` lỗi HTTP 400), nhưng mô hình `openai/gpt-oss-120b` xuất `problem_spec = null` trên toàn bộ các câu hỏi live, khiến không bỏ qua được lượt LLM checker nào trong khi lại cộng thêm chi phí schema + các lượt refill do `unsupported_excerpt` / `unsupported_explanation`.
> 3. **Còn tồn đọng bổ sung:** `MT-HO06` vẫn `abstained` trên live; `4` cặp Quiz còn lại (`05–08`) dừng sạch tại trần ngày 2 (`98,407 / 100,000` tokens); chưa có chữ ký Human QA thực tế trên 04 tệp CSV và chưa có phê duyệt chính thức cho trade-off `Graded nDCG@5 (0.6780)` / `Packed-2048 (65%)`.

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Cấu hình ưu tiên State 3 (`E5-small`, `recursive_512_100`, `pool=20`, `ml=256`, `budget=2048`) | **`DONE`** | `.local-qa/state3/s3_preflight_verification.json`: `6,366` points, `384`-dim, `54` docs, `check_model` PASS, chặn trộn vector MiniLM/E5, bảo toàn MiniLM `19,756` points để rollback. |
| Tái xác minh live 4 lỗi Chat/HTTP (`HTTP-03`, `NEG-HO10`, `ROB_PARA_01`, `MT-HO06`) | **`DONE (3/4 PASS, 1/4 ABSTAINED)`** | Ngày 2 live: `HTTP-03 = 422` (`9/9` HTTP PASS), `NEG-HO10 = abstained` (`11/11` neg controls PASS), `ROB_PARA_01 = llm` (`2` cites -> `3/3` paraphrases grounded); `MT-HO06` vẫn `abstained` live. |
| Kiểm chứng live `ProblemSpec` strict schema & Quiz A/B (State 3 vs State 2) | **`DONE (4 CẶP — FAIL GATE -30%)`** | Groq chấp nhận 100% `ProblemSpec` (`0` HTTP 400), nhưng `det=0` live và State 3 dùng `+8.71%` tokens/câu so với State 2; dừng sạch tại trần ngày `98,407 / 100,000` tokens. |
| Human QA (04 tệp CSV hiện có) | **`PENDING HUMAN QA`** | Cột `human_verdict` giữ trống trung thực cho QA Lead, không giả mạo nhận xét hay chữ ký. |
| Bộ kiểm thử hồi quy, Live Runner Safety & Windows Reliability | **`DONE`** | **`561/561`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |

---

## 2. Cấu Hình Truy Xuất Đã Chọn & Trade-off (E5-small)

- **Cấu hình giữ nguyên:** `recursive_512_100`, `intfloat/multilingual-e5-small` (`dim=384`, `max_seq_length=512`, prefix `"query: "` / `"passage: "`), BM25 + Dense + RRF (`k=60`), `BAAI/bge-reranker-v2-m3` (`candidate_top_k=20`, `reranker_max_length=256`), Context budget `2,048` tokens (`max_passages=10`).
- **Kết quả đo thực tế trên 54 tài liệu / 40 câu hỏi (so với MiniLM baseline):**
  - Embedding truncation: **`0.00%`** (`0/6,366`, đạt mục tiêu `<=10%`, giảm từ `43.20%` ở MiniLM).
  - `Complete Evidence@15`: **`75.00%`** (đạt `>=70%`), `Span nDCG@5`: **`0.6525`** (vượt MiniLM `0.6422`), CPU latency `p50 = 6,040.5 ms` (`-41.5%`), `p95 = 6,837.6 ms` (`-54.4%`).
  - **Trade-off trình Owner/QA phê duyệt (bảo lưu giá trị đo và mục tiêu gốc):**
    - `Graded nDCG@5`: **`0.6780`** so với mục tiêu **`0.70`** (chịu pooling bias nhãn Stage 03 MiniLM).
    - `Packed-2048 Complete Evidence`: **`65.00%`** so với mục tiêu **`70%`** (tăng `+10.00%` so với MiniLM `55.00%`).

---

## 3. Ánh Xạ 5 Bài Báo Nghiên Cứu (Five-Paper Attribution)

| Nguồn | Đóng góp gốc / Thích nghi kỹ thuật | Tệp mã nguồn |
|---|---|---|
| **Paper 01 — Rewrite-Retrieve-Read** | Viết lại truy vấn hội thoại có điều kiện (`0` LLM call cho câu độc lập, bảo toàn topic switch, tách bạch lịch sử khỏi bằng chứng). | `query_rewriter.py`, `request_flow.py`, `frontend/screens/chat_ui.py` |
| **Paper 02 — RAGChecker** | Chẩn đoán tách biệt Retriever & Generator; tách bạch `ragchecker_llm_entailment` vs `heuristic_lexical_proxy`. | `evaluation/diagnostics/ragchecker_adapter.py`, `chat_retrieval.py`, `rag_engine.py` |
| **Paper 03 — ConQuer** | Sinh câu hỏi trắc nghiệm theo khái niệm từ Shared Concept Inventory (`Question Blueprint`) và nén ngữ cảnh theo từng giai đoạn. | `quiz_blueprint.py`, `quiz_generator.py`, `quiz.py` |
| **Paper 04 — Answer Planning before Question Generation** | Hoạch định đáp án/khái niệm mục tiêu trước khi sinh câu hỏi. *(Bộ xác minh tất định thuần Python `quiz_solvers.py` là **thích nghi kỹ thuật riêng của dự án — project-specific engineering adaptation**.)* | `quiz_blueprint.py` *(Paper 04)*; `quiz_solvers.py` *(project-specific adaptation)* |
| **Paper 05 — GlossEx / Term Extraction** | Trích xuất danh mục khái niệm DSA chuẩn hóa (`0` LLM call), phân loại bằng chứng riêng từng khái niệm (`supported` vs `mentioned_only`), lọc TOC-only. | `concept_inventory.py`, `study_topics.py`, `frontend/screens/revision_ui.py` |

---

## 4. Kết Quả Live Track 1 — Chatbot, Paraphrases, Negative Controls & RAGChecker

**Nguồn:** `.local-qa/state3/s3_live_ab_summary.json`, `.local-qa/state3/state3_live_ab_results.jsonl`, `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`

- **HTTP Edge Cases:** **`9/9` PASS (`100%`)** (xác nhận live `HTTP-03 = 422`).
- **Negative Controls:** **`11/11` ABSTAINED (`100%`)** (`8/8` ca gốc abstain với `0` tokens + `NEG-HO10` Kruskal abstain + `HO-11` Transformer abstain + `HO-12` Prompt Injection abstain).
- **Citation Range Validity:** **`100.0%`** (`33/33` câu chat live hợp lệ trong phạm vi đoạn ngữ cảnh đóng gói).
- **Paraphrase Robustness (`ROB_PARA_01–03`):** **`3/3` có căn cứ & đúng nội dung** — `ROB_PARA_01` (`llm`, `2` cites, `1,540` tok — đã sửa thành công trên live!), `ROB_PARA_03` (`llm`, `2` cites), `ROB_PARA_02` (`extractive`, trích đoạn `[1]` trả lời đúng `O(n log n)` Quick Sort có căn cứ trực tiếp).
- **Multi-Turn Live:** `MT-HO07` (`llm`, `1` cite), `MT-SWITCH` (`extractive`, `2` cites), `MT-HO06` (`abstained` live dù retrieval thu hồi đúng đoạn trọng số không âm `score=0.897` — mô hình bảo thủ không suy diễn phủ định cho cạnh âm).
- **Chat Budget `1024` vs `2048` & RAGChecker True LLM Entailment (`ragchecker_llm_entailment`):** `8/8` `llm` mỗi nhánh (`16/16`); trên `6/6` ca chấm NLI thật (`Q001`, `Q015`, `Q030`), trung bình `faithfulness = 0.6667`, `gt_recall = 0.8333` ở cả hai nhánh (tách bạch hoàn toàn với `heuristic_lexical_proxy`).

---

## 5. Kết Quả Live Track 2 — Quiz A/B (State 3 vs State 2) & Phân Tích Nguyên Nhân `NO-GO`

**Nguồn:** `.local-qa/state3/s3_live_ab_summary.json`, `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`

| Chủ đề (5 câu/bài) | State 3 Verified | State 3 `det` | State 3 Tokens (`tok/q`) | State 2 Verified | State 2 Tokens (`tok/q`) | Chênh lệch `tok/q` (S3 vs S2) |
|---|---:|---:|---:|---:|---:|---:|
| 01. Binary Search Tree *(S3 chạy Ngày 1 trước `ProblemSpec`)* | **`5/5`** | `0` | `9,793` (`1,958.6`) | `5/5` | `12,666` (`2,533.2`) | `-22.68%` *(chưa đạt `-30%`)* |
| 02. AVL Tree *(S3 dùng `ProblemSpec`)* | `4/5` | `0` | `16,891` (`4,222.8`) | `4/5` | `12,892` (`3,223.0`) | **`+31.02%` (tệ hơn)** |
| 03. Quick Sort *(S3 dùng `ProblemSpec`)* | `3/5` | `0` | `16,972` (`5,657.3`) | `3/5` | `13,555` (`4,518.3`) | **`+25.21%` (tệ hơn)** |
| 04. Merge Sort *(S3 dùng `ProblemSpec`; S2 chạm trần ngày ở pass 2)* | **`5/5`** | `0` | `14,043` (`2,808.6`) | `3/5` | `7,720` (`2,573.3`) | **`+9.14%` (tệ hơn)** |
| 05–08. Dijkstra, BFS/DFS, Hash Table, Stack/Queue | — | — | Dừng tại trần ngày `98,407/100k` | — | Dừng tại trần ngày | Chưa chạy |
| **Tổng cộng 4 cặp hoàn chỉnh** | **`17/20` (`2/4` sạch `5/5`)** | **`0`** | **`57,699` (`3,394.1 tok/q`)** | **`15/20` (`1/4` sạch `5/5`)** | **`46,833` (`3,122.2 tok/q`)** | **`+8.71%` (FAIL mục tiêu `-30%`)** |

**Phân tích gốc rễ khoa học (tại sao Offline `-38.51%` nhưng Live `+8.71%`):**
1. **Groq `openai/gpt-oss-120b` không tự điền `problem_spec` (`det=0` trên 3/3 chủ đề):** Schema `ProblemSpec` hợp lệ 100% (`0` HTTP 400), nhưng mô hình chọn `problem_spec=null` trên toàn bộ câu hỏi nên **không bỏ qua được lượt LLM checker nào**, đồng thời vẫn tốn thêm token cho phần schema 8 trường.
2. **Nén ngữ cảnh + cắt đoạn ở bước kiểm tra làm tăng tỷ lệ bị loại & refill:** Trên `AVL` và `Quick Sort`, `unsupported_excerpt` và `unsupported_explanation` buộc State 3 chạy tới 3 pass refill (`16.8k–16.9k` tokens/bài), cao hơn hẳn State 2 (`12.9k–13.6k` tokens/bài).
3. **Tính so sánh của `QUIZ-S3-01`:** `QUIZ-S3-01` chạy Ngày 1 trước khi bổ sung `ProblemSpec` vào schema và đạt `-22.68%` (tốt hơn 3 bài có `ProblemSpec` nhưng vẫn dưới ngưỡng `-30%`). Không cần lặp lại vì kết luận `FAIL` ngưỡng `-30%` đã rõ ràng trên cả 4 cặp.

---

## 6. Thống Kê Ngân Sách Thực Tế (Persistent State 3 Ledger)

**Sổ ngân sách độc lập:** `.local-qa/state3/state3_live_budget_ledger.json` *(không đụng sổ State 2)*.

| Hạng mục | Mức cấp phép | Ngày 1 (`2026-12-03`) | Ngày 2 (`2026-12-04`) | Tổng lũy kế | Còn lại |
|---|---:|---:|---:|---:|---:|
| Cumulative Tokens | `240,000` | `74,376` | `98,407` | **`172,783`** (`71.99%`) | `67,217` |
| Daily Cap | `100,000`/ngày | `74,376` | `98,407` *(chạm trần ngày)* | — | `1,593` (Ngày 2) |
| Cumulative Calls | `165` | `95` | `50` | **`145`** (`87.88%`) | `20` |
| Local `429` Failures | `0` | `0` | `0` | **`0`** | — |

---

## 7. Study Topics, Human QA & Hồi Quy Cuối Cùng

- **Study Topics (54 tài liệu, `6,366` chunks):** `65` khái niệm (`59 supported`, `6 mentioned_only`, `0` rỗng nguồn, `0` TOC-only `supported`, `0` LLM calls, `Kruskal=0` hits); kiểm toán tự động `est_P=1.0000`, `est_R=0.9028`, `est_F1=0.9489`.
- **04 tệp Human QA chờ QA Lead ký duyệt (cột `human_verdict` để trống trung thực):**
  - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`
  - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`
  - `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
  - `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`
- **Hồi quy toàn hệ thống:** **`561/561` pytest PASS**, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch.

---

## 8. Ma Trận Nghiệm Thu Cuối Cùng (Final Acceptance Matrix)

| # | Tiêu chí | Mục tiêu | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| 1 | Embedding truncation (`E5-small`) | `<= 10%` | **`0.00%`** (`0/6,366`) | **`PASS`** |
| 2 | `nDCG@5` (comparable) | `>= 0.70` | `0.6780` (graded, pooling bias); `Span nDCG@5 = 0.6525 > MiniLM 0.6422` | **`TRADE-OFF PENDING OWNER/QA`** |
| 3 | Complete Evidence | `>= 70%` | `@15 = 75.00%` (`PASS`); `Pack2048 = 65.00%` (`+10%` vs MiniLM) | **`TRADE-OFF PENDING OWNER/QA`** |
| 4 | HTTP Edge (`9`), Negative Controls (`8` gốc + `3`), Citations | `100%` | **`9/9` HTTP**, **`11/11` neg abstained**, **`100%` (`33/33`) citations** | **`PASS`** |
| 5 | Paraphrase `ROB_PARA_01–03` live | `3/3` | **`3/3` grounded** (`ROB_PARA_01/03 llm`, `ROB_PARA_02` đúng `O(n log n)`) | **`PASS (PENDING HUMAN QA)`** |
| 6 | Multi-turn live (`HO-06`, `HO-07`, topic switch) | Đầy đủ | `HO-07 llm`, `SWITCH extractive`, `MT-HO06 abstained` live | **`PARTIAL`** |
| 7 | Study Topics (`P>=85%`, `R>=75%`, `TOC=0`, `LLM=0`) | Đủ 4 ngưỡng | `TOC=0`, `LLM=0`, `est_P=100%`, `est_R=90.28%` | **`PENDING HUMAN QA`** |
| 8 | **Quiz Live Token Reduction & Deterministic Solver** | **`>= 30%` giảm** | **`+8.71%` TĂNG** (`3,394.1` vs `3,122.2 tok/q`), **`det=0` live** | **`FAIL`** |
| 9 | Quiz Live Completion (`>=6/8` `5/5`, `>=32/40`) | `>=6/8`, `>=32/40` | `2/4` sạch `5/5`, `17/20` verified (4 bài còn lại dừng ở trần ngày) | **`INCOMPLETE / AT RISK`** |
| 10 | Regression (`561`), Runner (`16`), Windows (`10/10`) | `100%` | **`561/561`**, **`16/16`**, **`10/10`**, `pip check` & `git diff --check` sạch | **`PASS`** |

---

## 9. Hạn Chế Đã Biết & Kiến Nghị Xử Lý Sau Phán Quyết `NO-GO`

1. **Nguyên nhân `NO-GO` tập trung duy nhất ở đường dẫn Quiz Live (`+8.71%` vs mục tiêu `-30%`, `det=0`):**
   - Để đạt giảm `>=30%` token thật trên Groq live: cần tách tạo bài toán tất định thành **template/generator tất định phía Python** (thay vì kỳ vọng LLM tự điền `problem_spec`), bỏ schema 8 trường `ProblemSpec` khỏi prompt LLM để giảm overhead, và nới `max_chars` ở `_cited_passages()` để triệt tiêu refill do `unsupported_excerpt`.
2. **Bảo toàn kỷ luật nhánh & bàn giao:**
   - Nhánh `fix/state-2-live-resolution` (`13377120f7fe059acd267fc7e89d14d2c937c243`) và `main` (`ee1cb58f8ff75ae0342a391d791b51001881e8f7`) được giữ nguyên vẹn tuyệt đối.
   - Không merge `feat/state-3-rag-optimization` vào `main` và không mở State 4 cho tới khi Project Owner quyết định: (a) chấp nhận tách phần Core RAG `E5-small` + Chat + Study Topics (đã chứng minh hiệu quả) khỏi mục tiêu Quiz `-30%`, hoặc (b) thực hiện bản sửa tập trung cho Quiz template tất định trước khi tái nghiệm thu.
