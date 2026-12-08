# STATE 4 — MA TRẬN NGHIỆM THU HỢP NHẤT (ACCEPTANCE MATRIX — DAY 3 ACCELERATED 200K SNAPSHOT)

**Ngày cập nhật:** 2026-12-08 (UTC `2026-12-08`)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái tổng thể hiện tại:** **`INCOMPLETE / NO-GO — HOÀN TẤT 100% TASK 4 (82/82 CANDIDATE CHAT + 35/35 STATE 2 PAIRED + 12/12 RAGCHECKER + 9/9 HTTP) + 4/8 CHỦ ĐỀ QUIZ S3 (15/20 CÂU); DỪNG SẠCH TẠI TRẦN NGÀY UTC 200,000 TOKENS (191,144/200,000); CHƯA ĐÓNG STATE 4`**
**Ngân sách đã tiêu thụ:** **`336,351 / 650,000` tokens** (`Task 4 = 243,795`, `Task 5 = 92,556`, dự phòng `40,000` vẫn **KHÓA**) | **`149 / 320` calls** | **1 worker**.

> **Nguyên tắc nghiệm thu:** Không miễn trừ bất kỳ cổng bắt buộc nào; không chuyển `PENDING` thành `PASS`; không tự động tuyên bố `GO` hoặc đóng State 4 khi còn thực nghiệm live chưa hoàn tất và chưa có Human QA cuối cùng.

---

## 1. Bảng 16 Cổng Nghiệm thu Bắt buộc (`G4-01`–`G4-16`) & Mục tiêu Nghiên cứu (`R4-01`)

