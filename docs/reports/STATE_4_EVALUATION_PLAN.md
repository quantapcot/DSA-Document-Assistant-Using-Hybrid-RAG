# STATE 4 — KẾ HOẠCH TÁI ĐÁNH GIÁ TOÀN DIỆN & PHÂN TÍCH KHẢ THI NGÂN SÁCH (EVALUATION PLAN)

**Ngày lập:** 2026-12-06 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-4-re-evaluation` (khởi tạo từ checkpoint State 3 `2f32ff8bdf2d5d51c3d7e8cb9126a0161845e9de`)
**Trạng thái hiện tại:** **Milestone 1 — Hạ tầng Đánh giá (Task 1), Bộ dữ liệu & Ground Truth (Task 2), Core RAG & Study Topics Offline (Tasks 3 & 6) — `0` Groq tokens đã tiêu thụ**
**Bảo toàn các nhánh khác:** `main` (`ee1cb58f`), `fix/state-2-live-resolution` (`23f96bea`), `feat/state-3-rag-optimization` (`2f32ff8b`), `feat/state-5-frontend` (`6eb68d2e`) nguyên vẹn.

---

## 1. Kiểm toán Lỗi Phương pháp luận Kế thừa từ States 1–3 (Task 1.1)

| # | Lỗi phương pháp luận phát hiện | Nguồn phát sinh | Khắc phục chuẩn hóa trong State 4 (`evaluation/state4/`) |
|---|---|---|---|
| 1 | **Kiểm tra Citation Validity không nhất quán** (`len(citations)` trong CSV cho `26/33` vs fallback `passages_packed or 10` trong summary cho `33/33`) | `.local-qa/state3/s3_live_ab_runner.py` | `citation_validator.py`: kiểm định độc lập 6 lớp dựa trên **tập nhãn thực tế** (`actual label set`) và ánh xạ `citation_to_passage_map`; cấm tuyệt đối fallback hằng số. |
| 2 | **Thiếu lưu trữ bằng chứng chi tiết** (JSONL không lưu mảng `citations[]`, Quiz chỉ lưu `sample_question`, RAGChecker thiếu từng claim) | `s3_live_ab_runner.py`, `s3_targeted_live_pilot.py` | `evidence_schema.py`: bắt buộc lưu toàn bộ payload (full response, full `citations[]`, đủ 4 phương án/đáp án/giải thích/evidence/trace deterministic từng câu Quiz, từng claim RAGChecker). |
| 3 | **Trùng Case ID gây ghép sai đáp án tham chiếu (`ROB_PARA_01..03`)** | `s3_live_ab_runner.py` tái sử dụng ID State 2 cho 3 câu tiếng Việt khác chủ đề | `datasets/robustness_v2.jsonl`: bảo toàn `ROB_PARA_01..03` (tiếng Anh gốc) và tách riêng `S3_PARA_01..03` (tiếng Việt) kèm đáp án kỳ vọng đúng. |
| 4 | **Lấy mẫu Study Topics theo trang thay vì exact `chunk_id` & mâu thuẫn số hit (`MC-08/09/13/14/15`)** | `s3_study_topics_deep_audit.py` | `run_task6_study_topics_offline.py`: truy xuất trực tiếp `chunk_id` khớp thuật ngữ/alias và quét lại regex thống nhất trên toàn bộ `6,366` chunks. |
| 5 | **Thiên lệch pooling trong bộ nhãn Stage 03 cũ** (chưa có E5-small khi dựng pool) | `ai_annotations_final.jsonl` | `run_task3_core_rag_offline.py`: dựng **Balanced Candidate Pool** (BM25 + MiniLM + E5 + S2 Frozen + S3 Frozen) trên toàn bộ `60` câu (`40` cũ + `20` held-out) và công khai số đoạn chưa chấm. |
| 6 | **Trộn chỉ mục hoặc so sánh không cùng phạm vi chunking** (`19,756` pts MiniLM gồm cả Adaptive vs `6,366` pts E5 chỉ Recursive) | Rủi ro vận hành | `run_manifest.py`: `validate_index_compatibility()` khóa chặt mô hình, số chiều, tiền tố E5 và lọc nghiêm ngặt `corpus_id = eval-recursive-512-v1` (`6,366` pts). |
| 7 | **Sai lệch quản trị trạng thái ca chưa xong & chia cho 0** | Ghi `0` cho ca chưa chạy | `RecordStatus` tường minh (`completed`/`incomplete`/`blocked`/`failed`/`pending`); `tokens_per_verified_question = None` (undefined) khi `0` câu đạt. |

---

## 2. Cấu hình Đối chứng Đóng băng & Cách ly Môi trường

- **Baseline — State 2 Frozen (`fix/state-2-live-resolution` @ `23f96be`, code `55b0c046`):**
  - Embedding: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`384`-dim, `max_seq_length=128`, không prefix).
  - Index: `.local-qa/round3/qdrant_eval_reconstructed/` (`19,756` points tổng -> **lọc bắt buộc** `eval-recursive-512-v1` = `6,366` points, `54` docs).
  - Retrieval: BM25 + Dense + RRF (`k=60`) + BGE Reranker (`candidate_top_k=30`, `max_length=512`), Context budget `1,024`, Quiz thuần LLM.
- **Candidate — State 3 Frozen (`feat/state-3-rag-optimization` @ `2f32ff8`, code `58ee069e`):**
  - Embedding: `intfloat/multilingual-e5-small` (`384`-dim, `max_seq_length=512`, prefix `"query: "` / `"passage: "`).
  - Index: `.local-qa/state3/qdrant_e5_small_recursive_512/` (`6,366` points, `54` docs).
  - Retrieval: BM25 + Dense + RRF (`k=60`) + BGE Reranker (`candidate_top_k=20`, `max_length=256`), Context budget `2,048` (`max_passages=10`), Conversational Chat, Hybrid Deterministic + LLM Quiz, Study Topics (`0` LLM calls).
- **Cách ly thực thi live:** Khi chạy song song đối chứng Baseline vs Candidate ở Tasks 4–6, sử dụng Git worktree cô lập riêng cho `fix/state-2-live-resolution` (không ghi đè working tree State 4 và không bao giờ trộn vector MiniLM/E5).

---

## 3. Kế hoạch Khả thi Ngân sách Chi tiết theo Từng Call & Token (Task 1.5)

### 3.1. Hạn mức được phê duyệt
- **Tổng ngân sách tối đa:** `650,000` tokens (gồm `40,000` quỹ dự phòng bị khóa mặc định -> **ngân sách tác nghiệp khi chưa mở dự phòng là `610,000` tokens**).
- **Phân bổ từng Task:** Tasks 1–3 = `0` | Task 4 = `320,000` | Task 5 = `250,000` | Task 6 Study Topics = `0` | Task 6 Legacy Roadmap = `40,000` | Reserve = `40,000` | Task 7 = `0`.
- **Ràng buộc cứng:** Tối đa **`320` provider API calls**, tối đa **`80,000` tokens/ngày UTC** (hoặc hạn mức provider nếu thấp hơn), **`1` worker** duy nhất, mô hình `openai/gpt-oss-120b` (`GROQ_TOKENS_PER_MINUTE=8000`), sổ cái riêng `.local-qa/state4/state4_budget_ledger.json` (không chạm sổ State 2/State 3).

### 3.2. Phân tích Thiếu hụt Thực tế (Full Naive Matrix vs Trần Cấp phép)

Dựa trên đơn giá thực đo tại State 2 & State 3 trên `openai/gpt-oss-120b` (Chat `~1,850` tok/call; Multi-turn `~2` calls/ca; RAGChecker `~2` calls / `3,200` tok/ca; Quiz S2 `~8` calls / `14,000` tok/bộ; Quiz S3 Hybrid `~7` calls / `12,500` tok/bộ; Legacy Roadmap `~12` calls / `18,000` tok/kịch bản):

| Phương án | Task 4 (Chat + RAGChecker) | Task 5 (Quiz A/B + S2 Probes) | Task 6 (Legacy Roadmap) | Tổng Calls / Trần `320` | Tổng Tokens / Trần `610k` | Kết luận khả thi |
|---|---:|---:|---:|---:|---:|---|
| **A. Ma trận Đầy đủ 100% cả 2 nhánh (Full Naive)** | `180` calls \| `318k` tok *(S3 60Q+Rob+MT + S2 60Q+Rob + RC 12)* | `135` calls \| `242k` tok *(16 bộ A/B + 2 S2 probes)* | `94` calls \| `144k` tok *(4 RM × 2 nhánh)* | **`409 / 320`** (**Thiếu `+89` calls**) | **`704k / 610k`** (**Thiếu `+94k` tok; Task 6 vượt `+104k`**) | **KHÔNG KHẢ THI** trong trần hiện tại |
| **B. Phương án Giới hạn Có Thống kê (ĐỀ XUẤT)** | **`140` calls \| `246.4k` tok** *(S3 FULL 60Q+Rob+MT+HTTP; S2 đối chứng 20Q Held-out + 10Q Q40 trọng yếu + 5 Rob lỗi; RAGChecker n=12)* | **`134` calls \| `240.0k` tok** *(ĐỦ 16 bộ 8-topic A/B + 2 S2 probes `QZ_08`, `QZ_03_RAW`)* | **`24` calls \| `36.0k` tok** *(2 kịch bản S3 `RM_02`, `RM_03` đối chiếu trực tiếp với 4/4 RM State 2 đã chạy 2026-12-06)* | **`298 / 320`** *(dư `22` calls dự phòng retry/preflight)* | **`522.4k / 610k`** *(giữ nguyên `40k` Reserve khóa)* | **KHẢ THI 100%** (7 ngày UTC ở mức `<=80k`/ngày) |

> **QUYẾT ĐỊNH PHẠM VI PHƯƠNG ÁN B (ĐÃ ĐƯỢC PROJECT OWNER PHÊ DUYỆT — CHỈ VỀ PHẠM VI, CHƯA CẤP PHÉP CHẠY LIVE TRƯỚC HUMAN VALIDATION):**
> - Giữ nguyên toàn bộ giới hạn cứng: **`650,000` tokens tổng** (gồm **`40,000` Reserve khóa** -> `610,000` tokens tác nghiệp), **`320` calls**, **`80,000` tokens/ngày UTC**, **`1` worker**.
> - **Tuyên bố về ước tính chi phí:** Con số **`~298` calls / `~522,400` tokens** là **ước tính kỹ thuật, KHÔNG phải chi phí đảm bảo**. Kiểm tra biên dự phòng đã bao gồm preflight (`2` calls / `200` tok), retry, đặt chỗ bảo thủ (conservative reservation) và các lượt kiểm định (biên dư `22` calls dưới trần `320`; `73.6k` trong Task 4, `10k` trong Task 5, `4k` trong Task 6 Roadmap; tổng dư `87.6k` dưới `610k`).
> - **Khóa cứng trước khi chạy live (`evaluation/state4/option_b_manifest.json`):**
>   - **35 ca State 2 Paired Subset:** Đủ `20` câu Held-out (`HO4-01..HO4-20`) + `10` câu Benchmark trọng yếu (`Q005, Q012, Q014, Q016, Q018, Q021, Q025, Q026, Q029, Q036`) + `5` ca Robustness lỗi (`ROB_PARA_01..03, ROB_TYPO_03, ROB_INJ_03`).
>   - **12 ca RAGChecker định trước (`n=12`):** `8` Q40 (`Q001, Q005, Q015, Q016, Q020, Q026, Q029, Q036`) + `4` HO20 (`HO4-03, HO4-06, HO4-09, HO4-14`). **Công bố tính đại diện:** Mẫu 12 ca này **chủ đích tập trung vào các ca khó và nhạy cảm về khái niệm, KHÔNG tất yếu đại diện cho toàn bộ benchmark**.
>   - **Task 5:** Đủ `16` bộ 8-topic Quiz A/B + `2` State 2 probes (`QZ_08`, `QZ_03_RAW_VALIDATION`).
>   - **Task 6 Legacy Roadmap:** `2` kịch bản State 3 (`RM_02`, `RM_03`) đối chiếu với `4/4` Roadmap State 2 đã hoàn tất ngày `2026-12-06`.

### 3.3. Kiểm chứng Tích hợp Runner End-to-End (Mocked Provider — `0` Groq Tokens)
- Runner thực thi thực tế `evaluation/state4/live_eval_runner.py` đã được kiểm chứng end-to-end với mocked provider tại `tests/test_state4_runner_integration.py`, chứng minh đầy đủ: cổng khóa cứng Human Validation (`HumanValidationGateError`), lưu trữ toàn văn bằng chứng (Chat, Quiz 4 phương án + trace deterministic, RAGChecker từng claim, Roadmap), kiểm định `citation_to_passage_map` nhãn không liên tục, khử bí mật, dừng sạch khi chạm trần ngày UTC hoặc lỗi TCP giữa chừng (tính phí đặt chỗ bảo thủ), và resume an toàn không chạy lặp / không cộng trùng ngân sách.

---

## 4. Lộ trình Thực thi 7 Tasks & Các Điểm Dừng Bắt buộc

| Task | Nội dung | Ngân sách | Trạng thái (2026-12-06) |
|---|---|---:|---|
| **Task 1** | Hạ tầng Evaluation (`citation_validator`, `evidence_schema`, `budget_ledger`, `run_manifest`, `15/15` unit tests) | `0` tok | **`DONE (OFFLINE VERIFIED)`** |
| **Task 2** | Kiểm toán 40Q (`benchmark_40_v2`), sửa trùng ID Paraphrase (`robustness_v2`), tạo 20Q Held-out (`heldout_20_v1`), Balanced Pool 60Q & Gói Human Validation | `0` tok | **`READY FOR MANDATORY HUMAN VALIDATION`** |
| **Task 3** | Xác minh chỉ mục, kiểm toán chunking, 8 cấu hình ablation có kiểm soát, paired bootstrap CI & độ trễ CPU cold/warm | `0` tok | **`DONE (PRELIMINARY LEGACY + HO20 EXACT; SẼ TÍNH LẠI SAU KHI KHÓA NHÃN HUMAN)`** |
| **Task 4** | Chatbot Live + RAGChecker (`n=12`) + HTTP Edge + Multi-turn | `<=320,000` tok | **`WAITING FOR TASK 2.4 HUMAN VALIDATION & SCOPE CONFIRMATION`** |
| **Task 5** | Full 8-topic Quiz A/B (16 bộ = 80 câu) + S2 probes (`QZ_08`, `QZ_03_RAW`) | `<=250,000` tok | **`WAITING FOR TASK 2.4 HUMAN VALIDATION`** |
| **Task 6** | Study Topics exact `chunk_id` audit (`0` tok) + Legacy Roadmap (`<=40,000` tok) | `<=40,000` tok | **Study Topics: `OFFLINE AUDIT DONE (WAITING FOR HUMAN CONCEPT GT)` \| Roadmap: `WAITING`** |
| **Task 7** | Tổng hợp so sánh, biểu đồ khoa học, phân tích nguyên nhân gốc, ma trận `G4-01`..`G4-16` & báo cáo cuối | `0` tok | **`PENDING TASKS 4–6`** |
