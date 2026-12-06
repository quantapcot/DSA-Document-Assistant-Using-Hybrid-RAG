# STATE 4 — MA TRẬN NGHIỆM THU HỢP NHẤT (ACCEPTANCE MATRIX — DAY 1 BOUNDED LIVE SNAPSHOT)

**Ngày cập nhật:** 2026-12-06 (UTC `2026-12-06`)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái tổng thể hiện tại:** **`INCOMPLETE / NO-GO — DỪNG SẠCH TẠI HẠN MỨC NGÀY GROQ (quota_exceeded) & TRẦN NGÀY UTC 80,000 TOKENS; CHƯA ĐÓNG STATE 4`**
**Ngân sách đã tiêu thụ:** **`65,215 / 650,000` tokens** (`Task 4 = 40,007`, `Task 5 = 25,208`, dự phòng `40,000` vẫn **KHÓA**) | **`30 / 320` calls** | **1 worker**.

> **Nguyên tắc nghiệm thu:** Không miễn trừ bất kỳ cổng bắt buộc nào; không chuyển `PENDING` thành `PASS`; không tự động tuyên bố `GO` hoặc đóng State 4 khi còn thực nghiệm live chưa hoàn tất và chưa có Human QA cuối cùng.

---

## 1. Bảng 16 Cổng Nghiệm thu Bắt buộc (`G4-01`–`G4-16`) & Mục tiêu Nghiên cứu (`R4-01`)

