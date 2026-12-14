# STATE 6.8.1 — ACCEPTANCE CLOSURE REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Verified `origin/main` HEAD:** `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`  
**Previous support checkpoint:** `a6bd79df4b37b2c67574eaf1eab5bb30d136099a` (`feat(state-6.6.3)`)  
**Trạng thái tổng thể State 6.8.1:** **`PARTIAL`** *(Technical alignment, real E5/BGE, real Qdrant server `v1.20.3` & C33–C40 verified; System DSA Knowledge Base = `BLOCKED` & Q40 CER@15 runtime discrepancy logged)*  
**Quyết định cổng mở State 6.6.4 (Part B):** **`NO-GO / BLOCKED`** — Không kích hoạt `dsa_knowledge` hoặc Hybrid RAG runtime vào Tutor cho tới khi có nguồn tài liệu System Knowledge Base được cấp phép hợp lệ và xử lý xong discrepancy Q40 CER@15.

---

## 1. Bảng Đánh giá Acceptance Gates (Phase 6)

| # | Gate | Trạng thái | Bằng chứng thực tế | Ghi chú / Blocker |
|---|---|---|---|---|
| 1 | Frozen artifact integrity | **PASS** | `state-4-evaluation-closed-v1` (`b37e13c5`), `benchmark_40_v3.jsonl`, `chunks_all.jsonl` nguyên vẹn (`0` chỉnh sửa) | Đã xác minh Git ancestry & SHA-256 |
| 2 | Real E5-small & BGE verification | **PASS** | `intfloat/multilingual-e5-small` (`614241f6`, dim `384`, `L2=1.0`, `HF_HUB_OFFLINE=1`); `BAAI/bge-reranker-v2-m3` (`953dc6f6`, `max_length=256`) | `0` random/mock embeddings cho real verification |
| 3 | Embedding truncation | **PASS** | `0 / 6,366` (`0.00%`) truncated trên frozen chunks (`max_seq_length=512`) | Không thay đổi chunking `512/100` |
| 4 | Q40 authoritative retrieval metrics (`C33`) | **PARTIAL** (`G4-04 PASS`, `G4-05 NOT MET`) | `confirmed_retrieval_judgments.jsonl` (`2,219` human-confirmed pairs, `4` PENDING): **`graded_ndcg@5 (pending=0) = 0.7074`** (`>= 0.70` **PASS**), `pending=3 = 0.7002`, `resolved_only = 0.7014`, `MRR@15 = 0.9271`, `Recall@5 = 0.5348`, `Recall@15 = 0.7548`; **`Q40 CER@15 = 70.0%`** (vs State 4 `S3_FROZEN_CANDIDATE` `77.5%`, ngưỡng `G4-05 >= 75.0%`) | Ghi nhận trung thực chênh lệch `-7.5 pp` trên `Q40 CER@15` giữa runtime `RetrievalEngine` và State 4 evaluator gốc; không tuning trên HO20 |
| 5 | HO20 historical post-freeze evidence | **PASS** *(không chạy lại)* | Giữ nguyên kết quả trước đó: `HO20 CER@15 = 75.0%`, `Recall@5 = 0.8417`, `Recall@15 = 0.8583`, `MRR@5 = 0.7792` (`0` HO20 reruns trong đợt closure này) | Không dùng HO20 để tuning |
| 6 | Collection integrity (`C37`) | **PASS** | Denominator đầy đủ **`6,367` points** (`6,366` frozen benchmark + `1` isolation sentinel): `dim=384`, `Cosine`, named vector `dense`, `100%` `embedding_model=intfloat/multilingual-e5-small`, `0` mixed-model, `0` missing metadata, `0` NaN/Inf, `0` zero-norm | Đã tách rõ denominator `6,366` vs `6,367` |
| 7 | Scope isolation | **PASS** | `0` cross-workspace leaks trên cả local benchmark (`6,367` points) và real Qdrant server `v1.20.3` | Đã kiểm chứng cả BM25 và Dense |
| 8 | Runtime config consistency (`C39`) | **PASS** | `load_retrieval_config()` tách sang `backend/app/retrieval/config.py`; cả `backend/app/main.py` và `backend/app/retrieval/indexing.py` dùng chung, không import `app.main` từ CLI | Unit test `test_shared_config_loader_used_by_backend_and_cli_without_main_import` PASS |
| 9 | Real Qdrant server integration (`C36`) | **PASS** *(representative fixture)* | `qdrant/qdrant:v1.20.3` container cô lập (`127.0.0.1:6339`, đã dọn dẹp sau test): `ALL_QDRANT_SERVER_CHECKS_PASSED=True` với real E5-small + real BGE, gồm schema, `check_model_exhaustive`, hybrid retrieval, cross-workspace isolation, BM25 cache invalidation, `delete_document_from_index`, session cleanup isolation và **server restart persistence** (`docker restart` → `3/3` points còn nguyên) | Đây là **representative server integration verification** (không phải full-corpus reindex trên server) |
| 10 | System corpus availability (`C34/C35`) | **BLOCKED** | `data/corpus/README.md` chưa có nguồn chính thức; `data/corpus/dataset_raw/` (`54` files) không có license/usage-rights manifest, chứa slide bên thứ 3 (`Studeersnel`, `Đỗ Bích Diệp`, `ĐHQG-HCM`) & lỗi học thuật `RM_03.T21`; `data/runtime/` rỗng | **Blocker quản trị:** Không tự ý dùng evaluation corpus hoặc slide chưa cấp phép làm System Knowledge Base |
| 11 | Rollback verification (`C38`) | **PASS** *(local + Compose audit)* | Local env override (`RETRIEVAL_CONFIG_PATH=configs/retrieval.legacy-minilm.yaml`) PASS unit test; Docker Compose audit phát hiện `docker-compose.yml:113` hardcode `RETRIEVAL_CONFIG_PATH: /app/configs/retrieval.mvp.yaml` → cần compose override + `docker compose up -d --force-recreate backend` | Đã bỏ tuyên bố `< 1` phút chưa đo; bảo toàn lưu ý reconciliation dữ liệu upload sau cutover |
| 12 | Offline regression tests | **PASS** | **`694 passed, 0 failed, 0 errors`** (`+1` test C39 so với baseline `693`), `7/7` trong `tests/unit/test_state681_rag_alignment.py` | `0` regressions, `0` live LLM calls |

