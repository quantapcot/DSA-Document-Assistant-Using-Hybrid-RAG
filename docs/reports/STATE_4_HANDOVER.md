# STATE 4 — HỒ SƠ BÀN GIAO TỪ STATE 3 (STATE 4 HANDOVER)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh bàn giao:** `feat/state-3-rag-optimization`  
**Trạng thái:** **`READY_FOR_LIVE_AB_AND_STATE_4_PLANNING`** *(Chưa merge `main`, chưa bắt đầu State 4.)*

---

## 1. Snapshot & Thành phần đã sẵn sàng cho State 4 (Official Re-Evaluation)

1. **Mã nguồn tối ưu State 3 (`535 passed, 0 failed`, `10/10` Windows reliability, `pip check` sạch):**
   - `chunk_text_token_aware()` (`0.00%` MiniLM-128 truncation trên mẫu ablation).
   - `query_rewriter.py` (conditional P01, 0-LLM standalone, rule-based coreference VI/EN, chống A07 `"đó thì"` != `"đồ thị"`).
   - Semantic evidence filter có điều kiện (hỗ trợ paraphrase `ROB_PARA_01` mà vẫn giữ `8/8` negative controls).
   - `concept_inventory.py` + `POST /api/study-topics` (`0` LLM calls, `0` TOC-only `supported`, `98.0%` recall trên 50 gold core concepts).
   - `quiz_blueprint.py` + `quiz_solvers.py` (giảm `>=50%` context prompt tokens, 5 deterministic pure-Python DSA solvers, giữ nguyên kiểm chứng độc lập).
   - `evaluation/diagnostics/ragchecker_adapter.py` (offline RAGChecker Appendix B + custom project metrics).
2. **Bằng chứng & Chỉ mục bảo toàn (ngoài Git, trong `.local-qa/`):**
   - `.local-qa/round3/qdrant_eval_reconstructed/` (`19,756` points, bất biến)
   - `.local-qa/live/results/state2_final_live_20261203/` & `state2_targeted_reval_20261203/` (bất biến)
   - `.local-qa/state3/` (`s31_core_rag_ablation_results.json`, `s33_study_topics_eval_results.json`, `final-regression/`)

---

## 2. Yêu cầu nghiệm thu State 2 & Live A/B State 3 còn tồn đọng (Cần đóng trước khi merge `main`)

1. **State 2 Frozen (`fix/state-2-live-resolution` @ `1337712`):** Còn **13 ca Quiz (`8+1`) & Roadmap (`4`)** chờ Groq reset hạn mức ngày TPD (`200,000` tokens/ngày) và ký duyệt Human QA (B-04).
2. **State 3 Live A/B:** Cần ngân sách live riêng được Project Owner phê duyệt sau khi TPD reset để đo trực tiếp:
   - Chat paraphrase (`ROB_PARA_01..03`) & multi-turn follow-up live.
   - Quiz A/B (State 2 vs State 3 Blueprint+Digest+Solvers: đo `tokens/verified_question` giảm `>=30%`, `>=6/8` sạch `5/5`, `>=32/40` verified).
   - Re-index cô lập `token_aware_112_20` trên toàn bộ 54 tài liệu và đo `nDCG@5` + `Complete Evidence@K` bằng `evaluation/diagnostics/ragchecker_adapter.py`.
3. **Human Validation (State 4):** Thẩm định ground truth (`human_validated=true`), xây tập held-out độc lập tách khỏi tập tuning, và thẩm định gold concept cho Study Topics.

---

## 3. Bảo toàn lộ trình 8 State (Roadmap to Final)

| State | Phạm vi bảo toàn |
|---|---|
| State 1 | Evaluation Baseline (`COMPLETED`) |
| State 2 | Backend Fixing (`FROZEN — PENDING LIVE ACCEPTANCE`) |
| State 3 | RAG & Learning System Optimization (`IMPLEMENTED OFFLINE — PENDING LIVE A/B & QA`) |
| State 4 | Official Re-Evaluation, Human-Validated Ground Truth & Held-Out Benchmark |
| State 5 | Complete Final Frontend UI/UX Redesign (Conversational Chat, Concept Quiz, Study Topics) |
| State 6 | **Accounts, Coding Practice, Dashboard, Personalized Learning Roadmap, Workspace Management & Administration** |
| State 7 | System-wide Security, Hardening & Production Deployment |
| State 8 | Final Documentation, Thesis Report & Defense Presentation |
