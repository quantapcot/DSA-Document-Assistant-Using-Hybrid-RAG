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
     - `Q40 v3` (`38/40` resolved): `Graded nDCG@5 = 0.7129` (biên nhạy cảm 4 dòng PENDING `[0.7062, 0.7129]`, vượt ngưỡng `0.70` ngay cả ở biên dưới; vs S2 `0.7150`, diff `-0.0020`, 95% CI `[-0.0339, +0.0312]`); **Recall@15 (grade ≥ 2)** tăng mạnh (`0.7657` vs `0.6948`, `+0.0709`); `CER@15 = 95.0%`; `Packed CER = 92.5%`.
     - `HO20 v2` (`20/20` resolved): `Graded nDCG@5 = 0.7111` (vs S2 `0.7160`, diff `-0.0049`, 95% CI `[-0.0428, +0.0370]`); `S3_FROZEN_CANDIDATE` dẫn trước ở **Recall@15** (`0.8711` vs `0.8032`, `+0.0679`), **MRR@15** (`0.8625` vs `0.8425`, `+0.0200`), **CER@15** (`95.0%` vs `90.0%`, `+5.0%`), và **Packed CER** (`90.0%` vs `85.0%`, `+5.0%`).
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
- **Task 5 — Quiz (`state3_e5_frozen`):**
  - `QZ_S4_01_Binary_Search_Tree`: chạm `quota_exceeded` của Groq giữa lượt refill (chỉ chấp nhận `1/5` câu deterministic verified; tổng `25,208` tokens ghi sổ qua lần chạy trước và sau sửa schema).
  - `QZ_S4_02_AVL_Tree`: bị chặn sạch bởi `daily_utc_cap:2026-12-06` (`63,171 + 18,000 > 80,000`).
- **Nguyên nhân dừng sạch:** Tại **`63,171` tokens / `27` calls** ngày UTC `2026-12-06`, Groq trả về **`quota_exceeded`** trên `openai/gpt-oss-120b` (4 ca `Q001..Q004` bị ảnh hưởng đã được đánh dấu `blocked` và rút khỏi `completed_case_ids` để chạy nối tiếp sạch vào ngày UTC kế tiếp; đồng thời đã gia cố `live_eval_runner.py` để dừng ngay lập tức khi gặp `quota_exceeded`).

---

## 4. Hạn chế, Tồn đọng & Bước tiếp theo

1. **Chưa hoàn tất thực nghiệm live (chờ làm mới hạn mức ngày UTC `2026-12-07`):**
   - `state3_e5_frozen`: `Q001..Q040` (`40`), `Robustness` hợp lệ (`22`), `Quiz` 8 chủ đề (`7` chủ đề chưa chạy + chạy lại BST), `QZ_08`/`QZ_03_RAW_VALIDATION`, `Roadmap` (`RM_02`, `RM_03`).
   - `state2_minilm_frozen`: Paired subset (`35` Chat) + `Quiz` 8 chủ đề (`8`).
   - `RAGChecker`: Mẫu định trước (`12`).
2. **Ngân sách còn lại (Budget Option B không thay đổi):** **`586,829 / 650,000` tokens** (`546,829` khả dụng + `40,000` dự phòng **KHÓA**), **`293 / 320` calls**, trần `80,000` tokens/ngày UTC.
3. **Gói Human QA hợp nhất:** Đã chuẩn bị đầy đủ tại `.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md` (`363` dòng, toàn bộ cột người chấm & chữ ký để trống).
