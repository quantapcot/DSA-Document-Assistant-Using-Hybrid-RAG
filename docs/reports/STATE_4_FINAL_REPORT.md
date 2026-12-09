# STATE 4 — BÁO CÁO TỔNG HỢP THỰC NGHIỆM (DAY 4 BOUNDED LIVE REPORT — INCOMPLETE)

**Ngày lập:** 2026-12-09 (UTC `2026-12-09`)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Ứng viên đóng băng:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`) — không tinh chỉnh.
**Quyết định kỹ thuật hiện tại:** **`NO-GO / INCOMPLETE — KHÔNG ĐÓNG STATE 4`** *(đã hoàn tất 100% Task 4 và 100% Task 5; còn 2 kịch bản Legacy Roadmap `RM_02`, `RM_03` ở Day 5 và hoàn tất semantic QA cho 33 câu Quiz mới sinh)*.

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
  - **Sổ ngân sách (UTC `2026-12-09`):** Phiên Day 4 tiêu thụ **`190,043` tokens** và **`15` ledger calls** (`1` preflight + `14` Quiz/probe runs); dừng sạch trước `RM_02` tại `daily_utc_cap:2026-12-09` (`190,043 + 19,000 > 200,000`). Tích lũy: **`526,394 / 650,000` tokens** (`Task 4 = 243,875 / 255,000` [dư `11,125`]; `Task 5 = 282,519 / 315,000` [dư `32,481`]; `Task 6 Roadmap = 0 / 40,000` [dư `40,000`]; **dự phòng `40,000` KHÓA**) | **`164 / 320` calls** (`156` calls còn lại).

---

## 4. Đánh giá Khả thi Ngân sách & Bước tiếp theo

1. **Khả thi ngân sách (Option B + Điều phối Option A đã phê duyệt — KHÔNG mở khóa `40,000` reserve):**
   - **Task 4 (`Chat` + `RAGChecker`):** **100% HOÀN TẤT** (`243,875 / 255,000`, dư `11,125` tokens).
   - **Task 5 (`Quiz A/B` + `2 Probes`):** **100% HOÀN TẤT** (`282,519 / 315,000`, dư `32,481` tokens).
   - **Task 6 (`Legacy Roadmap`):** Còn nguyên **`40,000 / 40,000`** tokens cho **`2` kịch bản duy nhất còn lại (`RM_02`, `RM_03`)** (ước tính `~32k–38k` tokens, dư khả năng hoàn tất trong `1` phiên ngắn ngày UTC `2026-12-10`).
2. **Ngân sách còn lại:** **`123,606 / 650,000` tokens** (`83,606` khả dụng + `40,000` dự phòng **KHÓA**), **`156 / 320` calls**. Ca nối tiếp chính xác: **`state3_e5_frozen::roadmap::RM_02`**.
3. **Gói Human QA hợp nhất:** `.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md`, `.local-qa/state4/STATE4_DAY4_QUIZ_SEMANTIC_QA_PACKAGE.md` & `.local-qa/state4/STATE4_CONSOLIDATED_QA.jsonl` (**`199` đơn vị QA duy nhất**: `34` `human_direct_confirmed`, `148` `ai_assisted_authorized`, `17` `pending`; sẵn sàng nối tiếp Day 5 tại `state3_e5_frozen::roadmap::RM_02`).
