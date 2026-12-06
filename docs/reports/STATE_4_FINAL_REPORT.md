# STATE 4 — BÁO CÁO TỔNG HỢP THỰC NGHIỆM (DAY 1 BOUNDED LIVE REPORT — INCOMPLETE)

**Ngày lập:** 2026-12-06 (UTC `2026-12-06`)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Ứng viên đóng băng:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`) — không tinh chỉnh.
**Quyết định kỹ thuật hiện tại:** **`NO-GO / INCOMPLETE — KHÔNG ĐÓNG STATE 4`** *(chờ hoàn tất các thực nghiệm live còn lại ở các ngày UTC kế tiếp và Human QA cuối cùng)*.

---

## 1. Import Xác thực Con người & Đóng băng Dữ liệu (Bước 1)

Toàn bộ phán quyết xác nhận của Project Owner từ 03 tệp CSV đã được import chính xác 1-1, bảo toàn riêng các đề xuất AI ban đầu, và kiểm tra toàn vẹn SHA-256 trên `benchmark_40_v3.jsonl`, `heldout_20_v2.jsonl`, `robustness_v3.jsonl`:

- **Ground Truth (`87` ca):** `76 PASS`, `6 PASS_WITH_CAVEAT` (`Q007`, `Q029`, `HO4-02`, `HO4-06`, `HO4-10`, `HO4-20`), `5 PENDING` (`ROB_UNANS_01`, `ROB_UNANS_02`, `ROB_UNANS_03`, `ROB_UNANS_04`, `NEG-HO10`).
- **Concept Inventory (`102` khái niệm):** `80 supported`, `6 mentioned_only`, `16 PENDING` *(không coi là vắng mặt; gồm 3 khái niệm kép `REF-IND-03/05/09` cần tách nguyên tử)*.
- **Retrieval Judgments (`2,219` cặp truy vấn–chunk mù đôi):** Grade `0`: `1,552`; Grade `1`: `395`; Grade `2`: `221`; Grade `3`: `47`; `PENDING`: `4` (`Q025` #30/#33; `Q037` #38/#43).
- **Trạng thái đóng băng (`dataset_manifest_v4.json`):** `human_validated: false`, `frozen_for_live_eval: true`, `human_validation_mode: "PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE"`, `g4_02_status: "PENDING"`. Cổng `HumanValidationGateError` mặc định vẫn chặn khi `human_validated=false`; chế độ eligibility có kiểm toán loại trừ rõ ràng 5 ca `PENDING` khỏi kết quả chấp nhận (`0` tokens).

---

## 2. Kết quả Core RAG & Study Topics trên Nhãn Xác nhận (Bước 2 — `0` Groq Tokens)

1. **Core RAG (`S3_FROZEN_CANDIDATE` vs `S2_FROZEN_HYBRID_RERANK`):**
   - **Standalone Dense (`S3_DENSE_E5` vs `S2_DENSE_MINILM`):** E5 vượt trội rõ rệt trên cả Q40 (`nDCG@5 = 0.5814` vs `0.4285`, `+0.1529`) và HO20 (`0.6048` vs `0.5226`, `+0.0822`), với `0.00%` truncation so với `43.20%` của MiniLM.
   - **Sau Reranker (`S3_FROZEN_CANDIDATE` vs `S2_FROZEN_HYBRID_RERANK`):**
     - `Q40 v3` (`38/40` resolved): `Graded nDCG@5 = 0.7129` (biên nhạy cảm 4 dòng PENDING `[0.7062, 0.7129]`, vượt `0.70` ngay cả ở biên dưới; vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`); **Recall@15 (grade ≥ 2)** = `0.7657` vs S2 `0.6948` (`+0.0709`); với tổng hợp chuẩn **AND giữa các KU + `single`/`alternative`/`jointly_necessary`**: **`CER@15 = 77.5%`** vs S2 `65.0%` (`+12.5%`, 95% CI `[+0.0%, +25.0%]`, `6W/1L/33T` → `G4-05 PASS`) và **`Packed CER = 60.0%`** vs S2 `45.0%` (**`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T` → **`G4-06 FAIL ON Q40`**, `60.0% < 70%`).
     - `HO20 v2` (`20/20` resolved): `Graded nDCG@5 = 0.7111` (vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`); `S3_FROZEN_CANDIDATE` dẫn trước ở **Recall@15** (`0.8711` vs `0.8032`, `+0.0679`) và **MRR@15** (`0.8625` vs `0.8425`, `+0.0200`), đạt **`CER@15 = 80.0%`** (retrievable KUs) / **`75.0%`** (all KUs gồm `HO4-02`/`HO4-20` có `KU2` ngoài nguồn) và **`Packed CER = 75.0%`** (retrievable) / **`70.0%`** (all KUs → **`G4-06 PASS ON HO20`**).
2. **Study Topics (Provisional với khoảng bất định):**
   - Precision trên 61 khái niệm đã trích xuất & đã giải quyết: `100.0%` (`supported`+`mentioned_only`), `93.44%` (`supported` only, khoảng bất định `[87.69%, 93.85%]`), khớp nhãn phân loại `52/61 (85.25%)`.
   - Recall (`supported`): **`71.25%`** (`57/80`), khoảng bất định **`[61.96%, 72.62%]`** → **KHÔNG ĐẠT ngưỡng `G4-15 ≥ 90%`** ngay cả ở biên trên (`23` khái niệm `supported` bị bỏ sót đã được xác nhận).

---

## 3. Kết quả Chạy Live Có giới hạn Ngày UTC `2026-12-06` (Option B)

- **Preflight Groq (`openai/gpt-oss-120b`):** PASS (`90` tokens, `891.8 ms`).
- **HTTP Edge Cases (`HTTP-01..HTTP-09`):** **`9/9` PASS** (`0` Groq tokens) → **G4-16 PASS**.
- **Task 4 — Held-out 20Q Chat (`HO4-01..HO4-20`, `state3_e5_frozen`):**
  - Hoàn tất **`20/20`** ca với `100%` bằng chứng đầy đủ (`37,873` tokens, trung bình `1,893.7` tokens/câu, trung vị độ trễ `19.4s`/câu trên CPU).
  - Chế độ sinh: `16/20` `llm`, `2/20` `extractive` (`HO4-03`, `HO4-08` do `truncated_text`), `2/20` `abstained` (`HO4-01`, `HO4-14` → false abstention `10.0%`).
  - Kiểm định trích dẫn 6 lớp: **`18/18` (`100%`) VALID** trên các ca không từ chối (`2/20` `not_applicable_abstention`).
- **Task 4 — `state3_e5_frozen` Benchmark 40Q (`Q001`):** Hoàn tất **`1/40`** (`Q001`: `llm`, `valid`, `1,964` tokens); `Q002` chạm `provider_quota_exceeded` và dừng tức thời (tổng `21` ca Chat live hoàn tất, `19/19` câu không từ chối đạt `100%` citation validity, trung bình **`1,897.0` tokens/câu**).
- **Task 5 — Quiz (`state3_e5_frozen` — `0` bộ hoàn tất 5/5 câu):**
  - **Làm rõ nguồn `25,208` tokens Task 5:** Gồm **Lượt 1** (`16,710` tokens, `reservation_id=1063c1de4a11`, thoát lỗi `invalid_output` + sai schema trước khi lưu — **KHÔNG phải** phép đo bộ 5 câu hoàn tất) và **Lượt 2** (`8,498` tokens, `reservation_id=b8b38f48df69`, dừng do `quota_exceeded` ở `1/5` câu — hiển thị đúng trạng thái **`INCOMPLETE`**, không tính vào A/B).
- **Tích hợp Human QA (`STATE4_LIVE_QA_AI_REVIEW_20261206.md` & quy tắc chất lượng câu trả lời):**
  - **Đã xác nhận bởi Project Owner:** `9/9` HTTP edge cases PASS *(phạm vi bảng status/expected)*.
  - **Chất lượng câu trả lời (`21` ca Chat):** `HO4-01` và `HO4-14` được phân loại **`FAIL (false_abstention)`** (không dùng `N/A` cho chất lượng câu trả lời; chiều khả dụng trích dẫn được tách riêng là `not_applicable_abstention`). `19` ca Chat còn lại và `Quiz BST` là **`PENDING`**. Đề xuất học thuật AI tách riêng (`HO20: 7 PASS, 12 FAIL, 1 PENDING; Q001: 1 PASS`) được bảo toàn riêng; citation-label validity tự động (`19/19`) **không** chứng minh tính đúng học thuật hay entailment.
- **Trạng thái hạn mức & sổ ngân sách:** Probe xác minh (`80` tok) + lượt `Q002` gặp lỗi kiểu KU (`2,105` tok, đã sửa) + lượt nối tiếp `Q002` chạm **`provider_quota_exceeded`** tại **`67,400` tokens / `33` calls** (`Task 4 = 42,192`, `Task 5 = 25,208`, dự phòng `40,000` **KHÓA**). Dừng ngay lập tức; chờ làm mới hạn mức UTC (`2026-12-07T00:00:00Z`).

---

## 4. Đánh giá Khả thi Ngân sách & Bước tiếp theo

1. **Khả thi ngân sách (Budget Option B giữ nguyên — KHÔNG tăng trần, KHÔNG điều phối liên-task, KHÔNG mở khóa `40,000` reserve):**
   - **Task 4 (`Chat` + `RAGChecker`):** Còn `277,808` tokens trong trần `320,000`. Với chi phí thực đo **`1,897.0` tok/câu Chat** (`n=21`), `96` ca Chat còn lại + `12` RAGChecker (`~42k`) ước tính **`~224,112` tokens** → **KHẢ THI** (dư `~53,696` tokens).
   - **Task 5 (`Quiz` — CẢNH BÁO RỦI RO TRẦN `250,000`):** Còn **`224,792` tokens** trong trần `250,000` (chưa có phép đo hoàn tất 5/5 câu nào). Với ước tính ban đầu `15,000` tok/bộ (`16×15k + 2×10k = 260,000` tok) hoặc mức đặt chỗ bảo thủ `18,000` tok/bộ (`308,000` tok), toàn bộ `18` lượt Quiz **vượt trần còn lại `224,792` tokens** (điểm hòa vốn là `≤ 12,488` tok/lượt). Sẽ đo chi phí thực tế sau UTC reset và dừng Task 5 để xin một quyết định phạm vi hợp nhất nếu không thể khớp trong `224,792` tokens, trong khi vẫn tiếp tục Task 4 & Roadmap trong giới hạn đã duyệt.
2. **Ngân sách còn lại:** **`582,600 / 650,000` tokens** (`542,600` khả dụng + `40,000` dự phòng **KHÓA**), **`287 / 320` calls**.
3. **Gói Human QA hợp nhất (đã sửa 04 lỗi xuất báo cáo offline):** `.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md` (`528` dòng — đã khôi phục đầy đủ `Mandatory KUs`, sửa nhãn `Q001` thành `v3`, bổ sung **toàn văn chunk trích dẫn** từ `chunks.jsonl`, và sửa trạng thái BST thành `INCOMPLETE`).
