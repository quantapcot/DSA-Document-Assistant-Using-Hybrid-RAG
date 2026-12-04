# STATE 4 — TRẠNG THÁI TẠM HOÃN & BÀN GIAO (ON HOLD)

**Ngày cập nhật:** 2026-12-04 (Asia/Saigon)
**Trạng thái chính thức State 4:** **`ON HOLD — WAITING FOR STATE 2 AND STATE 3 ACCEPTANCE`**
**Nhánh State 4:** **KHÔNG TẠO** (theo chỉ thị Project Owner).
**Nhánh State 2 đóng băng:** `fix/state-2-live-resolution` @ `13377120f7fe059acd267fc7e89d14d2c937c243` (`FROZEN — PENDING LIVE ACCEPTANCE`)
**Nhánh State 3 đóng băng:** `feat/state-3-rag-optimization` (`FROZEN — PENDING LIVE ACCEPTANCE & HUMAN QA`)
**Nhánh `main`:** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

---

## 1. Quy Định Tạm Hoãn State 4

- Không tạo nhánh `feat/state-4*`.
- Không chạy thực nghiệm đánh giá State 4, không mở rộng bộ dữ liệu đánh giá, không triển khai tính năng State 4 cho tới khi cả **State 2** và **State 3** hoàn tất nghiệm thu chính thức (Live Acceptance + Human QA + phê duyệt trade-off).
- Dự án chuyển sang thực hiện độc lập **State 5 — Frontend & Integration** trên nhánh `feat/state-5-frontend` tách từ checkpoint đóng băng State 3.

---

## 2. Tài Nguyên Đã Chuẩn Bị Sẵn Cho State 4 (Bảo Lưu)

- Tập 6 câu hỏi held-out hoàn toàn mới chưa từng dùng tinh chỉnh: `.local-qa/state3/state4_fresh_heldout_set.jsonl` (`S4-HO-01`..`S4-HO-06`).
- Lộ trình kỹ thuật kế thừa khi State 4 được mở lại: tăng tốc reranker GPU/ONNX, mở rộng deterministic solvers (`AVL rotations`, `Heap`, `Dijkstra trace`), và chạy đánh giá toàn diện trên tập held-out mở rộng.
