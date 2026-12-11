# STATE 4 — BÁO CÁO TỔNG HỢP THỰC NGHIỆM & ĐÓNG PHẠM VI CHÍNH THỨC (FORMAL CLOSURE REPORT)

**Ngày đóng chính thức (Closure date):** `2026-12-10` (UTC `2026-12-10`)
**Nhánh làm việc:** `feat/state-4-re-evaluation` | **Tag đóng:** `state-4-evaluation-closed-v1`
**Ứng viên đóng băng:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`) — không tinh chỉnh.
**Phê duyệt đóng phạm vi:** Project Owner chính thức phê duyệt đóng State 4 dưới trạng thái **`CLOSED WITH KNOWN LIMITATIONS — QUALITY NO-GO`**.
> **Phân biệt bắt buộc giữa Hoàn tất Đánh giá và Chấp nhận Chất lượng:** Hoàn tất 100% tập đánh giá live đủ điều kiện (`158/158`) chỉ khép lại giai đoạn đo kiểm State 4; kết luận kỹ thuật vẫn giữ nguyên **`QUALITY NO-GO`** (không sẵn sàng sản xuất, không miễn trừ bất kỳ ngưỡng chất lượng nào, không chuyển bằng chứng `PENDING` thành `PASS`).

**Trạng thái chính thức cuối cùng:**
- **Eligible live evaluation:** **`COMPLETED`** (`158/158` ca đủ điều kiện; `5` negative controls chưa xác thực GT bị loại trừ có kiểm toán với `0` tokens).
- **Semantic review:** **`COMPLETED WITH KNOWN EVIDENCE LIMITATIONS`** (`201` tổng đơn vị QA = `199` bản ghi chuẩn schema 6 chiều `STATE4_CONSOLIDATED_QA.jsonl` + `2` bản ghi đồng hành Roadmap `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`: `34` `human_direct_confirmed`, `150` `ai_assisted_authorized`, `17` `pending`).
- **Quality acceptance:** **`NO-GO`**.
- **Research objective R4-01:** **`NOT MET`**.
- **State 4 formal status:** **`CLOSED WITH KNOWN LIMITATIONS`**.
- **Closure date:** **`2026-12-10`**.
- **Tài liệu bàn giao kỹ thuật chính thức cho State 6 & State 7:** `docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md`.

---

## 1. Import Xác thực Con người & Đóng băng Dữ liệu (Bước 1)

Toàn bộ phán quyết xác nhận của Project Owner từ 03 tệp CSV đã được import chính xác 1-1, bảo toàn riêng các đề xuất AI ban đầu, và kiểm tra toàn vẹn SHA-256 trên `benchmark_40_v3.jsonl`, `heldout_20_v2.jsonl`, `robustness_v3.jsonl`:

- **Ground Truth (`87` ca):** `76 PASS`, `6 PASS_WITH_CAVEAT` (`Q007`, `Q029`, `HO4-02`, `HO4-06`, `HO4-10`, `HO4-20`), `5 PENDING` (`ROB_UNANS_01`, `ROB_UNANS_02`, `ROB_UNANS_03`, `ROB_UNANS_04`, `NEG-HO10`).
- **Concept Inventory (`102` khái niệm):** `80 supported`, `6 mentioned_only`, `16 PENDING` *(không coi là vắng mặt; gồm 3 khái niệm kép `REF-IND-03/05/09` cần tách nguyên tử)*.
- **Retrieval Judgments (`2,219` cặp truy vấn–chunk mù đôi):** Grade `0`: `1,552`; Grade `1`: `395`; Grade `2`: `221`; Grade `3`: `47`; `PENDING`: `4` (`Q025` #30/#33; `Q037` #38/#43).
- **Trạng thái đóng băng (`dataset_manifest_v4.json`):** `human_validated: false`, `frozen_for_live_eval: true`, `human_validation_mode: "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE"`, `g4_02_status: "PENDING"`. Cổng `HumanValidationGateError` mặc định vẫn chặn khi `human_validated=false`; chế độ eligibility có kiểm toán loại trừ rõ ràng 5 ca `PENDING` khỏi kết quả chấp nhận (`0` tokens).

---

## 2. Kết quả Core RAG & Study Topics trên Nhãn Xác nhận (Bước 2 — `0` Groq Tokens)

1. **Core RAG (`S3_FROZEN_CANDIDATE` vs `S2_FROZEN_HYBRID_RERANK`):**
   - **Standalone Dense (`S3_DENSE_E5` vs `S2_DENSE_MINILM`):** E5 vượt trội rõ rệt trên cả Q40 (`nDCG@5 = 0.5814` vs `0.4285`, `+0.1529`) và HO20 (`0.6048` vs `0.5226`, `+0.0822`), với `0.00%` truncation so với `43.20%` của MiniLM.
   - **Sau Reranker (`S3_FROZEN_CANDIDATE` vs `S2_FROZEN_HYBRID_RERANK`):**
     - `Q40 v3` (`38/40` resolved): `Graded nDCG@5 = 0.7129` (biên nhạy cảm 4 dòng PENDING `[0.7062, 0.7129]`, vượt `0.70` ngay cả ở biên dưới; vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`); **Recall@15 (grade ≥ 2)** = `0.7657` vs S2 `0.6948` (`+0.0709`); với tổng hợp chuẩn **AND giữa các KU + `single`/`alternative`/`jointly_necessary`**: **`CER@15 = 77.5%`** vs S2 `65.0%` (`+12.5%`, 95% CI `[+0.0%, +25.0%]`, `6W/1L/33T` → `G4-05 PASS`) và **`Packed CER = 60.0%`** vs S2 `45.0%` (**`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T` → **`G4-06 FAIL ON Q40`**, `60.0% < 70%`).
     - `HO20 v2` (`20/20` resolved): `Graded nDCG@5 = 0.7111` (vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`); `S3_FROZEN_CANDIDATE` dẫn trước ở **Recall@15** (`0.8711` vs `0.8032`, `+0.0679`) và **MRR@15** (`0.8625` vs `0.8425`, `+0.0200`), đạt **`CER@15 = 80.0%`** (retrievable KUs) / **`75.0%`** (all KUs gồm `HO4-02`/`HO4-20` có `KU2` ngoài nguồn) và **`Packed CER = 75.0%`** (retrievable) / **`70.0%`** (all KUs → **`G4-06 PASS ON HO20`**).
2. **Study Topics (Provisional với khoảng bất định):**
   - Precision trên 61 khái niệm đã trích xuất & đã giải quyết: `100.0%` (`supported`+`mentioned_only`), `93.44%` (`supported` only, khoảng bất định `[87.69%, 93.85%]`), khớp nhãn phân loại `52/61 (85.25%)`.
   - Recall (`supported`): **`71.25%`** (`57/80`), khoảng bất định **`[61.96%, 72.62%]`** → **KHÔNG ĐẠT ngưỡng `G4-15 ≥ 90%`** ngay cả ở biên trên (`23` khái niệm `supported` bị bỏ sót đã được xác nhận).

---

## 3. Kết quả Chạy Live Có giới hạn Ngày UTC `2026-12-06` (Option B)

- **Preflight Groq (`openai/gpt-oss-120b`):** PASS (`90` tokens, `891.8 ms`).
- **HTTP Edge Cases (`HTTP-01..HTTP-09`):** **`9/9` PASS** (`0` Groq tokens) → **G4-16 PASS**.
- **Task 4 — Held-out 20Q Chat (`HO4-01..HO4-20`, `state3_e5_frozen`):**
  - Hoàn tất **`20/20`** ca với `100%` bằng chứng đầy đủ (`37,873` tokens, trung bình `1,893.7` tokens/câu, trung vị độ trễ `19.4s`/câu trên CPU).
  - Chế độ sinh: `16/20` `llm`, `2/20` `extractive` (`HO4-03`, `HO4-08` do `truncated_text`), `2/20` `abstained` (`HO4-01`, `HO4-14` → false abstention `10.0%`).
  - Kiểm định trích dẫn 6 lớp: **`18/18` (`100%`) VALID** trên các ca không từ chối (`2/20` `not_applicable_abstention`).
- **Task 4 — `state3_e5_frozen` (`82/82` = 100% Candidate Chat hoàn tất!) & `state2_minilm_frozen` Paired (`25/35`):**
  - Hoàn tất **`22/22 (100%)` Robustness hợp lệ** (`18` ca mới ngày UTC `2026-12-08`: `11` `llm`, `2` `extractive`, `9` `abstained`; citation `12/13`, lỗi tại `MT-SWITCH`; `5` negative controls `PENDING` giữ nguyên `0` tokens). Tổng Candidate citation validity = **`65/69 (94.20%)`** (`4` lỗi: `Q003`, `Q007`, `Q015`, `MT-SWITCH` → `G4-09 FAIL`).
  - Hoàn tất **`25/35` State 2 Paired (`state2_minilm_frozen`)**: **`20/20` HO20 Paired** (`13` `llm`, `5` `extractive`, `2` `abstained` [`HO4-01`, `HO4-14`], `18/18` citation valid, TB `1,932.0` tok/câu) + **`5/10` Q40 Paired** (`Q005`, `Q012`, `Q014`, `Q016`, `Q018`; `3/4` citation valid, lỗi `Q018`; TB `1,937.8` tok/câu). Ca kế tiếp chưa chạy: **`state2_minilm_frozen::chat::Q021`**.
- **Hoàn tất `100%` Task 4 (`82/82` Candidate Chat + `35/35` State 2 Paired + `12/12` RAGChecker + `9/9` HTTP) & `1/8` Quiz S3 (`BST_R2 5/5`) dưới trần ngày phê duyệt `150,000` (UTC `2026-12-08`):**
  - **State 2 Paired (`35/35` = 100%):** `state3_e5_frozen` (`26` `llm`, `4` `extractive`, `5` `abstained`, TB `22.64s`) vượt `state2_minilm_frozen` (`23` `llm`, `6` `extractive`, `6` `abstained`, TB `33.82s`, nhanh hơn **`33.1%`**).
  - **RAGChecker (`12/12` = 100%):** **Mean Faithfulness = `80.83%`** (`0` contradicted; `7/12 = 1.00`, `HO4-14 = 0.00` do từ chối sai → **`G4-10 FAIL`**), **Mean GT Recall = `76.81%`**.
  - **Quiz (`4/8` chủ đề S3 đã chạy dưới trần `200,000`):** `BST_R2` (`5/5`, `14,705` tok, `err=None`), `AVL Tree` (`3/5` incomplete, `18,374` tok, `invalid_output`), `Quick Sort` (`3/5` incomplete, `18,269` tok, `invalid_output`), `Merge Sort` (`4/5` incomplete, `16,000` tok, `invalid_output`) → **`15/20` câu** (`5` det + `10` LLM), TB **`16,837` tok/chủ đề**.
- **Hoàn tất `100%` Task 5 Quiz A/B & Probes trong phiên Day 4 (UTC `2026-12-09`, trần ngày `200,000`, phân bổ Option A `Task 4 = 255k / Task 5 = 315k`):**
  - **Preflight Day 4 (`openai/gpt-oss-120b`):** `HTTP 200`, `80` tokens (`x-ratelimit-remaining-requests: 999/1000`, `x-ratelimit-remaining-tokens: 7920/8000`).
  - **4 chủ đề Quiz State 3 còn lại (`QZ_S4_05..08`):** `Dijkstra` (`3/5`, `16,829` tok, `invalid_output`), `BFS and DFS` (`2/5`, `20,428` tok, `invalid_output`), `Hash Table` (`2/5`, `6,721` tok, `err=provider`), `Stack and Queue` (`0/5`, `0` tok, `err=provider`).
  - **8/8 chủ đề Quiz State 2 Paired (`state2_minilm_frozen`, LLM-only):** `BST` (`4/5`, `17,881`), `AVL` (`4/5`, `15,951`), `Quick Sort` (`4/5`, `17,840`), `Merge Sort` (`1/5`, `14,820`, `timeout`), `Dijkstra` (`2/5`, `12,709`), `BFS and DFS` (`1/5`, `16,712`), `Hash Table` (`5/5`, `11,374`, `completed`), `Stack and Queue` (`1/5`, `11,950`) → tổng **`22/40` câu (`1/8` sạch `5/5`, `119,237` tok, `5,419.9` tok/câu)**.
  - **So sánh 8-topic A/B (`R4-01`):**
    - *Tổng hợp 8 chủ đề (thô):* S3 **`22/40`** (`1/8` sạch `5/5`, `5` det + `17` LLM, `111,326` tok, `5,060.3` tok/câu) vs S2 **`22/40`** (`1/8` sạch `5/5`, `119,237` tok, `5,419.9` tok/câu) → giảm thô `+6.63%` *(nhiễu do S3 bị lỗi `provider` sớm ở `Hash Table` và `Stack and Queue`)*.
    - *6 chủ đề sạch không lỗi `provider` (`BST`, `AVL`, `Quick Sort`, `Merge Sort`, `Dijkstra`, `BFS and DFS`):* S3 **`20/30`** (`104,605` tok, `5,230.3` tok/câu) vs S2 **`16/30`** (`95,913` tok, `5,994.6` tok/câu) → tổng token **`-9.06%`** (S3 tốn hơn), token/câu xác minh giảm **`+12.75%`** → **`R4-01 NOT MET (< 30%)`**, **`G4-12 FAIL (1/8 < 6/8)`**, **`G4-13 FAIL (22/40 < 32/40)`**.
  - **2 Probes chuyển giao từ State 2 (`state3_e5_frozen`):** `QZ_08` (`Algorithm Design Techniques` → `0/5`, `failed`, `11,929` tok, `invalid_output` do toàn bộ bị loại vì `missing_question_context`), `QZ_03_RAW_VALIDATION` (`Tree, BST & AVL` → `4/5`, `incomplete`, `14,819` tok, `2` det + `2` LLM, xác nhận chấp nhận HTTP 200 thay vì 422).
  - **Kiểm định cấu trúc & Semantic QA (`AI-assisted`, đã import & đối chiếu đầy đủ `48/48` câu):**
    - *Day 4 (`33` câu mới từ `STATE4_DAY4_QUIZ_SEMANTIC_QA_PACKAGE.md`, SHA-256 `6fc382ace346da7cd3de69a144590bcb1f47290ada77e75329841f09ab89884f`):*
      - **Group A (`state3_e5_frozen`, 4 chủ đề còn lại):** `7` câu → `4` Correctness PASS, `5` Grounding PASS, `4` Joint PASS.
      - **Group B (`state2_minilm_frozen`, 8 chủ đề ghép cặp):** `22` câu → `17` Correctness PASS, `12` Grounding PASS, `11` Joint PASS.
      - **Group C (`QZ_03_RAW_VALIDATION`):** `4` câu → `4` Correctness PASS, `2` Grounding PASS, `2` Joint PASS.
      - **Tổng Day 4 (`33` câu):** **`25` Correctness PASS, `19` Grounding PASS, `17` Joint PASS** *(bảo lưu lưu ý quy ước ở câu `#19`; toàn bộ trace lịch sử giữ `NOT_PERSISTED`)*.
    - *Hợp nhất cùng `15` đề xuất Day 3 (`48` câu đã phát hành):* **`38/48` Correctness PASS (`79.17%`), `28/48` Grounding PASS (`58.33%`), `26/48` Joint PASS (`54.17%`)**.
    - *So sánh đối xứng 8 chủ đề chính (loại trừ probes, giữ mẫu số dự kiến `40` câu/nhánh):*
      - **`state3_e5_frozen` (Hybrid Det+LLM):** `22/40` accepted → **`17/40` (`77.3%` của accepted) Correctness PASS**, **`14/40` (`63.6%`) Grounding PASS**, **`13/40` (`59.1%`) Joint PASS**.
      - **`state2_minilm_frozen` (LLM-only):** `22/40` accepted → **`17/40` (`77.3%` của accepted) Correctness PASS**, **`12/40` (`54.5%`) Grounding PASS**, **`11/40` (`50.0%`) Joint PASS**.
    - *Sổ QA hợp nhất (`STATE4_CONSOLIDATED_QA.jsonl`):* **`199` đơn vị duy nhất** (`34` `human_direct_confirmed`, `148` `ai_assisted_authorized`, `17` `pending` gồm `5` negative controls & `12` concept inventory; bảo toàn riêng `4` dòng mù retrieval `PENDING` và `4` phán quyết ngữ cảnh tách biệt).
  - **Đề xuất Backlog Cải tiến State 6 từ Phân tích Nguyên nhân Gốc Quiz:** (1) Loại bỏ phương án đúng trùng lặp / thiếu phân định chế độ độ phức tạp (`#03`, `#28`); (2) Bắt buộc nêu rõ tiền điều kiện thuật toán (`#02` loại heap, `#05` BFS đỉnh nguồn, `#23` phạm vi DFS, `#27` giả định phân bố hash, `#19` quy ước phân hoạch); (3) Kiểm chứng bước tính toán & công thức trong giải thích (`#10`, `#15`); (4) Siết chặt kiểm tra suy diễn nguồn dẫn (`#11`, `#13`, `#18`, `#19`, `#21`, `#22`, `#31`, `#33`); (5) Lưu trữ đầy đủ `deterministic_problem_spec`, solver execution trace và `llm_verification_result` thay vì `NOT_PERSISTED`.
  - **Sổ ngân sách cuối Day 4 (UTC `2026-12-09`):** `526,394 / 650,000` tokens (`164 / 320` ledger calls).
- **Hoàn tất `100%` Task 6 Legacy Roadmap trong phiên Day 5 cuối cùng (UTC `2026-12-10`):**
  - **Preflight Day 5 (`openai/gpt-oss-120b`):** `HTTP 200 OK`, `90` tokens (`1,355.0 ms`; `999/1000` requests còn lại, `7,910/8,000` TPM còn lại).
  - **`RM_02`** (`Ôn cây: binary tree, BST, AVL, heap`): `status=completed`, `HTTP 200`, `llm`, `generation_error=None`, **`13` mục**, **`15` citations** (`15/15` phân giải được toàn văn chunk E5), **`12` inner provider calls**, **`18,912` tokens** (`13,463` prompt + `5,449` completion), **`192.34s`** (so với baseline S2 đóng băng ngày `2026-12-06`: `13` mục, `15` citations, `12` calls, `19,794` tok, `238.9s`). Kiểm định tự động: `100%` DAG prerequisite hợp lệ, `12/13` `support_quote` khớp nguyên văn (`T10` lệch), **`AVL` bị lọt sang `uncovered_topics`** (`Binary Tree/BST/Heap` có mặt trong items), `6/66` tiêu đề nhiễu PDF/slide trong `uncovered_topics`.
  - **`RM_03`** (`Ôn đồ thị: biểu diễn, BFS, DFS, đường đi ngắn nhất`): `status=completed`, `HTTP 200`, `llm`, `generation_error=None`, **`13` mục**, **`16` citations** (`16/16` phân giải được toàn văn chunk E5), **`12` inner provider calls**, **`19,178` tokens** (`14,015` prompt + `5,163` completion), **`191.29s`** (so với baseline S2 ngày `2026-12-06`: `11` mục, `13` citations, `12` calls, `19,181` tok, `229.6s`). Kiểm định tự động: `100%` DAG prerequisite hợp lệ, `12/13` `support_quote` khớp nguyên văn (`T10` lệch), **`BFS` bị lọt sang `uncovered_topics`** (`Graph Representation/DFS/Shortest Path` có mặt trong items), `5/23` tiêu đề nhiễu PDF/slide trong `uncovered_topics`.
  - **Semantic QA Roadmap (`RM_02`, `RM_03` — ĐÃ IMPORT, `ai_assisted_authorized`, lưu tại `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`):**
    - Nguồn xác minh: `.local-qa/state4/STATE4_FINAL_ROADMAP_QA_PACKAGE.md` (`66,035` bytes, SHA-256 `44850faeb24417fefd0072e3853c4ea3f087c5b56393eb77f1f3d7cb84129a26`).
    - **`RM_02` (`state3_e5_frozen::roadmap::RM_02`):** Semantic Correctness = **`FAIL`**, Semantic Grounding = **`FAIL`**, cả 5 chiều rubric bổ trợ định tính = **`FAIL`** (`KU1: PARTIAL`, `KU2: PARTIAL`, `KU3: FAIL — thiếu AVL`, `KU4: PARTIAL`). Lý do chính: thiếu AVL, duyệt cây nhị phân/thao tác BST chưa đầy đủ, thiếu heapify/extract/đầy đủ tính chất heap; lỗi trình tự sư phạm (`T10` weighted-tree nâng cao lại là tiên quyết của `T2` Tree Fundamentals); scope drift (`T8–T11`); trùng lắp `T1`/`T4`; `T17` thiếu ngữ cảnh chứng minh; `T18` không phân biệt rõ explicit-key vs implicit-key Treap; `T10` lệch `support_quote` verbatim (dù ý nghĩa cốt lõi được hỗ trợ); `uncovered_topics` chứa mục trùng, ngoài phạm vi và boilerplate.
    - **`RM_03` (`state3_e5_frozen::roadmap::RM_03`):** Semantic Correctness = **`FAIL`**, Semantic Grounding = **`FAIL`**, cả 5 chiều rubric bổ trợ định tính = **`FAIL`** (`KU1: PARTIAL`, `KU2: FAIL — thiếu BFS`, `KU3: PASS`, `KU4: PARTIAL`). Lý do chính: thiếu BFS, biểu diễn đồ thị chưa đầy đủ, thiếu điều kiện áp dụng đường đi ngắn nhất; nội dung DFS/shortest-path nâng cao thiếu tiên quyết nền tảng; trùng lặp Fibonacci Heap (`T5`/`T9`); `T18` chủ yếu dựa mục lục; scope drift (`T12`/`T13` độ phức tạp tính toán); `T11` không phân biệt liệt kê mọi đường đi vs cây đường đi ngắn nhất; `T16` thiếu điều kiện & ký hiệu nhất quán; **`T21` không phân biệt FIFO Queue, Stack và Priority Queue do chính nguồn trích dẫn chứa phát biểu gây hiểu nhầm (ghi nhận rõ là lỗi chất lượng tài liệu corpus, không chỉ là ảo giác LLM)**; `T10` lệch `support_quote` verbatim; `uncovered_topics` chứa boilerplate và mục đã phủ một phần.
    - **Bảo toàn kết quả kiểm định cấu trúc độc lập:** `HTTP 2/2`, `DAG tiên quyết hợp lệ về mặt cấu trúc 2/2` *(không đồng nhất với chất lượng tiên quyết sư phạm)*, `31/31` citations phân giải toàn văn, `24/26` `support_quote` verbatim. Các nhãn 5 chiều & KU là phán quyết định tính bổ trợ, không tạo thêm cổng số lượng chính thức mới.

---

## 4. Đối soát Ngân sách Cuối cùng & Tách bạch 7 Tầng Đánh giá

1. **Đối soát Ngân sách Tích lũy (KHÔNG vượt bất kỳ trần nào; dự phòng `40,000` giữ KHÓA nguyên vẹn):**
   - **Phiên Day 5 (`UTC 2026-12-10`):** **`38,180` tokens** (`90` preflight + `18,912` `RM_02` + `19,178` `RM_03`), **`3` ledger calls** (`25` yêu cầu HTTP nội bộ tới Groq).
   - **Tích lũy toàn State 4:** **`564,574 / 650,000` tokens** (`85,426` còn lại = **`45,426` khả dụng** + **`40,000` dự phòng KHÓA**).
   - **Theo từng Task:**
     - `task4`: **`243,965 / 255,000`** (dư `11,035`) — **100% hoàn tất**.
     - `task5`: **`282,519 / 315,000`** (dư `32,481`) — **100% hoàn tất**.
     - `task6_roadmap`: **`38,090 / 40,000`** (dư `1,910`) — **100% hoàn tất**.
     - `reserve`: **`0 / 40,000`** — **KHÓA**.
   - **Ledger Calls vs Actual Provider HTTP Requests:** **`167 / 320` ledger calls** (cấp ca/lượt chạy) so với **`292` yêu cầu HTTP nội bộ thực tế tới Groq** (`8` preflight + `75` S3 Chat có token + `6` S3 Chat `quota_exceeded` Day 1 + `32` S2 Paired Chat + `12` RAGChecker + `76` S3 Quiz/Probes + `59` S2 Paired Quiz + `24` S3 Roadmap `RM_02`/`RM_03`).
2. **Tách bạch nghiêm ngặt các tầng bằng chứng (`199` đơn vị schema đóng băng + `2` đơn vị Roadmap đồng hành = `201` tổng đơn vị QA):**
   - *Live execution coverage:* **`158/158` (`100%`)** ca đủ điều kiện (`5` negative controls chưa xác thực GT giữ loại trừ `0` tokens).
   - *Automated structural / citation checks:* `48/48` Quiz hợp lệ cấu trúc, `65/69 (94.20%)` Chat citation-label valid, `2/2` Roadmap `HTTP 200` & `DAG cấu trúc hợp lệ` (`31/31` citations phân giải toàn văn, `24/26` `support_quote` verbatim). **KHÔNG** thay thế cho đánh giá ngữ nghĩa hay chất lượng sư phạm.
   - *Independent human judgments (`34` units):* `20` S3 HO20 (`8/20 PASS`), `5` S3 Q001–Q005, `9` HTTP edge cases (`9/9 PASS` status/expected scope).
   - *AI-assisted authorized proposals (`150` tổng = `148` trong `STATE4_CONSOLIDATED_QA.jsonl` + `2` trong `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`):* `92` Chat (`Q006–Q040`, `ROB 22`, `S2 Paired 35`), `48` Quiz (`38/48` đúng, `28/48` grounding, `26/48` Joint PASS), `4` Study Topics, `4` Retrieval contextual proposals *(tách biệt khỏi `4` dòng mù gốc `PENDING`)*, và **`2` Roadmap (`RM_02` FAIL/FAIL, `RM_03` FAIL/FAIL)**. Không bao giờ gán nhãn các đề xuất AI-assisted thành phán quyết độc lập của con người.
   - *Unresolved `PENDING` & Evidence Limitations (`17` units trong sổ + `4` dòng mù retrieval gốc + traces `NOT_PERSISTED`):* `5` negative controls GT (`ROB_UNANS_01..04`, `NEG-HO10`), `12` concept inventory, `4` original blind retrieval rows (`Q025` #30/#33, `Q037` #38/#43), lỗi chất lượng corpus ở `RM_03.T21`, và các trace nội bộ `NOT_PERSISTED`. **Không tuyên bố các bằng chứng chưa giải quyết này đã được giải quyết.**

---

## 5. Backlog Bàn giao Khả thi cho State 6 (Update) & State 7 (Final Testing & Deployment)

> **Quy ước phân biệt:** **[CONFIRMED]** = nguyên nhân gốc đã có bằng chứng trực tiếp trong dữ liệu thực đo State 4; **[PROPOSED]** = giả thuyết/hướng xử lý đề xuất cần xác minh bằng thí nghiệm A/B trong State 6.

1. **Chat Correctness & Completeness (`G4-07 FAIL`: HO20 `40.0%` direct human, Q40 `35.0%` AI-assisted):**
   - *[CONFIRMED]:* Nhiều câu trả lời thiếu Mandatory KUs dù bằng chứng có mặt trong Top-15 (`CER@15 = 77.5%–80.0%`), và `finish_reason="length"` gây `truncated_text` → rơi xuống `extractive` (`HO4-03`, `HO4-08`, `Q018`, `Q034`, `Q037`, `Q039`). Hai ca false abstention (`HO4-01`, `HO4-14`) kéo faithfulness xuống `0.00`.
   - *[PROPOSED]:* Rà soát ngưỡng abstention (`rag_engine.py`), tăng ngân sách token sinh/tối ưu prompt yêu cầu phủ đủ từng ý con câu hỏi (multi-part decomposition) trước khi rút gọn, và kiểm thử hồi quy trên tập HO20/Q40 trong State 6/7.
2. **Context Packing & Evidence Recall (`G4-06 FAIL` trên Q40: `60.0% < 70%`):**
   - *[CONFIRMED]:* Rớt **`17.5` điểm %** từ `CER@15 = 77.5%` xuống `Packed CER = 60.0%` trên `Q40` chứng minh nút thắt nằm ở khâu **chọn/nén đoạn (packing)** sau rerank chứ không chỉ ở dense/BM25 recall.
   - *[PROPOSED]:* Áp dụng packing đa dạng theo tài liệu/tiểu mục (MMR / aspect-diverse packing) thay vì cắt cứng top-k liên tiếp dễ trùng lặp ngữ cảnh trên cùng 1 trang PDF.
3. **Citation Validity & Semantic Grounding (`G4-09 FAIL 94.20%`, `G4-10 FAIL 80.83%`, Quiz Grounding `58.33%`):**
   - *[CONFIRMED]:* `4` lỗi citation-label tự động (`Q003`, `Q007`, `Q015`, `MT-SWITCH`); nhiều câu Quiz & Chat đúng về kiến thức ngoài nhưng trích đoạn được gắn nhãn không chứng minh trực tiếp cơ chế/điều kiện (`#11`, `#13`, `#18`, `#19`, `#21`, `#22`, `#31`, `#33`); `2/26` mục Roadmap có `support_quote` (`T10`) không khớp nguyên văn chunk trích dẫn.
   - *[PROPOSED]:* Thêm hậu kiểm ánh xạ nhãn trích dẫn (strict post-validator) cho Chat và nâng kiểm tra entailment giữa claim/explanation và chunk trích dẫn ở Quiz/Roadmap.
4. **Quiz Generation, Verification & Answer Uniqueness (`G4-12 FAIL 1/8`, `G4-13 FAIL 13/40 Joint PASS`):**
   - *[CONFIRMED]:* Tỷ lệ bộ sạch `5/5` rất thấp (`1/8` ở cả S3 và S2) do vòng checker loại mạnh nhưng không hội tụ; xuất hiện câu hỏi có **2 phương án cùng đúng** (`#03`, `#28`), **thiếu tiền điều kiện thuật toán** (`#02` loại heap, `#05` BFS đỉnh nguồn, `#23` DFS, `#27` hash), và **giải thích tính toán sai** (`#10` BST insert, `#15` `log2` vs `log^2`); chủ đề rộng (`QZ_08`) thất bại `0/5` vì `missing_question_context`.
   - *[PROPOSED]:* Bổ sung quy tắc kiểm tra tính duy nhất đáp án & chế độ độ phức tạp (average vs worst case), chuẩn hóa ràng buộc tiền điều kiện trong prompt sinh câu hỏi, và kiểm chứng số học cho câu hỏi truy vết.
5. **Study Topics Extraction & Legacy Roadmap Quality (`G4-15 FAIL`, `RM_02` & `RM_03` Semantic QA `FAIL`):**
   - *[CONFIRMED OBSERVATIONS]:* Bỏ sót `23` khái niệm `supported` trong Study Topics; trên Roadmap: (a) **Thiếu chủ đề bắt buộc** (`RM_02` thiếu `AVL`, duyệt cây nhị phân/BST/Heapify chưa đủ; `RM_03` thiếu `BFS`, biểu diễn đồ thị & điều kiện đường đi ngắn nhất chưa đủ); (b) **Lỗi trình tự tiên quyết sư phạm dù DAG cấu trúc hợp lệ** (`RM_02 T10` weighted-tree nâng cao đặt trước `T2` Tree Fundamentals; `RM_03` thiếu tiên quyết nền tảng cho DFS/shortest-path); (c) **Scope drift & trùng lặp chủ đề** (`RM_02` lệch `T8–T11` & trùng `T1`/`T4`; `RM_03` trùng Fibonacci Heap `T5`/`T9`, `T18` dựa mục lục, lệch `T12`/`T13`); (d) **Lỗi suy diễn trích dẫn & `support_quote`** (`RM_02 T17`/`T18`, `RM_03 T11`/`T16`, và `T10` lệch verbatim ở cả 2 ca); (e) **Lỗi chất lượng nguồn corpus** (`RM_03 T21` lẫn lộn FIFO Queue/Stack/Priority Queue bắt nguồn từ chính tài liệu nguồn gây hiểu nhầm); (f) **Nhiễu boilerplate** trong `uncovered_topics` (`Studeersnel`, tiêu đề tác giả/khoa, `Tips`, mục trùng).
   - *[PROPOSED ROOT CAUSES & FIXES]:* Áp đặt ràng buộc bao phủ bắt buộc các tiểu chủ đề mục tiêu người dùng trước khi cắt budget; bổ sung kiểm định tầng độ khó/tiên quyết sư phạm ngoài kiểm tra chu trình DAG; khử trùng ngữ nghĩa & lọc lạc đề; chuẩn hóa kiểm tra entailment & trích dẫn verbatim; kiểm duyệt/loại bỏ hoặc gắn cờ tài liệu nguồn kém chất lượng trong quy trình corpus hygiene; xây bộ lọc boilerplate/slide-header và alias Việt–Anh cho Study Topics & Roadmap.
6. **Token Efficiency (`R4-01 NOT MET`: `+6.63%` thô / `-9.06%` sạch trên 6 chủ đề):**
   - *[CONFIRMED]:* Deterministic solver chỉ kích hoạt trên `3/8` chủ đề (`5/22` câu S3), không đủ bù chi phí nhiều vòng refill LLM (`4–9` inner calls/bộ, trung bình `~16k–20k` tok/bộ Quiz và `~19k` tok/bộ Roadmap).
   - *[PROPOSED]:* Mở rộng độ phủ template deterministic sang các chủ đề còn lại (AVL, Dijkstra, BFS/DFS, Hash Table, Stack/Queue) và giảm số vòng retry lặp lại context dài; đánh giá lại tỷ lệ tiết kiệm trong State 6/7.
7. **Provider Resilience (`err=provider` ở `Hash Table` & `Stack and Queue`, `timeout` ở S2 `Merge Sort`):**
   - *[CONFIRMED]:* Giới hạn `8,000` TPM của Groq khiến các chuỗi gọi đa bước (Quiz/Roadmap `6–12` inner calls) nhạy cảm với lỗi `provider` nhất thời (`QZ_S4_07` dừng ở `2/5`, `QZ_S4_08` thất bại `0/5`) và `timeout` (`S2 Merge Sort` dừng `1/5`).
   - *[PROPOSED]:* Triển khai pacing thích ứng theo header `x-ratelimit-remaining-tokens`/`x-ratelimit-reset-tokens`, backoff có giới hạn cho lỗi 5xx/transient provider (khác với quota cạn), và kiểm thử chịu tải ở State 7.
8. **Missing Verification Observability (`NOT_PERSISTED` Traces):**
   - *[CONFIRMED]:* Backend đóng băng không lưu `deterministic_problem_spec`, solver execution trace, `llm_verification_result` và danh sách ứng viên bị loại ở Quiz/Roadmap (`NOT_PERSISTED`), làm giảm khả năng kiểm toán độc lập sau thực nghiệm.
   - *[PROPOSED]:* Bổ sung telemetry có cấu trúc (opt-in/debug mode) lưu đầy đủ spec, trace giải thuật, phán quyết checker và lý do loại ứng viên trong State 6 để phục vụ kiểm định tái lập ở State 7.

---

## 6. Ghi nhận Đóng Chính thức State 4 & Chuyển giao sang State 6 / State 7
- **Quyết định chính thức (ngày `2026-12-10`):** State 4 được đóng dưới trạng thái **`CLOSED WITH KNOWN LIMITATIONS — QUALITY NO-GO`** theo phê duyệt của Project Owner, gắn tag Git có chú thích `state-4-evaluation-closed-v1` trên nhánh `feat/state-4-re-evaluation`.
- **Bảo toàn tuyệt đối:** Toàn bộ `201` đơn vị QA (`34` human_direct_confirmed, `150` ai_assisted_authorized, `17` pending), `7` cổng `FAIL`, `Task 6 Legacy Roadmap` `0/2` semantic QA `FAIL`, `R4-01 NOT MET`, `564,574 / 650,000` tokens (`40,000` reserve khóa chưa dùng), `167 / 320` ledger calls (`292` inner HTTP requests), và `23/23` offline tests PASS được bảo toàn làm đường cơ sở đóng băng (frozen baseline).
- **Bàn giao chính thức:** Toàn bộ danh sách lỗi đã xác nhận, nguyên nhân gốc đề xuất, backlog ưu tiên `P0`/`P1`, tệp mã nguồn liên quan, bộ regression tests bắt buộc, tiêu chí nghiệm thu và chiến lược tích hợp nhánh được ban hành tại **`docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md`**. Việc tích hợp nhánh vào `main` và khởi động State 6 sẽ được thực hiện theo chỉ thị riêng của Project Owner.
