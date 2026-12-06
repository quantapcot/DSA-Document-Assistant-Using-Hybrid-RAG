# STATE 4 — DANH MỤC ARTIFACT ĐÃ KHỬ NHẠY CẢM (ARTIFACT MANIFEST — MILESTONE 1)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái bảo mật:** **Sanitized — An toàn cho repository công khai** *(không chứa API key, `.env`, thông tin cá nhân hay gói QA cục bộ)*.

---

## 1. Mã nguồn Hạ tầng Đánh giá & Bộ Dữ liệu Phiên bản (Tracked trên `feat/state-4-re-evaluation`)

| Tệp | Vai trò |
|---|---|
| `evaluation/state4/__init__.py` | Export API chuẩn hóa của hạ tầng State 4 |
| `evaluation/state4/citation_validator.py` | Bộ kiểm định Citation Validity 6 lớp theo tập nhãn thực tế & ánh xạ passage |
| `evaluation/state4/evidence_schema.py` | Schema lưu trữ bằng chứng đầy đủ (Chat, Quiz 4 phương án + deterministic trace, Study Topics, Roadmap, RAGChecker claims) & khử bí mật |
| `evaluation/state4/budget_ledger.py` | Sổ ngân sách State 4 độc lập (`650k` tok, `320` calls, `80k` UTC/ngày, khóa `40k` reserve, `1` worker, atomic & resume-safe) |
| `evaluation/state4/run_manifest.py` | Manifest tái lập, SHA-256 integrity check & chặn trộn chỉ mục MiniLM/E5 |
| `evaluation/state4/build_datasets.py` | Script tái tạo bộ dữ liệu phiên bản State 4 |
| `evaluation/state4/datasets/benchmark_40_v2.jsonl` | Bộ 40Q đã kiểm toán (gắn cờ `Q029` lỗi tài liệu nguồn; SHA-256 `77592da24ceeafd9`) |
| `evaluation/state4/datasets/heldout_20_v1.jsonl` | Bộ 20Q held-out độc lập mới từ 54 tài liệu gốc (SHA-256 `4c28b1e3e30efe53`) |
| `evaluation/state4/datasets/robustness_v2.jsonl` | Bộ 27 ca Robustness đã tách `ROB_PARA_01..03` (EN) và `S3_PARA_01..03` (VI) (SHA-256 `7ac6e78735433f10`) |
| `evaluation/state4/datasets/dataset_manifest_v4.json` | Manifest checksums & trạng thái `human_validated: false` |
| `evaluation/state4/run_task3_core_rag_offline.py` | Script chạy 8 cấu hình ablation Core RAG + chunking audit + Balanced Pool 60Q (`0` Groq tokens) |
| `evaluation/state4/run_task6_study_topics_offline.py` | Script kiểm toán exact `chunk_id` cho 65 Study Topics & 17 Missed Concepts (`0` Groq tokens) |
| `evaluation/state4/build_human_validation_packages.py` | Script sinh gói Human Validation cục bộ |
| `evaluation/state4/build_datasets_v3.py` | Script hiệu đính 12 điểm học thuật, gắn toàn văn Evidence-to-KU & sửa `S3_PARA_03` (`v3`/`v2`) |
| `evaluation/state4/datasets/benchmark_40_v3.jsonl` | Bộ 40Q hiệu đính v3 kèm toàn văn chunk, Evidence-to-KU đầy đủ (`111/111`, đã sửa B1–B4) (SHA-256 `a6275462cf98b78c`) |
| `evaluation/state4/datasets/heldout_20_v2.jsonl` | Bộ 20Q Held-out hiệu đính v2 kèm toàn văn chunk, ánh xạ KU tách bạch & cờ lỗi nguồn (đã sửa B5–B7) (SHA-256 `25b62bd7d0670685`) |
| `evaluation/state4/datasets/robustness_v3.jsonl` | Bộ 27 ca Robustness đầy đủ fixture distractor/injection & lịch sử multi-turn (SHA-256 `4d3a5822adc8b80c`) |
| `evaluation/state4/option_b_manifest.json` | Khóa cứng Phương án B (`35` ca S2 paired subset + `12` ca RAGChecker + biên dự phòng chi phí) |
| `evaluation/state4/live_eval_runner.py` | Runner đánh giá State 4 thực tế (khóa cổng Human Validation, lưu bằng chứng đầy đủ, resume-safe) |
| `evaluation/state4/build_blinded_retrieval_pool.py` | Script dựng gói chấm truy xuất mù đôi Top-15 + packed + known evidence (`2,219` đoạn toàn văn) |
| `evaluation/state4/run_task6_independent_inventory.py` | Script mở rộng danh mục khái niệm tham chiếu độc lập (`102` khái niệm toàn văn bằng chứng; đã sửa B8–B9) |
| `evaluation/state4/build_ai_review_packages.py` | Script dựng bảng đề xuất rà soát AI sơ bộ cho Ground Truth (`87` dòng), Concept Inventory (`102` dòng) & 10 shard chấm truy xuất mù đôi (`0` Groq tokens) |
| `evaluation/state4/merge_retrieval_ai_review.py` | Script hợp nhất `87` dòng pilot + `2,132` dòng chấm mù đôi vào `STATE4_RETRIEVAL_AI_REVIEW.csv` (`2,219` dòng, đối soát 1-1) |
| `evaluation/state4/import_human_validation.py` | Script import 1-1 phán quyết xác nhận của con người (`87` GT, `102` Concepts, `2,219` Retrieval) & đóng băng `PARTIAL_CONFIRMED_ELIGIBILITY_FREEZE` |
| `evaluation/state4/recalc_task3_and_task6_confirmed.py` | Script tính lại Core RAG (Q40/HO20, sensitivity bounds, 95% CI) & Study Topics provisional trên nhãn xác nhận (`0` Groq tokens) |
| `evaluation/state4/run_live_option_b.py` | Script điều phối thực thi live State 4 Option B (preflight, 9 HTTP edge, HO20, Quiz, Q40+Rob, dừng sạch tại trần ngày UTC / `quota_exceeded`) |
| `evaluation/state4/build_task7_and_final_qa.py` | Script tổng hợp Task 7 & xuất gói Human QA hợp nhất cuối cùng |
| `tests/test_state4_evaluation_infra.py` | `15` regression tests cho Citation 6 lớp, Evidence Persistence, Budget Cap, Index Isolation & Manifest |
| `tests/test_state4_datasets_and_parity.py` | `4` validation tests cho bộ dữ liệu `v3`/`v2`, Option B & sửa `S3_PARA_03` |
| `tests/test_state4_runner_integration.py` | `3` integration tests end-to-end với mocked provider (evidence, citation, budget, interruption & resume) |

