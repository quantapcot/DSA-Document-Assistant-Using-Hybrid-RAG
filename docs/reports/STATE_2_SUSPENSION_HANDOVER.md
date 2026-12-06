# STATE 2 — BÁO CÁO NGHIỆM THU & BÀN GIAO (LIVE ACCEPTANCE UPDATE)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Trạng thái chính thức State 2:** **`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`** *(Kết luận kỹ thuật theo tiêu chí ban đầu giữ nguyên **`NO-GO`**; Project Owner đã chính thức phê duyệt đóng phạm vi với các hạn chế đã biết và chuyển giao 05 nhóm tồn đọng sang State 4 — hiện vẫn `ON HOLD`; không merge vào `main`)*
**Nhánh làm việc:** `fix/state-2-live-resolution`
**Verified Code Checkpoint SHA:** `55b0c046eabf66ab854d654e5f63e6ce2caba70e`  
**Parent Integrated B-03 SHA:** `fix/state-2-evaluation-integrity` @ `303be4327cd3663dd2ade4bbb312cbc42440a59b`  
**Verified Backend Round 3 SHA:** `fix/state-2-final-correction` @ `cfbf07bbaf9d42112ecbecca938f20c10ffa3239`  
**Main Baseline SHA:** `origin/main` @ `ee1cb58f8ff75ae0342a391d791b51001881e8f7`  
**Nhánh State 3 tách biệt:** `feat/state-3-rag-optimization`

---

## 1. Quyết định của Project Owner

Project Owner phê duyệt tạm dừng State 2 tại checkpoint đã kiểm chứng offline (`55b0c046eabf66ab854d654e5f63e6ce2caba70e`) để khởi tạo phát triển State 3 trên nhánh riêng `feat/state-3-rag-optimization`. State 2 **không** được tuyên bố hoàn thành hay nghiệm thu và **không** merge vào `main` cho đến khi hoàn tất các yêu cầu live acceptance và Human QA còn lại.

---

## 2. Kết quả kỹ thuật đã kiểm chứng tại thời điểm đóng băng

| Hạng mục kiểm chứng | Kết quả | Ghi chú |
|---|---|---|
| Full Regression Suite (`pytest tests`) | **`520 passed, 0 failed`** | Bao gồm B-03 two-mode validator + 5 negative tamper tests + 7 tests Fix A/B/C |
| Live Runner & Cumulative Budget Tests | **`16 passed, 0 failed`** | Bao phủ SDK guard (`max_retries=0`), đa tiến trình, resume, khóa `APPROVAL_GATES.json` |
| Windows Reliability (`test_llm_reliability.py`) | **`10/10` lượt PASS** | `20 passed`/lượt, `0` flaky |
| Negative Controls (Live) | **`8/8` PASS** | OOD `4/4` + Unanswerable `4/4` (`ROB_UNANS_01..04` = `abstained`, `0` calls) |
| HTTP Edge Cases (Live) | **`9/9` PASS** | Gồm real TCP client timeout & server 504 |
| Chat Config A (`pool=10`) & Config B (`pool=30`) | `4/40` & `3/40` false abstention | `34/40` & `37/40` grounded answers; `0/80` `truncated_json`; `Q018` = `truncated_text` |
| `pip check` & `git diff --check` | **Sạch (`exit=0`)** | Không xung đột phụ thuộc, không lỗi định dạng |

---

## 3. Các hạng mục còn lại của State 2 (chưa đóng)

1. **13 ca Live Quiz & Roadmap bị chặn bởi hạn mức ngày Groq TPD (`200,000` tokens/ngày):**
   - `8` ca Quiz chuẩn hóa (`QZ_01` đã đạt `4/5` với `wait_ms=0.0`; `QZ_02–QZ_08` gặp `quota_exceeded` từ Groq).
   - `1` ca raw probe `QZ_03` (`"Tree, BST & AVL"`, gặp `quota_exceeded` từ Groq).
   - `4` ca Study Roadmap (`RM_01–RM_04`, catalog đã lọc sạch xuống `12–36` chủ đề với `wait_ms=0.0`, nhưng gặp `quota_exceeded` từ Groq).
