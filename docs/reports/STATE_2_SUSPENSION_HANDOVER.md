# STATE 2 — BÁO CÁO NGHIỆM THU & BÀN GIAO (LIVE ACCEPTANCE UPDATE)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)  
**Trạng thái State 2:** **`BLOCKED`** *(Đã hoàn tất 4/4 Study Roadmap live ngày 2026-12-06; dừng sạch tại trần ngân sách 150,000 tokens ở QZ_02; chưa merge vào `main`)*  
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

### 6.3. Kết quả Quiz & Trạng thái Ma trận Nghiệm thu State 2
- Do `4` ca Roadmap tiêu thụ `72,074` tokens (`~18,018` tokens/roadmap), phần ngân sách còn lại (`8,247` tokens) chỉ đủ chạy `pass 1` của `QZ_02` (`3` calls, `5,671` tokens -> `2/5` câu xác minh) trước khi chạm trần `token_cap` (`147,424 / 150,000` tokens).
- **Chưa hoàn tất (9 ca Quiz):** `QZ_02–QZ_08`, `QZ_03_RAW_VALIDATION` (và `QZ_01` đã có `4/5` ở đợt 2026-12-03). Không tự ý mở rộng ngân sách.
- **Tồn đọng Paraphrase:** `ROB_PARA_01` (`2/3` Paraphrase) giữ nguyên trạng thái lịch sử trên nhánh State 2 (không backport mã State 3 sang nhánh đóng băng).
- **Human QA (B-04):** Chưa có chữ ký QA Lead thực sự trên `.local-qa/human-qa/STATE2_HUMAN_QA_CASE_SHEETS.md`.

| Hạng mục State 2 | Trạng thái (2026-12-06) |
|---|---|
| Offline Regression (`520`), Live Runner (`16`), Windows (`10/10`) | **`PASS`** |
| Negative Controls (`8/8`) & HTTP Edge (`9/9`) | **`PASS`** |
| Study Roadmap (`G2-08`, `RM_01–RM_04`) | **`PASS (4/4 llm, 41 items, 46 citations; chờ Human QA)`** |
| Quiz (`G2-06`, `QZ_01–QZ_08` + raw `QZ_03`) | **`BLOCKED (chạm trần 150,000 tokens ở QZ_02; cần phê duyệt thêm ~95,000–115,000 tokens / ~45 calls nếu muốn chạy nốt 8+1 ca Quiz)`** |
| Robustness Paraphrase (`ROB_PARA_01`) | **`PARTIAL (2/3)`** |
| Human QA (B-04) & Owner/QA Sign-off | **`PENDING HUMAN QA`** |
| **Phán quyết State 2** | **`BLOCKED` (không merge `main`)** |
