# STATE 2 — BÁO CÁO ĐÓNG BĂNG TẠM DỪNG (SUSPENSION HANDOVER)

**Ngày đóng băng:** 2026-12-03 (Asia/Saigon)  
**Trạng thái State 2:** **`FROZEN — PENDING LIVE ACCEPTANCE`** *(Chưa hoàn tất, chưa nghiệm thu, chưa merge vào `main`)*  
**Nhánh đóng băng:** `fix/state-2-live-resolution`  
**Verified Code Checkpoint SHA:** `55b0c046eabf66ab854d654e5f63e6ce2caba70e`  
**Parent Integrated B-03 SHA:** `fix/state-2-evaluation-integrity` @ `303be4327cd3663dd2ade4bbb312cbc42440a59b`  
**Verified Backend Round 3 SHA:** `fix/state-2-final-correction` @ `cfbf07bbaf9d42112ecbecca938f20c10ffa3239`  
**Main Baseline SHA:** `origin/main` @ `ee1cb58f8ff75ae0342a391d791b51001881e8f7`  
**Nhánh State 3 tiếp nối:** `feat/state-3-rag-optimization` (tạo trực tiếp từ checkpoint đóng băng của State 2)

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