| Gate | Yêu cầu bắt buộc | Kết quả thực đo hiện tại (2026-12-06) | Tập dữ liệu & Cỡ mẫu | Cấu hình | Bằng chứng | Trạng thái | Hành động còn lại |
|---|---|---|---|---|---|---|---|
| **G4-01** | `100%` bằng chứng bắt buộc được lưu cho thí nghiệm hoàn tất | `23/23` tests PASS; `100%` bằng chứng lưu đầy đủ cho Task 3 (`60Q`), Study Topics (`102`), Live `HO20` (`20/20`), Quiz #1 & `9` HTTP edge cases | Offline + Day-1 Live (`20` Chat + `1` Quiz + `9` HTTP) | `evaluation/state4/` | `task7_consolidated_summary.json`, `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`IN PROGRESS (100% ON COMPLETED)`** | Duy trì cho các lượt chạy nối tiếp ngày UTC kế tiếp |
| **G4-02** | `100%` benchmark ground truth được con người xác thực | Đã import xác nhận con người: GT `76 PASS, 6 PASS_WITH_CAVEAT, 5 PENDING`; Concepts `80 supported, 6 mentioned_only, 16 PENDING`; Retrieval `2,215` chấm điểm + `4 PENDING`. Đóng băng theo chế độ `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` | `87` GT + `102` Concepts + `2,219` Retrieval | `dataset_manifest_v4.json` | `.local-qa/state4/confirmed_*.json*` | **`PENDING`** *(KHÔNG tuyên bố 100%)* | Hoàn tất 5 negative controls, 16 concepts, 4 retrieval pairs nếu muốn đạt 100% |
| **G4-03** | `0%` embedding truncation | **`0.00%`** (`0 / 6,366` chunks E5-small ≤ `512` tok vs `43.20%` MiniLM). *(Lưu ý phân biệt: `truncated_text` ở `Q018/Q034/Q037/Q039` là cắt độ dài đầu ra LLM `finish_reason="length"`, không phải cắt đầu vào embedding)* | `6,366` chunks (`54` docs) | `S3_FROZEN_CANDIDATE` | `task3_core_rag_offline_report.json` | **`PASS`** | Bảo toàn |
| **G4-04** | `Graded nDCG@5 ≥ 0.70` | **`Q40 = 0.7129`** *(biên nhạy cảm 4 dòng PENDING: `[0.7062, 0.7129]`, vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`)* \| **`HO20 = 0.7111`** *(20/20 resolved, vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`)* | `Q40 v3` (`38/40` resolved), `HO20 v2` (`20/20` resolved) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`PASS`** *(kèm công bố biên nhạy cảm & giới hạn pooling Top-15)* | Bảo toàn |
| **G4-05** | `Complete Evidence Recall@15 ≥ 75%` | **`Q40 = 77.5%`** *(31/40, AND giữa các KU và tuân thủ `single`/`alternative`/`jointly_necessary`; vs S2 `65.0%`, diff `+12.5%`, 95% CI `[+0.0%, +25.0%]`, `6W/1L/33T`)* \| **`HO20 = 80.0%`** *(retrievable KUs, 16/20, vs S2 `75.0%`)* / **`75.0%`** *(all KUs gồm cả 2 ca có `KU2` ngoài nguồn `HO4-02`/`HO4-20`, 15/20, vs S2 `70.0%`)* | `Q40 v3` (`40`), `HO20 v2` (`20`) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`PASS`** *(kèm tách bạch retrievable-KU vs all-KU & giới hạn pooling Top-15)* | Bảo toàn |
| **G4-06** | `Packed Complete Evidence ≥ 70%` | **`Q40 = 60.0%`** *(24/40, vs S2 `45.0%`, diff **`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T`)* \| **`HO20 = 75.0%`** *(retrievable KUs, 15/20, vs S2 `70.0%`)* / **`70.0%`** *(all KUs gồm `HO4-02`/`HO4-20`, 14/20, vs S2 `65.0%`)* | `Q40 v3` (`40`), `HO20 v2` (`20`) | `S3_FROZEN_CANDIDATE` | `task3_and_task6_confirmed_metrics.json` | **`FAIL ON Q40 (60.0% < 70%) / PASS ON HO20`** | Giữ nguyên kết luận FAIL trên Q40; không hạ ngưỡng |
| **G4-07** | Chat đúng & đủ `≥ 80%` trên từng bộ benchmark | Hoàn tất **`100%` Task 4 Chat (`82/82` Candidate + `35/35` State 2 Paired)**: trên `HO20` có `2` ca xác nhận `FAIL (false_abstention)` (`HO4-01`, `HO4-14`) + `18` `PENDING` *(đề xuất AI tách riêng: `7 PASS, 12 FAIL, 1 PENDING`)*; `Q40` (`40`), `ROB` (`22`) & `S2` (`35`) chờ Human QA | `HO20` (`20`), `Q40` (`40`), `ROB` (`22`), `S2` (`35/35`) | `state3_e5_frozen` & `state2_minilm_frozen` | `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`PENDING HUMAN QA (HO20 AT RISK)`** | Owner chấm Human QA |
| **G4-08** | Chat false abstention `≤ 10%` | **`HO20 = 2/20 (10.0%)`** (`HO4-01`, `HO4-14`) \| **`Q40 = 2/40 (5.0%)`** (`Q014`, `Q025`) — cả hai bộ benchmark đều `≤ 10%` | `HO20` (`20/20`), `Q40` (`40/40`) | `state3_e5_frozen` | `task7_consolidated_summary.json` | **`PASS`** | Bảo toàn |
| **G4-09** | Citation-label validity `= 100%` | Kiểm định nhãn 6 lớp tự động (mẫu số: câu không từ chối): `HO20 = 18/18 (100.0%)` \| `Q40 = 35/38 (92.11%)` (`Q003`, `Q007`, `Q015` invalid) \| `ROB = 12/13 (92.31%)` (`MT-SWITCH` invalid) → tổng **`65/69 (94.20%) < 100%`** | `HO20` (`20`), `Q40` (`40`), `ROB` (`22`) | `citation_validator.py` | `task7_consolidated_summary.json` | **`FAIL (65/69 = 94.20% < 100%)`** | Ghi nhận `4` lỗi citation cho State 6 |
| **G4-10** | Faithfulness `≥ 90%` trên mẫu định trước | **`12/12` RAGChecker hoàn tất:** **Mean Faithfulness = `80.83%`** (`0.8083`, `0` claims `contradicted`; `7/12` đạt `1.00`, `HO4-14 = 0.00` do từ chối sai; trên `11` ca không từ chối = `88.18% < 90%`); **Mean GT Recall = `76.81%`** | `n=12` prespecified (`8` Q40 + `4` HO20) | `ragchecker_llm_entailment` (`openai/gpt-oss-120b`) | `ragchecker_state3_e5_frozen.jsonl` | **`FAIL (80.83% < 90%)`** | Giữ nguyên kết luận FAIL; không hạ ngưỡng |
| **G4-11** | Negative controls `= 100%` đúng kỳ vọng | **`5/5` ca negative controls (`ROB_UNANS_01..04`, `NEG-HO10`) đang `PENDING` ở bước Human Validation** nên bị loại khỏi tập chấp nhận (`0` tokens tiêu thụ) | `5` ca PENDING | `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` | `dataset_manifest_v4.json` | **`PENDING / BLOCKED BY UNRESOLVED GT`** | Cần xác thực 5 ca negative controls trước khi chấm G4-11 |
| **G4-12** | `≥ 6/8` bộ Quiz ứng viên đạt Human QA | Đã chạy **`4/8` chủ đề S3**: `BST_R2` (`5/5` completed, `14,705` tok), `AVL` (`3/5` incomplete, `18,374` tok), `Quick Sort` (`3/5` incomplete, `18,269` tok), `Merge Sort` (`4/5` incomplete, `16,000` tok) — tổng **`15/20` câu** (`5` det + `10` LLM), TB `16,837` tok/chủ đề; chờ Human QA & còn `4` chủ đề S3 (`QZ_S4_05_Dijkstra` kế tiếp) + `8` S2 + `2` probes | `4/8` S3 đã chạy, `0/8` S2 | `state3_e5_frozen` | `quiz_state3_e5_frozen.jsonl` | **`PENDING / IN PROGRESS (4/8 S3; 1/4 FULL 5/5)`** | Chạy nối tiếp từ `QZ_S4_05_Dijkstra` ngày UTC `2026-12-09` |
| **G4-13** | `≥ 32/40` câu Quiz ứng viên đạt Human QA | **`15/40` câu** từ `4/8` chủ đề S3 (`5` BST + `3` AVL + `3` Quick Sort + `4` Merge Sort) chờ Human QA *(tối đa còn `20` câu từ `4` chủ đề S3 còn lại → tổng tối đa `35/40`)* | `15/40` | `state3_e5_frozen` | `STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **`PENDING / IN PROGRESS (15/40)`** | Chạy nối tiếp `4` chủ đề S3 còn lại |
| **G4-14** | Study Topics Precision `≥ 90%` | **Provisional** trên 61 khái niệm đã trích xuất & đã giải quyết: Precision (`supported`+`mentioned_only`) = **`100.0%`** (`61/61`); Precision (`supported` only) = **`93.44%`** (`57/61`, khoảng bất định **`[87.69%, 93.85%]`**; khớp trạng thái `52/61 = 85.25%`) | `65` extracted (`4` PENDING) | Offline (`0` tok) | `task3_and_task6_confirmed_metrics.json` | **`PROVISIONAL / PENDING`** *(còn 4 PENDING; biên dưới `87.69% < 90%`)* | Giải quyết 16 khái niệm PENDING & tách 3 khái niệm kép (`REF-IND-03/05/09`) |
| **G4-15** | Study Topics Recall `≥ 90%` | **Provisional** trên `supported`: **`71.25%`** (`57/80` resolved), khoảng bất định **`[61.96%, 72.62%]`** *(không coi 16 khái niệm PENDING là vắng mặt)* | `102` concepts (`16` PENDING) | Offline (`0` tok) | `task3_and_task6_confirmed_metrics.json` | **`FAIL (PROVISIONAL — BIÊN TRÊN 72.62% < 90%)`** | Cải thiện danh mục trích xuất (23 khái niệm `supported` bị bỏ sót đã xác nhận) |
| **G4-16** | HTTP edge cases `= 100%` PASS | **`9/9 = 100% PASS`** — **ĐÃ ĐƯỢC PROJECT OWNER XÁC NHẬN HUMAN QA** *(phạm vi bảng status/expected; chưa đánh giá toàn bộ payload)* | `9` ca biên HTTP | FastAPI `TestClient` | `http_edge_cases_9.json`, `confirmed_live_human_qa_20261206.json` | **`PASS (CONFIRMED STATUS/EXPECTED SCOPE)`** | Bảo toàn |
| **R4-01** *(Research)* | Giảm token Quiz `≥ 30%` *(không phải release gate)* | Bảo lưu Pilot State 3: `4.53%` (`NOT MET`); Full 8-topic A/B chưa hoàn tất do `quota_exceeded` | `8` cặp A/B | Task 5 | — | **`PENDING`** | Báo cáo sau khi hoàn tất 8 cặp A/B |

