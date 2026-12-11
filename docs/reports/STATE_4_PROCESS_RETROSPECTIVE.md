# STATE 4 — BÁO CÁO TỔNG KẾT & HỒI CỨU TOÀN DIỆN QUÁ TRÌNH ĐÁNH GIÁ (COMPREHENSIVE PROCESS RETROSPECTIVE)

**Tài liệu bổ sung hậu đóng (Supplemental Process Retrospective):** `docs/reports/STATE_4_PROCESS_RETROSPECTIVE.md`  
**Ngày lập:** `2026-12-10` (UTC `2026-12-10`)  
**Phạm vi hồi cứu:** Toàn bộ vòng đời **State 4 (Comprehensive Re-evaluation)** từ khởi tạo kế hoạch (`2026-12-06`) đến thời điểm đóng chính thức (`2026-12-10`, tag bất biến `state-4-evaluation-closed-v1` tại commit `b37e13c59c69d6f42ff48d34e6b389fdbde4060e`).  
**Nhánh làm việc:** `feat/state-4-re-evaluation`  
**Trạng thái đóng State 4 được bảo toàn nguyên vẹn:** **`CLOSED WITH KNOWN LIMITATIONS — QUALITY NO-GO`** (`Eligible live evaluation: COMPLETED 158/158`, `Semantic review: COMPLETED WITH KNOWN EVIDENCE LIMITATIONS — 201 combined QA units`, `R4-01: NOT MET`, `564,574 / 650,000 tokens`, `167 / 320 ledger calls`, `292 observed inner Groq HTTP requests`, `40,000 reserve LOCKED`, `23/23 offline tests PASS`).  
**Ràng buộc tuân thủ:** `0` cuộc gọi Groq mới; `0` lượt chạy lại live; chỉ bổ sung tài liệu; **KHÔNG** di chuyển hoặc ghi đè tag `state-4-evaluation-closed-v1`; **KHÔNG** thay đổi mã nguồn production backend, `main`, State 5 hay State 6; **KHÔNG** tiết lộ API key, `.env` hay dữ liệu QA cá nhân cục bộ.

---

## 1. Mục tiêu Đánh giá Ban đầu, Phương pháp luận, Giả định & Kế hoạch Thực thi

### 1.1. Mục tiêu gốc của State 4
State 4 được khởi tạo từ checkpoint đóng băng State 3 (`2f32ff8bdf2d5d51c3d7e8cb9126a0161845e9de`, mã thực thi `58ee069e35382efc26edaf1f773bad3ba2990bb6`) nhằm trả lời một câu hỏi khoa học duy nhất, không thiên lệch: **Các cải tiến ở State 2 (Backend Fixing) và State 3 (RAG Optimization: E5-small, Recursive 512–100, Hybrid Retrieval + Reranker, Conversational Chat, Hybrid Deterministic+LLM Quiz, Study Topics) có thực sự tạo ra một hệ thống chính xác hơn, tin cậy hơn, hiệu quả hơn và hữu ích về mặt sư phạm hơn hay không?**

Nguyên tắc phương pháp luận cốt lõi xuyên suốt State 4:
1. **Không coi HTTP 200, sự hiện diện của trích dẫn hay kiểm định nội bộ tự động là bằng chứng cho tính đúng đắn học thuật.**
2. **Đóng băng tuyệt đối hai nhánh so sánh (`state3_e5_frozen` vs `state2_minilm_frozen`)** — cấm tinh chỉnh prompt, ngưỡng abstention, reranker hay logic sinh câu trả lời dựa trên quan sát benchmark (đặc biệt là tập `heldout_20`).
3. **Quy trình 7 Tasks theo chuỗi kiểm soát:** `IMPLEMENT → VALIDATE → EXECUTE → INSPECT RESULTS → RECORD EVIDENCE → PROCEED`, với các điểm dừng bắt buộc tại xác thực con người (Human Validation), giới hạn ngân sách/quota, hoặc sai lệch tính toàn vẹn bằng chứng.
4. **Cổng nghiệm thu định lượng không hạ chuẩn:** `16` cổng bắt buộc (`G4-01`..`G4-16`) và `1` mục tiêu nghiên cứu độc lập (`R4-01`: giảm `≥ 30%` token Quiz — không phải release gate theo quyết định đóng phạm vi State 3).

### 1.2. Giả định ban đầu và Kế hoạch ngân sách gốc (`docs/reports/STATE_4_EVALUATION_PLAN.md`)
- **Nhà cung cấp & mô hình cố định:** Groq, `openai/gpt-oss-120b`, giới hạn `GROQ_TOKENS_PER_MINUTE = 8,000`, `1` worker tuần tự duy nhất.
- **Khung ngân sách gốc phê duyệt:** `650,000` tokens tổng (`610,000` tác nghiệp + `40,000` dự phòng khóa `reserve_approved=False`), `320` calls, `80,000` tokens/ngày UTC. Phân bổ ban đầu theo Task: `Tasks 1–3 = 0`, `Task 4 = 320,000`, `Task 5 = 250,000`, `Task 6 Study Topics = 0`, `Task 6 Legacy Roadmap = 40,000`, `Reserve = 40,000`, `Task 7 = 0`.
- **Giả định chi phí đơn vị ban đầu:** Chat `~1,850` tok/call; RAGChecker `~3,200` tok/ca; Quiz S2 `~8` calls / `14,000` tok/bộ; Quiz S3 Hybrid `~7` calls / `12,500` tok/bộ; Legacy Roadmap `~12` calls / `18,000` tok/kịch bản. *(Trên thực tế, chi phí Quiz S3 thực đo cao hơn ước tính ban đầu: trung bình `16,837` tok/chủ đề ở 4 chủ đề đầu và `17,434` tok/chủ đề trên 6 chủ đề sạch không lỗi `provider`.)*

---

## 2. Các Lỗi Phương pháp luận Kế thừa từ States 1–3

Trong Task 1.1 (`commit 6ceb4195`), kiểm toán toàn bộ mã nguồn đánh giá State 1–3 đã phát hiện **07 lỗi phương pháp luận nghiêm trọng** cần xử lý dứt điểm trước khi chạy bất kỳ thực nghiệm mới nào:

| Mã kế thừa | Lỗi phương pháp luận từ States 1–3 | Nguồn phát sinh | Xử lý trong State 4 | Trạng thái |
|---|---|---|---|---|
| **INH-01** | Hai công thức Citation Validity mâu thuẫn (`len(citations)` trong CSV cho `26/33` vs fallback `passages_packed or 10` trong summary cho `33/33`) | `.local-qa/state3/s3_live_ab_runner.py` | Xây `evaluation/state4/citation_validator.py` kiểm định 6 lớp dựa trên **tập nhãn thực tế** & `citation_to_passage_map`, cấm fallback hằng số | `IMPLEMENTED AND VERIFIED` |
| **INH-02** | Thiếu lưu trữ bằng chứng chi tiết (JSONL thiếu `citations[]`, Quiz chỉ lưu 1 `sample_question`, RAGChecker thiếu claim) | `s3_live_ab_runner.py`, `s3_targeted_live_pilot.py` | Xây `evaluation/state4/evidence_schema.py` bắt buộc lưu toàn văn câu trả lời, `citations[]`, đủ 4 phương án/đáp án/giải thích/evidence cho từng câu Quiz và từng claim RAGChecker | `PARTIALLY RESOLVED` *(solver trace & LLM verifier gốc vẫn `NOT_PERSISTED` từ backend đóng băng)* |
| **INH-03** | Trùng Case ID `ROB_PARA_01..03` dẫn đến ghép sai đáp án tham chiếu tiếng Anh gốc cho 3 câu tiếng Việt mới | `s3_live_ab_runner.py` | Bảo toàn `ROB_PARA_01..03` (tiếng Anh) và tách riêng `S3_PARA_01..03` (tiếng Việt) kèm đáp án & KU độc lập trong `robustness_v2/v3.jsonl` | `IMPLEMENTED AND VERIFIED` |
| **INH-04** | Lấy mẫu Study Topics theo trang thay vì exact `chunk_id` và mâu thuẫn số hit ở `MC-08/09/13/14/15` | `s3_study_topics_deep_audit.py` | Xây `run_task6_study_topics_offline.py` đối chiếu exact `chunk_id` trên đủ `6,366` chunks, giải quyết dứt điểm 5 ca mâu thuẫn số hit | `IMPLEMENTED AND VERIFIED` |
| **INH-05** | Thiên lệch pooling trong bộ nhãn Stage 03 cũ (E5-small chưa tồn tại khi tạo pool) | `ai_annotations_final.jsonl` | Dựng **Balanced Candidate Pool** từ 8 cấu hình + packed + known evidence (`2,219` cặp toàn văn mù đôi) | `IMPLEMENTED AND VERIFIED` *(vẫn còn giới hạn pool-relative Top-15)* |
| **INH-06** | Rủi ro trộn vector MiniLM (`19,756` pts gồm cả Adaptive) và E5 (`6,366` pts Recursive) | Khác biệt cấu hình chỉ mục S2 vs S3 | `run_manifest.py::validate_index_compatibility()` khóa chặt mô hình, số chiều, prefix E5 và lọc bắt buộc `corpus_id=eval-recursive-512-v1` (`6,366` pts) | `IMPLEMENTED AND VERIFIED` |
| **INH-07** | Quy ước `0` cho ca chưa chạy và lỗi chia cho `0` khi `0` câu Quiz đạt | Báo cáo tổng hợp cũ | Dùng enum `RecordStatus` (`completed`/`incomplete`/`blocked`/`failed`/`pending`) và `tokens_per_verified_question=None` khi `accepted=0` | `IMPLEMENTED AND VERIFIED` |

---

## 3. Lịch sử Thực thi Theo Dòng Thời gian (Milestone 1 & Day 1–Day 5: `2026-12-06` → `2026-12-10`)