---

## 2. Tổng hợp Xử lý Review Corrections `C33–C40`

- **C33 (Q40 Evaluation Integrity):** Tìm thấy bộ human judgments chính thức tại backup chỉ-đọc `confirmed_retrieval_judgments.jsonl` (`2,219` cặp human-confirmed, `4` PENDING tại `Q025`/`Q037`) và hàm tính điểm `evaluation/state4/recalc_task3_and_task6_confirmed.py`. Đã chạy xác minh Q40 độc lập (`0` HO20 reruns, `0` LLM calls) trên `RetrievalEngine` mới: `graded_ndcg@5 (pending=0) = 0.7074` (`G4-04 PASS`), `pending=3 = 0.7002`, `resolved_only = 0.7014`; `Q40 CER@15 = 70.0%` (`G4-05` chưa đạt ngưỡng `75.0%` so với State 4 `77.5%` — giữ minh bạch để điều tra khác biệt giữa runtime `RetrievalEngine` và evaluator gốc).
- **C34 / C35 (Runtime Corpus Architecture):** Phân tách rõ 3 lớp dữ liệu: (1) Frozen Evaluation Corpus, (2) System DSA Knowledge Base, (3) Personal Document Corpus. Xác nhận **System DSA Knowledge Base = `BLOCKED`** do thiếu nguồn tài liệu có bản quyền/phân phối hợp lệ. Không đưa evaluation artifacts vào runtime corpus.
- **C36 (Real Qdrant Server `v1.20.3` Verification):** Đã chạy kiểm chứng đầy đủ trên container `qdrant/qdrant:v1.20.3` cô lập (`127.0.0.1:6339`, không đụng volume hiện có) với real E5-small + real BGE-reranker-v2-m3. Tất cả 8 nhóm kiểm tra đều PASS, bao gồm **restart persistence** sau `docker restart` (`3` system points còn nguyên và truy vấn Dijkstra top-1 chính xác). Container tạm đã được xóa sạch (`docker rm -f`).
- **C37 (Integrity Denominator):** Ghi rõ denominator đầy đủ là **`6,367` points** = `6,366` frozen benchmark chunks + `1` isolation sentinel point (`100%` model identity & vector integrity verified trên toàn bộ `6,367` points).
- **C38 (Rollback Semantics):** Kiểm tra `docker-compose.yml` (dòng 113) xác nhận `RETRIEVAL_CONFIG_PATH` đang đặt cứng `/app/configs/retrieval.mvp.yaml`, nên biến môi trường host không tự truyền vào container và `docker compose restart` không nạp lại env mới — bắt buộc override qua compose file/env và `docker compose up -d --force-recreate backend`. Đã gỡ bỏ tuyên bố thời gian `< 1` phút chưa đo.
- **C39 (Shared Configuration Loader):** Đã tách `load_retrieval_config()` không có side-effect vào `backend/app/retrieval/config.py`; cả `backend/app/main.py` và `backend/app/retrieval/indexing.py` gọi trực tiếp hàm dùng chung này (CLI không còn import `app.main`). Đã có unit test xác minh.
- **C40 (Readiness & Progress Tracking):** Xác nhận `GET /ready` HTTP 200 chỉ chứng minh kết nối Qdrant và effective config (`collection`, `embedding_model`), **không** chứng minh runtime corpus đã có dữ liệu (empty workspace vẫn hợp lệ). Đã đồng bộ `docs/STATE_6_PROGRESS_TRACKER.md` với trạng thái `6.8.1 = PARTIAL` và `6.6.4 = BLOCKED`.

