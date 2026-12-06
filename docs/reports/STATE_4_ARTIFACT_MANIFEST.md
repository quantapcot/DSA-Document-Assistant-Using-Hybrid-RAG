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
| `tests/test_state4_evaluation_infra.py` | `15` regression tests cho Citation 6 lớp, Evidence Persistence, Budget Cap, Index Isolation & Manifest |
| `tests/test_state4_datasets_and_parity.py` | `4` validation tests cho bộ dữ liệu v4 & sửa trùng ID Paraphrase |

---

## 2. Báo cáo Công khai State 4 (`docs/reports/`)

| Tệp | Trạng thái |
|---|---|
| `docs/reports/STATE_4_EVALUATION_PLAN.md` | Hoàn tất Milestone 1 (kèm kế hoạch khả thi ngân sách call-by-call & mẫu RAGChecker `n=12`) |
| `docs/reports/STATE_4_DATASET_VALIDATION.md` | Hoàn tất Milestone 1 (kiểm toán 40Q, sửa Paraphrase, 20Q Held-out, Study Topics exact `chunk_id`) |
| `docs/reports/STATE_4_ACCEPTANCE_MATRIX.md` | Cập nhật Milestone 1 (`G4-01`..`G4-16` + `R4-01`, kết quả Task 3 offline) |
| `docs/reports/STATE_4_ARTIFACT_MANIFEST.md` | Tệp hiện tại |
| `docs/reports/STATE_4_FINAL_REPORT.md` | Sẽ lập sau khi hoàn tất Tasks 4–7 & Human QA cuối cùng |

---

## 3. Bằng chứng & Gói Human Validation Cục bộ (Gitignored trong `.local-qa/state4/`)

| Đường dẫn cục bộ | Nội dung |
|---|---|
| `.local-qa/state4/STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md` | **Gói Xác thực Con người Bắt buộc #1:** 40Q v2 + 20Q Held-out + 27 Robustness + 65 Study Topics exact `chunk_id` + 17 Missed Concepts + Khu vực ký đóng băng & chốt phương án ngân sách |
| `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md` | **Gói Xác thực Con người Bắt buộc #2:** Balanced Candidate Pool 60 câu (hợp Top-5 của 5 bộ xếp hạng) để chấm nhãn độ liên quan `0/1/2/3` |
| `.local-qa/state4/task3_core_rag_offline_report.json` | Báo cáo JSON đầy đủ 8 cấu hình Core RAG, paired bootstrap 95% CI, chunking audit & độ trễ CPU |
| `.local-qa/state4/task2_balanced_retrieval_pool_60q.jsonl` | Dữ liệu thô Balanced Candidate Pool 60 câu |
| `.local-qa/state4/task3_run_manifest.json` | Manifest SHA-256 của đợt chạy Task 3 offline |
| `.local-qa/state4/task6_study_topics_exact_audit.json` | Kiểm toán exact `chunk_id` cho 65 Study Topics & 17 Missed Concepts |
| `.local-qa/state4/task3_cache/` | Bộ nhớ đệm 3 lượt rerank CPU (`s2_frozen_rr`, `s3_ablation_rr`, `s3_frozen_rr`) |