Tổng cộng State 4 trải qua **18 commit chính thức** trên `feat/state-4-re-evaluation` (kèm nhánh tích hợp giữa kỳ `state-1-5-unified-baseline-v1` tại `c771b9c` / đồng bộ `b2cffa9`), **5 ngày cửa sổ UTC**, và **12 bản sao lưu cục bộ** tại `D:\DSA-State4-Backups\`:

| Ngày UTC | Giai đoạn | Commit chính | Sự kiện & Khối lượng hoàn tất | Token ngày UTC | Ledger Calls ngày | Sự kiện dừng / Chặn | Backup liên quan |
|---|---|---|---|---:|---:|---|---|
| **2026-12-06** *(Offline)* | Milestone 1 & Pre-freeze Audit | `6ceb4195`, `258fa875`, `ae5d1e4b` | Dựng hạ tầng `evaluation/state4/`, 23 offline tests, `benchmark_40_v3`/`heldout_20_v2`/`robustness_v3`, sửa B1–B10, 2,219 cặp retrieval mù đôi, 102 concepts độc lập, 3 file đề xuất AI | `0` | `0` | Chặn đúng điểm dừng bắt buộc **Human Validation** | — |
| **2026-12-06** *(Day 1 Live)* | Human Validation Import & Day 1 Live | `65d87fe4`, `00ebbc83`, `fa9d504a`, `f49f5e36`, `b2cffa9d` | Import 3 CSV xác nhận con người (`PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE`), tính lại Core RAG/Study Topics; chạy `9/9` HTTP edge, `20/20` HO20 Chat, `Q001`, `1/5` BST Quiz bị ngắt giữa chừng; vá 4 lỗi offline QA/CER; đồng bộ `state-1-5-unified-baseline-v1` | **`67,400`** | `33` *(gồm `9` retry/quota)* | Groq **`provider_quota_exceeded`** tại `Q002` & `QZ_S4_01_Binary_Search_Tree` | `backup-20261206-pre-sync` (`54` files) |
| **2026-12-07** *(Day 2 Live)* | Benchmark 40Q & OOD Robustness | `19ad83c6` | Khôi phục quota Groq; hoàn tất `Q002..Q040` (**`40/40` Q40**) + `ROB_OOD_01..04` (`4/22` Robustness) | **`77,807`** | `45` | Dừng sạch tại **`daily_utc_cap:2026-12-07`** (`80,000`) trước `ROB_PARA_01` | `backup-20261207-post-day2` (`54` files) |
| **2026-12-08** *(Day 3 Live + Tăng tốc)* | Robustness, S2 Paired, RAGChecker, 4/8 S3 Quiz & Option A | `6632f0db`, `cbc225cd`, `d4105163`, `c148c1ab`, `d8270648` | (1) Hoàn tất `22/22` Robustness + `25/35` S2 Paired dưới trần `80k`; (2) Xác minh API key mới không reset sổ; (3) Nâng trần ngày `80k → 150k` → hoàn tất `35/35` S2 Paired, `12/12` RAGChecker, `BST_R2 (5/5)`; (4) Nâng trần ngày `150k → 200k` → chạy `AVL (3/5)`, `Quick Sort (3/5)`, `Merge Sort (4/5)`; (5) Export QA bổ sung, đối soát `119 → 166` đơn vị, phê duyệt **Option A** (`Task 4 320k→255k`, `Task 5 250k→315k`, Quiz reservation `18k→19k`) & thẩm định offline `4` cặp retrieval + `2` concepts | **`191,144`** | `71` | Dừng sạch tại **`daily_utc_cap:2026-12-08`** (`200,000`) trước `QZ_S4_05_Dijkstra` | `backup-20261208-post-day3`, `post-cred-audit`, `post-150k`, `post-200k` (`56–58` files) |
| **2026-12-09** *(Day 4 Live + Semantic QA)* | Full Task 5 Quiz A/B, Probes & Semantic QA Import | `495c8257`, `522ffc2d` | Khôi phục `effective_daily_cap=200k`, nối Stage 5B/5C/6 vào `run_live_option_b.py`; hoàn tất `4` chủ đề S3 Quiz còn lại (`Dijkstra`, `BFS/DFS`, `Hash Table`, `Stack/Queue`) + `8/8` S2 Paired Quiz (LLM-only) + `2/2` probes (`QZ_08`, `QZ_03_RAW_VALIDATION`); xuất gói `33` câu Quiz toàn văn (`63/63` chunks) và import `33` phán quyết semantic QA (`166 → 199` đơn vị) | **`190,043`** | `15` | Dừng sạch tại **`daily_utc_cap:2026-12-09`** (`200,000`) trước `RM_02`; ghi nhận `err=provider` ở `S3 Hash Table`/`Stack & Queue` và `timeout` ở `S2 Merge Sort` | `backup-20261209-pre-day4`, `post-day4` (`65`, `0` mis.), `post-day4-qa-import` (`68`, `0` mis.) |
| **2026-12-10** *(Day 5 Live + Closure)* | Legacy Roadmap `RM_02`/`RM_03`, Roadmap QA & Đóng chính thức | `1f272ea1`, `bac9d37d`, `b37e13c5` | Hoàn tất **`RM_02` (`18,912` tok)** và **`RM_03` (`19,178` tok)** → **`100%` (`158/158`) ca live đủ điều kiện hoàn tất**; xuất `STATE4_FINAL_ROADMAP_QA_PACKAGE.md` (`31/31` chunks); import phán quyết `FAIL/FAIL` vào tệp đồng hành (`199 + 2 = 201` đơn vị); hoàn thiện handover State 6/7; đóng chính thức dưới tag **`state-4-evaluation-closed-v1`** | **`38,180`** | `3` | **Không chạm trần** (`45,426` khả dụng + `40,000` reserve khóa còn lại); dừng hoàn tất theo thiết kế | `backup-20261210-pre-day5` (`68`), `post-day5` (`71`), `final-closure-ready` (`72`, `0` mis.) |
| **TỔNG CỘNG** | **Toàn bộ State 4** | **18 commits** | **100% Eligible Live + 201 Combined QA Units** | **`564,574`** | **`167`** *(292 inner HTTP)* | **Tuân thủ tuyệt đối mọi trần ngân sách** | **12 backups** |

---

## 4. Danh mục Chi tiết 18 Sự cố, Khó khăn & Quyết định Kỹ thuật Trọng điểm (`S4-ISS-01` → `S4-ISS-18`)

> **Quy ước nhãn trạng thái bắt buộc:**  
> `IMPLEMENTED AND VERIFIED` · `IMPLEMENTED WORKAROUND` · `PARTIALLY RESOLVED` · `UNRESOLVED` · `PROPOSED FOR STATE 6/7`

---

### `S4-ISS-01` — Ma trận đối chứng đầy đủ 100% cả hai nhánh vượt trần ngân sách & lượt gọi
- **Ngày / Giai đoạn:** `2026-12-06` — Milestone 1 (Lập kế hoạch ngân sách, Task 1.5).
- **Cách tiếp cận ban đầu:** Chạy ma trận đầy đủ (Full Naive Matrix): `60Q + 27 Robustness` trên cả State 2 & State 3, `16` bộ Quiz + `2` probes, và `4` kịch bản Roadmap trên cả hai nhánh.
- **Vấn đề quan sát được & Bằng chứng:** Phân tích call-by-call tại `docs/reports/STATE_4_EVALUATION_PLAN.md` cho thấy ma trận đầy đủ cần `~409` calls (`+89` vượt trần `320`) và `~704,000` tokens (`+94,000` vượt trần tác nghiệp `610,000`, riêng Task 6 cần `144,000` vs trần `40,000`).
- **Nguyên nhân gốc đã xác nhận:** Chi phí đa vòng gọi nội bộ của Quiz (`6–9` calls/bộ) và Roadmap (`12` calls/kịch bản) nhân đôi trên hai cấu hình vượt quá ngân sách cố định `650k` / `320` calls.
- **Các phương án thay thế đã cân nhắc:** (A) Xin tăng trần ngân sách vượt `650k` và mở khóa reserve; (B) **Phương án B (Option B)** — giữ 100% độ phủ ứng viên State 3 + đối chứng ghép cặp có thống kê (`35` ca State 2 Paired + `12` ca RAGChecker + đủ `16` bộ Quiz A/B + `2` probes + `2` Roadmap S3 đối chiếu `4/4` Roadmap S2 ngày `2026-12-06`).
- **Giải pháp thực tế đã triển khai:** Khóa cứng **Phương án B** trong `evaluation/state4/option_b_manifest.json` sau khi được Project Owner phê duyệt phạm vi; giữ nguyên mọi trần cứng (`650k` / `320` calls / `40k` reserve khóa).
- **Lý do lựa chọn:** Bảo toàn 100% độ phủ đánh giá trên ứng viên chính (`state3_e5_frozen`), giữ nguyên thí nghiệm Quiz A/B 8 chủ đề đầy đủ và so sánh ghép cặp công bằng trên toàn bộ tập unseen `HO20` + các ca khó trọng yếu mà không vượt trần ngân sách.
- **Bằng chứng Trước / Sau:** Trước: ước tính `704k` tok / `409` calls (bất khả thi). Sau: hoàn tất thực tế `564,574 / 650,000` tokens (`45,426` dư khả dụng, `40,000` reserve còn nguyên) và `167 / 320` ledger calls (`292` inner HTTP requests).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/option_b_manifest.json`, `docs/reports/STATE_4_EVALUATION_PLAN.md` (`6ceb4195`, `258fa875`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** So sánh trực tiếp S2 vs S3 trên Chat chỉ bao phủ `35` ca ghép cặp thay vì toàn bộ `82` ca (không gộp lịch sử S2 cũ vào tập paired); mẫu RAGChecker `n=12` thiên về ca khó, không đại diện ngẫu nhiên toàn bộ benchmark.
- **Bài học rút ra:** Phải tính khả thi ngân sách theo từng request nội bộ trước khi khởi chạy live để tránh bỏ dở giữa chừng hoặc gộp dữ liệu không đồng nhất.

---

### `S4-ISS-02` — 12 khiếm khuyết học thuật trong Ground Truth, liên kết sai `S3_PARA_03 → Q019` và 10 lỗi chặn đóng băng (`B1–B10`)
- **Ngày / Giai đoạn:** `2026-12-06` — Milestone 1 → Pre-freeze AI Audit (Task 2).
- **Cách tiếp cận ban đầu:** Kế thừa đáp án tham chiếu `benchmark_40_v2`, `heldout_20_v1`, `robustness_v2` và ánh xạ Evidence-to-KU sơ bộ.
- **Vấn đề quan sát được & Bằng chứng:** Rà soát học thuật và `STATE4_PRE_FREEZE_AI_AUDIT.md` phát hiện: (a) 12 câu (`Q002, Q007, Q017, Q026, Q030, Q035, Q036, HO4-02, HO4-06, HO4-10, HO4-14, HO4-20`) thiếu tiền điều kiện hoặc chứa lỗi nguồn (như `log(0)` ở `HO4-06`, định nghĩa `O/Ω/Θ` ở `Q029`, Splay Tree amortized ở `HO4-20`); (b) `S3_PARA_03` trỏ nhầm sang `Q019` (DFS); (c) 10 lỗi pre-freeze (`B1–B10`) gồm thiếu ánh xạ KU ở một số câu và thiếu payload fixture đầy đủ.
- **Nguyên nhân gốc đã xác nhận:** Đáp án tham chiếu kế thừa từ State 1–2 viết rút gọn, thiếu trường `evidence_to_ku_map` tường minh và một số tài liệu gốc trong corpus thực sự chứa sai sót học thuật.
- **Các phương án thay thế đã cân nhắc:** (1) Sửa trực tiếp ghi đè file gốc `v1/v2`; (2) Bảo toàn bất biến phiên bản cũ và tạo phiên bản hiệu đính mới `benchmark_40_v3.jsonl`, `heldout_20_v2.jsonl`, `robustness_v3.jsonl` gắn cờ `source_document_error_flag` và `unsupported_claim_flags`.
- **Giải pháp thực tế đã triển khai:** Xây `evaluation/state4/build_datasets_v3.py`, hiệu đính đủ 12 điểm học thuật, tách độc lập `S3_PARA_01..03`, gắn đủ `111/111` ánh xạ Evidence-to-KU toàn văn (`single`/`alternative`/`jointly_necessary`), bổ sung đầy đủ distractor/injection/multi-turn fixtures, và kiểm chứng bằng `tests/test_state4_datasets_and_parity.py`.
- **Lý do lựa chọn:** Bảo toàn khả năng truy xuất nguồn gốc lịch sử, đồng thời loại bỏ sai số đánh giá do Ground Truth lỗi.
- **Bằng chứng Trước / Sau:** Trước: `benchmark_40_v2`/`heldout_20_v1` còn 12 thiếu sót học thuật & 10 lỗi `B1–B10`. Sau: `benchmark_40_v3` (SHA-256 `a6275462cf98b78c`), `heldout_20_v2` (`25b62bd7d0670685`), `robustness_v3` (`4d3a5822adc8b80c`) đạt `76 PASS + 6 PASS_WITH_CAVEAT` từ xác nhận trực tiếp của Project Owner.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/build_datasets_v3.py`, `evaluation/state4/datasets/*_v3.jsonl`, `evaluation/state4/datasets/dataset_manifest_v4.json` (`258fa875`, `ae5d1e4b`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`** *(6 ca caveat được bảo lưu tường minh)*.
- **Hạn chế còn sót lại:** 2 ca `HO4-02` và `HO4-20` có `KU2` là hiệu đính học thuật ngoài corpus, không thể phủ hoàn toàn chỉ bằng truy xuất; cần báo cáo song song `retrievable-KU` và `all-KU`.
- **Bài học rút ra:** Phải tách bạch lỗi do mô hình RAG với lỗi sẵn có trong tài liệu nguồn (`source_document_error_flag`) ngay từ khâu dựng Ground Truth.

---

### `S4-ISS-03` — Gói chấm truy xuất `717` dòng cắt ngắn văn bản & lộ hạng hệ thống
- **Ngày / Giai đoạn:** `2026-12-06` — Milestone 1 → Pre-freeze Validation (Task 2 & Task 3).
- **Cách tiếp cận ban đầu:** Xuất Balanced Candidate Pool `717` dòng chỉ phủ Top-5 với đoạn trích bị cắt ngắn (preview) và hiện thông tin hệ thống.
- **Vấn đề quan sát được & Bằng chứng:** Không đủ độ phủ cho các chỉ số Top-15 (`CER@15`, `Recall@15`) và `Packed Complete Evidence`; đoạn trích bị cắt ngắn làm người chấm không thể xác minh độ liên quan chính xác; hiển thị tên hệ thống/hạng gây thiên lệch xác nhận (confirmation bias).
- **Nguyên nhân gốc đã xác nhận:** Script dựng pool ban đầu tối ưu cho kích thước nhỏ thay vì phủ đủ độ sâu đánh giá và chuẩn mù đôi.
- **Các phương án thay thế đã cân nhắc:** (1) Giữ 717 dòng và chấp nhận thiên lệch thiếu nhãn ở Top-6..15; (2) Mở rộng lên toàn bộ hợp Top-15 + actual packed + known evidence qua 8 cấu hình, hiển thị toàn văn chunk, ẩn hoàn toàn tên hệ thống/rank/nhãn cũ, xáo trộn tái lập (`seed=20261206`) và tách khóa giải mù ra tệp riêng.
- **Giải pháp thực tế đã triển khai:** Xây `evaluation/state4/build_blinded_retrieval_pool.py` tạo **`2,219` cặp truy vấn–chunk toàn văn (`0` cắt ngắn)** cùng `retrieval_pool_unblinding_key.jsonl`; hỗ trợ đề xuất rà soát mù đôi chia 10 shard (`build_ai_review_packages.py` + `merge_retrieval_ai_review.py`) tách biệt hoàn toàn cột xác nhận con người.
- **Lý do lựa chọn:** Đảm bảo tính khoa học mù đôi cho phép so sánh công bằng cả 8 cấu hình ablation ở cả Top-5, Top-15 và Packed.
- **Bằng chứng Trước / Sau:** Trước: `717` dòng cắt ngắn, thiên lệch Top-5. Sau: `2,219` cặp toàn văn mù đôi, Project Owner xác nhận **`2,215` điểm (`1,552` G0, `395` G1, `221` G2, `47` G3) + `4 PENDING`**.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/build_blinded_retrieval_pool.py`, `evaluation/state4/build_ai_review_packages.py`, `evaluation/state4/merge_retrieval_ai_review.py` (`258fa875`, `ae5d1e4b`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Vẫn là *pool-relative recall* trên hợp Top-15 của 8 cấu hình (không chứng minh độ phủ tuyệt đối toàn corpus `6,366` chunks); 4 cặp mù gốc vẫn ở trạng thái `PENDING` (xem `S4-ISS-15`).
- **Bài học rút ra:** Không bao giờ dùng preview cắt ngắn để chấm relevance và luôn tách bảng giải mù khỏi giao diện người chấm.

---

### `S4-ISS-04` — Danh mục Study Topics bị giới hạn trong `65 + 17` ứng viên cũ và dính khái niệm kép
- **Ngày / Giai đoạn:** `2026-12-06` — Task 6.1 (Study Topics Offline Audit).
- **Cách tiếp cận ban đầu:** Tính Precision/Recall chỉ dựa trên 65 khái niệm hệ thống trích xuất + 17 khái niệm bỏ sót từng ghi nhận ở State 3.
- **Vấn đề quan sát được & Bằng chứng:** Đánh giá chỉ trên danh mục phát sinh từ đầu ra hệ thống gây đánh giá quá cao Recall (selection bias); ngoài ra tồn tại 3 khái niệm kép (`REF-IND-03` Bridge & Articulation Point, `REF-IND-05` Suffix Tree & Suffix Array, `REF-IND-09` NP/NP-Complete/NP-Hard/Polynomial Reduction) làm méo đơn vị đếm.
- **Nguyên nhân gốc đã xác nhận:** Thiếu kiểm kê độc lập toàn bộ 54 tài liệu gốc và thiếu quy ước đơn vị khái niệm nguyên tử (atomic concept unit).
- **Các phương án thay thế đã cân nhắc:** (1) Công bố ngay Precision/Recall trên 82 khái niệm cũ; (2) Kiểm kê độc lập bổ sung 20 khái niệm mới lên **`102` ứng viên** kèm toàn văn bằng chứng, phân biệt *keyword absence* vs *verified corpus absence*, và đề xuất bảng tách nguyên tử riêng không âm thầm sửa mẫu số đóng băng.
- **Giải pháp thực tế đã triển khai:** Xây `evaluation/state4/run_task6_independent_inventory.py` tạo bộ `102` khái niệm độc lập; khi import xác nhận con người (`80 supported`, `6 mentioned_only`, `16 PENDING`), chỉ công bố Precision/Recall ở dạng **provisional kèm khoảng bất định** (`Recall = 71.25% [61.96%, 72.62%]` → `G4-15 FAIL`; `Precision = 93.44% [87.69%, 93.85%]` → `G4-14 PROVISIONAL`).
- **Lý do lựa chọn:** Tránh công bố sai số Recall quá lạc quan và giữ tính minh bạch toán học khi còn các khái niệm chưa giải quyết.
- **Bằng chứng Trước / Sau:** Trước: 82 khái niệm phụ thuộc đầu ra hệ thống. Sau: `102` khái niệm độc lập, xác nhận chắc chắn ít nhất `23` khái niệm `supported` bị hệ thống bỏ sót (`G4-15 FAIL` ngay cả ở biên trên `72.62% < 90%`).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/run_task6_independent_inventory.py`, `evaluation/state4/recalc_task3_and_task6_confirmed.py`, `evaluation/state4/adjudicate_final_offline_qa.py` (`258fa875`, `65d87fe4`, `495c8257`).
- **Trạng thái xử lý:** **`PARTIALLY RESOLVED`** (`12` khái niệm còn `PENDING`, `G4-14` vẫn `PROVISIONAL`, `G4-15` chuyển State 6 cải thiện trích xuất).
- **Hạn chế còn sót lại:** `12` đơn vị (`REF-EX-57`, `REF-EX-61`, `REF-MC-02/03/04/10/12/14/15/16/17`, `REF-IND-05`) chưa có xác nhận nguồn đầy đủ và không được coi là vắng mặt trong corpus.
- **Bài học rút ra:** Phải thiết lập bộ quy chiếu nguyên tử (atomic taxonomy) trước khi đo Recall cho bài toán trích xuất khái niệm.

---

### `S4-ISS-05` — Xác thực con người hoàn tất không đạt 100% (`5` GT, `16` Concepts, `4` Retrieval còn `PENDING`)
- **Ngày / Giai đoạn:** `2026-12-06` — Cổng chuyển giao sang chạy live (Task 2.4 → Tasks 4–6).
- **Cách tiếp cận ban đầu:** Khóa cứng toàn cục `HumanValidationGateError` cho đến khi `human_validated == true` (100% mọi mục được xác nhận).
- **Vấn đề quan sát được & Bằng chứng:** Sau vòng xác nhận của Project Owner trên 3 tệp CSV, `82/87` ca GT đã được xác nhận (`76 PASS + 6 PASS_WITH_CAVEAT`), nhưng còn `5` negative controls (`ROB_UNANS_01..04`, `NEG-HO10`), `16` khái niệm và `4` cặp retrieval ở trạng thái `PENDING`. Nếu giữ khóa toàn cục sẽ chặn toàn bộ benchmark live hợp lệ; nếu tắt cổng toàn cục sẽ làm hỏng kỷ luật nghiệm thu.
- **Nguyên nhân gốc đã xác nhận:** Khó chứng minh tuyệt đối sự vắng mặt của một khái niệm trên 54 tài liệu PDF/DOCX đa ngôn ngữ chỉ bằng rà soát nhanh.
- **Các phương án thay thế đã cân nhắc:** (1) Ép chuyển 5 ca `PENDING` sang `PASS` để vượt cổng (BỊ TỪ CHỐI tuyệt đối); (2) Tắt `HumanValidationGateError` toàn cục (BỊ TỪ CHỐI); (3) Triển khai chế độ **`PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE`** có kiểm toán: giữ `human_validated: false`, giữ `G4-02 = PENDING` và `G4-11 = PENDING`, chỉ cấp phép chạy các ca đã xác nhận và tự động loại trừ 5 ca `PENDING` với `0` tokens.
- **Giải pháp thực tế đã triển khai:** Xây `evaluation/state4/import_human_validation.py` và cờ `allow_partial_confirmed_eligibility=True` trong `State4EvaluationRunner`, đồng thời tính khoảng nhạy cảm (sensitivity bounds) cho 4 cặp retrieval `PENDING` trên `Q40 nDCG@5` (`[0.7062, 0.7129]`).
- **Lý do lựa chọn:** Cho phép đánh giá khoa học trên 82/87 ca hợp lệ mà không gian lận trạng thái `G4-02`/`G4-11` hay tiêu tốn token cho dữ liệu chưa xác thực.
- **Bằng chứng Trước / Sau:** Trước: bị chặn hoàn toàn bởi 5 ca chưa xác thực. Sau: hoàn tất `158/158` ca hợp lệ, `5` ca negative controls ghi nhận tường minh `excluded_unresolved_human_validation_pending` (`0` tokens), `G4-02` & `G4-11` giữ nguyên `PENDING`.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/import_human_validation.py`, `evaluation/state4/live_eval_runner.py`, `evaluation/state4/datasets/dataset_manifest_v4.json` (`65d87fe4`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`** *(cho cơ chế eligibility)* / **`UNRESOLVED`** *(cho 5 ca negative controls chưa có xác nhận nguồn tuyệt đối)*.
- **Hạn chế còn sót lại:** Không thể kết luận `G4-11` (Negative Controls) trong State 4.
- **Bài học rút ra:** Thiết kế cổng eligibility cấp từng bản ghi (case-level audit gate) ưu việt hơn cổng đóng/mở toàn cục khi làm việc với bộ dữ liệu kiểm toán thực tế.

---

### `S4-ISS-06` — Cạn quota Groq trong Day 1 (`Q002` lặp `quota_exceeded` & `QZ_S4_01_Binary_Search_Tree` ngắt ở `1/5` câu)
- **Ngày / Giai đoạn:** `2026-12-06` — Day 1 Live Execution.
- **Cách tiếp cận ban đầu:** Chạy liên tục HO20, Quiz #1 và Q40 trong ngày UTC đầu tiên với giả định hạn mức TPD tổ chức Groq đủ `80,000` tokens.
- **Vấn đề quan sát được & Bằng chứng:** Sau khi hoàn tất `20/20` HO20 Chat (`37,873` tok) và `Q001`, tài khoản Groq chạm hạn mức TPD tổ chức (`provider_quota_exceeded`): `QZ_S4_01_Binary_Search_Tree` bị ngắt giữa chừng sau `5` inner calls / `8,498` tokens (chỉ kịp phát hành `1/5` câu deterministic); `Q002` ghi nhận nhiều lượt `blocked` với `provider_quota_exceeded` (cộng `9` sự kiện lịch sử trong sổ `167` calls vs `158` completed cases).
- **Nguyên nhân gốc đã xác nhận:** Hạn mức token/ngày (TPD) thực tế của khóa API Groq cấp tổ chức bị chia sẻ/thấp hơn trần nội bộ `80,000` tại thời điểm `2026-12-06`.
- **Các phương án thay thế đã cân nhắc:** (1) Tự động retry hoặc đổi key/mô hình để né quota (BỊ CẤM); (2) Dừng ngay lập tức khi nhận `quota_exceeded`, bảo toàn nguyên vẹn bản ghi `QZ_S4_01_Binary_Search_Tree` (`1/5`, `8,498` tok) như bản ghi lịch sử bị ngắt, và tạo định danh mới `QZ_S4_01_Binary_Search_Tree_R2` khi quota phục hồi.
- **Giải pháp thực tế đã triển khai:** Giữ nguyên toàn bộ bản ghi lịch sử bị ngắt trong `quiz_state3_e5_frozen.jsonl` và sổ ngân sách (không xóa `8,498` tok), tách run đầy đủ mới thành `QZ_S4_01_Binary_Search_Tree_R2` (hoàn tất `5/5`, `14,705` tok vào Day 3).
- **Lý do lựa chọn:** Bảo toàn 100% trung thực hạch toán ngân sách và không trộn dữ liệu nửa vời (`1/5`) vào bảng so sánh 8 chủ đề A/B.
- **Bằng chứng Trước / Sau:** Trước: `QZ_S4_01_Binary_Search_Tree` dừng ở `1/5` (`err=quota_exceeded`). Sau: lịch sử `1/5` vẫn còn nguyên dấu vết và `BST_R2` đạt `5/5` sạch trong bảng A/B.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/run_live_option_b.py`, `.local-qa/state4/live_runs/quiz_state3_e5_frozen.jsonl` (`65d87fe4`, `00ebbc83`, `f49f5e36`, `d4105163`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Tốn thêm `8,498` tokens (tính vào ngân sách Task 5) cho lượt chạy bị ngắt lịch sử.
- **Bài học rút ra:** Luôn tách định danh lượt chạy lại (`_R2`) thay vì ghi đè bản ghi bị ngắt để duy trì khả năng kiểm toán kế toán token.

---

### `S4-ISS-07` — 04 lỗi báo cáo QA offline & lỗi tổng hợp Evidence-to-KU CER (`_format_kus`, `Q001 v2`, thiếu toàn văn chunk, hiển thị sai BST)
- **Ngày / Giai đoạn:** `2026-12-06` — Sau Day 1 Live (trước khi nối tiếp Day 2).
- **Cách tiếp cận ban đầu:** Xuất gói `STATE4_FINAL_HUMAN_QA_PACKAGE.md` trực tiếp từ JSONL đầu ra của runner và tính CER đơn giản theo từng chunk.
- **Vấn đề quan sát được & Bằng chứng:** Khi rà soát `STATE4_LIVE_QA_AI_REVIEW_20261206.md`, Project Owner phát hiện 4 lỗi nghiêm trọng trong báo cáo: (1) Cả 21 ca Chat hiển thị `Mandatory KUs` rỗng; (2) `Q001` hiển thị đáp án tham chiếu bản `v2` dù `benchmark_40_v3` đã đóng băng; (3) Thiếu toàn văn chunk nguồn để kiểm định grounding độc lập; (4) `QZ_S4_01_Binary_Search_Tree` bị ngắt `1/5` lại hiển thị `status=completed`; kèm lỗi tổng hợp CER chưa áp dụng chặt toán tử AND giữa các KU và `single`/`alternative`/`jointly_necessary` trong từng KU.
- **Nguyên nhân gốc đã xác nhận:** Lỗi ở tầng kết nối dữ liệu (dataset join & formatting) của `run_live_option_b.py` và `build_task7_and_final_qa.py` (không truyền đúng trường `required_knowledge_units_v3` / đọc sai khóa dict trong `_format_kus()`; `live_eval_runner.py` ban đầu đặt `status=COMPLETED` cho Quiz ngay cả khi `accepted < requested` và `generation_error != None`).
- **Các phương án thay thế đã cân nhắc:** (1) Chạy lại 21 ca Chat trên Groq (BỊ TỪ CHỐI vì lãng phí token); (2) Khôi phục chính xác trường bị thiếu offline từ `benchmark_40_v3`/`heldout_20_v2`/`chunks.jsonl` và sửa logic phân loại trạng thái `COMPLETED`/`INCOMPLETE`/`FAILED` trong runner.
- **Giải pháp thực tế đã triển khai:** Sửa `_format_kus()` (bao gồm cho `rob27_cases`), sửa join `v3`, gắn toàn văn chunk trích dẫn trong `build_task7_and_final_qa.py`, sửa quy tắc trạng thái Quiz (`accepted == req_count and not generation_error` mới là `COMPLETED`), và sửa công thức tổng hợp CER chuẩn theo `single`/`alternative`/`jointly_necessary` trong `recalc_task3_and_task6_confirmed.py`.
- **Lý do lựa chọn:** Khắc phục triệt để 100% offline (`0` Groq tokens) mà không cần rerun hay bịa đặt bằng chứng.
- **Bằng chứng Trước / Sau:** Trước: 21/21 ca thiếu KU, `Q001` lệch `v2`, BST `1/5` ghi nhầm `completed`. Sau: 100% ca Chat đầy đủ Mandatory KUs bản `v3/v2` & toàn văn chunk; mọi bộ Quiz `<5/5` sau đó đều gắn đúng `status=incomplete`/`failed`.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/recalc_task3_and_task6_confirmed.py`, `evaluation/state4/build_task7_and_final_qa.py`, `evaluation/state4/live_eval_runner.py`, `evaluation/state4/run_live_option_b.py` (`00ebbc83`, `fa9d504a`, `f49f5e36`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Bản ghi JSONL gốc của `QZ_S4_01_Binary_Search_Tree` Day 1 vẫn giữ nguyên chuỗi `"status": "completed"` (bất biến lịch sử) nhưng mọi bảng tổng hợp đều giải thích rõ là bản ghi bị ngắt `1/5` (`err=quota_exceeded`).
- **Bài học rút ra:** Phải kiểm thử tích hợp cả pipeline sinh báo cáo Human QA chứ không chỉ kiểm thử schema từng bản ghi JSONL rời rạc.

---

### `S4-ISS-08` — Nguy cơ phân loại nhầm hai ca từ chối sai (`HO4-01`, `HO4-14`) thành `N/A` thay vì `FAIL`
- **Ngày / Giai đoạn:** `2026-12-06` — Tích hợp Human QA Day 1 (`commit f49f5e36`).
- **Cách tiếp cận ban đầu:** Khi một câu trả lời có `generation_mode="abstained"`, kiểm định trích dẫn tự động trả về `not_applicable_abstention`, dễ dẫn tới việc gán nhầm luôn trạng thái chất lượng câu trả lời là `N/A`.
- **Vấn đề quan sát được & Bằng chứng:** `HO4-01` (DSU/Union-Find) và `HO4-14` (Pseudopolynomial time) đều là câu hỏi **có bằng chứng trả lời được** trong `heldout_20_v2`, nhưng ứng viên State 3 lại từ chối trả lời (`abstained`). Nếu tính `N/A` sẽ thổi phồng giả tạo tỷ lệ PASS chất lượng trả lời.
- **Nguyên nhân gốc đã xác nhận:** Trộn lẫn hai chiều đánh giá độc lập: *tính áp dụng của kiểm tra trích dẫn* (`citation_applicability`) với *chất lượng học thuật của câu trả lời* (`answer_quality`).
- **Các phương án thay thế đã cân nhắc:** Tách cứng hai cột `answer_quality` (từ chối sai = `FAIL`) và `automated_citation_status` (`not_applicable_abstention`).
- **Giải pháp thực tế đã triển khai:** Cập nhật quy tắc phân loại và bảng tổng hợp ghi rõ `HO4-01` và `HO4-14` là **`FAIL (false_abstention)`** cho `G4-07`, `G4-08` (`2/20 = 10.0%`), và `G4-10` (`HO4-14` đạt `0.00` faithfulness trong RAGChecker).
- **Lý do lựa chọn:** Đảm bảo không làm đẹp giả tạo chỉ số độ chính xác Chat.
- **Bằng chứng Trước / Sau:** `HO20` giữ đúng `8/20 PASS (40.0%)`, `12/20 FAIL` (gồm `HO4-01`, `HO4-14`); `RAGChecker` giữ đúng `80.83%` (và công bố minh bạch thêm `88.18%` nếu loại ca từ chối).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/build_task7_and_final_qa.py`, `docs/reports/STATE_4_ACCEPTANCE_MATRIX.md` (`f49f5e36`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Nguyên nhân backend từ chối sai trên `HO4-01`, `HO4-14`, `Q014`, `Q025` vẫn nằm trong `backend/app/generation/abstention.py` (chuyển State 6 `P0-01`).
- **Bài học rút ra:** Từ chối sai trên câu hỏi có thể trả lời luôn phải bị phạt là `FAIL` về chất lượng nội dung, tách rời khỏi tính áp dụng của citation.

---

### `S4-ISS-09` — Nút thắt tốc độ do giới hạn `8,000` TPM của Groq & trần ngày nội bộ `80,000` tokens trước hạn chót MVP (`17/12/2026`)
- **Ngày / Giai đoạn:** `2026-12-07` → `2026-12-08` (Day 2 & Day 3).
- **Cách tiếp cận ban đầu:** Giữ trần ngày nội bộ `80,000` tokens/ngày UTC (tương đương dự kiến 7–8 ngày để hoàn tất ~`560k` tokens).
- **Vấn đề quan sát được & Bằng chứng:** Với giới hạn `8,000` TPM của Groq (`openai/gpt-oss-120b`), mỗi cuộc gọi cần giãn cách `time.sleep(22.0)` để tránh 429; trần ngày `80,000` khiến Day 2 dừng ở `77,807` và Day 3 đợt đầu dừng sớm ở `77,979` khi vẫn còn hàng trăm nghìn tokens khối lượng live trước hạn chót MVP `2026-12-17`. Đồng thời Project Owner cập nhật khóa Groq API mới trong `backend/.env` ngày `2026-12-08`.
- **Nguyên nhân gốc đã xác nhận:** Khối lượng token Quiz A/B (16 bộ + 2 probes) và Roadmap lớn, trong khi trần ngày nội bộ `80k` bảo thủ hơn mức tổ chức Groq mới cho phép.
- **Các phương án thay thế đã cân nhắc:** (1) Tăng song song nhiều worker (BỊ CẤM vì sẽ vi phạm `8,000` TPM và phá kỷ luật `1` worker); (2) Giữ `1` worker + giãn cách `22s`, bảo toàn nguyên vẹn toàn bộ trần tổng `650k` / `320` calls / `40k` reserve, và chỉ nâng có phê duyệt trần ngày nội bộ `80k → 150k → 200k` sau khi xác minh quota thực tế; tuyệt đối không reset sổ ngân sách khi đổi API key.
- **Giải pháp thực tế đã triển khai:** Sao lưu sổ trước mỗi lần điều chỉnh, cập nhật tối thiểu `max_daily_utc_tokens` trong `option_b_manifest.json` và `effective_daily_cap` trong sổ (`80k → 150k` ở `d4105163`; `150k → 200k` ở `c148c1ab`); xác minh khóa mới load đúng từ `backend/.env` ở `cbc225cd`.
- **Lý do lựa chọn:** Đẩy nhanh tiến độ hoàn tất State 4 trong 5 ngày (trước hạn MVP `17/12` tận 7 ngày) mà vẫn giữ nguyên 0 lỗi TPM 429 và bảo toàn toàn vẹn lịch sử tiêu thụ.
- **Bằng chứng Trước / Sau:** Trước (`80k`/ngày): chỉ chạy được `~40` ca Chat/ngày. Sau (`200k`/ngày + pacing `22s`): Day 3 đạt `191,144 / 200,000`, Day 4 đạt `190,043 / 200,000` với `0` lỗi 429 vượt TPM.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/option_b_manifest.json`, `.local-qa/state4/state4_budget_ledger.json` (`cbc225cd`, `d4105163`, `c148c1ab`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Tốc độ chạy từng bộ Quiz vẫn mất `~2–3` phút/bộ do pacing cố định `22s` (chuyển tối ưu pacing thích ứng sang State 6 `P1-02`).
- **Bài học rút ra:** Tách bạch trần tổng (hard project budget) khỏi trần ngày vận hành (operational pacing cap) giúp điều tốc linh hoạt mà không làm suy yếu kiểm soát chi phí.

---

### `S4-ISS-10` — Chi phí Quiz thực đo cao hơn ước tính gây nguy cơ vỡ trần `task5` (`250,000`) trong khi `task4` dư `76,205` tokens
- **Ngày / Giai đoạn:** `2026-12-08` — Cuối Day 3 (sau `4/8` chủ đề Quiz S3).
- **Cách tiếp cận ban đầu:** Cố định `task4 = 320,000`, `task5 = 250,000`, đặt chỗ bảo thủ Quiz `18,000` tok/lượt.
- **Vấn đề quan sát được & Bằng chứng:** Khi `task4` hoàn tất 100% (`243,795 / 320,000`, dư **`76,205`** tokens), `task5` đã tiêu `92,556 / 250,000` (còn `157,444`) cho `14` lượt Quiz/Probe còn lại. Với chi phí thực đo trung bình **`16,837` tok/chủ đề** (`AVL = 18,374`, `Quick Sort = 18,269` — vượt cả mức đặt chỗ `18,000`!), `157,444` tokens chỉ đủ cho `~9` lượt, thiếu `~65k–78k` để chạy đủ `8` chủ đề S2 + `2` probes.
- **Nguyên nhân gốc đã xác nhận:** Vòng refill Quiz (`MAX_PASSES = 3`, `8–9` inner calls) trên các chủ đề không kích hoạt deterministic solver tiêu tốn `16k–20k` tok/bộ thay vì ước tính ban đầu `12.5k–14k`.
- **Các phương án thay thế đã cân nhắc:** (1) Bỏ bớt chủ đề S2 Quiz (làm hỏng đối chứng 8 chủ đề A/B); (2) Mở khóa `40,000` reserve (không cần thiết); (3) **Điều phối ngân sách Option A**: chuyển đúng `65,000` tokens dư của `task4` sang `task5` (`task4: 320k → 255k`, `task5: 250k → 315k`) và tăng reservation Quiz `18,000 → 19,000` tok/lượt, giữ nguyên tổng `650k` và giữ khóa `40k` reserve.
- **Giải pháp thực tế đã triển khai:** Project Owner phê duyệt **Option A**; cập nhật đồng bộ `option_b_manifest.json`, `run_live_option_b.py` (`estimated_tokens_per_case=19000`) và `task_caps` trong sổ sau khi sao lưu (`commit d8270648`).
- **Lý do lựa chọn:** Hoàn tất 100% thí nghiệm Quiz A/B 8 chủ đề + 2 probes mà không tăng tổng ngân sách hay mở khóa reserve.
- **Bằng chứng Trước / Sau:** Trước: `task5` thiếu `~65k` tokens và reservation `18k` thấp hơn thực tế `18,374`. Sau: `task5` hoàn tất 100% (`18` lượt) ở mức **`282,519 / 315,000`** (dư `32,481` tokens!), `task4` kết thúc ở **`243,965 / 255,000`** (dư `11,035`).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/option_b_manifest.json`, `evaluation/state4/run_live_option_b.py`, `.local-qa/state4/state4_budget_ledger.json` (`d8270648`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Một ca ngoại lệ (`QZ_S4_06_BFS_and_DFS` = `20,428` tok) vẫn nhỉnh hơn reservation `19,000` (`+1,428` tok), khẳng định reservation chỉ là ước lượng bảo thủ chứ không phải cận trên tuyệt đối (đã được công bố tường minh).
- **Bài học rút ra:** Theo dõi chi phí thực đo sớm sau 3–4 mẫu đầu giúp tái phân bổ nội bộ kịp thời trước khi chạm trần cứng.

---

### `S4-ISS-11` — Lệnh preflight Day 4 làm tụt `effective_daily_cap` trong sổ từ `200,000` xuống `80,000`
- **Ngày / Giai đoạn:** `2026-12-09` — Preflight Day 4 (trước khi chạy `run_live_option_b.py`).
- **Cách tiếp cận ban đầu:** Gọi nhanh `State4BudgetLedger(Path(...))` trong lệnh preflight one-liner mà không truyền tham số `daily_utc_token_cap=200_000`.
- **Vấn đề quan sát được & Bằng chứng:** Hàm khởi tạo `State4BudgetLedger.__init__` mặc định `daily_utc_token_cap=80_000` và áp dụng `min(persisted_cap, passed_cap)`, dẫn tới việc ghi đè `effective_daily_cap` từ `200000` xuống `80000` trong `.local-qa/state4/state4_budget_ledger.json` (và giữ `halted_reason="daily_utc_cap:2026-12-08"`).
- **Nguyên nhân gốc đã xác nhận:** Thiết kế phòng thủ `min(persisted, passed)` trong `budget_ledger.py` giúp không bao giờ tự nới trần ngoài ý muốn, nhưng đòi hỏi mọi caller phải đọc trần hiệu lực từ `option_b_manifest.json`.
- **Các phương án thay thế đã cân nhắc:** (1) Sửa cơ chế `min()` trong `budget_ledger.py` (không cần thiết vì làm giảm tính an toàn của unit tests); (2) Khôi phục chính xác `"effective_daily_cap": 200000` & `"halted_reason": None` trước khi chạy Day 4, và từ Day 5 luôn khởi tạo `State4BudgetLedger` kèm đầy đủ tham số từ `option_b_manifest.json`.
- **Giải pháp thực tế đã triển khai:** Khôi phục trực tiếp `effective_daily_cap=200000` trong sổ trước Day 4 (xác nhận giữ nguyên `committed_tokens=336431`, `committed_calls=150`) và áp dụng nạp cấu hình đầy đủ từ `option_b_manifest.json` cho preflight Day 5 (`2026-12-10`).
- **Lý do lựa chọn:** Sửa đúng lỗi vận hành mà không làm thay đổi hành vi đã kiểm thử của `budget_ledger.py`.
- **Bằng chứng Trước / Sau:** Day 4 chạy trọn vẹn tới `190,043 / 200,000` tokens; Day 5 preflight giữ nguyên `effective_daily_cap=200000`.
- **Tệp ảnh hưởng & Commit:** `.local-qa/state4/state4_budget_ledger.json` (vận hành trước `495c8257`).
- **Trạng thái xử lý:** **`IMPLEMENTED WORKAROUND`** *(đã phòng ngừa ở quy trình preflight Day 5; `budget_ledger.py` giữ nguyên thiết kế bảo thủ)*.
- **Hạn chế còn sót lại:** Bất kỳ script mới nào gọi `State4BudgetLedger(path)` mà quên truyền `daily_utc_token_cap` vẫn có thể bị thu hẹp trần về mặc định `80,000`.
- **Bài học rút ra:** Không chạy one-liner khởi tạo lớp có side-effect ghi file mà thiếu tham số cấu hình từ manifest nguồn chân lý duy nhất.

---

### `S4-ISS-12` — `run_live_option_b.py` chưa nối 3 chặng cuối (S2 Quiz, Probes, Roadmap) & yêu cầu cô lập nhánh State 2 Quiz thuần LLM không sửa `backend/`
- **Ngày / Giai đoạn:** `2026-12-09` — Chuẩn bị chạy Day 4 (`commit 495c8257`).
- **Cách tiếp cận ban đầu:** `run_live_option_b.py` ban đầu mới dừng ở Stage 5 (`S3 Quiz 8`), và hàm `generate_quiz()` của nhánh hiện hành luôn gọi `build_deterministic_questions()`.
- **Vấn đề quan sát được & Bằng chứng:** Cần thực thi thêm `8` chủ đề `state2_minilm_frozen` Quiz (thuần LLM, không có deterministic solver), `2` probes (`QZ_08`, `QZ_03_RAW_VALIDATION`), và `2` kịch bản Roadmap (`RM_02`, `RM_03`), trong khi bị **CẤM sửa mã production `backend/`**.
- **Nguyên nhân gốc đã xác nhận:** Trong kiến trúc State 3 (`backend/app/generation/quiz_generator.py`), `build_deterministic_questions` không có cờ cấu hình bật/tắt trong `settings`.
- **Các phương án thay thế đã cân nhắc:** (1) Thêm feature flag vào `backend/app/core/config.py` (VI PHẠM lệnh cấm sửa production backend); (2) Tạo Git worktree riêng cho `fix/state-2-live-resolution` chạy process riêng; (3) Tham số hóa `invoke_state3_quiz(..., workspace_id, corpus_id, disable_deterministic=True)` ngay trong harness đánh giá `evaluation/state4/run_live_option_b.py` bằng context `try/finally` monkeypatch tạm `build_deterministic_questions` trả `[]` riêng cho nhánh `state2_minilm_frozen`.
- **Giải pháp thực tế đã triển khai:** Chọn phương án (3) kết hợp nối đầy đủ Stage 5B (S2 Quiz trên MiniLM index `eval_dsa_chunks_v1` / `eval-recursive-512-v1` + `disable_deterministic=True`), Stage 5C (`QZ_08`, `QZ_03_RAW_VALIDATION`), và Stage 6 (`RM_02`, `RM_03` gọi `inventory_for_roadmap` + `generate_roadmap`), giữ `time.sleep(22.0)` cho mọi chặng.
- **Lý do lựa chọn:** Giữ 100% production `backend/` bất biến, đảm bảo `state2_minilm_frozen` chạy đúng bản chất thuần LLM (`det=0/0` trên 8/8 chủ đề) trên đúng chỉ mục MiniLM (`6,366` chunks Recursive), và đảm bảo chạy nối tiếp tự động trong một runner duy nhất có chung sổ ngân sách.
- **Bằng chứng Trước / Sau:** `23/23` offline tests PASS; Day 4 hoàn tất `100%` Task 5 (`8/8` S3 + `8/8` S2 `det=0/0` + `2/2` probes); Day 5 hoàn tất `2/2` Roadmap.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/run_live_option_b.py` (`495c8257`).
- **Trạng thái xử lý:** **`IMPLEMENTED WORKAROUND`** *(harness-level monkeypatch trong `evaluation/state4/`, giữ `backend/` bất biến)*.
- **Hạn chế còn sót lại:** Do dùng cùng runtime prompt/checker của State 3 (chỉ tắt deterministic solver và dùng chỉ mục MiniLM), sự khác biệt A/B đo chính xác tác động kết hợp của **E5-small + Deterministic Solvers** trong cùng bộ khung kiểm chứng (điều này thậm chí tăng tính kiểm soát biến số, nhưng khác nhẹ với mã checker State 2 cũ ở một số nhánh phụ).
- **Bài học rút ra:** Các thành phần tối ưu thực nghiệm (như deterministic solver) cần luôn có feature flag cấu hình sạch trong production để phục vụ ablation A/B.

---

### `S4-ISS-13` — Lỗi `provider` nhất thời & `timeout` trong Day 4 Quiz A/B làm nhiễu con số giảm token thô `+6.63%`
- **Ngày / Giai đoạn:** `2026-12-09` — Day 4 Live Execution (`commit 495c8257`).
- **Cách tiếp cận ban đầu:** So sánh tổng token 8 chủ đề trực tiếp giữa S3 và S2 để đánh giá mục tiêu nghiên cứu `R4-01` (`≥ 30%` giảm token).
- **Vấn đề quan sát được & Bằng chứng:** Trên `state3_e5_frozen`, `QZ_S4_07_Hash_Table` dừng sớm ở `2/5` (`6,721` tok, `4` calls, `err=provider`) và `QZ_S4_08_Stack_and_Queue` dừng ngay `0/5` (`0` tok, `0` calls, `err=provider`); trên `state2_minilm_frozen`, `QZ_S4_04_Merge_Sort` dừng ở `1/5` (`14,820` tok, `err=timeout`). Nếu chỉ lấy tổng thô 8 chủ đề (`111,326` vs `119,237`), mức giảm `+6.63%` bị **thổi phồng giả tạo** do 2 chủ đề S3 chết sớm!
- **Nguyên nhân gốc đã xác nhận:** Lỗi nhất thời tầng provider Groq (`reason=provider`) trong chuỗi gọi Quiz đa bước (`6–9` inner calls) và độ trễ vượt deadline `QUIZ_REQUEST_TIMEOUT` ở S2 `Merge Sort`.
- **Các phương án thay thế đã cân nhắc:** (1) Chạy lại 2 chủ đề S3 lỗi để làm đẹp bảng (BỊ CẤM bởi quy tắc không rerun để cải thiện điểm số); (2) Báo cáo song song **cả tổng thô 8 chủ đề** (`+6.63%` kèm cảnh báo nhiễu) **và đối chiếu sạch 6 chủ đề không lỗi `provider`** (`104,605` tok / `20` câu S3 vs `95,913` tok / `16` câu S2 → tổng token **`-9.06%`** [S3 tốn hơn], nhưng token/câu xác minh giảm **`+12.75%`**).
- **Giải pháp thực tế đã triển khai:** Giữ nguyên dữ liệu sống thực đo, phân tách rõ 2 lát cắt (8 chủ đề thô vs 6 chủ đề sạch) trong `STATE_4_ACCEPTANCE_MATRIX.md`, `STATE_4_FINAL_REPORT.md` và `STATE_4_TO_STATE_6_7_HANDOVER.md`, xác nhận chắc chắn **`R4-01 NOT MET (< 30%)`** ở mọi lát cắt.
- **Lý do lựa chọn:** Bảo vệ tuyệt đối tính liêm chính khoa học, không che giấu nhiễu thống kê và không tiêu tốn thêm ngân sách sai nguyên tắc.
- **Bằng chứng Trước / Sau:** Cả hai lát cắt đều khẳng định `R4-01 NOT MET` và `G4-12/G4-13 FAIL`; lỗi resilience được đưa vào backlog State 6 `P1-02`.
- **Tệp ảnh hưởng & Commit:** `docs/reports/STATE_4_ACCEPTANCE_MATRIX.md`, `docs/reports/STATE_4_FINAL_REPORT.md` (`495c8257`).
- **Trạng thái xử lý:** **`PARTIALLY RESOLVED`** *(đã minh bạch hóa về mặt phân tích thống kê)* / **`PROPOSED FOR STATE 6/7`** *(cho cơ chế resilience & pacing thích ứng)*.
- **Hạn chế còn sót lại:** Hai chủ đề `Hash Table` và `Stack and Queue` trên S3 không hoàn thành đầy đủ vòng sinh 3 pass do lỗi provider.
- **Bài học rút ra:** Phải luôn kiểm tra phân tầng theo trạng thái hoàn tất khi so sánh tổng chi phí token, vì lỗi dừng sớm có thể tạo ra "tiết kiệm ảo".

---

### `S4-ISS-14` — Thiếu hụt độ phủ sổ QA (`119 → 166` đơn vị) và nút thắt tốc độ Human QA toàn phần
- **Ngày / Giai đoạn:** `2026-12-08` → `2026-12-09` — Hợp nhất QA offline (`d8270648`, `522ffc2d`).
- **Cách tiếp cận ban đầu:** Kỳ vọng Project Owner chấm trực tiếp từng ca cho toàn bộ >200 đơn vị QA; bản hợp nhất `STATE4_CONSOLIDATED_QA.jsonl` đầu tiên ghi nhận `119` bản ghi.
- **Vấn đề quan sát được & Bằng chứng:** (1) Bản `119` bản ghi vô tình chỉ đưa `35` ca Chat State 3 ghép cặp thay vì đủ `82` ca Chat State 3 (thiếu `47` bản ghi); (2) Với hơn `200` đơn vị (Chat + Quiz + Concepts + Retrieval + Roadmap) trước hạn chót MVP, việc chấm tay từng câu đơn lẻ gây nghẽn tiến độ.
- **Nguyên nhân gốc đã xác nhận:** Lỗi lọc tập ghép cặp trong script hợp nhất ban đầu (`consolidate_final_offline_qa.py`) và khối lượng rà soát thủ công quá lớn cho một người.
- **Các phương án thay thế đã cân nhắc:** (1) Đánh dấu toàn bộ kết quả AI-assisted thành xác nhận con người (BỊ CẤM tuyệt đối); (2) Project Owner cấp phép rõ ràng quy trình **batch AI-assisted QA (`ai_assisted_authorized`)** cho các đợt sau, đồng thời **tách biệt cứng nhãn provenance** với `human_direct_confirmed` (`34` đơn vị), và bổ sung đủ `47` ca Chat State 3 bị thiếu (`119 → 166`, rồi `166 → 199` sau 33 câu Quiz Day 4).
- **Giải pháp thực tế đã triển khai:** Sửa độ phủ lên đủ `166` đơn vị (`82` S3 Chat + `35` S2 Chat + `15` Quiz Day 3 + `5` Negative Controls + `16` Concepts + `4` Retrieval + `9` HTTP), rồi import thêm `33` câu Quiz Day 4 (`import_day4_quiz_semantic_qa.py`) lên **`199` đơn vị khóa duy nhất** (`34` human, `148` AI-assisted, `17` pending).
- **Lý do lựa chọn:** Đảm bảo 100% độ phủ kiểm toán trên mọi đơn vị đã chạy trong khi vẫn giữ trung thực tuyệt đối nguồn gốc phán quyết.
- **Bằng chứng Trước / Sau:** Trước: `119` dòng (thiếu 47 ca Chat S3). Sau: `199` khóa duy nhất (`0` trùng lặp) + `2` Roadmap companion = **`201` đơn vị QA** (`34` human_direct_confirmed, `150` ai_assisted_authorized, `17` pending).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/consolidate_final_offline_qa.py`, `evaluation/state4/import_day4_quiz_semantic_qa.py` (`d8270648`, `522ffc2d`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Tỷ trọng `human_direct_confirmed` là `34/201` (`16.9%`), chủ yếu tập trung ở `HO20` (`20/20`), `Q001–Q005` (`5`) và `HTTP` (`9/9`); phần còn lại là `ai_assisted_authorized` (`150/201`).
- **Bài học rút ra:** Luôn kiểm tra tự động tổng số khóa duy nhất theo từng nhánh & từng tập con ngay trong script hợp nhất QA.

---

### `S4-ISS-15` — 04 cặp chấm truy xuất mù đôi (`Q025` #30/#33, `Q037` #38/#43) thiếu ngữ cảnh tiêu đề thuật toán
- **Ngày / Giai đoạn:** `2026-12-06` → `2026-12-08` — Retrieval Validation & Contextual Adjudication (`adjudicate_final_offline_qa.py`).
- **Cách tiếp cận ban đầu:** Chấm mù từng chunk đứng độc lập không có chunk liền trước (`PREV`) và liền sau (`NEXT`).
- **Vấn đề quan sát được & Bằng chứng:** `Q025` (blind_order `30`, `33`) là đoạn mã/bước sắp xếp bị cắt khỏi tiêu đề thuật toán nên không rõ là Bubble Sort hay Insertion Sort; `Q037` (blind_order `38`, `43`) là đoạn dẫn nhập độ phức tạp không rõ phạm vi Convex Hull Trick → cả 4 cặp được giữ `PENDING`.
- **Nguyên nhân gốc đã xác nhận:** Chunking `recursive_512_100` cắt đoạn giữa phần thuật toán khiến một số chunk đứng rời mất ngữ cảnh tiêu đề mục cha.
- **Các phương án thay thế đã cân nhắc:** (1) Quy ước `PENDING = 0` không công bố (BỊ CẤM); (2) Trích xuất chính xác `PREV / TARGET / NEXT` từ kho chunk và trang gốc (`STATE4_LAST_PENDING_EVIDENCE.md`), thẩm định ngữ cảnh thành đề xuất riêng (`Q025` #30/#33 → Grade `0` vì thuộc Insertion Sort; `Q037` #38/#43 → Grade `1`), **bảo toàn nguyên vẹn 4 dòng mù gốc `PENDING`** và lưu phán quyết ngữ cảnh ở tệp tách biệt.
- **Giải pháp thực tế đã triển khai:** Xuất `STATE4_LAST_PENDING_EVIDENCE.md` và lưu 4 đề xuất ngữ cảnh tại `.local-qa/state4/STATE4_CONTEXTUAL_RETRIEVAL_ADJUDICATIONS.json`; báo cáo `Q40 nDCG@5` kèm biên nhạy cảm `[0.7062, 0.7129]`.
- **Lý do lựa chọn:** Không làm nhiễm tập phán quyết mù đôi gốc, không ép điểm số vào trường enum `PASS`/`FAIL`, nhưng vẫn cung cấp đủ bằng chứng xác định bản chất 4 chunk.
- **Bằng chứng Trước / Sau:** Dù tính biên dưới hay biên trên nhạy cảm, `Q40 nDCG@5` (`0.7062..0.7129`) vẫn vượt ngưỡng `0.70` (`G4-04 PASS`).
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/adjudicate_final_offline_qa.py`, `.local-qa/state4/STATE4_CONTEXTUAL_RETRIEVAL_ADJUDICATIONS.json` (`495c8257`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`** *(cho cơ chế tách bạch & phân tích độ nhạy)* / **`PARTIALLY RESOLVED`** *(4 dòng mù gốc vẫn giữ `PENDING`)*.
- **Hạn chế còn sót lại:** Cho thấy một điểm yếu thực sự của chunking không nhúng tiêu đề mục cha (contextual header prefixing) — bài học trực tiếp cho tối ưu chunking tương lai.
- **Bài học rút ra:** Phán quyết bổ sung dùng ngữ cảnh mở rộng (`PREV/NEXT`) phải luôn lưu tách rời khỏi tập chấm mù gốc.

---

### `S4-ISS-16` — Schema QA đóng băng 6 chiều không hỗ trợ giá trị `evaluation_dimension = "roadmap"`
- **Ngày / Giai đoạn:** `2026-12-10` — Final Roadmap QA Import (`commit bac9d37d`).
- **Cách tiếp cận ban đầu:** Dự định append trực tiếp 2 bản ghi Roadmap (`RM_02`, `RM_03`) vào `STATE4_CONSOLIDATED_QA.jsonl` (`199 → 201`).
- **Vấn đề quan sát được & Bằng chứng:** Kiểm tra schema đóng băng trong `evaluation/state4/export_supplementary_qa_package.py` (dòng 357) xác nhận `evaluation_dimension` chỉ định nghĩa 6 giá trị hợp lệ: `chat | quiz | negative_control | concept_inventory | retrieval_judgment | http_edge` — không có `"roadmap"`.
- **Nguyên nhân gốc đã xác nhận:** Schema QA bổ sung được đóng băng vào Day 3 trước khi có dữ liệu live Roadmap (Day 5).
- **Các phương án thay thế đã cân nhắc:** (1) Ép ghi `"roadmap"` vào `STATE4_CONSOLIDATED_QA.jsonl` (gây vi phạm schema đóng băng); (2) Mở rộng tùy tiện schema đóng băng; (3) **Giữ `STATE4_CONSOLIDATED_QA.jsonl` hợp lệ 100% ở `199` bản ghi** và lưu 2 phán quyết Roadmap (kèm đầy đủ bảng 5 chiều định tính & KU1–KU4) trong tệp đồng hành `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`, báo cáo song song cả hai lớp số lượng (`199 + 2 = 201`).
- **Giải pháp thực tế đã triển khai:** Xây `evaluation/state4/import_final_roadmap_qa.py` kiểm định chặt 6 giá trị enum cho `199` dòng cũ, tạo `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json` (`2` đơn vị), và đối chiếu tổng hợp `201` (`34` human + `150` AI + `17` pending).
- **Lý do lựa chọn:** Tuân thủ đúng chỉ thị không ép bản ghi sai schema, đồng thời lưu được cấu trúc 5 chiều rubric và KU1–KU4 phong phú của Roadmap.
- **Bằng chứng Trước / Sau:** `0` bản ghi vi phạm enum trong `STATE4_CONSOLIDATED_QA.jsonl`; khớp tuyệt đối `199 + 2 = 201` trong `STATE4_FINAL_BUDGET_RECONCILIATION.json` và mọi báo cáo cuối.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/import_final_roadmap_qa.py`, `.local-qa/state4/STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json` (`bac9d37d`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`**.
- **Hạn chế còn sót lại:** Công cụ tiêu thụ dữ liệu QA sau này cần đọc cả 2 tệp (sổ chính `199` + tệp đồng hành Roadmap `2`) để có đủ `201` đơn vị.
- **Bài học rút ra:** Định nghĩa schema từ sớm cần bao quát toàn bộ danh mục thực nghiệm đã chốt trong manifest (kể cả Legacy Roadmap).

---

### `S4-ISS-17` — Thiếu lưu trữ gốc các trace xác minh (`deterministic_problem_spec`, solver trace, `llm_verification_result`, Roadmap rejected logs)
- **Ngày / Giai đoạn:** Xuyên suốt Day 1–Day 5 (Quiz & Roadmap).
- **Cách tiếp cận ban đầu:** `evidence_schema.py` thiết kế sẵn các trường `deterministic_problem_spec`, `llm_verification_result` để lưu toàn bộ quá trình kiểm chứng nội bộ.
- **Vấn đề quan sát được & Bằng chứng:** Khi chạy trên backend State 3 đóng băng (`quiz_generator.py`, `quiz_solvers.py`, `revision_generator.py`, `telemetry.py`), backend chỉ cập nhật bộ đếm tổng (`StudyMetrics.deterministic_verified`, `content_retries`, `provider_calls`, `token_usage`) và in log console (`study_output stage=quiz.checker / roadmap.review ...`), **không trả về hay lưu chi tiết problem spec, trace giải từng bước, phán quyết checker từng slot hay ứng viên Roadmap bị loại**.
- **Nguyên nhân gốc đã xác nhận:** Thiết kế telemetry ở State 2–3 hướng tới metrics tổng hợp thay vì structured audit trail, trong khi State 4 bị cấm sửa mã production backend.
- **Các phương án thay thế đã cân nhắc:** (1) Tái dựng hậu kiểm (reconstruct) trace từ câu hỏi đầu ra rồi ghi như bằng chứng gốc (BỊ CẤM tuyệt đối vì là hành vi ngụy tạo bằng chứng); (2) Ghi nhãn tường minh **`NOT_PERSISTED`** ở mọi trường thiếu, giữ nguyên `G4-01` ở trạng thái **`PARTIAL / PASS WITH OBSERVABILITY CAVEAT`**, và chuyển thành hạng mục **`P1-03`** trong handover State 6/7.
- **Giải pháp thực tế đã triển khai:** Mọi gói QA (`STATE4_SUPPLEMENTARY_QA_PACKAGE.md`, `STATE4_DAY4_QUIZ_SEMANTIC_QA_PACKAGE.md`, `STATE4_FINAL_ROADMAP_QA_PACKAGE.md`) và toàn bộ 48 bản ghi Quiz + 2 bản ghi Roadmap đều gắn nhãn `NOT_PERSISTED` minh bạch.
- **Lý do lựa chọn:** Bảo vệ tuyệt đối tính trung thực bằng chứng; không đánh tráo kiểm tra ngữ nghĩa hậu kiểm thành bằng chứng thực thi solver lịch sử.
- **Bằng chứng Trước / Sau:** `0` trace bị ngụy tạo; `100%` bằng chứng thực sự tồn tại (`63/63` chunk Quiz Day 4 + `31/31` chunk Roadmap Day 5) được truy xuất toàn văn trực tiếp từ kho Qdrant đóng băng ở chế độ chỉ đọc.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/export_supplementary_qa_package.py`, `evaluation/state4/build_day5_roadmap_qa_and_closure.py`, `docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md` (`d8270648`, `1f272ea1`, `b37e13c5`).
- **Trạng thái xử lý:** **`UNRESOLVED`** *(trong phạm vi State 4 đóng băng)* / **`PROPOSED FOR STATE 6/7`** (`P1-03`).
- **Hạn chế còn sót lại:** Không thể kiểm toán tự động từng bước thực thi của solver deterministic hay thống kê nguyên nhân loại ứng viên ở cấp từng slot trên dữ liệu State 4.
- **Bài học rút ra:** Khả năng kiểm toán (observability) phải là một yêu cầu kiến trúc hạng nhất ngay từ giai đoạn phát triển backend, không thể vá hoàn toàn từ bên ngoài bằng harness đánh giá.

---

### `S4-ISS-18` — Lỗi chất lượng nguồn tài liệu corpus (`RM_03.T21`, `Q029`, `HO4-06`, `HO4-20`) & Thất bại ngữ nghĩa của Legacy Roadmap bất chấp DAG hợp lệ
- **Ngày / Giai đoạn:** `2026-12-06` (Dataset Audit) & `2026-12-10` (Day 5 Roadmap Live & QA Import).
- **Cách tiếp cận ban đầu:** Giả định mọi lỗi học thuật của hệ thống đều do truy xuất hoặc ảo giác LLM, và cấu trúc DAG hợp lệ + HTTP 200 là tín hiệu tốt của Roadmap.
- **Vấn đề quan sát được & Bằng chứng:**
  - Trên `RM_02` và `RM_03`, dù đạt `HTTP 2/2`, `DAG cấu trúc hợp lệ 2/2`, `31/31` citations phân giải toàn văn, cả hai đều **`FAIL` toàn diện cả 5 chiều rubric ngữ nghĩa**: bỏ sót chủ đề bắt buộc (`AVL` ở `RM_02`, `BFS` ở `RM_03`), đảo ngược trình tự sư phạm (`RM_02 T10` weighted-tree nâng cao đặt trước `T2` Tree Fundamentals), lạc đề (`T8–T11`, `T12–T13`), trùng lặp (`T1`/`T4`, `T5`/`T9`), và lọt boilerplate (`Studeersnel`, tiêu đề tác giả/khoa) vào `uncovered_topics`.
  - Đặc biệt, ở **`RM_03.T21`** (không phân biệt được FIFO Queue, Stack và Priority Queue), đối chiếu toàn văn chunk nguồn xác nhận **chính tài liệu huấn luyện trong corpus chứa phát biểu gây hiểu nhầm** (tương tự lỗi `O/Ω/Θ` ở `Q029`, `log(0)` ở `HO4-06`, Splay Tree ở `HO4-20`).
- **Nguyên nhân gốc đã xác nhận:** (1) Pipeline tạo Roadmap chưa có ràng buộc phủ mục tiêu người dùng, chưa kiểm tra tầng độ khó sư phạm và chưa lọc boilerplate; (2) Kho 54 tài liệu nguồn chưa qua kiểm duyệt chất lượng học thuật (corpus hygiene).
- **Các phương án thay thế đã cân nhắc:** (1) Đổ lỗi toàn bộ cho ảo giác LLM hoặc xóa âm thầm tài liệu lỗi trong khi đánh giá (BỊ TỪ CHỐI); (2) Ghi nhận minh bạch thành **lỗi chất lượng corpus (`corpus_quality_defect`)** tách riêng với lỗi LLM, không đồng nhất DAG cấu trúc với chất lượng sư phạm, và đưa trọn vẹn 6 hạng mục cải tiến Roadmap + corpus hygiene vào **`P0-05`** cho State 6/7.
- **Giải pháp thực tế đã triển khai:** Lưu đầy đủ flag `corpus_quality_defect_flags` trong `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json` và biên soạn đầy đủ backlog `P0-05` trong `STATE_4_TO_STATE_6_7_HANDOVER.md`.
- **Lý do lựa chọn:** Giúp đội kỹ thuật State 6 sửa đúng gốc (lọc/kiểm duyệt corpus song song với sửa thuật toán planner) thay vì chỉ chỉnh prompt một cách vô ích.
- **Bằng chứng Trước / Sau:** Trước: có nguy cơ đánh giá nhầm `RM_02/RM_03` là ổn vì `HTTP 200`, `13` items, `100%` DAG hợp lệ. Sau: phát hiện chính xác `0/2` đạt ngữ nghĩa và xác lập bằng chứng lỗi nguồn `RM_03.T21`.
- **Tệp ảnh hưởng & Commit:** `evaluation/state4/import_final_roadmap_qa.py`, `docs/reports/STATE_4_FINAL_REPORT.md`, `docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md` (`bac9d37d`, `b37e13c5`).
- **Trạng thái xử lý:** **`IMPLEMENTED AND VERIFIED`** *(cho ghi nhận kiểm toán & phân loại gốc)* / **`PROPOSED FOR STATE 6/7`** *(cho khắc phục hệ thống & corpus hygiene `P0-05`)*.
- **Hạn chế còn sót lại:** Kho 54 tài liệu gốc vẫn còn các đoạn slide/PDF chất lượng thấp cho tới khi được xử lý ở State 6.
- **Bài học rút ra:** Một hệ thống RAG trung thành (grounded) vào một tài liệu sai sẽ sinh ra câu trả lời có nguồn trích dẫn hợp lệ nhưng sai học thuật — **corpus hygiene quan trọng ngang bằng mô hình và retriever**.

---

## 5. Tổng hợp Các Cách tiếp cận Ban đầu bị Từ chối / Thay thế / Điều chỉnh

| Cách tiếp cận ban đầu | Quyết định | Giải pháp thay thế thực tế | Lý do chính |
|---|---|---|---|
| Ma trận Full Naive 100% cả 2 nhánh (`~409` calls / `~704k` tok) | **Bị từ chối** | **Option B** (`35` S2 Paired + `12` RAGChecker + `16` Quiz A/B + `2` probes + `2` S3 Roadmap) | Vượt trần `320` calls & `610k` tác nghiệp |
| Khóa cứng toàn cục `HumanValidationGateError` cho tới khi đạt 100% | **Được điều chỉnh** | `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` (loại trừ tường minh `5` negative controls `PENDING`, `0` tok) | Chạy được `158/158` ca hợp lệ mà không gian lận `G4-02`/`G4-11` |
| Gói chấm retrieval `717` dòng Top-5 cắt ngắn | **Bị thay thế** | Gói mù đôi toàn văn **`2,219` cặp** phủ Top-15 + packed + known evidence | Loại bỏ bias cắt ngắn và đủ độ phủ cho `CER@15`/`Packed` |
| Đánh giá Study Topics trên `65 + 17` ứng viên cũ | **Bị thay thế** | Kiểm kê độc lập **`102` khái niệm** kèm khoảng bất định provisional | Tránh thiên lệch chọn mẫu và mâu thuẫn số hit |
| Trần ngày UTC cố định `80,000` tokens | **Được điều chỉnh (có phê duyệt)** | Nâng theo bậc `80k → 150k → 200k` giữ nguyên trần tổng `650k` & `1` worker | Hoàn tất live trong 5 ngày trước hạn MVP `17/12` |
| Phân bổ `task4 = 320k / task5 = 250k`, Quiz reservation `18k` | **Được điều chỉnh (Option A)** | Chuyển `65k` từ `task4` sang `task5` (`255k / 315k`), nâng Quiz reservation `19k` | Phản ánh chi phí Quiz thực đo (`~16.8k–18.4k`/bộ) |
| Chấm Human QA 100% thủ công từng câu | **Được điều chỉnh (có ủy quyền)** | Kết hợp **`34` `human_direct_confirmed`** + **`150` `ai_assisted_authorized`** tách biệt hoàn toàn | Đủ độ phủ `201` đơn vị mà không đánh tráo provenance |
| Sửa `backend/` để tắt deterministic solver cho S2 Quiz | **Bị từ chối** | Monkeypatch có kiểm soát `try/finally` trong harness `run_live_option_b.py` | Tuân thủ tuyệt đối lệnh cấm sửa production backend |
| Ép ghi `"roadmap"` vào `STATE4_CONSOLIDATED_QA.jsonl` | **Bị từ chối** | Giữ `199` dòng chuẩn schema + tệp đồng hành `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json` (`+2`) | Không phá vỡ enum 6 chiều đóng băng |
| Tái dựng historical solver traces bị thiếu | **Bị từ chối tuyệt đối** | Gắn nhãn **`NOT_PERSISTED`** & đưa vào backlog State 6 `P1-03` | Bảo vệ tính trung thực khoa học |

---

## 6. Tác động của Các Thay đổi Phương pháp luận lên Chất lượng Nghiên cứu

1. **Tính tái lập (Reproducibility):** **Tăng mạnh.** Mọi bộ dữ liệu (`v3/v2`), manifest (`option_b_manifest.json`, `dataset_manifest_v4.json`), seed xáo trộn mù đôi (`20261206`), sổ ngân sách nguyên tử, và `12` bản backup SHA-256 đều khóa chặt, cho phép tái kiểm tra `100%` các con số offline với `0` Groq tokens. Điểm trừ duy nhất đã công bố là `NOT_PERSISTED` historical traces ở backend đóng băng.
2. **Tính công bằng (Fairness):** **Được bảo vệ chặt chẽ.** Việc cô lập chỉ mục MiniLM (`6,366` Recursive chunks) với E5 (`6,366` Recursive chunks), tắt deterministic solver trên nhánh S2 Quiz, giữ cùng mẫu 35 ca ghép cặp cho S2 vs S3 Chat, và chấm mù đôi `2,219` cặp đã loại bỏ phần lớn thiên lệch kế thừa từ State 1–3. Việc công bố song song lát cắt 6 chủ đề sạch (`-9.06%`) bên cạnh 8 chủ đề thô (`+6.63%`) ngăn ngừa kết luận bất công do lỗi provider.
3. **Diễn giải thống kê (Statistical Interpretation):** **Thận trọng và có khoảng bất định rõ ràng.** Không còn điểm số đơn lẻ giả tạo: `Q40 nDCG@5` có khoảng nhạy cảm `[0.7062, 0.7129]` và `95%` bootstrap CI; `Study Topics` có biên trên/dưới rõ ràng (`Recall [61.96%, 72.62%]`); mẫu `RAGChecker n=12` công bố rõ thiên hướng chọn ca khó; `Quiz` giữ nguyên mẫu số kế hoạch `40` câu/nhánh thay vì chỉ chia cho `22` câu accepted.
4. **Giá trị nghiên cứu (Research Validity):** **Đạt chuẩn nghiên cứu thực nghiệm trung thực.** State 4 đã chứng minh thành công cả hai mặt: (a) E5-small + Recursive 512–100 **thực sự cải thiện mạnh truy xuất nền** (`0%` truncation vs `43.2%`, `CER@15 +12.5%`, `Packed CER +15.0%` trên Q40); nhưng (b) **cải thiện truy xuất không tự động chuyển hóa thành chất lượng đầu cuối đạt chuẩn sản xuất** (`Chat HO20 = 40%`, `Quiz Joint PASS = 13/40`, `Roadmap = 0/2`, `R4-01 NOT MET`), chỉ đích danh nút thắt thực sự nằm ở **Context Packing, Prompt/Generation, Verifier & Corpus Hygiene**.

---

## 7. Đối soát Sai lệch Số liệu, Ngày Báo cáo Cũ & Ba Lớp Đếm Lượt gọi (Không Sửa Đè Lịch sử)

| Hạng mục sai lệch / cần đối soát | Giá trị trong tài liệu cũ / lớp khác | Giá trị chuẩn cuối cùng (`2026-12-10`) | Giải thích kỹ thuật minh bạch |
|---|---|---|---|
| **3 lớp đếm lượt gọi & ước tính ban đầu** | Ước tính Option B: **`~298` calls**; Sổ ngân sách: **`167 / 320` ledger calls**; Completed cases: **`158`** | **`158`** completed case IDs \| **`167`** ledger committed calls \| **`292`** actual inner Groq HTTP requests | `167 - 158 = 9` là đúng `9` sự kiện lỗi/retry Day 1 (`Q002` +4, `BST` +1, `Q001` +1, `Q003` +1, `Q004` +1, `ROB_TYPO_01` +1). Mỗi Quiz run (`4–9` inner calls) và Roadmap run (`12` inner calls) chỉ tính **`1` ledger call**, nên tổng HTTP request thực tế tới Groq là **`292`** (khớp cực sát với ước tính Option B ban đầu `~298` calls, chênh chỉ `-2.0%`!). |
| **Tổng đơn vị QA (`119` vs `166` vs `199` vs `201`)** | Day 3 sơ bộ: `119` → Sau bổ sung 47 S3 Chat: `166` → Sau Day 4 Quiz: `199` | **`199`** trong `STATE4_CONSOLIDATED_QA.jsonl` + **`2`** trong `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json` = **`201`** tổng | Phản ánh tiến trình bổ sung hợp lệ và tuân thủ schema 6 chiều đóng băng (`34` human + `150` AI-assisted + `17` pending; cộng `4` contextual retrieval tách riêng). |
| **`docs/reports/STATE_4_ARTIFACT_MANIFEST.md`** | Ghi ngày `2026-12-06`, sổ `63,171` tok / `27` calls, `15+4+3=22` tests, `FINAL_HUMAN_QA` `363` dòng | Sổ cuối `564,574` tok / `167` calls; **`23/23` tests PASS**; `FINAL_HUMAN_QA` `418 KB` | Tài liệu này là bản chụp lịch sử **Milestone 1 / Day 1** (không sửa đè); số liệu chuẩn cuối cùng nằm tại `STATE_4_FINAL_REPORT.md`, `STATE_4_ACCEPTANCE_MATRIX.md` và `STATE4_FINAL_BUDGET_RECONCILIATION.json`. |
| **`docs/reports/STATE_4_DATASET_VALIDATION.md` vs `STATE_4_ARTIFACT_MANIFEST.md`** | `DATASET_VALIDATION.md` ghi SHA-256 `benchmark_40_v3` là `288a57008af4ad73` & `heldout_20_v2` là `b7b5e6ffa0805a8c` (trước vá B1–B10) | Sau vá B1–B10 (`ae5d1e4b`): `benchmark_40_v3` = `a6275462cf98b78c`, `heldout_20_v2` = `25b62bd7d0670685` | Bản `DATASET_VALIDATION.md` là bản chụp trước commit vá `B1–B10` (`ae5d1e4b`); checksum hiệu lực đóng băng là bản ghi trong `dataset_manifest_v4.json`. |
| **`docs/reports/STATE_4_ACCEPTANCE_MATRIX.md` tiêu đề cột bảng 1** | Dòng 14 vẫn giữ chữ `Kết quả thực đo hiện tại (2026-12-06)` | Dữ liệu trong các ô đã cập nhật đầy đủ đến ngày đóng **`2026-12-10`** | Sót chuỗi ngày ở tiêu đề cột cũ trong quá trình cập nhật gia tăng; toàn bộ số liệu trong bảng là số liệu cuối cùng `2026-12-10`. |
| **`docs/reports/STATE_4_HANDOVER.md`** | Ghi `ON HOLD — CHƯA KHỞI ĐỘNG` (`2026-12-06`) | State 4 đã **`CLOSED WITH KNOWN LIMITATIONS`** (`2026-12-10`) | Là tài liệu lịch sử trước khi State 4 khởi động; tài liệu bàn giao hiệu lực mới nhất là `docs/reports/STATE_4_TO_STATE_6_7_HANDOVER.md`. |
| **Tổng hợp số học Ngân sách ngày UTC** | Từng ngày: `67,400` + `77,807` + `191,144` + `190,043` + `38,180` | **`564,574`** (khớp tuyệt đối với `task4 243,965 + task5 282,519 + task6_roadmap 38,090`) | `0` sai số cộng dồn; `45,426` khả dụng + `40,000` reserve khóa = `85,426` tổng còn lại (`564,574 + 85,426 = 650,000`). |

---

## 8. Các Vấn đề Chưa giải quyết & Bài học Kinh nghiệm Cốt lõi

### 8.1. Các vấn đề chưa giải quyết (bảo lưu trung thực khi đóng State 4)
1. **Chất lượng hệ thống chưa đạt phát hành (`QUALITY NO-GO`):** `7` cổng bắt buộc `FAIL` (`G4-06` Q40, `G4-07`, `G4-09`, `G4-10`, `G4-12`, `G4-13`, `G4-15`), `Legacy Roadmap` `0/2` semantic `FAIL`, `R4-01` `NOT MET`.
2. **Bằng chứng còn `PENDING`:** `5` negative controls (`ROB_UNANS_01..04`, `NEG-HO10`) khiến `G4-02` & `G4-11` `PENDING`; `12` đơn vị Concept Inventory `PENDING` (`G4-14` provisional); `4` dòng mù retrieval gốc `PENDING`.
3. **Thiếu hụt quan sát & vệ sinh dữ liệu:** `NOT_PERSISTED` historical traces ở Quiz/Roadmap (`P1-03`) và lỗi chất lượng nguồn tài liệu corpus (`RM_03.T21`, `Q029`, `HO4-06`, `HO4-20`).

### 8.2. Bài học Kinh nghiệm cho State 6, State 7 và Các Dự án RAG Tương lai
1. **Tối ưu truy xuất chỉ là điều kiện cần, không phải điều kiện đủ:** Nâng `CER@15` lên `77.5%–80.0%` vẫn tạo ra Chat đúng `40%` và Roadmap `0/2` nếu **Context Packing**, **Prompt/Abstention**, **Verifier** và **Corpus Hygiene** còn yếu.
2. **Kiểm định cấu trúc (`HTTP 200`, `DAG hợp lệ`, `4 đáp án`) tuyệt đối không thay thế Semantic QA:** `48/48` câu Quiz và `2/2` Roadmap đều vượt qua kiểm định cấu trúc tự động nhưng lần lượt chỉ đạt `54.17%` Joint PASS và `0/2` ngữ nghĩa.
3. **Thiết kế đánh giá phải đi kèm kế toán ngân sách 2 lớp & checkpoint nguyên tử:** Sổ ngân sách nguyên tử, đặt chỗ bảo thủ, `12` bản backup SHA-256 và quy tắc cấm rerun cảm tính đã giúp State 4 hoàn tất `100%` `158/158` ca live trong `564,574 / 650,000` tokens mà không hề chạm tới `40,000` quỹ dự phòng.
4. **Tính minh bạch nguồn gốc (Provenance) và trung thực bằng chứng là nền tảng tin cậy:** Phân biệt rạch ròi `human_direct_confirmed` vs `ai_assisted_authorized`, tách phán quyết ngữ cảnh khỏi tập mù gốc, ghi nhãn `NOT_PERSISTED` thay vì tái dựng, và công bố đầy đủ sai lệch lịch sử giúp bản bàn giao sang State 6 & State 7 hoàn toàn có thể kiểm chứng và hành động trực tiếp.
