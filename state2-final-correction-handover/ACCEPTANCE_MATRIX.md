# State 2 Acceptance Matrix (Round 3 Final Correction — Pre-Live)

**Lưu ý:** Giữ nguyên toàn bộ ngưỡng gốc G2-01–G2-10. Không tự cấp `PASS` thay QA Lead.

| Gate | Ngưỡng gốc | Round 2 | Cập nhật Round 3 | Bằng chứng | Trạng thái hiện tại |
|---|---|---|---|---|---|
| **G2-01** | 100% router/target regression PASS | PASS (offline, biên A\*) | D-03 (`A* Search`) đã đóng; 329/329 targeted+corrective+round3 PASS | `evidence/offline/targeted_pytest.txt`, `evidence/probes/round2_probes_after_r3.json` | `READY_FOR_QA_REVIEW` |
| **G2-02** | False abstention ≤4/40 mỗi Config A & B | FAIL + BLOCKED (D-10) | **D-10 đã đóng** (facet-aware substantive coverage); B-01 tái tạo xong chờ QA duyệt; thiếu B-02 & live 40×2 | `test_state2_round3.py`, `evidence/probes/round2_probes_after_r3.json` | `BLOCKED` (B-01 QA, B-02, B-04) |
| **G2-03** | ≥32/40 grounded useful answers mỗi config | FAIL + BLOCKED (D-12) | **D-12 đã đóng** (`[1, 99]`, `[-1]`, `[1-3]` → fallback extractive; giữ code & `dp[i][99]`); thiếu live 40×2 & Human QA | `test_state2_round3.py`, `evidence/probes/round2_probes_after_r3.json` | `BLOCKED` (B-01 QA, B-02, B-04) |
| **G2-04** | 8/8 OOD/unanswerable, 9/9 edge, 0 scope leak | BLOCKED | Offline/mock PASS; thiếu live 20 robustness & 9 edge | `evidence/offline/targeted_pytest.txt` | `BLOCKED` (B-01 QA, B-02) |
| **G2-05** | 0 plain-text bị nhãn JSON; SDK/deadline PASS; Q018 trace | BLOCKED (code PASS) | Offline/SDK/API fallback PASS; thiếu Q018 live trace | `evidence/offline/targeted_pytest.txt` | `BLOCKED` (B-01 QA, B-02) |
| **G2-06** | Mock 5/5; live ≥6/8 sạch 5/5, ≥32/40 verified | BLOCKED | Mock 8 nhóm Quiz PASS; thiếu live 8 ca & Human QA | `evidence/offline/targeted_pytest.txt` | `BLOCKED` (B-01 QA, B-02, B-04) |
| **G2-07** | 0 avoidable 429 mock; live phân loại 429; topic policy | FAIL + BLOCKED (D-11) | **D-11 đã đóng** (đủ 8 tổ hợp `RPM×TPM×RPD`, bắt buộc `TPM > 0`, `bypass=false`); thiếu live 8 ca | `test_state2_round3.py`, `evidence/probes/round2_probes_after_r3.json` | `BLOCKED` (B-01 QA, B-02) |
| **G2-08** | 4/4 Roadmap RM_01–04 grounded, đủ topic | BLOCKED (code PASS) | Offline/mock PASS (D-08, D-09 đóng); thiếu live 4 ca & Human QA | `evidence/offline/targeted_pytest.txt` | `BLOCKED` (B-01 QA, B-02, B-04) |
| **G2-09** | Windows reliability 10/10; full 0 unresolved; `pip check` | FAIL/BLOCKED | Reliability **10/10 PASS**, `pip check` sạch; full suite còn 5 lỗi Evaluation baseline (`503 passed, 5 failed`, đề xuất B-03 đã lập) | `evidence/offline/reliability_10x_summary.txt`, `full_pytest.txt`, `pip_check.txt` | `BLOCKED` (B-03) |
| **G2-10** | Research/config/API/session/secrets integrity | BLOCKED | 0 diff trên `evaluation/`, `data/`, `configs/`, `retrieval/`, `document_processing/`, `state2-handover/`, `state2-corrective-handover/`; 0 secrets | `git status --short`, `git diff --check` | `READY_FOR_QA_REVIEW` |
