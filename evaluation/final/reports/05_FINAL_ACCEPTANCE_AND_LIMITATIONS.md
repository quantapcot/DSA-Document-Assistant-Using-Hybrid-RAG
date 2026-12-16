# 05 — NGHIỆM THU CUỐI CÙNG, HẠN CHẾ VÀ PHÂN TÁCH HỌC THUẬT VS PRODUCTION

Tài liệu này cung cấp ma trận nghiệm thu đầy đủ gồm **`24` cổng** ([`acceptance_matrix.csv`](../data/acceptance_matrix.csv)), báo cáo trung thực mọi mục tiêu chưa đạt hoặc bị chặn, phân tích các hạn chế khoa học/kỹ thuật, và phân định dứt khoát giữa **Nghiệm thu Học thuật (`GO`)** và **Sẵn sàng Production Công cộng (`NO-GO`)**.

---

## 1. Ma Trận Nghiệm Thu Toàn Hệ Thống (`24` Cổng)

| Mã Cổng | Giai đoạn | Tiêu chí | Ngưỡng | Kết quả thực đo | Trạng thái | Phương pháp xác minh |
|---|---|---|---|---|---|---|
| `G4-01` | State 4/7 | Lưu vết bằng chứng bắt buộc | `100%` | `33/33` `EXACT_HASH_MATCH` (giữ nguyên vết `NOT_PERSISTED` lịch sử S4) | `PASS_WITH_CAVEAT` | `MACHINE_VERIFIED` |
| `G4-02` | State 4/7 | Ground Truth có xác thực con người | `100%` | `state7_v2` đóng băng có PO sign-off (`0` PENDING) | **`PASS`** | **`HUMAN_VERIFIED`** |
| `G4-03` | State 4/6.8 | Cắt cụt Embedding (E5-small) | `0%` | `0,00%` (`0/6.366` chunks) | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-04` | State 4/6.8 | Graded `nDCG@5` (Q40 & HO20) | `>= 0,70` | `Q40 = 0,7129`, `HO20 = 0,7111`; `40/40` parity | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-05` | State 4/6.8 | Complete Evidence Recall@15 | `>= 75%` | `Q40 = 77,5%` (`31/40`), `HO20 = 80,0%` retr. / `75,0%` all-KU | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-06` | State 4/6.8 | Packed Complete Evidence Recall | `>= 70%` | `Q40 = 75,0%` (`30/40`, C55 `<= 2.560` tok), `HO20 = 75,0%` | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-07` | State 4/7 | Chat Correctness & Completeness | `>= 80%` | `HO20 = 95,0%` (`19/20`); `Q40 = 87,0%` trên `23/40` đã chạy (`17` TPD-blocked) | **`PARTIAL`** | `AI_JUDGED (human=false)` |
| `G4-08` | State 4/7 | False Abstention Rate | `<= 10%` | `HO20 = 0,0%` (`0/20`); `Q40 = 4,3%` (`1/23` executed) | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-09` | State 4/7 | Citation-Label Validity (6 lớp) | `= 100%` | `HO20 = 100%` (`20/20`); `Q40 = 95,5%` (`21/22`, lỗi `Q016` đã sửa sau run) | **`PARTIAL`** | `MACHINE_VERIFIED` |
| `G4-10` | State 4/7 | Citation Faithfulness (`n=12`) | `>= 90%` | S4 `80,83%` (`FAIL`); v13 có `9/12`, thiếu `3/12` Q40 do TPD | **`BLOCKED`** | `AI_JUDGED / BLOCKED` |
| `G4-11` | State 4/7 | Negative Controls Abstention | `= 100%` | `4/4` (`100,0%`) PASS ở v9 (bảo toàn v13) | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-12` | State 4/7 | Doc-Grounded Quiz Clean `5/5` Sets | `>= 6/8` | v13 Run 1 = `2/8` (`QZ_03`, `QZ_07`; Iter 2 thêm `QZ_01`) | **`FAIL`** | `HYBRID_DET_AI_JUDGED` |
| `G4-13` | State 4/7 | Doc-Grounded Quiz Joint Semantic | `>= 32/40` | v13 Run 1 = `32/40` (`80,0%`) đạt ngưỡng số học (`human=false`) | `PASS_WITH_CAVEAT` | `HYBRID_DET_AI_JUDGED` |
| `G4-14` | State 4/6.8 | Study Topics Precision | `>= 90%` | `92,86%` (`78/84`) trên `state7_v2` | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-15` | State 4/6.8 | Study Topics Recall | `>= 90%` | `97,50%` (`78/80`) trên `state7_v2` | **`PASS`** | `MACHINE_VERIFIED` |
| `G4-16` | AC-04/S4 | HTTP Edge Cases | `= 100%` | `9/9` (`100%`) PASS | **`PASS`** | **`HUMAN_VERIFIED`** |
| `R4-01` | State 4/7 | Quiz Token Reduction (Research) | `>= 30%` | S4 `-12,75%` → v13 Matched `QZ01–06` **`-42,9%`** (`4.888→2.789`) | **`PASS`** | `MACHINE_VERIFIED` |
| `S7-RM` | State 7 | Roadmap Semantic (`RM_02`, `RM_03`) | `2/2` | v9.1/v13 `2/2` AI-judged PASS, DAG acyclic, `0` `unsupported_excerpt` | `PASS_WITH_CAVEAT` | `AI_JUDGED (human=false)` |
| `S7-TUT` | State 7 | AI Tutor Non-Judge (`12` kịch bản) | `12/12` | v13 Ph2: `5/12` đã chạy (`4` completed, `TUT_05` fail-closed), `7/12` RPD-blocked | **`PARTIAL`** | `LIVE_GROQ / BLOCKED` |
| `S81-OCR` | State 8.1/9.1 | OCR song ngữ & 2-Pass Slide Opt | `0/6` partial | Partial `5/6→0/6`, `+54,2%` ký tự, `20/20` OCR tests PASS | **`PASS`** | `REAL_INTEGRATION` |
| `S82-CONV` | State 8.2 | Conversational RAG & Adaptive Ret. | `FU>=90%` | Follow-up `100%`, Turn `98,21%`, Ret `-18,9%`, Live `18/18` | **`PASS`** | `OFFLINE + LIVE_GROQ` |
| `S83-J0` | State 8.3/9 | Coding Workspace (18) & Judge0 VM | `36/36` | `36/36` Live Judge0 Accepted, `5/5` verdicts, `3x` VM cycle PASS | **`PASS`** | `REAL_INFRASTRUCTURE` |
| `S84-QZ` | State 8.4 | Topic-Based Quiz Post-Fix Live | `<=2` calls | `15/15` yield & engineer correct, `-62,5%` calls, `-60%` tok/Q (`n=3`) | `PASS_WITH_CAVEAT` | `LIVE_GROQ (n=3, human=false)` |
| `S9-REG` | State 9 | Full Backend/Frontend/Docker/E2E | `0` fail | BE `912` PASS (`0` fail), FE `86/86`, Docker config, Chrome `8/8` | **`PASS`** | `AUTOMATED + E2E` |

**Tổng hợp 24 cổng:** **`15 PASS` · `4 PASS_WITH_CAVEAT` · `3 PARTIAL` · `1 FAIL` (`G4-12`) · `1 BLOCKED` (`G4-10`)**.

---

## 2. Các Mục Tiêu Chưa Đạt & Thực Nghiệm Bị Chặn (Báo Cáo Trung Thực)

1. **`G4-12` (`FAIL`):** Document-grounded Quiz Core-8 chỉ đạt **`2/8` bộ sạch `5/5`** trong lượt chạy đồng bộ `v13` Run 1 (`QZ_03`, `QZ_07`; Iter 2 khôi phục thêm `QZ_01`), thấp hơn ngưỡng `>= 6/8`.
2. **`G4-10` (`BLOCKED`):** Faithfulness `n=12` mới có `9/12` đầu ra sẵn sàng; `3` câu Q40 (`Q026`, `Q029`, `Q036`) bị chặn bởi Groq `CHAT` daily TPD (không tự ý thay thế bằng câu khác).
3. **Các tập Live bị chặn một phần bởi hạn mức ngày Groq Free-Tier:** `Q40` còn `17/40` câu (`Q024–Q040`), `ROB` `22/22` câu, và `AI Tutor` `7/12` kịch bản (`TUT_06–TUT_12`) chưa thể chạy lại đồng bộ trong cùng cửa sổ quota.
4. **Thẩm định con người độc lập (`human_verified = false`):** Dù Ground Truth (`G4-02`) và HTTP Edge Cases (`G4-16`) đã được Project Owner ký xác nhận, toàn bộ điểm số ngữ nghĩa đầu ra Live LLM (Chat, Quiz, Roadmap, Tutor, Conversational RAG, State 8.4) vẫn là đánh giá tự động/AI-assisted hoặc rà soát kỹ sư nội bộ — **chưa có hội đồng 2 người chấm mù độc lập**.

---

## 3. Các Hạn Chế Khoa Học & Kỹ Thuật Cần Lưu Ý

- **Giới hạn cỡ mẫu & khả năng tổng quát hóa:** Tập `Q40` (`40` câu), `HO20` (`20` câu), Roadmap (`2` kịch bản `RM_02/RM_03`), và State 8.4 Live (`3` chủ đề / `15` câu) phù hợp cho nghiệm thu học thuật nhưng còn nhỏ để suy diễn thống kê diện rộng trên mọi chuyên ngành ngoài DSA.
- **Giới hạn hạ tầng provider free-tier:** Groq `8.000 TPM` và trần ngày `TPD/RPD` tạo ra độ trễ chờ rolling window (ví dụ `HO-02` chờ ~52s ở State 8.4) và chặn việc chạy toàn bộ benchmark lớn trong 1 phiên duy nhất.
- **Giới hạn vận hành đơn tiến trình & CPU:** `ConversationContextStore` và `ProviderBudget` lưu trong RAM đơn tiến trình (`--workers 1`); OCR mặc định chạy CPU (`OCR_TIMEOUT_SECONDS=300` là *soft deadline*) và chưa hiểu được công thức toán phức tạp hoặc sơ đồ thuần vector không chữ; `QUIZ_ENABLE_E5_DEDUP` hiện là runtime no-op; Live Judge0 phụ thuộc máy host có VirtualBox + Ubuntu 22.04 VM.
- **Lưu trữ raw artifacts cục bộ:** Các thư mục `.local-qa/` và `artifacts/state7_*` nằm trong `.gitignore`, nên trên bản clone sạch các chỉ số liên quan mang nhãn `REPORT_ONLY` (có SHA-256 đối chiếu trong báo cáo gốc).

---

## 4. Phân Tách Nghiệm Thu Học Thuật vs Sẵn Sàng Production

| Tiêu chí | Nghiệm thu Học thuật & Bảo vệ Đồ án (**`GO`**) | Triển khai Production Công cộng (**`NO-GO`**) |
|---|---|---|
| **Phạm vi mục tiêu** | Chứng minh phương pháp Hybrid RAG, quy trình đánh giá khoa học, 11 phân hệ hoạt động thật & Demo cục bộ | Vận hành đa người dùng công cộng ổn định 24/7 dưới tải thật |
| **Bằng chứng đáp ứng** | `15` PASS + `4` PASS_WITH_CAVEAT; `G4-02..06, 08, 11, 14..16, R4-01` PASS; `G4-13` `32/40`; OCR `0/6` partial; Conv `98,2%`; Judge0 `36/36`; `912` BE + `86` FE + `8/8` Chrome E2E | Bị chặn bởi `G4-12` (`2/8`), `G4-10` (`BLOCKED`), quota free-tier Groq, in-memory store đơn tiến trình, local VM Judge0, và `human_verified=false` |
| **Điều kiện nâng cấp lên Production** | Không áp dụng (đã đạt `GO` cho bảo vệ đồ án) | (1) Dùng API tier trả phí có SLA & hoàn tất `Q024–40`/`ROB`/`G4-10`/`Tutor`; (2) Hội đồng Human QA độc lập; (3) Chuyển Context/Budget sang Redis; (4) Triển khai Judge0 trên cụm Linux server riêng; (5) Cải thiện `G4-12 >= 6/8` |