| Gate | Yêu cầu bắt buộc | Kết quả thực đo hiện tại (2026-12-06) | Tập dữ liệu & Cỡ mẫu | Cấu hình | Bằng chứng | Trạng thái | Hành động còn lại |
|---|---|---|---|---|---|---|---|
| **G4-01** | `100%` bằng chứng bắt buộc được lưu cho thí nghiệm hoàn tất | `23/23` tests PASS; `100%` bằng chứng lưu đầy đủ cho Task 3 (`60Q`), Study Topics (`102`), Live `HO20` (`20/20`), Quiz #1 & `9` HTTP edge cases | Offline + Day-1 Live (`20` Chat + `1` Quiz + `9` HTTP) | `evaluation/state4/` | `task7_consolidated_summary.json`, `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`IN PROGRESS (100% ON COMPLETED)`** | Duy trì cho các lượt chạy nối tiếp ngày UTC kế tiếp |
| **G4-02** | `100%` benchmark ground truth được con người xác thực | Đã import xác nhận con người: GT `76 PASS, 6 PASS_WITH_CAVEAT, 5 PENDING`; Concepts `80 supported, 6 mentioned_only, 16 PENDING`; Retrieval `2,215` chấm điểm + `4 PENDING`. Đóng băng theo chế độ `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` | `87` GT + `102` Concepts + `2,219` Retrieval | `dataset_manifest_v4.json` | `.local-qa/state4/confirmed_*.json*` | **`PENDING`** *(KHÔNG tuyên bố 100%)* | Hoàn tất 5 negative controls, 16 concepts, 4 retrieval pairs nếu muốn đạt 100% |
| **G4-03** | `0%` embedding truncation | **`0.00%`** (`0 / 6,366` chunks E5-small vs `43.20%` MiniLM) | `6,366` chunks (`54` docs) | `S3_FROZEN_CANDIDATE` | `task3_core_rag_offline_report.json` | **`PASS`** | Bảo toàn |
| **G4-04** | `Graded nDCG@5 ≥ 0.70` | **`Q40 = 0.7129`** *(biên nhạy cảm 4 dòng PENDING: `[0.7062, 0.7129]`, vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`)* \| **`HO20 = 0.7111`** *(20/20 resolved, vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`)* | `Q40 v3` (`38/40` resolved), `HO20 v2` (`20/20` resolved) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`PASS`** *(kèm công bố biên nhạy cảm & giới hạn pooling Top-15)* | Bảo toàn |
| **G4-05** | `Complete Evidence Recall@15 ≥ 75%` | **`Q40 = 85.0%`** *(34/40, AND trên mọi KU truy xuất được; vs S2 `70.0%`, diff **`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T`)* \| **`HO20 = 85.0%`** *(17/20, vs S2 `85.0%`; loại trừ `KU2` ngoài tài liệu nguồn ở `HO4-02`/`HO4-20` khỏi mẫu số truy xuất được)* | `Q40 v3` (`40`), `HO20 v2` (`20`) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`PASS`** *(kèm công bố mẫu số KU & giới hạn pooling Top-15)* | Bảo toàn |
| **G4-06** | `Packed Complete Evidence ≥ 70%` | **`Q40 = 72.5%`** *(29/40, vs S2 `57.5%`, diff **`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T`)* \| **`HO20 = 80.0%`** *(16/20, vs S2 `80.0%`)* | `Q40 v3` (`40`), `HO20 v2` (`20`) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`PASS`** *(kèm công bố mẫu số KU)* | Bảo toàn |
| **G4-07** | Chat đúng & đủ `≥ 80%` trên từng bộ benchmark | Live `HO20` đã hoàn tất `20/20`, `Q40` hoàn tất `1/40` (`Q001`, `llm`, `valid`); `Q002..Q040` (`39/40`) dừng do `provider_quota_exceeded` | `HO20` (`20/20`), `Q40` (`1/40`) | `state3_e5_frozen` | `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`PENDING`** | Chấm Human QA `HO20`+`Q001` & chạy nối tiếp `Q002..Q040` ngày UTC kế tiếp |
| **G4-08** | Chat false abstention `≤ 10%` | Live `HO20`: **`2/20 = 10.0%`** (`HO4-01`, `HO4-14`); `Q40`: `0/1` (`Q001` trả lời `llm`, còn `39/40` chưa chạy) | `HO20` (`20/20`), `Q40` (`1/40`) | `state3_e5_frozen` | `task7_consolidated_summary.json` | **`IN PROGRESS (HO20=10.0%, Q40 1/40)`** | Chạy nối tiếp `Q002..Q040` ngày UTC kế tiếp |
| **G4-09** | Citation-label validity `= 100%` | Live `HO20` + `Q001` (kiểm định 6 lớp): **`19/19 = 100.0%` VALID** trên các câu không từ chối (`2/21` `not_applicable_abstention`) | `HO20` (`20/20`), `Q40` (`1/40`) | `citation_validator.py` | `task7_consolidated_summary.json` | **`IN PROGRESS (19/19 VALID)`** | Xác minh tiếp trên `Q002..Q040` & Robustness |
| **G4-10** | Faithfulness `≥ 90%` trên mẫu định trước | Chưa chạy live (mẫu `n=12` đã khóa trước, chờ lượt chạy nối tiếp) | `n=12` prespecified | Task 4 RAGChecker | `option_b_manifest.json` | **`PENDING`** | Chạy sau khi hoàn tất `Q40` Chat |
| **G4-11** | Negative controls `= 100%` đúng kỳ vọng | **`5/5` ca negative controls (`ROB_UNANS_01..04`, `NEG-HO10`) đang `PENDING` ở bước Human Validation** nên bị loại khỏi tập chấp nhận (`0` tokens tiêu thụ) | `5` ca PENDING | `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` | `dataset_manifest_v4.json` | **`PENDING / BLOCKED BY UNRESOLVED GT`** | Cần xác thực 5 ca negative controls trước khi chấm G4-11 |
| **G4-12** | `≥ 6/8` bộ Quiz ứng viên đạt Human QA | Chủ đề #1 (`Binary Search Tree`) chỉ đạt `1/5` câu do `quota_exceeded`; chủ đề #2 (`AVL Tree`) bị chặn bởi `daily_utc_cap:2026-12-06`; còn `7` chủ đề S3 + `8` chủ đề S2 | `1/8` S3 (partial), `0/8` S2 | `state3_e5_frozen` | `quiz_state3_e5_frozen.jsonl` | **`PENDING / INCOMPLETE`** | Chạy nối tiếp 8-topic A/B ngày UTC kế tiếp |
| **G4-13** | `≥ 32/40` câu Quiz ứng viên đạt Human QA | Mới sinh `1/40` câu (`1` deterministic verified cho BST) trước khi hết hạn mức ngày Groq | `1/40` | `state3_e5_frozen` | `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`PENDING / INCOMPLETE`** | Chạy nối tiếp Task 5 |
| **G4-14** | Study Topics Precision `≥ 90%` | **Provisional** trên 61 khái niệm đã trích xuất & đã giải quyết: Precision (`supported`+`mentioned_only`) = **`100.0%`** (`61/61`); Precision (`supported` only) = **`93.44%`** (`57/61`, khoảng bất định **`[87.69%, 93.85%]`**; khớp trạng thái `52/61 = 85.25%`) | `65` extracted (`4` PENDING) | Offline (`0` tok) | `task3_and_task6_confirmed_metrics.json` | **`PROVISIONAL / PENDING`** *(còn 4 PENDING; biên dưới `87.69% < 90%`)* | Giải quyết 16 khái niệm PENDING & tách 3 khái niệm kép (`REF-IND-03/05/09`) |
| **G4-15** | Study Topics Recall `≥ 90%` | **Provisional** trên `supported`: **`71.25%`** (`57/80` resolved), khoảng bất định **`[61.96%, 72.62%]`** *(không coi 16 khái niệm PENDING là vắng mặt)* | `102` concepts (`16` PENDING) | Offline (`0` tok) | `task3_and_task6_confirmed_metrics.json` | **`FAIL (PROVISIONAL — BIÊN TRÊN 72.62% < 90%)`** | Cải thiện danh mục trích xuất (23 khái niệm `supported` bị bỏ sót đã xác nhận) |
| **G4-16** | HTTP edge cases `= 100%` PASS | **`9/9 = 100% PASS`** (`HTTP-01..HTTP-09`, `0` Groq tokens) | `9` ca biên HTTP | FastAPI `TestClient` | `http_edge_cases_9.json` | **`PASS`** | Bảo toàn |
| **R4-01** *(Research)* | Giảm token Quiz `≥ 30%` *(không phải release gate)* | Bảo lưu Pilot State 3: `4.53%` (`NOT MET`); Full 8-topic A/B chưa hoàn tất do `quota_exceeded` | `8` cặp A/B | Task 5 | — | **`PENDING`** | Báo cáo sau khi hoàn tất 8 cặp A/B |

