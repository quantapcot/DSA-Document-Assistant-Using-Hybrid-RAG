# STATE 6.8.1 — RUNTIME RAG ALIGNMENT ROLLBACK RUNBOOK

**Ngày ban hành:** `2026-12-12` (UTC+7)  
**Nguyên tắc bảo toàn:** **KHÔNG BAO GIỜ** xóa collection `dsa_chunks_v1` (MiniLM) hoặc `dsa_chunks_v2_e5` (E5-small) trong quy trình rollback mặc định.

---

## 1. Khi nào cần Rollback
- Backend `/ready` báo lỗi `503` sau cutover hoặc `check_model_exhaustive()` phát hiện mismatch trên collection E5.
- Độ trễ hoặc lỗi tải model `intfloat/multilingual-e5-small` gây gián đoạn dịch vụ học tập.

---

## 2. Quy trình Rollback Nhanh (`< 1` phút)

### Cách A — Override qua biến môi trường (không sửa file Git)
1. Đặt biến môi trường trước khi khởi động lại Backend / Docker Compose:
   ```powershell
   $env:RETRIEVAL_CONFIG_PATH = "configs/retrieval.legacy-minilm.yaml"
   ```
2. Khởi động lại tiến trình FastAPI (hoặc `docker compose -f docker-compose.yml -f docker-compose.qdrant-v1203.yml restart backend`) để xóa sạch in-process BM25 cache và nạp lại `dsa_chunks_v1` + `MiniLM`.

### Cách B — Rollback vĩnh viễn bằng Git Revert
1. Sử dụng `git revert <state-6.8.1-commit-sha>` để khôi phục `configs/retrieval.mvp.yaml`, `configs/retrieval.example.yaml`, `backend/app/retrieval/indexing.py` và `backend/app/api/routes/health.py`.
2. Restart backend.

---

## 3. Xác minh Sau Rollback
1. Gọi `GET /ready` → xác nhận `status == "ready"`, `collection == "dsa_chunks_v1"`, `embedding_model == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"`.
2. Chạy truy vấn smoke retrieval theo đúng `(corpus_id, workspace_id)` để xác nhận dữ liệu cũ hoạt động bình thường và giữ nguyên scope isolation.

---

## 4. Giới hạn Minh bạch về Dữ liệu Ghi Sau Cutover
- Mọi tài liệu mới được upload và lập chỉ mục **sau thời điểm cutover** sẽ nằm trong `dsa_chunks_v2_e5` (không tự động ghi ngược vào `dsa_chunks_v1`). Do đó **không** tuyên bố rollback là "zero data loss" đối với các lượt upload phát sinh sau cutover trừ khi chạy lại quá trình đồng bộ/re-index các tài liệu mới đó.
- **Bằng chứng kiểm thử rollback rehearsal:** `tests/unit/test_state681_rag_alignment.py::test_rollback_rehearsal_preserves_both_minilm_v1_and_e5_v2_collections` (**PASS** trên in-memory Qdrant fixture; bản clone hiện chưa có collection `dsa_chunks_v1` runtime thực nên đây là rollback rehearsal trên fixture).


---

## Addendum (`2026-12-12` — `C38` Docker Compose Override & Timing Caveat)
- **Kiểm chứng `docker-compose.yml` (dòng 113):** `services.backend.environment` đang đặt cứng `RETRIEVAL_CONFIG_PATH: /app/configs/retrieval.mvp.yaml`. Do đó đặt `$env:RETRIEVAL_CONFIG_PATH` trên host **không** tự động truyền vào container, và `docker compose restart backend` không nạp lại biến môi trường mới.
- **Quy trình Docker Compose chính xác:** Bắt buộc ghi đè `RETRIEVAL_CONFIG_PATH: /app/configs/retrieval.legacy-minilm.yaml` qua compose override file (hoặc sửa cấu hình compose) rồi chạy `docker compose up -d --force-recreate backend` (không xóa volume `qdrant_data_v1203`).
- **Đính chính thời gian rollback:** Bỏ tuyên bố `< 1` phút do chưa đo thời gian recreate container + warmup model trên full Docker stack.
- **Lưu ý dữ liệu sau cutover:** Mọi tài liệu upload sau cutover nằm trong `dsa_chunks_v2_e5` và cần reconciliation nếu rollback lâu dài sang `dsa_chunks_v1`.
