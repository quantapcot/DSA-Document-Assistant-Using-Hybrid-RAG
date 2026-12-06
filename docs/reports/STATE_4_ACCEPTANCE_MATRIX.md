# STATE 4 — MA TRẬN NGHIỆM THU HỢP NHẤT (ACCEPTANCE MATRIX — MILESTONE 1 SNAPSHOT)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái tổng thể hiện tại:** **`PENDING / IN PROGRESS — CHỜ XÁC THỰC CON NGƯỜI BẮT BUỘC (TASK 2.4) TRƯỚC KHI CHẠY LIVE TASKS 4–6`**
**Ngân sách đã tiêu thụ:** **`0 / 650,000` tokens** | **`0 / 320` calls** (`0` Groq tokens trong Tasks 1–3 & Study Topics offline).

> **Nguyên tắc nghiệm thu:** Không miễn trừ âm thầm bất kỳ cổng bắt buộc nào; không ghi `PASS` cho chỉ số chưa đo hoặc chưa được con người xác thực; mọi chỉ số Core RAG trên Q40 hiện mang nhãn **`PRELIMINARY (LEGACY JUDGMENTS)`** cho đến khi hoàn tất chấm nhãn Balanced Pool ở Task 2.4.

---

## 1. Bảng 16 Cổng Nghiệm thu Bắt buộc (`G4-01`–`G4-16`) & Mục tiêu Nghiên cứu (`R4-01`)

| Gate | Yêu cầu bắt buộc | Kết quả thực đo hiện tại (2026-12-06) | Tập dữ liệu & Cỡ mẫu | Cấu hình | Bằng chứng | Trạng thái | Hành động còn lại |
|---|---|---|---|---|---|---|---|
| **G4-01** | `100%` bằng chứng bắt buộc được lưu cho thí nghiệm hoàn tất | Hạ tầng & schema bắt buộc đã cài đặt + `15/15` unit tests PASS; Task 3 & Study Topics offline lưu `100%` | Offline tests (`15`), Task 3 (`60Q`), Study Topics (`65+17`) | `evaluation/state4/` | `tests/test_state4_evaluation_infra.py`, `task3_run_manifest.json` | **`IN PROGRESS (OFFLINE PASS)`** | Xác minh `100%` cho các lượt chạy live Tasks 4–6 |
| **G4-02** | `100%` benchmark ground truth được con người xác thực | Gói xác thực đầy đủ đã sẵn sàng (`40Q v2` + `20Q Held-out` + `27` Robustness + `60Q` Balanced Pool + `65+17` Concept GT) | `40` + `20` + `27` + `82` | Versioned v4 datasets | `.local-qa/state4/STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md` | **`PENDING HUMAN VALIDATION`** | **BẮT BUỘC:** Project Owner rà soát & đóng băng trước khi chạy live |
| **G4-03** | `0%` embedding truncation | **`0.00%`** (`0 / 6,366` chunks E5-small vs `43.20%` = `2,750 / 6,366` MiniLM) | `6,366` chunks (`54` docs) | `S3_FROZEN_CANDIDATE` (`e5-small`, `512` tok) | `.local-qa/state4/task3_core_rag_offline_report.json` | **`PASS`** | Bảo toàn |
| **G4-04** | `Graded nDCG@5 ≥ 0.70` | **`0.6819`** *(preliminary legacy Stage 03 judgments; vs S2 `0.6882`, diff `-0.0063`, 95% CI `[-0.0363, +0.0264]`; `2/200` E5 top-5 unjudged)* | `Q40` (`n=40`) | `S3_FROZEN_CANDIDATE` (`pool=20, ml=256`) | `.local-qa/state4/task3_core_rag_offline_report.json` | **`FAIL (PRELIMINARY LEGACY)`** | Tính lại trên Balanced Pool sau khi Owner chấm nhãn Task 2.4 |
| **G4-05** | `Complete Evidence Recall@15 ≥ 75%` | **`80.0%`** trên `Q40` *(vs S2 `67.5%`, `+12.5%`)* \| **`75.0%`** trên `HO20` *(exact chunks)* | `Q40` (`n=40`), `HO20` (`n=20`) | `S3_FROZEN_CANDIDATE` | `.local-qa/state4/task3_core_rag_offline_report.json` | **`PASS (PRELIMINARY)`** | Xác nhận lại sau khi đóng băng nhãn Task 2.4 |
| **G4-06** | `Packed Complete Evidence ≥ 70%` | **`60.0%`** trên `Q40` *(vs S2 `47.5%`, diff `+12.5%`, 95% CI `[+2.5%, +25.0%]`, `5` thắng / `0` thua)* \| **`70.0%`** trên `HO20` | `Q40` (`n=40`), `HO20` (`n=20`) | `S3_FROZEN_CANDIDATE` (`budget=2048, max=10`) | `.local-qa/state4/task3_core_rag_offline_report.json` | **`FAIL ON Q40 / PASS ON HO20 (PRELIMINARY)`** | Phân tích nguyên nhân gốc tại Task 7; không hạ ngưỡng |
| **G4-07** | Chat đúng & đủ `≥ 80%` trên từng bộ benchmark | Chưa chạy live | `Q40` (`40`), `HO20` (`20`) | Task 4 | — | **`PENDING`** | Chạy sau khi đóng băng Ground Truth Task 2.4 |
| **G4-08** | Chat false abstention `≤ 10%` | Chưa chạy live | `Q40` (`40`), `HO20` (`20`) | Task 4 | — | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-09** | Citation-label validity `= 100%` | Bộ kiểm định 6 lớp đã xong (`8/8` edge tests PASS); chưa chạy live | Task 4 Chat | `citation_validator.py` | `tests/test_state4_evaluation_infra.py` | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-10** | Faithfulness `≥ 90%` trên mẫu định trước | Đã khóa trước mẫu `n=12` (`8` Q40 + `4` HO20); chưa chạy live | `n=12` prespecified | Task 4 RAGChecker | `docs/reports/STATE_4_EVALUATION_PLAN.md` | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-11** | Negative controls `= 100%` đúng kỳ vọng | Chưa chạy live | `robustness_v2.jsonl` | Task 4 | — | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-12** | `≥ 6/8` bộ Quiz ứng viên đạt Human QA | Chưa chạy live | `8` chủ đề × `2` hệ thống | Task 5 | — | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-13** | `≥ 32/40` câu Quiz ứng viên đạt Human QA | Chưa chạy live | `40` câu State 3 | Task 5 | — | **`PENDING`** | Chạy sau Task 2.4 |
| **G4-14** | Study Topics Precision `≥ 90%` | Đã kiểm toán `65` khái niệm bằng exact `chunk_id`; chờ Reference Concept Inventory được con người đóng băng | `65` khái niệm + `17` ứng viên | Task 6.1/6.2 (`0` tok) | `.local-qa/state4/task6_study_topics_exact_audit.json` | **`PENDING HUMAN CONCEPT GT`** | Tính P/R chính thức sau khi Owner xác nhận Phần D gói Validation |
| **G4-15** | Study Topics Recall `≥ 90%` | Đã giải quyết mâu thuẫn hit (`DSU 33/3`, `AdjMat 14/4`, `AdjList 12/2`, `SCC 10/2`, `Knapsack 5/2`, `KMP 5/1`, `Memo 3/1`); chờ Concept GT đóng băng | `6,366` chunks | Task 6.1/6.2 (`0` tok) | `.local-qa/state4/task6_study_topics_exact_audit.json` | **`PENDING HUMAN CONCEPT GT`** | Tính sau khi đóng băng Concept GT |
| **G4-16** | HTTP edge cases `= 100%` PASS | Chưa chạy live trên hạ tầng State 4 | `9` ca biên HTTP | Task 4 | — | **`PENDING`** | Chạy cùng Task 4 |
| **R4-01** *(Research)* | Giảm token Quiz `≥ 30%` *(không phải release gate)* | Bảo lưu Pilot State 3: `4.53%` (`NOT MET`); chưa chạy Full 8-topic A/B | `8` cặp A/B | Task 5 | — | **`PENDING`** | Báo cáo độc lập `MET`/`NOT MET` sau Task 5 |

