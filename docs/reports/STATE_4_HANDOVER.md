# STATE 4 — TÀI LIỆU BÀN GIAO (HANDOVER)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Nhánh State 3 hiện tại:** `feat/state-3-rag-optimization`
**Nhánh State 2 đóng băng:** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243`
**Nhánh `main`:** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`
**Trạng thái:** **CHƯA BẮT ĐẦU STATE 4** — Chờ hoàn tất cổng Live Acceptance & Human QA của State 3 (và quyết định từ Project Owner về 13 ca live còn lại của State 2).

---

## 1. Điều kiện Tiên quyết trước khi Merge hoặc Mở State 4

1. **Hoàn tất Human QA cho Study Topics:** QA Lead chấm cột `human_verdict` trong `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv` (65 khái niệm từ 54 tài liệu) để xác nhận Document-Grounded Precision `>= 85%`.
2. **Chạy đợt Live Acceptance có cấp phép ngân sách Groq riêng:**
   - Chat: kiểm chứng live Faithfulness ở `budget=2,048` vs `1,024`, `3/3` paraphrase, và 12 câu held-out (`HO-01`..`HO-12`) gồm cả cổng abstention/từ chối prompt injection.
   - Quiz: kiểm chứng live `>= 6/8` bài hoàn chỉnh `5/5`, `>= 32/40` câu xác minh sạch, và xác nhận mức giảm token thực tế trên provider traces (`>= 30%`).
   - Quyết định của Project Owner về việc đóng hoặc hợp nhất 13 ca live Quiz/Roadmap còn chờ của State 2 trên nhánh `fix/state-2-live-resolution`.

---

## 2. Đề xuất Ưu tiên Kỹ thuật cho State 4 (Dựa trên Bằng chứng State 3)

1. **Nâng cấp Dense Embedding lên mô hình đa ngôn ngữ `512` token** (ví dụ `BAAI/bge-m3` hoặc `intfloat/multilingual-e5-large`) để kết hợp ưu điểm của cả hai thế giới: **`0%` cắt cụt embedding** VÀ **giữ nguyên trọn vẹn KU** như `recursive_512_100` (giải quyết triệt để đánh đổi đã chứng minh ở S3-G01).
2. **Mở rộng `query_rewriter.py` cho đại từ quy chiếu cùng câu có danh từ DSA phụ** (khắc phục ca `HO-06`: `"Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?"` khi lượt trước hỏi về Dijkstra).
3. **Tăng tốc Reranker cho môi trường production** (hỗ trợ GPU/ONNX/INT8 quantization để kéo `p50` `pool=30` từ `~10.3s` CPU xuống `<1.5s`).
4. **Mở rộng bộ Deterministic DSA Solvers** (thêm AVL rotations, Min/Max Heap insert/extract, Dijkstra step-by-step trace) để tăng tỷ lệ câu Quiz xác minh không tốn LLM checker.
5. **Hoàn thiện giao diện UI sản xuất** (lưu phiên lịch sử, trực quan hóa nguồn trích dẫn, bảng điều khiển Study Topics -> khởi tạo Quiz trực tiếp từ một khái niệm `supported`).