---

## 2. Báo cáo Công khai State 4 (`docs/reports/`)

| Tệp | Trạng thái |
|---|---|
| `docs/reports/STATE_4_EVALUATION_PLAN.md` | Hoàn tất Milestone 1 (kèm kế hoạch khả thi ngân sách call-by-call & mẫu RAGChecker `n=12`) |
| `docs/reports/STATE_4_DATASET_VALIDATION.md` | Hoàn tất Milestone 1 (kiểm toán 40Q, sửa Paraphrase, 20Q Held-out, Study Topics exact `chunk_id`) |
| `docs/reports/STATE_4_ACCEPTANCE_MATRIX.md` | Cập nhật Day-1 Bounded Live (`G4-01`..`G4-16` + `R4-01`, Core RAG trên nhãn xác nhận, `G4-02=PENDING`, `G4-15=FAIL provisional`) |
| `docs/reports/STATE_4_ARTIFACT_MANIFEST.md` | Tệp hiện tại |
| `docs/reports/STATE_4_FINAL_REPORT.md` | Báo cáo tổng hợp Day-1 Bounded Live (`NO-GO / INCOMPLETE — CHƯA ĐÓNG STATE 4`) |

---

## 3. Bằng chứng & Gói Human Validation Cục bộ (Gitignored trong `.local-qa/state4/`)