---

## 2. Tóm tắt Kết quả Core RAG Controlled Ablation (Task 3 — Offline, `0` Groq Tokens)

| Cấu hình | `Q40` Graded nDCG@5 *(legacy)* | `Q40` Span nDCG@5 | `Q40` CompEv@15 | `Q40` Packed CompEv | `HO20` Chunk R@5 | `HO20` CompEv@15 | `HO20` Packed CompEv | CPU Warm p50 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `BM25_ONLY` (`1024`) | `0.5584` | `0.5517` | `60.0%` | `37.5%` | `0.7917` | `80.0%` | `65.0%` | `36.3` |
| `S2_DENSE_MINILM` (`1024`) | `0.3921` | `0.3749` | `42.5%` | `27.5%` | `0.6167` | `65.0%` | `55.0%` | `273.0` |
| `S2_RRF_MINILM` (`1024`) | `0.5065` | `0.4956` | `65.0%` | `32.5%` | `0.7833` | `75.0%` | `70.0%` | `308.1` |
| **`S2_FROZEN_HYBRID_RERANK`** (`pool=30, ml=512, 1024`) | **`0.6882`** | `0.6538` | `67.5%` | `47.5%` | `0.8417` | `75.0%` | `70.0%` | `5,510.8` |
| `S3_DENSE_E5` (`2048`) | `0.5479` | `0.5290` | `70.0%` | `60.0%` | `0.6917` | `60.0%` | `55.0%` | `152.8` |
| `S3_RRF_E5` (`2048`) | `0.6075` | `0.5798` | `65.0%` | `57.5%` | `0.7167` | `70.0%` | `65.0%` | `183.2` |
| `S3_ABLATION_E5_POOL30_ML512` (`2048`) | `0.6819` | `0.6525` | **`80.0%`** | **`60.0%`** | **`0.8583`** | **`75.0%`** | **`70.0%`** | `5,429.5` |
| **`S3_FROZEN_CANDIDATE`** (`pool=20, ml=256, 2048`) | `0.6819` | `0.6525` | **`80.0%`** | **`60.0%`** | `0.8417` | **`75.0%`** | **`70.0%`** | **`5,359.7`** |
