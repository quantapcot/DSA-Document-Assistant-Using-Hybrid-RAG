# STATE 3 — BÁO CÁO NGHIỆM THU CUỐI CÙNG & BÀN GIAO (FINAL REPORT)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Trạng thái chính thức State 3:** **`SCOPE BOUNDED — PENDING HUMAN QA & STATE 4 TRANSFER`** *(Dừng toàn bộ tối ưu kiến trúc & Quiz token-efficiency theo Quyết định Phạm vi Cuối cùng của Project Owner; KHÔNG tuyên bố nghiệm thu vô điều kiện; KHÔNG tiêu thụ thêm ngân sách State 3)*
**Trạng thái State 4:** **`ON HOLD — WAITING FOR EXPLICIT AUTHORIZATION`**
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization` (mã nguồn bảo toàn nguyên vẹn từ checkpoint `58ee069e35382efc26edaf1f773bad3ba2990bb6`)
**Nhánh State 2 (bảo toàn tách biệt):** `fix/state-2-live-resolution`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

> **QUYẾT ĐỊNH PHẠM VI CUỐI CÙNG CỦA PROJECT OWNER (FINAL SCOPE DECISION — 2026-12-06):**
>
> - **Dừng toàn bộ tối ưu hóa kiến trúc & hiệu quả token Quiz** và **bảo toàn nguyên vẹn mã nguồn hiện tại** tại `58ee069e35382efc26edaf1f773bad3ba2990bb6` (`E5-small`, `Recursive 512–100`, Hybrid Retrieval, Conversational Chat, Hybrid Deterministic + LLM Quiz, Study Topics). Không thực hiện thêm lượt chạy live hay tiêu thụ thêm ngân sách State 3.
> - **Mục tiêu giảm `>= 30%` token Quiz gốc được ghi nhận chính thức là `NOT MET`** (giữ nguyên số đo live thực tế **`4.53%`** trên Pilot đối chứng 2 chủ đề; không sửa số liệu lịch sử và không hồi tố đánh dấu thí nghiệm thất bại thành đạt). Project Owner phê duyệt xem mục tiêu `30%` là **mục tiêu nghiên cứu thực nghiệm (experimental research objective)** thay vì cổng phát hành bắt buộc (mandatory release gate), phụ thuộc kết quả **Human QA thực sự**.
> - **Giữ Hybrid Quiz làm ứng viên ưu tiên (preferred candidate)** chờ xác minh độ đúng và grounding.
> - **Các tồn đọng được bảo lưu nguyên trạng & chuyển giao có phê duyệt sang State 4 (Approved Scope Transfer):**
>   - `MT-HO06`: vẫn chưa được giải quyết live (`abstained`).
>   - Core RAG: `Graded nDCG@5 = 0.6780` (vs `0.70`), `Packed Complete Evidence (2048) = 65%` (vs `70%`).
>   - Full 8-Topic Quiz A/B: chưa hoàn tất (`2/8` Pilot Hybrid đã chạy đối chứng).
>   - Human QA: vẫn **`PENDING`** trên 04 tệp CSV (không giả mạo đánh giá hay phê duyệt).
>   - Đánh giá toàn diện còn lại được chuyển giao chính thức sang **State 4** (hiện vẫn **`ON HOLD`** cho đến khi có phê duyệt mở khóa rõ ràng).
> - **Tuyên bố trạng thái:** **KHÔNG tuyên bố nghiệm thu vô điều kiện (`NO UNCONDITIONAL ACCEPTANCE`)**; không merge vào `main`.

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Bảo toàn cấu hình Core RAG `E5-small` (`recursive_512_100`, `pool=20`, `ml=256`, `budget=2048`) | **`DONE`** | Không lặp thí nghiệm Core RAG; chỉ mục E5 (`6,366` pts) và MiniLM rollback (`19,756` pts) nguyên vẹn. |
| Triển khai **Hybrid Deterministic + LLM Quiz** (`quiz_solvers.py`, `quiz_generator.py`, `quiz_blueprint.py`) | **`DONE`** | Kích hoạt thực tế `det=2` trên cả `BST` và `Quick Sort` khi chạy live ngày 2026-12-06. |
| **Targeted Live Pilot (2026-12-06):** `PILOT-NEG-01/04`, `MT-HO06`, `Hybrid Quiz (BST, Quick Sort)` | **`COMPLETED — FAILED >=30% TARGET`** | `.local-qa/state3/s3_targeted_pilot_report.json`: Neg controls `2/2 PASS`; `MT-HO06` vẫn `abstained` (`1,108` tok); Hybrid Quiz giảm **`4.53%`** (`3,129.1` vs `3,277.6 tok/q`, FAIL ngưỡng `>= 30%`). Dừng tối ưu thêm theo chỉ đạo Owner. |
| Bộ kiểm thử hồi quy, Live Runner Safety & Windows Reliability | **`DONE`** | **`562/562`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |
| Human QA (04 tệp CSV) & phê duyệt trade-off Core RAG / Quiz scope | **`PENDING HUMAN QA & OWNER`** | Cột `human_verdict` giữ trống trung thực trên toàn bộ 04 tệp CSV. |

---

## 2. Kiến Trúc Cuối Cùng & Cải Tiến Hybrid Quiz (Final Architecture)

- **Core RAG (bảo toàn):** `recursive_512_100` + `intfloat/multilingual-e5-small` (`384`-dim, `512`-tok, `0.00%` cắt cụt) + BM25 + RRF (`k=60`) + `BAAI/bge-reranker-v2-m3` (`pool=20`, `max_length=256`, CPU `p50=6,040.5 ms`) + Context budget `2,048` (`max_passages=10`).
- **Hybrid Deterministic + LLM Quiz (`quiz_solvers.py` + `quiz_generator.py`):**
  1. `build_deterministic_questions()` kiểm tra trực tiếp văn bản bằng chứng truy xuất (chỉ kích hoạt khi đoạn nguồn thực sự chứa khái niệm + quy tắc/độ phức tạp tương ứng), sinh câu hỏi tiếng Việt tự đầy đủ giả thiết + 4 phương án khác biệt + trích dẫn nguyên văn (`>=25` ký tự), và **xác minh độc lập qua `verify_deterministic_problem()`** (tuyệt đối không dùng `eval`/`exec`).
  2. `_verified_questions()` sinh tối đa `min(2, len(pending)//2)` câu tất định ở pass đầu (ghi nhận `study_metrics.deterministic_verified`), chỉ gửi các slot lý thuyết còn lại (`3–4` câu thay vì `5`) cho `_draft_batch()` và `_check_answers()`, sau đó gửi **toàn bộ 5 câu** qua `_review_explanations()` để bảo toàn kiểm định giải thích và độ khác ý.
  3. **Loại bỏ overhead schema `ProblemSpec`:** `Candidate` quay về 6 trường gọn (`question`, `options`, `correct_index`, `explanation`, `sources`, `slot`), `strict: True`.
  4. **Giảm refill do cắt ngữ cảnh:** `build_compact_evidence_digest(..., max_chars_per_source=680)`, `_check_answers` giữ nguyên đoạn trích đầy đủ (`max_chars=None`), `_review_explanations` giữ `max_chars=820` kèm bảo toàn `required_quotes`.
- **Conversational Chat (`rag_engine.py`):** Bổ sung quy tắc tổng quát xử lý câu hỏi về điều kiện áp dụng thuật toán (trích dẫn điều kiện trong tài liệu, nêu rõ không có đảm bảo đúng khi vi phạm điều kiện và phân biệt với khẳng định "luôn sai").

---

## 3. Ánh Xạ 5 Bài Báo Nghiên Cứu (Five-Paper Attribution)

| Nguồn | Đóng góp gốc / Thích nghi kỹ thuật | Tệp mã nguồn |
|---|---|---|
| **Paper 01 — Rewrite-Retrieve-Read** | Viết lại truy vấn hội thoại có điều kiện (`0` LLM call cho câu độc lập, bảo toàn topic switch, tách bạch lịch sử khỏi bằng chứng). | `query_rewriter.py`, `request_flow.py`, `frontend/screens/chat_ui.py` |
| **Paper 02 — RAGChecker** | Chẩn đoán tách biệt Retriever & Generator; tách bạch `ragchecker_llm_entailment` vs `heuristic_lexical_proxy`. | `evaluation/diagnostics/ragchecker_adapter.py`, `chat_retrieval.py`, `rag_engine.py` |
| **Paper 03 — ConQuer** | Sinh câu hỏi trắc nghiệm theo khái niệm từ Shared Concept Inventory (`Question Blueprint`) và nén ngữ cảnh theo từng giai đoạn. | `quiz_blueprint.py`, `quiz_generator.py`, `quiz.py` |
| **Paper 04 — Answer Planning before Question Generation** | Hoạch định đáp án/khái niệm mục tiêu trước khi sinh câu hỏi. *(Template + bộ giải tất định thuần Python `quiz_solvers.py` là **thích nghi kỹ thuật riêng của dự án**.)* | `quiz_blueprint.py` *(Paper 04)*; `quiz_solvers.py` *(project-specific adaptation)* |
| **Paper 05 — GlossEx / Term Extraction** | Trích xuất danh mục khái niệm DSA chuẩn hóa (`0` LLM call), phân loại bằng chứng riêng từng khái niệm (`supported` vs `mentioned_only`), lọc TOC-only. | `concept_inventory.py`, `study_topics.py`, `frontend/screens/revision_ui.py` |

---

## 4. Kết Quả Core RAG, Chat Live & Lịch Sử Thí Nghiệm Quiz (Không Trộn Phiên Bản)

- **Core RAG (54 tài liệu / 40 câu hỏi, `E5-small + recursive_512 + pool=20 + ml=256`):**
  - Embedding truncation: **`0.00%`** (`<=10%` PASS); `Complete Evidence@15`: **`75.00%`** (`>=70%` PASS); `Span nDCG@5`: **`0.6525`** (> MiniLM `0.6422`).
  - Trade-off trình Owner/QA: `Graded nDCG@5 = 0.6780` (vs `0.70`), `Packed-2048 Complete Evidence = 65.00%` (vs `70%`).
- **Chat & HTTP Live (đã hoàn tất, không lặp lại):**
  - **`9/9` HTTP Edge PASS (`100%`)**, **`11/11` Negative Controls ABSTAINED (`100%`)**, **`100%` (`33/33`) Citation Validity**, **`3/3` Paraphrases grounded** (`ROB_PARA_01/03 llm`, `ROB_PARA_02` đúng `O(n log n)`), `16/16 llm` Chat Budget `1024` vs `2048`, `6/6` True LLM Entailment RAGChecker (`faithfulness = 0.6667`, `gt_recall = 0.8333`).
  - `MT-HO06`: đã sửa quy tắc suy luận điều kiện trong `rag_engine.py` (chờ 1 lượt xác nhận live Ngày 3).
- **Lịch sử thí nghiệm Quiz trước bản sửa Hybrid (lưu làm đối chứng lịch sử, KHÔNG trộn vào kết quả ứng viên Hybrid mới):**
  - Phiên bản cũ (dùng `ProblemSpec` trong schema LLM): `4` cặp hoàn chỉnh cho `3,394.1` vs `3,122.2 tok/q` (`+8.71%`, `det=0`, FAIL).
  - **Các bản ghi baseline State 2 hoàn chỉnh có thể tái sử dụng hợp lệ (`3` chủ đề):**
    - `QUIZ-S2-01 (BST)`: `5/5` verified, `12,666` tokens (`2,533.2 tok/q`).
    - `QUIZ-S2-02 (AVL)`: `4/5` verified, `12,892` tokens (`3,223.0 tok/q`).
    - `QUIZ-S2-03 (Quick Sort)`: `3/5` verified, `13,555` tokens (`4,518.3 tok/q`).
  - **Bản ghi State 2 không hoàn chỉnh (KHÔNG tái sử dụng, cần chạy lại sạch):** `QUIZ-S2-04 (Merge Sort)` (`3/5`, dừng giữa pass 2 do chạm trần Ngày 2).
- **Kiểm chứng Offline ứng viên Hybrid mới trên bằng chứng E5 thật (`.local-qa/state3/s3_hybrid_templates_and_mtho06_check.json`):**
  - `BST`: `det=2` (`bst_traversal`, `complexity_fact`), chỉ còn `3` slot LLM.
  - `AVL`: `det=1` (`complexity_fact`), còn `4` slot LLM.
  - `Quick Sort`: `det=2` (`complexity_fact` × 2), còn `3` slot LLM.
  - `Merge Sort`: `det=2` (`complexity_fact` × 2), còn `3` slot LLM.
  - `Dijkstra`, `BFS & DFS`, `Hash Table`, `Stack & Queue`: giữ `5` slot LLM khi đoạn truy xuất hiện tại không khớp đủ mẫu bài tập (bảo toàn 100% tính grounded, không ép sinh câu thiếu căn cứ).

---

## 5. Sổ Ngân Sách Hiện Tại & Kết Quả Thực Thi Ngày 2026-12-06

**Sổ ngân sách State 3 (bảo toàn nguyên vẹn, không reset):** `.local-qa/state3/state3_live_budget_ledger.json`
- Đã dùng tích lũy: **`198,997 / 240,000` tokens** (`74,376` Ngày 1 + `98,407` Ngày 2 + `26,214` Ngày 3 `2026-12-06`: `73` quota probe + `1,108` `MT-HO06` + `11,138` Hybrid BST + `13,895` Hybrid Quick Sort) | **`161 / 165` calls** | **`0` local `429`**.
- Còn lại theo cấp phép hiện tại: **`41,003` tokens** | **`4` calls** | Trần ngày `2026-12-06`: `26,214 / 100,000` tokens.

| Mục Pilot (2026-12-06) | Arm Hybrid / Live | Đối chứng State 2 | Chênh lệch / Kết quả |
|---|---|---|---|
| `PILOT-NEG-01` & `PILOT-NEG-04` | `2/2 abstained` (`0` tok) | Negative control | **`PASS (100%)`** |
| `MT-HO06` (Dijkstra cạnh âm) | `abstained` (`0` cit, `1,108` tok) | Cần grounded | **`FAIL (ABSTAINED)`** |
| `Hybrid Quiz: Binary Search Tree` | `5/5` (`det=2`), `11,138` tok (`2,227.6 tok/q`) | `QUIZ-S2-01`: `5/5`, `12,666` tok (`2,533.2 tok/q`) | Giảm **`12.06%`** (`<30%`) |
| `Hybrid Quiz: Quick Sort` | `3/5` (`det=2`), `13,895` tok (`4,631.7 tok/q`) | `QUIZ-S2-03`: `3/5`, `13,555` tok (`4,518.3 tok/q`) | Tăng **`+2.51%`** (`<30%`) |
| **Tổng hợp Pilot (2 chủ đề)** | **`8/10` (`det=4`), `25,033` tok (`3,129.1 tok/q`)** | **`8/10`, `26,221` tok (`3,277.6 tok/q`)** | **Giảm `4.53%` -> `FAIL` (`>=30%`)** |

- **Quyết định dừng:** Do Pilot không đạt mục tiêu `>= 30%`, **không yêu cầu cấp phép bổ sung** và dừng toàn bộ tối ưu thêm để trình Project Owner quyết định phạm vi cuối cùng.

---

## 6. Kiểm Thử Hồi Quy, Study Topics & Human QA

- **Hồi quy toàn hệ thống:** **`562/562` pytest PASS** (bảo toàn toàn bộ `561` test cũ + test mới cho Hybrid Quiz và `MT-HO06`), **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch.
- **Study Topics:** `65` khái niệm (`59 supported`, `6 mentioned_only`, `0` TOC-only `supported`, `0` LLM calls, `Kruskal=0` hits; `est_P=1.0000`, `est_R=0.9028`, `est_F1=0.9489`).
- **04 tệp CSV Human QA chờ QA Lead ký duyệt (cột `human_verdict` trống trung thực; đã bổ sung 2 dòng Pilot Hybrid vào `STATE_3_LIVE_QUIZ_HUMAN_QA.csv`):**
  - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`
  - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`
  - `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
  - `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`

---

## 7. Ma Trận Nghiệm Thu Hiện Tại & Quyết Định Phạm Vi (Scope Decision)

| # | Tiêu chí | Mục tiêu gốc | Trạng thái & Quyết định Phạm vi (2026-12-06) |
|---|---|---|---|
| 1 | Core RAG (`E5-small`, `0.00%` trunc, `CompEv@15=75%`) | `nDCG@5>=0.70`, `Packed>=70%` | **`RETAINED WITH KNOWN TRADE-OFF` (`nDCG@5=0.6780`, `Packed=65%`; chuyển đánh giá toàn diện sang State 4)** |
| 2 | Chat (`9/9` HTTP, `11/11`+`2/2` neg, `100%` cit, `3/3` para, `MT-HO06`) | `100%` | **`PARTIAL — MT-HO06 UNRESOLVED LIVE` (bảo lưu hạn chế, chuyển theo dõi sang State 4)** |
| 3 | Study Topics (`P>=85%`, `R>=75%`, `TOC=0`, `LLM=0`) | Đủ 4 ngưỡng | **`PENDING HUMAN QA`** |
| 4 | Hybrid Quiz Live (`>=30%` tok reduction, Full 8-topic A/B) | Giảm `>=30%`, `8/8` A/B | **`NOT MET (4.53% Pilot)` — Chuyển thành *experimental research objective* theo quyết định Owner; giữ Hybrid Quiz làm ứng viên ưu tiên; Full 8-topic A/B chuyển sang State 4; chờ Human QA** |
| 5 | Regression (`562`), Runner (`16`), Windows (`10/10`) | `100%` | **`PASS`** |

**Kết luận chuyển giao State 3:**
- Đóng băng phạm vi tối ưu State 3 tại checkpoint mã nguồn `58ee069e35382efc26edaf1f773bad3ba2990bb6` (không tiêu thụ thêm ngân sách State 3: giữ nguyên `198,997 / 240,000` tokens và `161 / 165` calls).
- **KHÔNG tuyên bố nghiệm thu vô điều kiện**; toàn bộ đánh giá mở rộng còn lại (Full 8-topic Quiz A/B, theo dõi `MT-HO06`, đánh giá tổng thể sau Human QA) được chuyển giao có phê duyệt sang **State 4** (hiện giữ nguyên **`ON HOLD`** cho đến khi Project Owner mở khóa).
