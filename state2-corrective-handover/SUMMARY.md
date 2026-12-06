# State 2 Corrective Fixing (Round 2) — Tóm tắt bàn giao kỹ thuật

**Ngày cập nhật:** 03/12/2026 (Asia/Saigon)  
**Nhánh làm việc:** `fix/state-2-corrective` (tạo từ mốc Round 1 `53690fc54b6144da59fe06b1aaec358cf2f3244e`)  
**Trạng thái Git:** QA review checkpoint trên nhánh `fix/state-2-corrective` *(không merge `main`, không sửa `fix/state-2-backend`)*  
**Trạng thái QA:** **CHƯA NGHIỆM THU (`0/6` checklist, `0/10` gates signed-off) — CHƯA CHUYỂN STATE 3**

---

## 1. Tổng hợp kết quả sửa 9 Defects (D-01–D-09)

Cả **9/9 defects kỹ thuật** từ báo cáo Independent QA Round 1 đã được sửa tối thiểu, có regression tests mới tại `tests/unit/test_state2_corrective.py` (+40 tests) và được xác minh bằng chạy lại bộ `independent_probes.py` trên Windows / Python 3.11.9:

| Defect | Module chính | Trạng thái kỹ thuật | Tóm tắt thay đổi |
|---|---|---|---|
| **D-01** | `intent_router.py` | `FIXED_PENDING_QA` | Không để prefix `"Complexity"` đè lên thuật toán cụ thể (`Quick Sort`); truyền `complexity` qua mọi nhánh return. |
| **D-02** | `intent_router.py`, `chat_retrieval.py` | `FIXED_PENDING_QA` | Bổ sung `complexity_facet` (`time`/`space`/`both`/`None`); không ép `space complexity` sang `time complexity`; giữ truy vấn trung tính khi mơ hồ; bổ sung động từ định nghĩa DSA vào `_FACT`. |
| **D-03** | `intent_router.py` | `FIXED_PENDING_QA` | Mở rộng `_ALIASES` có căn cứ (Trie, MST, Kruskal, Prim, Floyd Warshall, Topological Sort, Segment/Fenwick/B Tree, Backtracking, Chaining, Open Addressing...); giữ bối cảnh MST khi so sánh Kruskal vs Prim; làm sạch tiền tố `how` và hậu tố `works for...` ở fallback chưa biết. |
| **D-04** | `chat_retrieval.py` | `FIXED_PENDING_QA` | Loại bỏ cụm BST (`binary search tree`, `cây nhị phân tìm kiếm`) trước khi đối chiếu alias cho target `Binary Search`, chặn BST-only mà vẫn giữ passage có cả hai khái niệm. |
| **D-05** | `citations.py`, `rag_engine.py` | `FIXED_PENDING_QA` | Phát hiện nhãn citation ngoài phạm vi `1..len(evidence)` (như `[0]`, `[99]`) ngoài code span/block và fallback sang `extractive` có nguồn với `generation_error="invalid_output"`. |
| **D-06** | `config.py`, `llm_client.py`, `.env.example` | `FIXED_PENDING_QA` | Fail-closed trên đường gọi live khi `RPM=0, TPM=0, RPD=0` (trả `not_configured`, 0 SDK call); thêm `GROQ_ALLOW_UNCONFIGURED_QUOTA=false` cho opt-in tường minh ở dev/mock-clock. |
| **D-07** | `quiz_topics.py`, `docs/data_contracts.md` | `FIXED_PENDING_QA` | Mở rộng `_JOIN`/`_PART_SPLIT` bắt `or`, `hoặc`, `/`, `+` (bảo toàn `C++`); chấp nhận `"Độ phức tạp thời gian và không gian"`; từ chối `"Cấu trúc dữ liệu và giải thuật"` bằng HTTP 422 theo quyết định owner. |
| **D-08** | `study_evidence.py` | `FIXED_PENDING_QA` | Đồng bộ họ `Tree` nhận `Heap`/`min heap`/`max heap`/`cấu trúc đống`/`đống`, loại trừ `heap memory/allocation/space/segment`; giữ nguyên phạm vi hẹp cho `BST`. |
| **D-09** | `study_planner.py` | `FIXED_PENDING_QA` | Tách mệnh đề (`but`/`nhưng`/`,`;) và kiểm tra phủ định VI/EN (`not`, `never`, `không`, `chưa`...) trước từ khóa dependency để không tạo cạnh prerequisite giả. |

## 2. Kết quả kiểm thử độc lập Round 2 (Windows / Python 3.11.9)

| Bộ kiểm thử | Kết quả | Exit | Bằng chứng trong hồ sơ |
|---|---|---:|---|
| `pip check` | `No broken requirements found.` | `0` | `evidence/offline/pip_check.txt` |
| Targeted State 2 + Corrective (13 files) | **295 passed, 0 failed, 0 skipped** | `0` | `evidence/offline/targeted_pytest.txt`, `evidence/offline/targeted_precommit.txt` |
| Windows Reliability 10x (`test_llm_reliability.py`) | **10/10 PASS** (20 passed/lượt) | `0` | `evidence/offline/reliability_10x_summary.txt` |
| Full suite `pytest tests` | **469 passed, 5 failed, 0 skipped** (0 regression mới; cùng 5 lỗi Evaluation có trước State 2) | `1` | `evidence/offline/full_pytest.txt` |
| Round 1 Independent Probes (re-run) | 0 defects kỹ thuật còn lại (D-01–D-09 đã đóng) | `0` | `evidence/probes/independent_probes_round2.json` |

## 3. Blockers còn lại ngoài phạm vi code Backend

- **B-01 (`BLOCKED`):** Thiếu chỉ mục `data/runtime/qdrant_eval/` và `ac04_eval_runtime/qdrant_eval_copy` (chờ Evaluation owner).
- **B-02 (`BLOCKED`):** Thiếu `GROQ_API_KEY` cục bộ, quota đã xác minh và ngân sách token (chờ Project Owner).
- **B-03 (`BLOCKED`):** 5 lỗi Evaluation full-suite (7 artifacts thiếu, 7 file lệch CRLF, validator khóa branch/SHA lịch sử và đòi `git rev-parse main`) cần quyết định của Evaluation owner & QA Lead.
- **B-04 (`BLOCKED`):** Chưa có Human QA sign-off sau khi chạy đủ bộ live.

**Không sửa đổi:** `evaluation/`, `data/`, `configs/`, `backend/app/retrieval/`, `backend/app/document_processing/`, `state2-handover/`.
