# STATE 6.8.5 — VERIFICATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED` (Offline + Isolated Real Qdrant `v1.20.3` Server Scope)  
**Số lần gọi Live LLM:** `0` | **Số lần chạy lại State 4 / HO20:** `0`  

---

## 1. Kết quả Kiểm thử Unit & Lifecycle (`tests/unit/test_state685_document_hygiene.py`)
`4/4 PASS` (`3.60s`):
1. `test_corpus_hygiene_removes_boilerplate_headers_toc_and_preserves_code_and_teaching` — **PASS** (`repeated_headers_footers_removed=3`, `boilerplate_lines_removed>=3`, `toc_lines_removed>=2`, `page_number_lines_removed=3`, `duplicate_lines_removed=1`, `code_blocks_preserved>=3`; bảo toàn `Goal:`/`Tips:`/`Summary:` học thuật & thụt lề code).
2. `test_source_quality_non_destructive_defect_detection_and_registry` — **PASS** (`SRC_DEFECT_RM03_T21_QUEUE_CONFLATION`, `SRC_DEFECT_DIJKSTRA_NEGATIVE_WEIGHT`, SHA-256 registry, không sửa văn bản gốc).
3. `test_corpus_governance_protects_system_kb_and_rejects_unsafe_uploads` — **PASS** (`403` cho `system_dsa_v1`/`system_dsa_knowledge` & benchmark scopes; `400` cho NUL/path traversal/spoofed PDF không có `%PDF-`).
4. `test_document_upload_reupload_delete_cache_invalidation_and_isolation` — **PASS** (upload, duplicate re-upload `duplicate_content=True`, `GET /api/documents` trả `document_sha256`/`embedding_model`, delete xóa Qdrant + file vật lý + invalidate caches, idempotent `404` khi xóa lại, cô lập hoàn toàn giữa `ws_a` và `ws_b`).

---

## 2. Kết quả Kiểm chứng Real Qdrant Server (`qdrant/qdrant:v1.20.3` cô lập + Real `intfloat/multilingual-e5-small`)
Chạy trong container cô lập tạm thời trên cổng `127.0.0.1:16333` (dọn sạch sau kiểm thử, **không đụng Docker volumes hay collection hiện có**):
- **Phase 1 Ingestion:** `indexed = 3` chunks, `repeated_headers_footers_removed = 3`, `boilerplate_lines_removed = 3`, `source_quality_warning_count = 1`.
- **Qdrant Restart Persistence (`docker restart`):** `tmp_persisted = 3`, `sys_persisted = 1` (`100%` bền vững sau khởi động lại server).
- **Deletion & System KB Isolation:** `deleted = 3`, `tmp_after = 0`, `sys_after = 1` (`0` ảnh hưởng đến scope `system_dsa_v1` / `system_dsa_knowledge`).

---

## 3. Kết quả Full Offline Regression Suite
- `tests/integration/test_document_lifecycle.py` + `tests/unit/test_state685_document_hygiene.py`: **`21 passed, 0 failed` (`7.45s`)**.
- **Full Offline Regression Suite (`tests/unit`, `tests/integration`, `tests/practice/test_schemas.py`, `tests/tutor`, `tests/test_state4_*.py`, loại trừ `tests/tutor/test_tutor_postgres.py`):** **`733 passed, 0 failed, 0 errors` (`33.11s`)** (tăng `+4` tests so với baseline `729`, `0` hồi quy trên Chat, Quiz, Study Topics, Roadmap, Tutor, Retrieval & State 4 infra).

---

## 4. Hạng mục Chưa Xử lý / Ngoài Phạm vi 6.8.5
- Account-scoped document ownership & persistent history: thuộc **State 6.7**.
- Live LLM evaluation cho Chat (`6.8.2`), Quiz (`6.8.3`), Roadmap (`6.8.4`): giữ **`NOT VERIFIED`**.
- Hiệu năng & tối ưu token toàn pipeline: chuyển sang **State 6.8.6**.
