# State 2 Corrective Fixing (Round 3) & Blocker Recovery — Tóm tắt bàn giao

**Ngày cập nhật:** 03/12/2026 (Asia/Saigon)  
**Nhánh làm việc:** `fix/state-2-final-correction` (tạo từ `origin/main` @ `ee1cb58f8ff75ae0342a391d791b51001881e8f7`)  
**Trạng thái Git:** `working-tree-only` *(chưa commit, chưa push, chưa merge `main`)*  
**Trạng thái QA:** **CHƯA NGHIỆM THU (`0/6` checklist, `0/10` gates signed-off) — CHƯA CHUYỂN STATE 3**

---

## 1. Tổng hợp kết quả sửa lỗi kỹ thuật Round 3

| Defect | Module chính | Trạng thái kỹ thuật | Tóm tắt thay đổi |
|---|---|---|---|
| **D-10** | `chat_retrieval.py` | `FIXED_PENDING_QA` | Tiêu thụ `plan.complexity_facet` (`time`/`space`/`both`/`None`); kiểm tra bằng chứng thực chất có giá trị/biên, không phủ định, đúng thuật toán mục tiêu (có theo dõi `active_subject`); báo rõ facet thiếu (`(thời gian)` / `(không gian)`) trong `missing_facets` và câu trả lời. |
| **D-11** | `llm_client.py`, `config.py`, `.env.example` | `FIXED_PENDING_QA` | Bắt buộc `GROQ_TOKENS_PER_MINUTE > 0` cho đường gọi live (fail-closed `not_configured`, 0 SDK call khi `TPM=0`, kể cả khi `RPM > 0` hoặc `RPD > 0`); cập nhật 4 mock fixtures RPM-only. |
| **D-12** | `citations.py` | `FIXED_PENDING_QA` | Thống nhất grammar citation: chặn `[1, 99]`, `[1, 2]`, `[-1]`, `[0]`, `[99]`, `[1][99]`, `[1-3]`, `[1–3]` qua fallback `extractive` + `invalid_output`, bảo toàn inline/fenced code, truy cập mảng (`arr[0]`, `dp[i][99]`) và Markdown link `[1](url)`. |
| **D-03 (A\*)** | `intent_router.py` | `FIXED_PENDING_QA` | Chuẩn hóa `\ba\*(?!\w)` → `"a star"` trong `match_text()` và thêm `A* Search` vào `_ALIASES`, không gây dương tính giả với `"a search"`. |

## 2. Kết quả kiểm thử (Windows / Python 3.11.9)

| Bộ kiểm thử | Round 2 | Round 3 (Hiện tại) | Exit | Bằng chứng |
|---|---|---|---:|---|
| `pip check` | Clean | **`No broken requirements found.`** | `0` | `evidence/offline/pip_check.txt` |
| Targeted State 2 + Round 2 + Round 3 (14 files) | 295 passed | **329 passed, 0 failed, 0 skipped** | `0` | `evidence/offline/targeted_pytest.txt` |
| Windows Reliability 10x (`test_llm_reliability.py`) | 10/10 PASS | **10/10 PASS** (20 passed/lượt) | `0` | `evidence/offline/reliability_10x_summary.txt` |
| Full Suite (`pytest tests`) | 469 passed, 5 failed | **503 passed, 5 failed, 0 skipped** (0 regression mới) | `1` | `evidence/offline/full_pytest.txt` |
| Round 1 & Round 2 Independent Probes | 3 gaps (D-10/11/12) | **0 technical gaps remaining** | `0` | `evidence/probes/round1_probes_after_r3.json`, `round2_probes_after_r3.json` |

## 3. Trạng thái chuẩn bị Blockers B-01–B-04

- **B-01 (`READY_FOR_QA_EQUIVALENCE_REVIEW`):** Đã tái tạo thành công `19.756` points (`6.366` Recursive + `13.390` Adaptive, `0` overlap, `model_check_exhaustive=PASSED`) tại `D:\DSA-State2-QA-Round3\qdrant_eval_reconstructed\` — xem `EVALUATION_INDEX_RECOVERY.md`.
- **B-02 (`BLOCKED`):** Đã lập template cấu hình & preflight checklist (`LIVE_PREFLIGHT.md`), chờ Project Owner cấp `GROQ_API_KEY`, hạn mức thực (`RPM/TPM/RPD > 0`) và ngân sách live.
- **B-03 (`BLOCKED`):** Đã lập đề xuất validator 2 chế độ (`EVALUATION_INTEGRITY_RESOLUTION.md`), chờ Evaluation Owner & QA phê duyệt trước khi sửa validator.
- **B-04 (`BLOCKED`):** Đã lập bảng chấm case-level & rubric (`HUMAN_QA_REVIEW_SHEET.md`), chờ kết quả live và chữ ký QA Lead.