---

## 2. Kết quả Core RAG Tính lại trên Nhãn Con người Xác nhận (`2,219` cặp mù đôi, `0` Groq Tokens)

### 2.1. Tập `Benchmark 40Q v3` (`38/40` truy vấn hoàn toàn resolved; `4` dòng PENDING thuộc `Q025` & `Q037`)

| Cấu hình | Graded nDCG@5 *(PENDING=0..3)* | MRR@15 *(g≥2)* | Recall@5 *(g≥2)* | Recall@15 *(g≥2)* | CompEv@15 | Packed CompEv |
|---|---:|---:|---:|---:|---:|---:|
| `BM25_ONLY` | `0.5806..0.5836` | `0.7752` | `0.4227` | `0.6615` | `65.0%` | `47.5%` |
| `S2_DENSE_MINILM` | `0.4285..0.4245` | `0.5602` | `0.3358` | `0.5356` | `52.5%` | `32.5%` |
| `S3_DENSE_E5` | `0.5814..0.5861` | `0.7751` | `0.4408` | `0.6770` | `72.5%` | `67.5%` |
| `S2_RRF_MINILM` | `0.5347..0.5257` | `0.7190` | `0.3863` | `0.6652` | `60.0%` | `35.0%` |
| `S3_RRF_E5` | `0.6327..0.6381` | `0.7883` | `0.4836` | `0.7522` | `75.0%` | `67.5%` |
| **`S2_FROZEN_HYBRID_RERANK`** | **`0.7150..0.7078`** | **`0.9350`** | `0.5433` | `0.6948` | `70.0%` | `57.5%` |
| `S3_ABLATION_E5_POOL30_ML512` | `0.7129..0.7062` | `0.9279` | `0.5546` | **`0.7657`** | **`85.0%`** | **`72.5%`** |
| **`S3_FROZEN_CANDIDATE`** | **`0.7129..0.7062`** | `0.9279` | `0.5546` | **`0.7657`** | **`85.0%`** | **`72.5%`** |

### 2.2. Tập `Held-out 20Q v2` (`20/20` truy vấn hoàn toàn resolved — `0` dòng PENDING)

| Cấu hình | Graded nDCG@5 | MRR@15 *(g≥2)* | Recall@5 *(g≥2)* | Recall@15 *(g≥2)* | CompEv@15 | Packed CompEv |
|---|---:|---:|---:|---:|---:|---:|
| `BM25_ONLY` | `0.5945` | `0.6875` | `0.4437` | `0.8044` | `85.0%` | `70.0%` |
| `S2_DENSE_MINILM` | `0.5226` | `0.6447` | `0.4090` | `0.6024` | `70.0%` | `60.0%` |
| `S3_DENSE_E5` | `0.6048` | `0.7247` | `0.4449` | `0.6519` | `75.0%` | `70.0%` |
| `S2_RRF_MINILM` | `0.6456` | `0.7668` | `0.4701` | `0.7740` | `80.0%` | `70.0%` |
| `S3_RRF_E5` | `0.6217` | `0.7597` | `0.4832` | `0.8151` | `85.0%` | `75.0%` |
| **`S2_FROZEN_HYBRID_RERANK`** | **`0.7160`** | `0.8425` | `0.5594` | `0.8032` | `85.0%` | `80.0%` |
| `S3_ABLATION_E5_POOL30_ML512` | `0.7111` | **`0.8625`** | `0.5625` | **`0.8711`** | **`85.0%`** | **`80.0%`** |
| **`S3_FROZEN_CANDIDATE`** | `0.7111` | **`0.8625`** | `0.5625` | **`0.8711`** | **`85.0%`** | **`80.0%`** |

> **Giới hạn Mẫu số KU & Pooling còn lại:** `CompEv@15` và `Packed CompEv` yêu cầu phủ **AND toàn bộ `ku_id` có thể truy xuất được** trong `evidence_to_ku_map` (loại trừ `source_document_error=True` ở `Q029` và `supports_ku=False` / `academic_correction_beyond_source` ở `HO4-02`, `HO4-20`). Phán quyết độ liên quan bao phủ hợp của Top-15 qua 8 cấu hình + đoạn packed + bằng chứng đã biết (`2,219` cặp); các đoạn ngoài Top-15 ở cả 8 cấu hình chưa được chấm (*pool-relative recall*).
