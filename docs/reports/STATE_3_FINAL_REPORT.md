# STATE 3 — BÁO CÁO NGHIỆM THU CUỐI CÙNG & BÀN GIAO (FINAL REPORT)

**Ngày cập nhật:** 2026-12-04 (Asia/Saigon)
**Trạng thái chính thức State 3:** **`FROZEN — PENDING LIVE ACCEPTANCE & HUMAN QA`** *(Xem [STATE_3_SUSPENSION_HANDOVER.md](STATE_3_SUSPENSION_HANDOVER.md) và [STATE_3_ARTIFACT_MANIFEST.md](STATE_3_ARTIFACT_MANIFEST.md))*
**Trạng thái State 4:** **`ON HOLD — WAITING FOR STATE 2 AND STATE 3 ACCEPTANCE`**
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng (bảo toàn nguyên vẹn):** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

> **PHÁN QUYẾT HỢP NHẤT CUỐI CÙNG (FINAL CONSOLIDATED VERDICT): `BLOCKED`**
>
> Nguyên nhân gây `NO-GO` ở lần chạy live trước (LLM luôn trả `problem_spec=null` + cắt ngữ cảnh quá tay gây refill) đã được khắc phục triệt để bằng kiến trúc **Hybrid Deterministic + LLM Quiz** và kiểm chứng offline (`562/562` pytest PASS, `16/16` live-runner tests PASS, `10/10` Windows reliability PASS, kích hoạt thực tế `7/20` = `35%` câu hỏi tất định trên bằng chứng E5 thật của 4 chủ đề đối chứng), đồng thời đã bổ sung hướng dẫn suy luận điều kiện tiền đề thuật toán tổng quát cho `MT-HO06`.
>
> Trạng thái chuyển sang **`BLOCKED`** (không merge vào `main`, không mở State 4, không giả mạo kết quả live hay chữ ký Human QA) do 3 điều kiện còn chờ thực thi:
> 1. **Trần ngân sách Ngày 2 đã chạm ngưỡng (`98,407 / 100,000` tokens):** Cần chờ khung ngày mới (Ngày 3) để chạy **Targeted Live Pilot** (`MT-HO06` + `2` bài Quiz Hybrid trong đúng `67,217` tokens / `20` calls còn lại) và — nếu Pilot đạt `>= 30%` — chạy tiếp toàn bộ 8 cặp Quiz A/B (cần 01 phê duyệt bổ sung hợp nhất `+70,000` tokens / `+35` calls).
> 2. **Human QA thực sự chưa có chữ ký QA Lead** trên 04 tệp CSV hiện có.
> 3. **Phê duyệt chính thức của Owner/QA** cho trade-off truy xuất `Graded nDCG@5 (0.6780 vs 0.70)` và `Packed-2048 Complete Evidence (65% vs 70%)`.

---

## 1. Bảng Kiểm Hoàn Tất (Completed Checklist)

| Hạng mục | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Bảo toàn cấu hình Core RAG `E5-small` (`recursive_512_100`, `pool=20`, `ml=256`, `budget=2048`) | **`DONE`** | Không lặp thí nghiệm Core RAG; chỉ mục E5 (`6,366` pts) và MiniLM rollback (`19,756` pts) nguyên vẹn. |
| Triển khai **Hybrid Deterministic + LLM Quiz** (`quiz_solvers.py`, `quiz_generator.py`, `quiz_blueprint.py`) | **`DONE (OFFLINE VERIFIED)`** | Sinh trực tiếp câu hỏi truy vết/tính toán/độ phức tạp có căn cứ nguồn bằng template Python thuần (0 `exec`/`eval`), xác minh độc lập bằng solver, loại bỏ schema `ProblemSpec` khỏi prompt LLM, bỏ cắt cứng `max_chars=600` ở `_check_answers` và nới `max_chars=820` ở `_review_explanations`. |
| Kiểm tra kích hoạt template tất định trên bằng chứng E5 thật (8 chủ đề) | **`DONE`** | `.local-qa/state3/s3_hybrid_templates_and_mtho06_check.json`: `BST=2`, `AVL=1`, `Quick Sort=2`, `Merge Sort=2` (**`7/20` = `35%`** câu hỏi trên 4 chủ đề đối chứng không tốn LLM draft/checker). |
| Khắc phục `MT-HO06` bằng suy luận điều kiện tiền đề tổng quát (`rag_engine.py`) | **`DONE (OFFLINE VERIFIED)`** | Phân biệt rõ "không đảm bảo tính đúng đắn khi vi phạm điều kiện" vs "luôn sai trong mọi trường hợp", không hardcode Dijkstra, bảo toàn 100% negative controls; chờ 1 lượt live ở Ngày 3. |
| Bộ kiểm thử hồi quy, Live Runner Safety & Windows Reliability | **`DONE`** | **`562/562`** pytest PASS, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch. |
| Targeted Live Pilot & Full Matched Quiz A/B (phiên bản Hybrid mới) | **`BLOCKED (DAY-2 CAP REACHED)`** | Ngày 2 đã dùng `98,407 / 100,000` tokens; giữ nguyên sổ ngân sách, chờ khung Ngày 3. |
| Human QA (04 tệp CSV) & phê duyệt trade-off Core RAG | **`PENDING HUMAN QA & OWNER`** | Cột `human_verdict` giữ trống trung thực. |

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