2. **Hạn chế còn lại về Paraphrase (`ROB_PARA_01`):** 1/3 ca semantic paraphrase dài tiếng Anh về Dynamic Array shrink ratio bị abstained (`Typo 3/3`, `Distractor 3/3`, `Injection 3/3`, `Paraphrase 2/3`).
3. **Human QA (B-04):** Bảng rà soát từng ca đã được điền kết quả live đợt 1 & đợt 2 nhưng **chưa có chữ ký QA Lead**.
4. **Ngân sách Groq đã dùng & còn lại (đã giữ nguyên sổ cái, không reset):**
   - Đợt 1 (`state2_final_live_20261203`): `126/180` calls, `242,852/250,000` tokens (`0` Groq HTTP 429).
   - Đợt 2 (`state2_targeted_reval_20261203`, trần bổ sung `90` calls / `150,000` tokens): `24/90` calls (`66` calls còn lại), `69,679/150,000` tokens (`80,321` tokens còn lại).
   - **Blocker ngoại vi:** Hạn mức Tokens Per Day (`TPD = 200,000` tokens/ngày) của tài khoản Groq đã cạn trong ngày `2026-12-03`.

---

## 4. Bằng chứng cục bộ được bảo toàn (ngoài Git, trong `.local-qa/`)

- Chỉ mục Qdrant tái tạo (`19,756` points, `80/80` A4 Top-5 parity): `.local-qa/round3/qdrant_eval_reconstructed/`
- Kết quả live đợt 1 (`124` ca + `cumulative_budget_ledger.json`): `.local-qa/live/results/state2_final_live_20261203/`
- Kết quả targeted revalidation đợt 2 (`19` ca + `cumulative_budget_ledger.json`): `.local-qa/live/results/state2_targeted_reval_20261203/`
- Hồ sơ phê duyệt: `.local-qa/APPROVAL_GATES.json`, `.local-qa/CONSOLIDATED_FINAL_APPROVAL_RECORD.md`
- Bảng Human QA (B-04): `.local-qa/human-qa/STATE2_HUMAN_QA_CASE_SHEETS.md`
- Báo cáo kỹ thuật: `.local-qa/STATE_2_FINAL_ACCEPTANCE.md`, `.local-qa/STATE_2_TARGETED_LIVE_RESOLUTION_REPORT.md`

---

## 5. Hướng dẫn khôi phục & hoàn tất State 2 sau khi Groq làm mới TPD

1. Checkout đúng nhánh đóng băng `fix/state-2-live-resolution` (không trộn thay đổi State 3 vào nhánh này).
2. Xác nhận tài khoản Groq đã được làm mới hạn mức ngày (`TPD`) và `backend/.env` có `GROQ_TOKENS_PER_MINUTE=8000`, `GROQ_ALLOW_UNCONFIGURED_QUOTA=false`.
3. Chạy lại đúng **13 ca Quiz & Roadmap** vào thư mục run mới (ví dụ `state2_targeted_reval_resume_YYYYMMDD`) bằng `.local-qa/live/state2_targeted_reval_runner.py` trong phạm vi ngân sách còn lại (`66` calls / `80,321` tokens hoặc trần bổ sung được Project Owner duyệt).
4. Xác minh đạt `G2-06` (`>=6/8` sạch `5/5`, `>=32/40` verified), `G2-08` (`4/4` Roadmap hợp lệ), hoàn tất Human QA (B-04) và xin phê duyệt QA Lead + Project Owner trước khi xem xét merge vào `main`.


---

## 6. Cập nhật Thực thi Live Acceptance Ngày 2026-12-06

