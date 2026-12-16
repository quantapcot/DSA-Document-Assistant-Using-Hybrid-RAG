# BỘ TÀI LIỆU ĐÁNH GIÁ TỔNG HỢP CUỐI CÙNG (FINAL EVALUATION SUITE)
**Dự án:** Intelligent Document Workspace — DSA Document Assistant Using Hybrid RAG  
**Phạm vi kiểm toán:** Toàn bộ vòng đời Evaluation từ Stage 01–05, AC-04, State 2, State 3, State 4, State 6 (6.1–6.9), State 7 (GT v2, v5–v13), State 8 (8.1–8.4) đến State 9 & Cleanup Phase 2  
**Quyết định Nghiệm thu:**
- **Nghiệm thu Học thuật & Bảo vệ Đồ án (Academic Defense / Local Demo):** **`GO`**
- **Triển khai Production Công cộng (Public Production Release):** **`NO-GO`** *(do `G4-12` Quiz Doc-grounded `2/8 < 6/8`, hạn mức free-tier Groq TPD/RPD chặn một phần live benchmark, và đánh giá ngữ nghĩa AI giữ nhãn `human_verified = false`)*

> **Trang điều hướng duy nhất:** Thư mục `evaluation/final/` là nguồn tham chiếu hợp nhất chính thức cho báo cáo học thuật, slide thuyết trình và vấn đáp. Toàn bộ dữ liệu đóng băng lịch sử (`evaluation/datasets/`, `evaluation/results/`, `evaluation/figures/{original,consolidated}/`, `evaluation/manifests/`, Git tags `state-4-evaluation-closed-v1`, `academic-rc-v1`, `academic-final-v1`, `defense-final-v1`) được bảo toàn nguyên vẹn.

---

## 1. Hệ Thống Báo Cáo Chính Thức (`reports/`)

| STT | Tài liệu | Nội dung trọng tâm |
|---:|---|---|
| **0** | [**FINAL_EVALUATION_REPORT.md**](reports/FINAL_EVALUATION_REPORT.md) | **Báo cáo tổng hợp điều hành (Master Report)** — Tóm tắt toàn diện cho báo cáo khóa luận, slide thuyết trình và vấn đáp |
| **1** | [01_EVALUATION_INVENTORY.md](reports/01_EVALUATION_INVENTORY.md) | Kiểm kê đầy đủ `19` nhóm thực nghiệm (`EXP-01..EXP-19`), Coverage Matrix, `44` biểu đồ lịch sử, bằng chứng còn thiếu và `8` bản ghi đối soát sai lệch |
| **2** | [02_EVALUATION_METHODOLOGY.md](reports/02_EVALUATION_METHODOLOGY.md) | Thiết kế thực nghiệm, chuẩn bị corpus/datasets, xây dựng Ground Truth `state7_v2`, công thức metrics và ranh giới giao thức |
| **3** | [03_COMPREHENSIVE_EVALUATION_RESULTS.md](reports/03_COMPREHENSIVE_EVALUATION_RESULTS.md) | Kết quả thực nghiệm chi tiết trên toàn bộ `12` nhóm chức năng kèm tham chiếu trực tiếp `12` biểu đồ hợp nhất |
| **4** | [04_COMPARATIVE_ANALYSIS.md](reports/04_COMPARATIVE_ANALYSIS.md) | Phân tích so sánh Baseline vs Candidate, tác động của Evaluation lên quyết định kiến trúc và giải quyết `RQ1–RQ8`, `R4-01` |
| **5** | [05_FINAL_ACCEPTANCE_AND_LIMITATIONS.md](reports/05_FINAL_ACCEPTANCE_AND_LIMITATIONS.md) | Ma trận nghiệm thu `24` cổng (`G4-01..G4-16`, `R4-01`, State 7–9), các mục tiêu chưa đạt/BLOCKED, hạn chế và phân tách Học thuật vs Production |

---

## 2. Bộ 12 Biểu Đồ Hợp Nhất Chính Thức (`figures/png/` @ 300 DPI & `figures/svg/`)

Tất cả `12` biểu đồ hợp nhất (**`62` panels**) được tái sinh tự động bằng script Python từ dữ liệu chuẩn hóa, sử dụng tiếng Việt học thuật nhất quán và bảng màu Okabe-Ito hỗ trợ người mù màu.

