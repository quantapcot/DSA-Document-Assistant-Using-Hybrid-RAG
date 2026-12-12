# STATE 6.8.2 — TARGETED LIVE EVALUATION PLAN (CHAT CORRECTNESS & FAITHFULNESS)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** **`READY FOR APPROVAL`** *(KHÔNG gọi Groq trong State 6.8.2 offline)*  
**Mục tiêu:** Xác minh hai cổng chất lượng live còn lại của Chat sau `P0-01`/`P0-02`/`P0-03`:
- **`G4-07`:** Chat Answer Correctness trên `HO20 v2` (`>= 80.0%`, baseline lịch sử `40.0%`).
- **`G4-09`:** Automated Citation-Label Validity (`= 100%`, baseline `94.20%`).
- **`G4-10`:** Citation Faithfulness / RAGChecker (`>= 90.0%`, baseline `80.83%`).

---

## 1. Dataset & Case IDs
- **Primary Live Split:** `evaluation/state4/datasets/heldout_20_v2.jsonl` (`HO20-01` đến `HO20-20`, `20` queries).
- **Regression Diagnostic Subset (không dùng tuning):** `HO4-01`, `HO4-03`, `HO4-08`, `HO4-14` (các ca false abstention / length truncation ở State 4).
- **Corpus:** `eval_e5_small_recursive_512` (`6,366` chunks, chỉ đọc).

## 2. Rubric & Acceptance Criteria
- **Correctness (`G4-07`):** Đúng học thuật DSA, trả lời đủ mọi ý/điều kiện được hỏi theo `expected_knowledge_units` (`>= 16 / 20 = 80.0%`), không bị false abstention khi có bằng chứng.
- **Citation Label Validity (`G4-09`):** `100%` nhãn `[k]` trong câu trả lời nằm trong `1..len(citations)` và khớp `1-1` với `response.citations`.
- **Semantic Faithfulness (`G4-10`):** Mọi khẳng định chính được đoạn trích hỗ trợ trực tiếp (`>= 90.0%` trên đánh giá RAGChecker / human review).

## 3. Ngân sách Token, Admission & Kiểm soát Quota (`C52`)
- **Estimated Live Calls:** **`20` calls** (Chat generation `HO20`) + **`20` calls** (nếu dùng LLM-as-judge RAGChecker; hoặc human review `0` calls). Tổng tối đa **`~40` calls**.
- **Admission theo Tổng Token Reservation Thực tế:** Mỗi request phải được `provider_budget.acquire()` cấp phát theo `estimate_tokens(messages, response_format) + max_completion_tokens` (`~3,800–4,200` tokens/call → tổng `~76,000–84,000` tokens cho 20 Chat calls).
- **Rolling RPM / TPM / TPD & Concurrency:** Chạy tuần tự (`concurrency = 1`) dưới cơ chế rolling window của `provider_budget.py`, kết hợp đọc header `x-ratelimit-remaining-tokens`, `x-ratelimit-reset-tokens` và `retry-after` khi khả dụng. **Lưu ý:** Không coi một khoảng ngủ cố định 32 giây là bảo đảm đủ quota; pacing thực tế phải tuân theo `provider_budget` và rate-limit headers.
- **Checkpoint / Resume & Stop Conditions:** Lưu kết quả từng `query_id` vào `.local-qa/state6/chat_ho20_live_checkpoint.jsonl` để resume an toàn. Dừng ngay lập tức khi gặp `quota_exceeded` (cạn hạn mức ngày/billing), `429` lặp vượt retry window, `5xx` liên tiếp `>= 3` lần, hoặc `G4-09 < 100%`.