---

## 3. Lý do Dừng trước Part B (State 6.6.4)

Theo yêu cầu cổng phụ thuộc tại Phase 3 & Phase 6:
1. **System DSA Knowledge Base = `BLOCKED`**: Chưa có tập tài liệu DSA chuẩn được Project Owner phê duyệt bản quyền/nguồn gốc để nạp làm kho tri thức hệ thống. Không được phép kích hoạt `dsa_knowledge` trong runtime thực hoặc gán nhãn `rag_grounded` khi kho tri thức chưa sẵn sàng.
2. **Q40 `CER@15` discrepancy (`70.0%` vs `77.5%`)**: Cần xác minh nguyên nhân chênh lệch giữa runtime `RetrievalEngine` (`candidate_top_k=20`, `top_k=15`) và State 4 evaluator trước khi chốt `G4-05` cho runtime RAG.

Do đó, `backend/app/tutor/` giữ nguyên trạng thái State 6.6.3 (`8/9` Tutor Modes enabled; `dsa_knowledge` disabled; `include_rag_knowledge=true` trả `422 rag_integration_unavailable`).


---

## Addendum (`2026-12-12` — Retrieval Parity Resolution & `G4-05 PASS`)
- **Root Cause & Fix (`docs/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md`):** Khôi phục chiều sâu ứng viên trước RRF `pre_rrf_k = max(candidate_k, self.config.rrf_k)` (`= 60`) trong `backend/app/retrieval/hybrid_search.py` trong khi giữ nguyên tuyệt đối rerank pool `candidate_top_k = 20`, `final_top_k = 5`, `rrf_k = 60`, `reranker_max_length = 256`, `Recursive 512/100`.
- **Q40 Authoritative Post-Fix Verification:**
  - `graded_ndcg@5 (pending_as_0)`: **`0.7129`** (`G4-04 >= 0.70` **PASS** — khớp 100% State 4 `S3_FROZEN_CANDIDATE`)
  - `complete_evidence_recall@15`: **`77.5%`** (`G4-05 >= 75.0%` **PASS** — khớp 100% State 4 `S3_FROZEN_CANDIDATE`; `avg_top15_overlap = 15.0/15.0`)
- **Trạng thái State 6.8.1:** Toàn bộ technical retrieval gates (`G4-04`, `G4-05`, E5/BGE, Qdrant server `v1.20.3`, integrity `6,367/6,367`, `703/703` offline regression) đã **PASS 100%**. State 6.8.1 chỉ còn giữ **`PARTIAL`** do cổng quản trị cuối cùng: `data/corpus/system_dsa_v1/` (`10` tài liệu nguyên tác) đang ở trạng thái **`DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`** chờ Project Owner phê duyệt trước khi kích hoạt State 6.6.4B.


---

## Addendum (`2026-12-12` — `C41–C48` Acceptance Sync)
- **C41:** Đã chuyển sang tham số tường minh `pre_rrf_top_k: 60` (tách khỏi `rrf_k = 60`, giữ nguyên rerank pool `20`, `final_top_k = 5`, legacy MiniLM giữ `pre_rrf_top_k = None`).
- **C42 / C43:** Xác nhận **`40 / 40` exact ordered chunk-ID sequence equality** trên Q40 (`G4-04 = 0.7129`, `G4-05 = 77.5%`). `HO20 CER@15 = 75.0%` là bằng chứng lịch sử post-freeze trước parity correction (`0` HO20 reruns).
- **C48:** `state-4-evaluation-closed-v1` annotated tag SHA = `fae16795cd8d2ee055957f52eae158e8a1d19fb4` → peeled commit SHA = `b37e13c59c69d6f42ff48d34e6b389fdbde4060e`.
- **Regression:** `706 passed, 0 failed, 0 errors` (`9/9` trong `test_state681_rag_alignment.py`).


---

## Addendum (`2026-12-12` — Official Closure: State 6.8.1 = `VERIFIED`)
- Project Owner đã chính thức phê duyệt `KB01–KB10` và quyền sử dụng/phân phối cho `data/corpus/system_dsa_v1/` phiên bản **`1.1.0`** (`approval_status="APPROVED"`, `runtime_activation_allowed=true`).
- Thực thi `index_approved_system_knowledge_base()` trên Real Qdrant Server `v1.20.3`: **`152` chunks** (`Recursive 512/100`, `E5-small`), `0` stale draft chunks, `8/8` Golden scenarios PASS, restart persistence `152/152` PASS.
- **Kết luận cuối cùng:** **State 6.8.1 = `VERIFIED`**.