| Hình | Chủ đề chức năng | Số Panels | Định dạng |
|---:|---|---:|---|
| **Hình 01** | Corpus, Chunking, Indexing & OCR song ngữ | 6 | [PNG](figures/png/fig01_corpus_chunking_indexing.png) · [SVG](figures/svg/fig01_corpus_chunking_indexing.svg) |
| **Hình 02** | Chất lượng Embedding & Retrieval (MiniLM vs E5, Parity) | 6 | [PNG](figures/png/fig02_embedding_retrieval_quality.png) · [SVG](figures/svg/fig02_embedding_retrieval_quality.svg) |
| **Hình 03** | Bao phủ Bằng chứng (Evidence) & Context Packing | 6 | [PNG](figures/png/fig03_evidence_coverage_context_packing.png) · [SVG](figures/svg/fig03_evidence_coverage_context_packing.svg) |
| **Hình 04** | Hiệu năng Retrieval, Tài nguyên, Độ nhạy & Pareto | 6 | [PNG](figures/png/fig04_retrieval_performance_resources.png) · [SVG](figures/svg/fig04_retrieval_performance_resources.svg) |
| **Hình 05** | Chất lượng Chat & Sinh câu trả lời (Controlled & Live) | 6 | [PNG](figures/png/fig05_chat_answer_generation_quality.png) · [SVG](figures/svg/fig05_chat_answer_generation_quality.svg) |
| **Hình 06** | Sinh câu hỏi Trắc nghiệm (Quiz) & Kiểm định chất lượng | 6 | [PNG](figures/png/fig06_quiz_generation_verification.png) · [SVG](figures/svg/fig06_quiz_generation_verification.svg) |
| **Hình 07** | Chủ đề học tập (Study Topics) & Lộ trình ôn tập (Roadmap) | 4 | [PNG](figures/png/fig07_study_topics_learning_roadmap.png) · [SVG](figures/svg/fig07_study_topics_learning_roadmap.svg) |
| **Hình 08** | Conversational RAG & Truy xuất thích ứng (State 8.2) | 4 | [PNG](figures/png/fig08_conversational_rag_context_awareness.png) · [SVG](figures/svg/fig08_conversational_rag_context_awareness.svg) |
| **Hình 09** | Độ vững chắc (Robustness), An toàn & Độ ổn định | 4 | [PNG](figures/png/fig09_robustness_safety_reliability.png) · [SVG](figures/svg/fig09_robustness_safety_reliability.svg) |
| **Hình 10** | Hiệu năng End-to-End & Hiệu quả Token (`R4-01`) | 6 | [PNG](figures/png/fig10_e2e_performance_token_efficiency.png) · [SVG](figures/svg/fig10_e2e_performance_token_efficiency.svg) |
| **Hình 11** | Ablation, Kiểm định thống kê & Câu hỏi nghiên cứu | 4 | [PNG](figures/png/fig11_ablation_statistics_research.png) · [SVG](figures/svg/fig11_ablation_statistics_research.svg) |
| **Hình 12** | Kiểm thử chức năng, Hạ tầng thật & Nghiệm thu cuối cùng | 4 | [PNG](figures/png/fig12_functional_testing_final_acceptance.png) · [SVG](figures/svg/fig12_functional_testing_final_acceptance.svg) |

---

## 3. Lớp Dữ Liệu Chuẩn Hóa & Manifests (`data/` & `manifests/`)

- [`data/evaluation_inventory.csv`](data/evaluation_inventory.csv) — Kiểm kê `19` nhóm thực nghiệm (`EXP-01` → `EXP-19`).
- [`data/consolidated_metrics.csv`](data/consolidated_metrics.csv) — `384` chỉ số chuẩn hóa kèm tử số/mẫu số, giao thức, nguồn gốc và trạng thái xác minh (`VERIFIED_RAW` / `REPORT_ONLY`).
- [`data/evidence_traceability.csv`](data/evidence_traceability.csv) — Truy vết `13` nhóm bằng chứng (phân tách rõ file có sẵn trong Git vs file local gitignored `REPORT_ONLY` vs `EVIDENCE_UNAVAILABLE`).
- [`data/figure_coverage_mapping.csv`](data/figure_coverage_mapping.csv) — Ánh xạ 100% toàn bộ `44` biểu đồ lịch sử (`34` gốc + `10` hợp nhất cũ) sang `12` biểu đồ hợp nhất cuối cùng.
- [`data/acceptance_matrix.csv`](data/acceptance_matrix.csv) — Ma trận `24` cổng nghiệm thu (`G4-01..G4-16`, `R4-01`, State 7–9).
- [`data/discrepancies_and_corrections.csv`](data/discrepancies_and_corrections.csv) — `8` bản ghi đối soát sai lệch số liệu / giao thức lịch sử.
- [`manifests/final_evaluation_manifest.json`](manifests/final_evaluation_manifest.json) — Checksum SHA-256 của toàn bộ biểu đồ và bảng dữ liệu chính thức.
- [`manifests/historical_evidence_inventory.json`](manifests/historical_evidence_inventory.json) — Kiểm kê bảo toàn `44` biểu đồ lịch sử trong `evaluation/figures/`.

---

## 4. Hướng Dẫn Tái Lập & Kiểm Định Toàn Vẹn (0 Chi Phí API)

```powershell
# 1. Tái sinh toàn bộ 6 bảng dữ liệu chuẩn hóa trong evaluation/final/data/
python evaluation/final/scripts/build_consolidated_data.py

# 2. Tái sinh toàn bộ 12 biểu đồ hợp nhất (PNG 300 DPI + SVG) và manifests SHA-256
python evaluation/final/scripts/generate_final_figures.py

# 3. Chạy kiểm toán độc lập (parity, broken links, PNG/SVG, manifest SHA-256, duplicate check)
python evaluation/final/scripts/verify_final_evaluation.py
```