| Đường dẫn cục bộ | Nội dung |
|---|---|
| `.local-qa/state4/STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md` | **Gói Xác thực Con người #1 (`2,566` dòng):** Toàn văn `40Q v3` + `20Q v2` + `27` Robustness đầy đủ fixture + `102` khái niệm độc lập toàn văn (đã vá B1–B10) + khu vực ký để trống |
| `.local-qa/state4/STATE4_GROUND_TRUTH_VALIDATION.csv` | Bảng CSV companion (`87` dòng) hỗ trợ rà soát nhanh Ground Truth & Robustness |
| `.local-qa/state4/STATE4_GROUND_TRUTH_AI_REVIEW.csv` | **Bảng đề xuất AI sơ bộ Ground Truth (`87` dòng):** Đề xuất đánh giá & giải thích tách biệt hoàn toàn với cột xác nhận con người để trống |
| `.local-qa/state4/STATE4_CONCEPT_INVENTORY_VALIDATION.csv` | Bảng CSV companion (`102` dòng) hỗ trợ chấm nhãn danh mục khái niệm độc lập |
| `.local-qa/state4/STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv` | **Bảng đề xuất AI sơ bộ Concept Inventory (`102` dòng):** Đề xuất phân loại, alias bổ sung & cờ tách khái niệm kép (`REF-IND-03/05/09`), cột con người để trống |
| `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md` | **Gói Xác thực Con người #2 (`2,219` đoạn toàn văn, `1.66 MB`):** Mù đôi hoàn toàn (ẩn tên hệ thống, thứ hạng, nhãn AI Stage 03; seed `20261206`; thang `0/1/2/3/PENDING`) |
| `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.csv` | Bảng CSV companion mù đôi (`2,219` dòng) hỗ trợ chấm điểm truy xuất nhanh |
| `.local-qa/state4/STATE4_RETRIEVAL_AI_REVIEW.csv` | **Bảng đề xuất AI sơ bộ Truy xuất mù đôi (`2,219` dòng):** Bảo toàn `87` dòng pilot + `2,132` dòng chấm ngữ nghĩa toàn văn mù đôi (`0` Groq tokens) |
| `.local-qa/state4/confirmed_ground_truth_judgments.json` | Bản chụp bất biến phán quyết xác nhận của con người cho `87` ca GT (tách riêng AI proposal) |
| `.local-qa/state4/confirmed_concept_inventory_judgments.json` | Bản chụp bất biến phán quyết xác nhận của con người cho `102` khái niệm |
| `.local-qa/state4/confirmed_retrieval_judgments.jsonl` | Bản chụp bất biến phán quyết xác nhận của con người cho `2,219` cặp truy vấn–chunk |
| `.local-qa/state4/task3_and_task6_confirmed_metrics.json` | Báo cáo JSON Core RAG (Q40/HO20 + sensitivity + 95% CI) & Study Topics provisional trên nhãn xác nhận |
| `.local-qa/state4/state4_budget_ledger.json` | Sổ ngân sách live State 4 (`63,171 / 650,000` tokens, `27 / 320` calls, `reserve_approved=false`) |
| `.local-qa/state4/live_runs/` | Nhật ký bằng chứng live đầy đủ (`chat_state3_e5_frozen.jsonl`, `quiz_state3_e5_frozen.jsonl`, `http_edge_cases_9.json`, manifests) |
| `.local-qa/state4/task7_consolidated_summary.json` | Tóm tắt Task 7 hợp nhất toàn bộ thực nghiệm đã chạy và phần còn tồn đọng |
| `.local-qa/state4/STATE4_FINAL_HUMAN_QA_PACKAGE.md` | **Gói Human QA Hợp nhất (`363` dòng):** Toàn văn `20/20` HO20 Chat, Quiz BST, `9/9` HTTP edge cases, danh sách tồn đọng & khu vực ký để trống |
| `.local-qa/state4/retrieval_pool_unblinding_key.jsonl` | Khóa giải mù tách riêng (chứa rank 8 cấu hình, cờ packed, cờ known evidence, nhãn AI lịch sử) |
| `.local-qa/state4/task6_independent_concept_inventory.json` | JSON toàn văn danh mục `102` khái niệm tham chiếu độc lập (`0` Groq tokens) |
| `.local-qa/state4/task3_core_rag_offline_report.json` | Báo cáo JSON đầy đủ 8 cấu hình Core RAG, paired bootstrap 95% CI, chunking audit & độ trễ CPU |
| `.local-qa/state4/task2_balanced_retrieval_pool_60q.jsonl` | Dữ liệu thô Balanced Candidate Pool 60 câu |
| `.local-qa/state4/task3_run_manifest.json` | Manifest SHA-256 của đợt chạy Task 3 offline |
| `.local-qa/state4/task6_study_topics_exact_audit.json` | Kiểm toán exact `chunk_id` cho 65 Study Topics & 17 Missed Concepts |
| `.local-qa/state4/task3_cache/` | Bộ nhớ đệm 3 lượt rerank CPU (`s2_frozen_rr`, `s3_ablation_rr`, `s3_frozen_rr`) |
