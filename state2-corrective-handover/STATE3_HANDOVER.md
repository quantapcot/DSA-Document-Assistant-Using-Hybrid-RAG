# State 3 Handover Readiness (Round 2 Corrective)

**Trạng thái hiện tại:** **CHƯA SẴN SÀNG CHUYỂN STATE 3 (`BLOCKED`)**

- **Accepted SHA:** *(Để trống — chờ QA Lead kiểm chứng Round 2 và ký sau khi đóng B-01–B-04)*
- **Candidate Branch:** `fix/state-2-corrective` (từ `53690fc54b6144da59fe06b1aaec358cf2f3244e`, `working-tree-only`)
- **Cấu hình RAG không thay đổi:** `configs/retrieval.mvp.yaml`, `backend/app/retrieval/*`, `backend/app/document_processing/*` giữ nguyên 100% (Recursive 512/100, MiniLM 384d, BM25 k1=1.5/b=0.75, RRF k=60, BGE Reranker max_length=512, pool=10, top_k=5, `accent_insensitive=false`).
- **Điều kiện còn thiếu trước khi mở State 3:**
  1. Đóng **B-01** (`qdrant_eval`), **B-02** (`GROQ_API_KEY` + quota thực > 0 + budget), **B-03** (5 lỗi full-suite Evaluation).
  2. Chạy đầy đủ live benchmark (40×2 Chat A/B, Q018, 8 Quiz + raw QZ_03, 4 Roadmap, 20 Robustness, 9 Edge).
  3. Đóng **B-04** (Human QA sign-off) và chốt 6/6 checklist, 10/10 gates PASS.
