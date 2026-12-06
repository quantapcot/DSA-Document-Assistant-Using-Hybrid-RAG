# State 2 Acceptance Matrix (Round 2 Corrective — Pre-Live)

**Lưu ý:** Không tự cấp `PASS` cho bất kỳ gate nào cần QA Lead độc lập hoặc bằng chứng live.

| Gate | Ngưỡng gốc | Trạng thái Round 1 | Cập nhật kỹ thuật Round 2 | Bằng chứng Round 2 | Trạng thái hiện tại |
|---|---|---|---|---|---|
| **G2-01** | 100% router/target regression PASS | FAIL (D-01/02/03) | D-01/02/03 đã sửa; 295/295 targeted + corrective tests PASS; probes sạch | `evidence/offline/targeted_precommit.txt`, `evidence/probes/independent_probes_round2.json` | `READY_FOR_QA_REVIEW` |
| **G2-02** | False abstention ≤4/40 mỗi Config A & B | BLOCKED + D-04 | D-04 đã sửa; thiếu live 40×2 trên `qdrant_eval` | `test_state2_corrective.py` (D-04) | `BLOCKED` (B-01, B-02, B-04) |
| **G2-03** | ≥32/40 grounded useful answers mỗi config | BLOCKED + D-05 | D-05 đã sửa; thiếu live 40×2 & human review | `test_state2_corrective.py` (D-05) | `BLOCKED` (B-01, B-02, B-04) |
| **G2-04** | 8/8 OOD/unanswerable, 9/9 edge, 0 scope leak | BLOCKED | Mock/API negative & scope tests PASS; thiếu live 20 robustness & 9 edge | `targeted_pytest.txt` | `BLOCKED` (B-01, B-02) |
| **G2-05** | 0 text length bị nhãn JSON; Q018 trace | BLOCKED (code PASS) | SDK/API/FE fallback tiếp tục PASS; thiếu Q018 live trace | `targeted_pytest.txt` | `BLOCKED` (B-01, B-02) |
| **G2-06** | Mock 5/5; live ≥6/8 sạch 5/5, ≥32/40 verified | BLOCKED | Mock 8 nhóm Quiz đạt 5/5; D-07 đã sửa; thiếu live 8 ca | `targeted_pytest.txt` | `BLOCKED` (B-01, B-02, B-04) |
| **G2-07** | 0 avoidable 429 mock; live phân loại 429; topic policy chặt | FAIL + BLOCKED (D-06/07) | D-06 (fail-closed) và D-07 (bypass/VI/422) đã sửa & có regression; thiếu live 8 ca | `test_state2_corrective.py` (D-06, D-07) | `BLOCKED` (B-01, B-02) |
| **G2-08** | 4/4 Roadmap RM_01–04 grounded, đủ topic | BLOCKED + D-08/09 | D-08 (Tree/Heap) và D-09 (negation) đã sửa; thiếu live 4 ca | `test_state2_corrective.py` (D-08, D-09) | `BLOCKED` (B-01, B-02, B-04) |
| **G2-09** | Windows reliability 10/10; full 0 unresolved; `pip check` sạch | FAIL/BLOCKED | Reliability **10/10 PASS** (Python 3.11.9), `pip check` sạch; full suite còn 5 lỗi Evaluation baseline | `reliability_10x_summary.txt`, `full_pytest.txt`, `pip_check.txt` | `BLOCKED` (B-03) |
| **G2-10** | Research/config/API/session/secrets integrity | BLOCKED | 0 diff trên `evaluation/`, `data/`, `configs/`, `retrieval/`, `document_processing/`; 0 secrets; spec hash đã xác minh ở Round 2 doc; cần quyết định phạm vi docs Final/PDF | `git diff --stat` | `READY_FOR_QA_REVIEW` *(chờ quyết định scope docs)* |
