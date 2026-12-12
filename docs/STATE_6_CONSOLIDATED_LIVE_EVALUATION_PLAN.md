# STATE 6 — CONSOLIDATED TARGETED LIVE EVALUATION PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `PLAN READY — NOT EXECUTED` (`0` live calls thực hiện trong State 6.8.6)  
**Nguyên tắc:** KHÔNG dùng `HO20` để tuning; chỉ đánh giá trên candidate đã đóng băng sau khi được phê duyệt ngân sách live.

---

## 1. Tổng hợp Ngân sách Live Evaluation (Phân tách Runs vs API Calls)

| Thứ tự ưu tiên | Sub-state & Gate | Quy mô Runs / Cases | Ước tính API Calls | Expected Tokens | Worst-Case Reservation (gồm retry allowance ~20%) | Hình thức chấm điểm |
|---|---|---|---:|---:|---:|---|
| **P1 (Wave 1 — Cao nhất)** | **6.8.2 Chat** (`G4-07`, `G4-10`) | **Đúng `20` cases `HO20`** (`heldout_20_v2.jsonl`, **không** thay thế bằng Q40 sample để tính `G4-07`) | `20` calls | `~42,000` tok | `~58,000+` tok *(ước tính có retry; không phải hard upper bound)* | Human rubric (ưu tiên thay LLM-as-judge) |
| **P2 (Wave 2)** | **6.8.3 Quiz** (`G4-12 >= 6/8`, `G4-13 >= 32/40`, `QZ_08`) | `9–10` quiz runs (`8` core topics + `QZ_08`) | `45–60` stage calls | `~95,000` tok | `~135,000+` tok *(tùy số vòng refill/repair)* | Deterministic solver + Human QA |
| **P3 (Wave 3)** | **6.8.4 Roadmap** (`RM_02`–`RM_05`) | `4` roadmap runs | `24–36` stage calls | `~50,000` tok | `~70,000+` tok *(tùy số batch & retry)* | Structural DAG + verbatim check + Human 5D rubric |
| **P4 (Wave 4)** | **6.6.6 AI Code Tutor** (`9/9` modes) | `12–18` tutor scenarios | `12–18` calls | `~35,000` tok | `~50,000+` tok *(capped `<= 3,800` tok/call)* | Schema/provenance check + Human pedagogical rubric |
| **TỔNG CỘNG (Ước tính lập kế hoạch)** | **4 Waves** | **`45–52` runs** | **`101–134` API calls** | **`~222,000` tok** | **`~313,000+` tok** *(ước tính lập kế hoạch, **không** coi là hard worst-case đã chứng minh)* | **Chạy theo từng wave có cumulative cap & checkpoint/resume** |

---

## 2. Điều kiện Vận hành, Checkpoint/Resume & Stop Conditions
- **Concurrency:** `1` (tuần tự tuyệt đối trong 1 tiến trình để `ProviderBudget` kiểm soát chặt TPM/RPM/RPD/TPD).
- **Header-Driven Pacing:** Nghỉ theo `retry-after` / `x-ratelimit-reset-tokens` trả về từ Groq thay vì sleep cố định.
- **Checkpoint / Resume:** Ghi kết quả từng `case_id` ra tệp JSONL sau mỗi run; nếu dừng giữa chừng chỉ chạy tiếp các `case_id` chưa hoàn tất.
- **Stop Conditions bắt buộc:**
  1. Dừng ngay lập tức khi gặp `quota_exceeded` (cạn TPD/RPD) và lưu checkpoint.
  2. Dừng phiên khi gặp `2` lỗi `provider_unavailable` liên tiếp sau retry.
  3. Không vượt quá ngân sách token đã phê duyệt của từng wave.