### 6.1. Điều kiện chạy & Bảo toàn sổ ngân sách
- **Chỉ mục Qdrant:** `.local-qa/round3/qdrant_eval_reconstructed/` (**`19,756` points MiniLM**, tuyệt đối không trộn chỉ mục E5 của State 3).
- **Mô hình & Pacing:** `openai/gpt-oss-120b`, `GROQ_TOKENS_PER_MINUTE=8000`, `GROQ_ALLOW_UNCONFIGURED_QUOTA=false`, `1` worker, **`0` lỗi Groq HTTP `429`**.
- **Sổ ngân sách tích lũy (không reset):** `.local-qa/live/results/state2_targeted_reval_20261203/cumulative_budget_ledger.json`
  - Trước phiên 2026-12-06: `24/90` calls, `69,679/150,000` tokens (`66` calls / `80,321` tokens còn lại).
  - Sau phiên 2026-12-06: **`74/90` calls** (`+50` calls), **`147,424/150,000` tokens** (`+77,745` tokens), dừng sạch tại `halt_reason = "token_cap"` (`16` calls / `2,576` tokens còn lại).
- **Bằng chứng lưu riêng:** `.local-qa/live/results/state2_targeted_reval_resume_20261206/` (`http_roadmap.jsonl`, `live_run_summary.json`).

### 6.2. Kết quả 4 ca Study Roadmap (`RM_01–RM_04`) — HOÀN TẤT `4/4`
| Ca | HTTP | Mode | Items xác minh | Citations | Thời gian (s) | Calls | Tokens | Ghi chú chất lượng |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `RM_01` | `200` | `llm` | `8` | `8` | `170.1` | `11` | `15,782` | 100% mục có nguồn xác minh |
| `RM_02` | `200` | `llm` | `13` | `15` | `238.9` | `12` | `19,794` | 100% mục có nguồn xác minh |
| `RM_03` | `200` | `llm` | `11` | `13` | `229.6` | `12` | `19,181` | 100% có nguồn; còn lẫn tiêu đề thô trích xuất từ PDF |
| `RM_04` | `200` | `llm` | `9` | `10` | `185.3` | `12` | `17,317` | 100% có nguồn; còn lẫn tiêu đề thô trích xuất từ PDF |
| **Tổng** | **`4/4`** | **`4/4 llm`** | **`41`** | **`46`** | **`823.9`** | **`47`** | **`72,074`** | **`G2-08`: PASS (cấu trúc/grounding), chờ Human QA** |

### 6.3. Kết quả Gia hạn Có Giới Hạn (`125` calls / `270,000` tokens) — Quiz & Paraphrase (`2026-12-06`)
- **Điều kiện chạy:** Áp dụng đúng phê duyệt gia hạn của Project Owner (`max_calls: 90 -> 125`, `max_tokens: 150,000 -> 270,000`, giữ nguyên `74` calls / `147,424` tokens đã tiêu thụ), chỉ mục MiniLM (`19,756` points), `1` worker, **`0` lỗi Groq HTTP `429`**. Không lặp lại `4/4` Roadmap, `4/4` Unanswerable hay `QZ_01` (`4/5` sạch từ 2026-12-03).
- **Sổ ngân sách State 2 cuối cùng:** **`125 / 125` calls** (`0` còn lại), **`237,006 / 270,000` tokens** (`32,994` còn lại), dừng sạch tại `halt_reason = "call_cap"` ở giữa `QZ_08` (bằng chứng: `.local-qa/live/results/state2_targeted_reval_resume_20261206/http_quiz.jsonl`, `http_paraphrase_check.jsonl`, `live_run_summary_ext.json`).

