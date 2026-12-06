# STATE 4 — TRẠNG THÁI TẠM HOÃN & BÀN GIAO (ON HOLD)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Trạng thái chính thức State 4:** **`ON HOLD — CHƯA KHỞI ĐỘNG (CHỜ LỆNH PHÊ DUYỆT CHÍNH THỨC TỪ PROJECT OWNER)`**
**Nhánh State 4:** **KHÔNG TẠO** (chưa khởi động State 4).
**Nhánh State 2:** `fix/state-2-live-resolution` @ `23f96bea87c89ba6358a6efd32849e44ef9046d6` (`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`; kỹ thuật `NO-GO`)
**Nhánh State 3:** `feat/state-3-rag-optimization` (`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`; kỹ thuật `NO-GO`)
**Nhánh State 5 (bảo toàn nguyên vẹn):** `feat/state-5-frontend` @ `6eb68d2eb098da427b1039c8ab2b823d2fff4ee4`
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

---

## 1. Quy Định Tạm Hoãn State 4

- Không tạo nhánh `feat/state-4*`.
- Không chạy thực nghiệm đánh giá State 4, không mở rộng bộ dữ liệu đánh giá, không triển khai tính năng State 4 cho tới khi cả **State 2** và **State 3** hoàn tất nghiệm thu chính thức (Live Acceptance + Human QA + phê duyệt trade-off).
- Dự án chuyển sang thực hiện độc lập **State 5 — Frontend & Integration** trên nhánh `feat/state-5-frontend` tách từ checkpoint đóng băng State 3.

---

## 2. Danh Mục 06 Nhóm Tồn Đọng Đã Phê Duyệt Chuyển Giao Sang State 4 (Từ State 2 & State 3)

1. **Citation Validity & Tính toàn vẹn bằng chứng Evaluation:**
   - Đo lại Citation Validity theo tập `label` thực tế (thay thế cả hai công thức lệch `len(citations)` vs fallback `10`); lưu đầy đủ `packed_passage_ids`, `citations[]` mapping, claim-level RAGChecker payload và full API response; kiểm tra entailment độc lập.
2. **Study Topics & Missed Concepts:**
   - Sửa lỗi lấy mẫu theo trang (nếu có), kiểm chứng exact `chunk_id`, đánh giá lại phân loại `supported`/`mentioned_only` (`8` FAIL + `20` PENDING); xử lý `7` khái niệm bị bỏ sót (`DSU`, `Adjacency Matrix`, `Adjacency List`, `Memoization`, `Knapsack`, `KMP`, `SCC`), alias và mâu thuẫn số hit (`MC-08/09/13/14/15`).
3. **Chat, Multi-turn & Paraphrase:**
   - Khắc phục các ca FAIL nội dung (`Q001`, `Q005`, `Q015`, `ROB_PARA_01/02`, `MT-HO07`, `MT-HO06`); sửa lỗi liên kết reference paraphrase (`Q005/Q016/Q028`); kiểm chứng grounding cho toàn bộ các ca `PENDING`.
4. **Full 8-topic Quiz A/B & Lưu Payload Đầy đủ:**
   - Lưu đầy đủ `question`, `options`, `correct_index`, `explanation`, `evidence` và trace `deterministic verification` cho từng câu hỏi; chạy đối chứng công bằng 8 chủ đề (tách bạch pre-hybrid và hybrid).
5. **Core RAG & Đánh đổi Kỹ thuật Chưa đạt:**
   - Đánh giá độc lập và phê duyệt trade-off cho `Graded nDCG@5 = 0.6780` (vs `0.70`) và `Packed-2048 Complete Evidence = 65%` (vs `70%`), kết hợp tối ưu độ trễ reranker khi cần.
6. **Kiểm chứng lại các Tồn đọng Chuyển giao từ State 2 (`23f96be`):**
   - Kiểm chứng trực tiếp trên ứng viên State 3 toàn bộ 05 nhóm tồn đọng từ State 2 (Chat `21` FAIL + `Q021`, Robustness `4` FAIL, Quiz `G2-06`, Roadmap `4/4` FAIL chất lượng học thuật, đối chiếu PDF/DOCX gốc & log TCP `EDGE_CLIENT_TIMEOUT`, hiệu đính riêng `Q029` / `O-Omega-Theta`) — tuyệt đối không tự mặc định đã giải quyết.

---

## 3. Tài Nguyên Đã Chuẩn Bị Sẵn Cho State 4 (Bảo Lưu)

- Tập 6 câu hỏi held-out hoàn toàn mới chưa từng dùng tinh chỉnh: `.local-qa/state3/state4_fresh_heldout_set.jsonl` (`S4-HO-01`..`S4-HO-06`).
- Chỉ mục tách biệt đã bảo toàn: E5 (`6,366` points) và MiniLM (`19,756` points).
- Toàn bộ bằng chứng live, 04 CSV Human QA + `STATE_3_HUMAN_QA_SUPPLEMENTAL.csv`, hồ sơ B-04 State 2 và 02 sổ ngân sách độc lập.
