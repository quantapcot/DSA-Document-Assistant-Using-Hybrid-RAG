# STATE 3 — MA TRẬN NGHIỆM THU (ACCEPTANCE MATRIX)

**Ngày cập nhật:** 2026-12-03 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-3-rag-optimization`
**Trạng thái tổng thể State 3:** **`OFFLINE COMPLETE — PENDING LIVE ACCEPTANCE & HUMAN QA`**
*(Không tuyên bố State 3 đã nghiệm thu hoàn tất trước khi có Live A/B trên Groq và kết quả Human QA.)*

**Quy ước phân loại trung thực:**
- `OFFLINE PASS`: Đã chứng minh bằng thực nghiệm hoặc kiểm thử tự động offline trên dữ liệu thực.
- `BASELINE REFERENCE`: Số liệu đối chiếu từ Stage 04 / State 2 đóng băng (không quy nhầm cho thay đổi mới).
- `IMPLEMENTED BUT UNVERIFIED`: Đã tích hợp vào mã nguồn runtime nhưng chưa chạy kiểm chứng live hoặc còn hạn chế thực nghiệm đã nêu rõ.
- `PENDING LIVE`: Chờ ngân sách Groq live được cấp phép riêng.
- `PENDING HUMAN QA`: Đã xuất bảng chấm, chờ chuyên gia / QA Lead đánh giá thủ công.

| # | Hạng mục & Mục tiêu | Bằng chứng đo thực tế | Trạng thái |
|---|---|---|---|
| 1 | Embedding truncation rate `<= 10%` trên toàn bộ 54 tài liệu | `token_aware_112_20`: **`0.00%`** (`0/9,763` chunks `>128` tok) vs `recursive_512_100`: `43.20%` (`2,750/6,366`) | **`OFFLINE PASS`** *(giữ `recursive` mặc định do đánh đổi KU recall)* |
| 2 | Truy xuất đầy đủ 40 câu hỏi (`recursive` vs `token_aware`, `pool=10/30`) | `recursive_512_100 (pool=30)`: `nDCG@5=0.6592`, `MRR@5=0.8604`, `EvRec@5=0.7375`, `CompEv@5=0.5250` (A4 graded Stage 04: `0.7039`). `token_aware_112_20 (pool=30)`: `nDCG@5=0.6312`, `CtxPrec@5=0.3700`, `p50 -35.7%` | **`OFFLINE PASS` / `BASELINE REFERENCE`** |
| 3 | Token-budget packed context (`1024` vs `2048` tokens) | Trên `recursive_512_100 (pool=30)`: `2048` nâng `Evidence Recall` `0.7167 -> 0.8083` (`+9.16%`) và `Complete Evidence` `0.5250 -> 0.6250` (`+10.00%`), `Redundancy=0.0618` | **`OFFLINE PASS`** (live faithfulness: **`PENDING LIVE`**) |
| 4 | Original negative controls `8/8` & HTTP edge cases `9/9` | Bảo toàn đầy đủ trong unit/integration tests + kết quả live State 2 | **`BASELINE REFERENCE` / `OFFLINE PASS`** |
| 5 | Conversational rewrite & Paraphrase robustness (`3/3`) | Tích hợp `query_rewriter.py` + bounded history frontend; `HO-07` pass offline, phát hiện edge case `HO-06` | **`IMPLEMENTED BUT UNVERIFIED`** (`PENDING LIVE`) |
| 6 | Citation range validity `100%` | `100%` qua kiểm thử tự động + bảo toàn trích dẫn trong `_pack()` và `_cited_passages()` | **`OFFLINE PASS`** |
| 7 | Study Topics: phân loại riêng từng khái niệm & `0` LLM calls | `65` khái niệm (`59 supported`, `6 mentioned_only`, `0 uncertain`, `0` TOC-only `supported`, `0` LLM calls, `Kruskal=0` hits); cache invalidation gắn vào upload/delete/purge | **`OFFLINE PASS` / `PENDING HUMAN QA`** |
| 8 | Study Topics Document-Grounded Precision (`>=85%`) | Đã xuất `STUDY_TOPICS_HUMAN_QA_SHEET.csv` (65 dòng, `human_verdict` để trống) | **`PENDING HUMAN QA`** |
| 9 | Quiz runtime integration + Deterministic Solvers + Token Reduction `>=30%` | Đã nối `build_study_topics` -> `quiz.py` -> `generate_quiz` + `_verify_deterministic_candidates` + stage trimming. Benchmark đủ 3 bước: `1,819.6 -> 1,118.8 tok/câu` (**`-38.51%`**) | **`OFFLINE PASS`** (live `>=6/8` `5/5`: **`PENDING LIVE`**) |
| 10 | Minimal Frontend Integration (`Chat` bounded history + `Study Topics` tab) | Đã tích hợp vào `api_client.py`, `chat_ui.py`, `revision_ui.py` (tab giữ nguyên tương thích ngược Legacy Roadmap, Streamlit `AppTest` PASS) | **`OFFLINE PASS`** |
| 11 | Independent Held-Out Eval Set (12 câu không tinh chỉnh) | Đã tạo `.local-qa/state3/heldout_eval_set.jsonl`; offline pass `9/12` (`75.0%`), ghi nhận minh bạch 3 điểm cần cải thiện/kiểm chứng live | **`OFFLINE PASS` / `PENDING LIVE`** |
| 12 | Full Regression, Live Runner Safety & Windows Reliability | **`545/545` pytest PASS**, **`16/16`** live-runner tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch | **`OFFLINE PASS`** |