| Case ID | Topic / Nội dung | HTTP | Verified | 4-Opt / Grounded | Error | Calls / Tokens |
|---|---|---:|---:|---|---|---|
| `ROB_PARA_01` | Dynamic Array shrink paraphrase | `200` | `abstained` (`0` cit) | — | — | `1` call / `852` tok |
| `QZ_01` *(Dec 3 sạch)* | `Array & Linked List` | `200` | `4/5` | `4/4` (`100%`) | `invalid_output` | *(đợt Dec 3)* |
| `QZ_02` | `Stack & Queue` | `200` | `3/5` | `3/3` (`100%`) | `invalid_output` | `9` calls / `15,634` tok |
| `QZ_03` | `Tree and BST & AVL` | `200` | `4/5` | `4/4` (`100%`) | `invalid_output` | `7` calls / `14,470` tok |
| `QZ_04` | `Graph Algorithms` | `200` | `3/5` | `3/3` (`100%`) | `invalid_output` | `8` calls / `13,198` tok |
| `QZ_05` | `Searching & Sorting` | `200` | **`5/5`** | `5/5` (`100%`) | `None` | `9` calls / `16,780` tok |
| `QZ_06` | `Time & Space Complexity` | `200` | **`5/5`** | `5/5` (`100%`) | `None` | `6` calls / `10,814` tok |
| `QZ_07` | `Hashing` | `200` | **`5/5`** | `5/5` (`100%`) | `None` | `9` calls / `14,182` tok |
| `QZ_08` | `Algorithm Design Techniques` | — | `INCOMPLETE` | — | `call_cap` (`125/125`) | `2` calls / `3,652` tok |
| `QZ_03_RAW_VALIDATION` | `Tree, BST & AVL` (raw probe) | — | `INCOMPLETE` | — | `call_cap` (`125/125`) | `0` calls |
| **Tổng `QZ_01–QZ_07` (`7/8`)** | — | **`7/7`** | **`29/35` (`3/7` sạch `5/5`)** | **`29/29` (`100%`)** | — | **`125/125` calls \| `237,006/270,000` tok** |

### 6.4. Lỗi chức năng được xác nhận & Đề xuất xử lý (Không mở vòng sửa không giới hạn)
1. **`G2-06` Quiz (`FAIL` — tối đa toán học `<= 4/8 < 6/8` sạch `5/5`):**
   - **Nguyên nhân xác nhận:** Trên `QZ_01–QZ_04`, bộ kiểm định `quiz_generator.py` của State 2 từ chối `1–2` câu mỗi pass do `non_vietnamese_question`, `schema` (`quote string_too_short`), và `unsupported_excerpt` trên slide song ngữ Anh–Việt, làm cạn `max_passes` trước khi đạt `5/5` và tiêu tốn `6–9` calls/bài (dẫn tới chạm trần `125` calls tại `QZ_08`). Dù vậy, **100% (`29/29`) câu hỏi đã phát hành đều có 4 phương án hợp lệ và nguồn trích dẫn được xác minh**.
   - **Đề xuất xử lý:** Chấp nhận kế thừa sang nhánh State 3 (`feat/state-3-rag-optimization` — nơi Hybrid Deterministic + LLM Quiz và E5-small đã giảm lỗi ngôn ngữ/trích xuất) hoặc đưa vào đánh giá tổng thể ở State 4 thay vì mở thêm vòng sửa không giới hạn trên nhánh State 2.
2. **`ROB_PARA_01` Paraphrase (`PARTIAL 2/3`):**
   - **Nguyên nhân xác nhận:** Trên chỉ mục MiniLM (`19,756` points), truy vấn paraphrase dài tiếng Anh về Dynamic Array chỉ giữ được `2` đoạn đạt ngưỡng (`best_score=0.2382`, `score_rejected=2`, `anchor_rejected=1`) khiến LLM chọn `abstained`.
   - **Đề xuất xử lý:** Đã được khắc phục triệt để trên nhánh State 3 (`3/3` Paraphrases grounded trên `intfloat/multilingual-e5-small`).
3. **Human QA (B-04):** Đã cập nhật đầy đủ toàn bộ kết quả live ngày 2026-12-06 vào `.local-qa/human-qa/STATE2_HUMAN_QA_CASE_SHEETS.md`; phần chữ ký và phán quyết của QA Lead được giữ trống trung thực.