---

## 2. Kết quả Core RAG Tính lại trên Nhãn Con người Xác nhận (`2,219` cặp mù đôi, `0` Groq Tokens)

### 2.1. Tập `Benchmark 40Q v3` (`38/40` truy vấn hoàn toàn resolved; `4` dòng PENDING thuộc `Q025` & `Q037`)

| Cấu hình | Graded nDCG@5 *(PENDING=0..3)* | MRR@15 *(g≥2)* | Recall@5 *(g≥2)* | Recall@15 *(g≥2)* | CompEv@15 | Packed CompEv |
|---|---:|---:|---:|---:|---:|---:|
| `BM25_ONLY` | `0.5806..0.5836` | `0.7752` | `0.4227` | `0.6615` | `60.0%` | `37.5%` |
| `S2_DENSE_MINILM` | `0.4285..0.4245` | `0.5602` | `0.3358` | `0.5356` | `42.5%` | `27.5%` |
| `S3_DENSE_E5` | `0.5814..0.5861` | `0.7751` | `0.4408` | `0.6770` | `67.5%` | `60.0%` |
| `S2_RRF_MINILM` | `0.5347..0.5257` | `0.7190` | `0.3863` | `0.6652` | `55.0%` | `32.5%` |
| `S3_RRF_E5` | `0.6327..0.6381` | `0.7883` | `0.4836` | `0.7522` | `70.0%` | `57.5%` |
| **`S2_FROZEN_HYBRID_RERANK`** | **`0.7150..0.7078`** | **`0.9350`** | `0.5433` | `0.6948` | `65.0%` | `45.0%` |
| `S3_ABLATION_E5_POOL30_ML512` | `0.7129..0.7062` | `0.9279` | `0.5546` | **`0.7657`** | **`77.5%`** | **`60.0%`** |
| **`S3_FROZEN_CANDIDATE`** | **`0.7129..0.7062`** | `0.9279` | `0.5546` | **`0.7657`** | **`77.5%`** | **`60.0%`** |