## 5. Sổ Ngân Sách Hiện Tại & Dự Toán Pilot + Full A/B Hợp Nhất

**Sổ ngân sách State 3 (bảo toàn nguyên vẹn, không reset):** `.local-qa/state3/state3_live_budget_ledger.json`
- Đã dùng: **`172,783 / 240,000` tokens** (`74,376` Ngày 1 + `98,407` Ngày 2) | **`145 / 165` calls** | **`0` local `429`**.
- Còn lại theo cấp phép hiện tại: **`67,217` tokens** | **`20` calls** | Trần ngày: `100,000` tokens (`1,593` còn lại trong Ngày 2).

| Giai đoạn Live (từ Ngày 3 trở đi) | Nội dung | Ước tính Calls | Ước tính Tokens | Cần cấp phép thêm? |
|---|---|---:|---:|---|
| **Bước 1 — Targeted Live Pilot** | `MT-HO06` (`1` call) + `2` bài Quiz Hybrid (`BST`, `Quick Sort` so với S2 hoàn chỉnh đã có) | **`7`** | **`~13,200–16,200`** | **KHÔNG** (nằm gọn trong `67,217` tok / `20` calls còn lại!) |
| **Bước 2 — Full 8-Topic Matched A/B** *(chỉ chạy nếu Pilot đạt `>=30%`)* | `6` bài Quiz Hybrid còn lại + `5` bài State 2 (`Merge Sort` chạy lại + `05–08`) | **`33–42`** | **`~91,000–118,000`** | **CÓ** (tổng Bước 1+2 `~104k–134k` tok, `40–49` calls) |

- **01 yêu cầu cấp phép bổ sung hợp nhất (chỉ kích hoạt cho Bước 2 sau khi Bước 1 Pilot thành công):** Nâng trần tổng từ `240,000 -> 310,000` tokens (`+70,000`) và trần tổng calls từ `165 -> 200` (`+35` calls), vẫn giữ nguyên `100,000` tokens/ngày và `1` worker.

---

## 6. Kiểm Thử Hồi Quy, Study Topics & Human QA

- **Hồi quy toàn hệ thống:** **`562/562` pytest PASS** (bảo toàn toàn bộ `561` test cũ + test mới cho Hybrid Quiz và `MT-HO06`), **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch.
- **Study Topics:** `65` khái niệm (`59 supported`, `6 mentioned_only`, `0` TOC-only `supported`, `0` LLM calls, `Kruskal=0` hits; `est_P=1.0000`, `est_R=0.9028`, `est_F1=0.9489`).
- **04 tệp CSV Human QA chờ QA Lead ký duyệt (cột `human_verdict` trống trung thực):**
  - `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv`
  - `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv`
  - `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv`
  - `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv`

---

## 7. Ma Trận Nghiệm Thu Hiện Tại & Điều Kiện Chuyển Sang `GO`

| # | Tiêu chí | Mục tiêu | Trạng thái hiện tại |
|---|---|---|---|
| 1 | Core RAG (`E5-small`, `0.00%` trunc, `CompEv@15=75%`, trade-off `0.6780` / `65%`) | Đạt + duyệt trade-off | **`PASS / PENDING OWNER-QA TRADE-OFF APPROVAL`** |
| 2 | Chat (`9/9` HTTP, `11/11` neg, `100%` citations, `3/3` paraphrases, `MT-HO06`) | `100%` | **`PASS (MT-HO06 FIXED OFFLINE, PENDING 1 LIVE CALL)`** |
| 3 | Study Topics (`P>=85%`, `R>=75%`, `TOC=0`, `LLM=0`) | Đủ 4 ngưỡng | **`PENDING HUMAN QA`** |
| 4 | Hybrid Quiz Live (`>=30%` tok reduction, `>=6/8` `5/5`, `>=32/40` verified) | Đủ 3 ngưỡng | **`FIXED OFFLINE (35% DET) / BLOCKED BY DAY-2 CAP`** |
| 5 | Regression (`562`), Runner (`16`), Windows (`10/10`) | `100%` | **`PASS`** |

**Hành động tiếp theo để gỡ `BLOCKED`:**
1. Khi khung ngày mới (Ngày 3) mở, chạy **Bước 1 Targeted Live Pilot** (`MT-HO06` + `BST` & `Quick Sort` Hybrid Quiz, dùng `~15k` tokens / `7` calls trong phần ngân sách còn lại) để xác nhận giảm `>= 30%` token thật trên Groq live; nếu Pilot không đạt, báo cáo ngay giới hạn đo được để Project Owner chốt phạm vi cuối cùng.
2. Nếu Pilot đạt, chạy **Bước 2** (với `+70k` tok / `+35` calls hợp nhất) + hoàn tất chữ ký Human QA trên 04 tệp CSV và phê duyệt trade-off Core RAG trước khi merge vào `main` và mở State 4.
