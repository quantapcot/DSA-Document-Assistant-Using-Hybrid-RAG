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
     - `Q40 v3` (`38/40` resolved): `Graded nDCG@5 = 0.7129` (biên nhạy cảm 4 dòng PENDING `[0.7062, 0.7129]`, vượt ngưỡng `0.70` ngay cả ở biên dưới; vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`); **Recall@15 (grade ≥ 2)** tăng mạnh (`0.7657` vs `0.6948`, `+0.0709`); **`CER@15 = 85.0%`** vs S2 `70.0%` (**`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T`); **`Packed CER = 72.5%`** vs S2 `57.5%` (**`+15.0%`**, 95% CI `[+5.0%, +27.5%]`, `6W/0L/34T`). *(Đã kiểm toán & sửa lỗi đọc tên trường `evidence_to_ku_map` để tổng hợp đúng AND trên toàn bộ KU truy xuất được thay vì fallback gom đơn KU).*
     - `HO20 v2` (`20/20` resolved): `Graded nDCG@5 = 0.7111` (vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`); `S3_FROZEN_CANDIDATE` dẫn trước ở **Recall@15** (`0.8711` vs `0.8032`, `+0.0679`), **MRR@15** (`0.8625` vs `0.8425`, `+0.0200`), đạt **`CER@15 = 85.0%`** và **`Packed CER = 80.0%`** (bằng S2; loại trừ `KU2` ngoài tài liệu nguồn ở `HO4-02`/`HO4-20` khỏi mẫu số truy xuất được).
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
- **Task 5 — Quiz (`state3_e5_frozen`):**
  - `QZ_S4_01_Binary_Search_Tree`: chạm `quota_exceeded` của Groq giữa lượt refill (chỉ chấp nhận `1/5` câu deterministic verified; tổng `25,208` tokens ghi sổ qua lần chạy trước `16,710` tok và sau sửa schema `8,498` tok). Lượt chạy lại định danh riêng `QZ_S4_01_Binary_Search_Tree_R2` bị chặn sạch bởi `daily_utc_cap:2026-12-06`.
- **Nguyên nhân dừng sạch:** Tại **`65,215` tokens / `30` calls** ngày UTC `2026-12-06` (`Task 4 = 40,007`, `Task 5 = 25,208`), Groq trả về **`quota_exceeded`** trên `openai/gpt-oss-120b` tại `Q002` và runner dừng tức thời không lãng phí cuộc gọi.

---

## 4. Đánh giá Khả thi Ngân sách theo Chi phí Thực đo & Bước tiếp theo

1. **Khả thi ngân sách thực đo (Budget Option B giữ nguyên — KHÔNG tăng trần, KHÔNG mở khóa `40,000` reserve):**
   - **Task 4 (`Chat` + `RAGChecker`):** Còn `279,993` tokens trong trần `320,000`. Với chi phí thực đo **`1,897.0` tok/câu Chat**, `96` ca Chat còn lại (`39` Q40 + `22` Rob hợp lệ + `35` S2 paired) + `12` RAGChecker (`~42k`) ước tính **`~224,112` tokens** → **KHẢ THI** (dư `~55,881` tokens headroom).
   - **Task 5 (`Quiz` — CẢNH BÁO RỦI RO NGÂN SÁCH):** Còn **`224,792`** tokens trong trần `250,000`. Với chi phí thực đo **`16,710` tokens/chủ đề** (lượt BST đầy đủ 3 pass refill), `16` chủ đề A/B đòi hỏi **`~267,360` tokens** (kèm `2` probe ≈ **`~287,360` tokens**) → **VƯỢT TRẦN `task5` `~42,568–62,568` tokens** (chỉ đủ cho **`~13.45` chủ đề** ở mức `16,710` tok/chủ đề; điểm hòa vốn cho 18 lượt Quiz là `≤ 12,488` tok/lượt). Không tự ý điều chỉnh phân bổ bucket — báo cáo để Project Owner quyết định.
   - **Tốc độ theo ngày UTC:** Hạn mức ngày thực tế của Groq trên `openai/gpt-oss-120b` là `~65,215` tokens/ngày UTC (chặt hơn trần nội bộ `80,000`) → cần khoảng **`~8–9` ngày UTC** để hoàn tất phần còn lại.
2. **Ngân sách còn lại:** **`584,785 / 650,000` tokens** (`544,785` khả dụng + `40,000` dự phòng **KHÓA**), **`290 / 320` calls**.
3. **Gói Human QA hợp nhất:** Đã cập nhật kèm `Q001` tại `.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md` (`381` dòng, toàn bộ cột người chấm & chữ ký để trống).