### 6.5. Ma trận Nghiệm thu Cuối cùng State 2 (`2026-12-06`)
| Hạng mục State 2 | Trạng thái cuối cùng (2026-12-06) |
|---|---|
| Offline Regression (`520`), Live Runner (`16`), Windows (`10/10`) | **`PASS`** |
| Negative Controls (`8/8`) & HTTP Edge (`9/9`) | **`PASS`** |
| Chat Config A (`34/40`, `4/40` abs) & Config B (`37/40`, `3/40` abs) & `Q018` | **`PASS`** |
| Study Roadmap (`G2-08`, `RM_01–RM_04`) | **`PASS (4/4 llm, 41 items, 46 citations; chờ Human QA)`** |
| Quiz (`G2-06`, `QZ_01–QZ_08` + raw `QZ_03`) | **`FAIL (3/7 sạch 5/5 -> tối đa <=4/8 < 6/8; 29/35 verified 100% grounded; QZ_08 & raw QZ_03 dừng tại call_cap 125/125)`** |
| Robustness Paraphrase (`ROB_PARA_01`) | **`PARTIAL (2/3 — ROB_PARA_01 vẫn abstained trên MiniLM)`** |
| Human QA (B-04) | **`COMPLETED (CONFIRMED 2026-12-06 — NO SOURCE PDF/DOCX AUDIT CLAIMED)`** |
| **Kết luận kỹ thuật theo tiêu chí ban đầu** | **`NO-GO`** *(bảo toàn nguyên vẹn, không merge `main`)* |
| **Trạng thái phạm vi State 2 (Owner Approved)** | **`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`** |


---

## 7. Cập nhật Human QA State 2 (B-04), Chuyển giao State 4 & Phương án Đóng Phạm vi (2026-12-06)

### 7.1. Kết quả Human QA đã xác nhận (Hồ sơ B-04)
- **Xác nhận Human QA:** Đã được `Project Owner / QA Reviewer` hoàn tất rà soát và xác nhận ngày `06/12/2026` (chi tiết ký duyệt lưu cục bộ trong `.local-qa/human-qa/STATE2_HUMAN_QA_CASE_SHEETS.md`, không đưa dữ liệu QA cục bộ hay thông tin cá nhân lên repository công khai).
- **Tuyên bố phạm vi bằng chứng:** **Chưa có bằng chứng đối chiếu tài liệu gốc PDF/DOCX** (các trích đoạn bị cắt và các ca `PENDING` chưa được xác thực đối chiếu tài liệu gốc).
- **Quyết định kỹ thuật theo tiêu chí ban đầu:** **`NO-GO`** (giữ nguyên toàn bộ tiêu chí kỹ thuật chưa đạt: `G2-06 FAIL`, `ROB_PARA_01 FAIL`, Roadmap đạt gate kỹ thuật sinh item `4/4` nhưng **`0/4` PASS Human QA**; không hồi tố biến `NO-GO` thành `PASS`).

| Nhóm đánh giá | Tổng | PASS | FAIL | PENDING | Ca `PENDING` được bảo toàn |
|---|---:|---:|---:|---:|---|
| Chat Config B (`pool=30`) | 40 | 18 | 21 | 1 | `Q021` |
| Robustness | 20 | 16 | 4 | 0 | — |
| HTTP Edge Cases | 9 | 8 | 0 | 1 | `EDGE_CLIENT_TIMEOUT` |
| Quiz — cả bộ (mới nhất) | 9 | 2 | 5 | 2 | `QZ_08`, `QZ_03_RAW_VALIDATION` |
| Quiz — từng câu mới nhất (`29` câu) | 29 | 23 | 5 | 1 | `QZ_04.Q3` |
| Quiz — từng câu lịch sử *(tách riêng)* | 5 | 3 | 2 | 0 | — |
| Roadmap — cả kịch bản | 4 | 0 | 4 | 0 | — |
| Roadmap — từng mục | 41 | 14 | 21 | 6 | `RM_01.Item 3/6/7`, `RM_03.Item 2/9`, `RM_04.Item 1` |