### 2.2. Tập `Held-out 20Q v2` (`20/20` truy vấn hoàn toàn resolved — `0` dòng PENDING)

| Cấu hình | Graded nDCG@5 | MRR@15 *(g≥2)* | Recall@5 *(g≥2)* | Recall@15 *(g≥2)* | CompEv@15 *(retr / all-KU)* | Packed CompEv *(retr / all-KU)* |
|---|---:|---:|---:|---:|---:|---:|
| `BM25_ONLY` | `0.5945` | `0.6875` | `0.4437` | `0.8044` | `80.0% / 75.0%` | `65.0% / 60.0%` |
| `S2_DENSE_MINILM` | `0.5226` | `0.6447` | `0.4090` | `0.6024` | `65.0% / 60.0%` | `55.0% / 50.0%` |
| `S3_DENSE_E5` | `0.6048` | `0.7247` | `0.4449` | `0.6519` | `65.0% / 60.0%` | `60.0% / 55.0%` |
| `S2_RRF_MINILM` | `0.6456` | `0.7668` | `0.4701` | `0.7740` | `75.0% / 70.0%` | `65.0% / 60.0%` |
| `S3_RRF_E5` | `0.6217` | `0.7597` | `0.4832` | `0.8151` | `80.0% / 75.0%` | `70.0% / 65.0%` |
| **`S2_FROZEN_HYBRID_RERANK`** | **`0.7160`** | `0.8425` | `0.5594` | `0.8032` | `75.0% / 70.0%` | `70.0% / 65.0%` |
| `S3_ABLATION_E5_POOL30_ML512` | `0.7111` | **`0.8625`** | `0.5625` | **`0.8711`** | **`80.0% / 75.0%`** | **`75.0% / 70.0%`** |
| **`S3_FROZEN_CANDIDATE`** | `0.7111` | **`0.8625`** | `0.5625` | **`0.8711`** | **`80.0% / 75.0%`** | **`75.0% / 70.0%`** |

> **Giới hạn Mẫu số KU & Pooling còn lại:** `CompEv@15` và `Packed CompEv` yêu cầu phủ **AND giữa mọi `ku_id` truy xuất được** đồng thời tuân thủ chặt **`single` / `alternative` (OR theo nhóm) / `jointly_necessary` (AND mọi bằng chứng cần đồng thời)** trong từng KU. Trên `HO20`, cột `retr` chỉ tính trên các KU có bằng chứng trong corpus; cột `all-KU` tính cả `HO4-02` & `HO4-20` (có `KU2` là hiệu đính ngoài nguồn, không thể phủ chỉ bằng truy xuất). Phán quyết độ liên quan bao phủ hợp Top-15 qua 8 cấu hình + packed + known evidence (`2,219` cặp; *pool-relative recall*).