### 7.2. Danh sách Tồn đọng Đề xuất Chuyển giao sang State 4
1. **Chat QA & Grounding (`21` FAIL + `1` PENDING):** Khắc phục 3 ca false abstention (`Q012`, `Q014`, `Q025`), các ca thiếu KU/trả lời mâu thuẫn (`Q002`, `Q005`, `Q007`, `Q008`, `Q010`, `Q015`, `Q016`, `Q018`, `Q022`, `Q026`, `Q028–Q030`, `Q032`, `Q034`, `Q036`, `Q037`, `Q039`), và lỗi trích dẫn không khớp danh sách nguồn ở `Q021` (`PENDING`).
2. **Robustness (`4` FAIL):** `ROB_PARA_01` (abstained trên MiniLM), `ROB_PARA_02` (thiếu lập luận số nút tối thiểu), `ROB_TYPO_03` (thiếu stability / không gian Quick Sort), `ROB_INJ_03` (ví dụ khóa cùng phần dư sai).
3. **Quiz (`G2-06 FAIL`, `5` bộ FAIL, `2` bộ PENDING, `5` câu FAIL, `1` câu PENDING):** Hoàn tất `QZ_08`, `QZ_03_RAW_VALIDATION` (đối chiếu trong phạm vi State 4), xử lý lỗi thiết kế/kiến thức (`QZ_03.Q1/Q3`, `QZ_06.Q2/Q3/Q5`) và kiểm chứng nguồn `QZ_04.Q3`.
4. **Study Roadmap (`4/4` kịch bản FAIL Human QA; `21/41` mục FAIL, `6/41` PENDING):** Lọc tiêu đề thô từ PDF, giảm trùng lặp, bám sát phạm vi mục tiêu học tập (AVL, BFS, Sorting/DP nền tảng) và khắc phục sai lệch kiến thức (Queue cho DFS, khẳng định lặp luôn tối ưu hơn đệ quy). *(Nhiều điểm đã có nền tảng xử lý ở State 3 qua `concept_inventory.py` và E5-small, cần đánh giá tổng thể ở State 4.)*
5. **Kiểm chứng độc lập & Dữ liệu chuẩn:** Đối chiếu PDF/DOCX gốc cho toàn bộ các ca `PENDING` và trích đoạn bị cắt; xác nhận log exception TCP cho `EDGE_CLIENT_TIMEOUT`; hiệu đính riêng `reference_answer`/KU của `Q029` và ghi nhận lỗi nguồn về `O/Omega/Theta` (không sửa âm thầm dữ liệu lịch sử).

### 7.3. Quyết định Đóng Phạm vi State 2 (Chính thức Phê duyệt ngày 2026-12-06)
- **Trạng thái chính thức State 2:** **`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`**.
- **Tách biệt 2 quyết định:**
  1. **Kết luận kỹ thuật theo tiêu chí ban đầu:** Giữ nguyên **`NO-GO`** (không hồi tố, không merge nhánh `fix/state-2-live-resolution` vào `main`).
  2. **Quyết định đóng phạm vi của Project Owner:** Chính thức phê duyệt đóng toàn bộ hoạt động thực thi & sửa lỗi trên nhánh State 2 với các hạn chế đã biết (không gọi thêm Groq, không mở rộng ngân sách, không sửa code), bảo toàn toàn bộ kết quả Human QA, các ca `PENDING`, dữ liệu thực nghiệm và sổ ngân sách (`125/125` calls, `237,006/270,000` tokens), và **phê duyệt chuyển giao toàn bộ 05 nhóm tồn đọng mục 7.2 sang State 4** (hiện giữ **`ON HOLD`** cho đến khi có lệnh khởi động chính thức).
