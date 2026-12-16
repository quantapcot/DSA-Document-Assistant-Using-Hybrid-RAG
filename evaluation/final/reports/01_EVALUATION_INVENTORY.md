# 01 — KIỂM KÊ THỰC NGHIỆM, MA TRẬN ĐỘ PHỦ VÀ TRUY VẾT BẰNG CHỨNG

Tài liệu này tổng hợp kết quả kiểm toán toàn bộ repository (tại baseline `main` SHA `a371826b093d652d69535ca73a78072d904eccef`) từ giai đoạn đánh giá đầu tiên (**Stage 01–05 + AC-04**) qua các đợt nâng cấp kiến trúc (**State 2 → State 9 + Cleanup Phase 2**). Dữ liệu máy đọc tương ứng nằm tại [`evaluation_inventory.csv`](../data/evaluation_inventory.csv), [`evidence_traceability.csv`](../data/evidence_traceability.csv), [`figure_coverage_mapping.csv`](../data/figure_coverage_mapping.csv) và [`discrepancies_and_corrections.csv`](../data/discrepancies_and_corrections.csv).

---

## 1. Kiểm Kê Toàn Bộ 19 Nhóm Thực Nghiệm (`EXP-01` – `EXP-19`)

| ID | Giai đoạn | Thực nghiệm | Chế độ | Cỡ mẫu chính | Kết quả cốt lõi | Trạng thái | Nguồn & Xác minh |
|---|---|---|---|---|---|---|---|
| `EXP-01` | Stage 01 | Môi trường & ổn định runtime | Offline | 20 checks | `20/20 PASS` | `PASS` | `VERIFIED_RAW` |
| `EXP-02` | Stage 02 | Phân đoạn kép & lập chỉ mục Qdrant cô lập | Offline | 54 docs; A=6.366, B=13.390 chunks | A cắt cụt `43,20%` vs B `0,00%`; `91/91 KU`; `0` lỗi provenance | `PASS` | `VERIFIED_RAW` |
| `EXP-03` | Stage 03 | Bộ câu hỏi Q40 & Ground Truth gộp | Offline | 40q (24 VI/16 EN), 9.068 nhãn | `Judged@60 = 1,000`; `human_validated = false` | `PASS` | `VERIFIED_RAW` |
| `EXP-04` | Stage 04 | 8 tổ hợp Retrieval, Evidence, Latency, RAM/VRAM | Offline | 320 lượt truy xuất (40q × 8) | `A4` dẫn đầu (`nDCG@5=0,7053`, `EvRec@15=0,9083`, Prod P95 `1.231ms`) | `PASS` | `VERIFIED_RAW` |
| `EXP-05` | Stage 04 | Controlled Agent Gen, Ablation, Sensitivity, Thống kê | Controlled | 360 answers, 20 rob, 8 quiz, 4 rm | `A4` Corr `0,9250` vs `NO_RAG` `0,9688`; Rerank `+0,2016` (`p_holm=0,001`) | `PARTIAL` | `VERIFIED_RAW` |
| `EXP-06` | AC-04 | Live Groq & HTTP E2E Baseline ban đầu | Live | 166 HTTP reqs, 90 Groq calls, 117.091 tok | Phơi bày 4 lỗi thật (`82,5%` false abstention, `truncated_json`, `429` quiz, `0/4` roadmap) | `FAIL` | `VERIFIED_RAW` |
| `EXP-07` | Stage 05 | Hợp nhất 34 biểu đồ gốc thành 10 hình tiếng Việt | Offline | 10 hình (34 hình gốc) | `6/6` gates PASS, 100% parity | `PASS` | `VERIFIED_RAW` |
| `EXP-08` | State 2 | Sửa lỗi backend & thiết lập `state2_minilm_frozen` | Offline | Contract & corrective test suites | Khắc phục 4 lỗi AC-04, tạo baseline State 2 | `PASS` | `REPORT_ONLY` |
| `EXP-09` | State 3 | Ablation Offline (`token_aware`, Packing, Quiz, Topics, 12q HO) | Offline | 40q; 5×5 quiz; 6.366c topics; 12q HO | Giữ Recursive + nâng E5-512; Pack 2048 CER `+10pp`; Quiz `-38,51%` offline | `PASS` | `REPORT_ONLY` |
| `EXP-10` | State 4 | Re-evaluation đóng băng (`state3_e5_frozen` vs `state2`) | Live + Offline | 158/158 ca live (564.574 tok, 292 HTTP), 2.219 cặp retrieval | E5 Dense `+0,1529`, `0%` trunc; nhưng Packed CER `60%`, Chat HO20 `40%`, Quiz `1/8`, RM `0/2`, R4-01 `+12,75%` → `QUALITY NO-GO` | `FAIL` | `REPORT_ONLY` |
| `EXP-11` | State 6 | Tích hợp Full-Stack (Auth, Practice, Tutor, Learning, Docker) | Real Infra | 78 PG16, 81 Vitest, 12 Tutor fixtures, Docker 7/7 | Core Stack `7/7` healthy; Tutor base prompt `-54%`, admit `3/6→4/6`; Judge0 tạm `DEFERRED` trên máy không VM | `PARTIAL` | `REPORT_ONLY` |
| `EXP-12` | State 6.8 | Cải thiện chất lượng Offline (Parity, Packing, Topics, Profiling) | Offline | 40q parity (600 vị trí); 102 concepts; 6.366c | Parity `40/40` (`CER@15 77,5%`); Packed CER `75,0%` (C55); Topics Recall `97,50%`; Concept Inv `~20s→3,29s` | `PARTIAL` | `REPORT_ONLY` |
| `EXP-13` | State 7 GT v2 | Đóng băng Ground Truth v2 có PO Human Sign-Off | Offline | 2.219 ret, 107 concepts, 5 neg controls | `G4-02 PASS` (`HUMAN_VERIFIED` ngày `2026-12-13`, `0 PENDING`) | `PASS` | `VERIFIED_RAW` |
| `EXP-14` | State 7 v5–v13 | Chuỗi thực nghiệm Live Groq & Academic Final | Live | HO20 `20/20`, Q40 `23/40`, Quiz `40` slots, RM `2/2`, Tutor `5/12` | HO20 `95%`, Q40 `20/23 (87%)`, G4-11 `4/4`, Quiz G4-13 `32/40`, R4-01 `-42,9%`, RM `2/2`; còn `G4-12` (`2/8`) FAIL & TPD blocks | `PARTIAL` | `REPORT_ONLY` |
| `EXP-15` | State 8.1 + 9.1 | Tích hợp OCR song ngữ & Tối ưu 2-Pass trên 6 bộ slide thật | Real Infra | 7 mẫu tổng hợp + 6 bộ slide thật (425 trang) | CER tổng hợp `0,00–0,93%`; Partial OCR `5/6→0/6`, bỏ qua ảnh `510→0`, ký tự OCR `+54,2%` | `PASS` | `REPORT_ONLY` |
| `EXP-16` | State 8.2 | Conversational RAG & Adaptive Retrieval + 3 Ablations | Offline + Live | 32 kịch bản / 112 lượt (×5 cấu hình) + 18 lượt Live Groq | Follow-up `58%→100%`, Turn pass `68,75%→98,21%`, Retrieval calls `-18,9%`, Live `18/18 (100%)` | `PASS` | `VERIFIED_RAW` |
| `EXP-17` | State 8.3 + 9 | Mở rộng 18 bài Coding Workspace & Live Judge0 VM | Real Infra | 18 bài (218 cases), 36 live submissions (436 runs), 3x VM cycle | `36/36 (100%)` Live Judge0 Accepted (Py3 + C++17), `2 MiB` nội bộ / `64 KiB` public, `5/5` verdicts | `PASS` | `REPORT_ONLY` |
| `EXP-18` | State 8.4 | Tối ưu Topic-Based vs Document-Grounded Quiz (Pre/Post-Fix) | Offline + Live | 10 kịch bản offline + 600 property seeds + 3 chủ đề live (15q) | Post-Fix `15/15` đúng kỹ sư (`0/9` lỗi AI), calls `-62,5%`, tok/Q `-60,0%`, latency `-64,1%`, cross-dup `60%→20%` | `PASS` | `VERIFIED_RAW` |
| `EXP-19` | State 9 / Cleanup | Tinh giản UI/UX 11 màn hình & Regression cuối cùng | Real Infra | 912 BE CI tests (+13 PG16), 86 FE Vitest, 8 Chrome routes | `0` test failures, `0` page errors, Docker compose config PASS → Học thuật `GO` / Production `NO-GO` | `PASS` | `REPORT_ONLY` |

---

## 2. Truy Vết Bằng Chứng & Danh Mục Raw Artifacts Còn Thiếu Trong Git

Một phát hiện kiểm toán quan trọng của vòng rà soát độc lập này là việc phân tách rành mạch giữa **raw artifacts có sẵn trong Git (`VERIFIED_RAW`)** và **bằng chứng chỉ còn ở báo cáo chính thức do thư mục local nằm trong `.gitignore` (`REPORT_ONLY`)**:

1. **Có sẵn Raw Artifacts trong Repository (`VERIFIED_RAW` — 6 nhóm):**
   - Toàn bộ Stage 01–05 & AC-04 (`evaluation/results/`, `evaluation/tables/`, `evaluation/manifests/`, `evaluation/datasets/`, `evaluation/artifacts/`).
   - State 4 Frozen Datasets (`evaluation/state4/datasets/`, `dataset_manifest_v4.json`).
   - State 7 Ground Truth v2 (`evaluation/state7/ground_truth/` — 5 file JSON/JSONL + SHA-256 manifest, PO Human Signed-Off).
   - State 8.2 Conversational RAG (`evaluation/conversational/results_*.json` — 6 file JSON đầy đủ).
   - State 8.4 Quiz Optimization (`evaluation/state8_quiz/results/*.json` — 4 file JSON đầy đủ).
2. **Thiếu Raw Artifacts trong Git — Ghi nhận `REPORT_ONLY` (5 nhóm, cần thành viên phụ trách bổ sung lưu trữ ngoài Git nếu hội đồng yêu cầu truy xuất thô):**
   - `.local-qa/state3/*` (State 3 Ablation JSON/CSV — thành viên phụ trách State 3 / Project Owner).
   - `.local-qa/state4/*` (`STATE4_CONSOLIDATED_QA.jsonl`, `task3_cache/`, Roadmap QA — Project Owner).
   - `artifacts/state7_automated_closure/` & `artifacts/state7_live_eval_v5..v13/` (`96` file JSON/JSONL, đã có bảng SHA-256 trong `V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md` Mục 7 — Project Owner).
   - `.venv/state633-golden-private/golden-private.json` (`164` hidden testcases, cố tình loại khỏi Git để chống lộ đáp án, SHA-256 `ec526b43...` ghim trong `golden.json`).
   - Dữ liệu PDF gốc của 6 bộ slide DSA thực tế State 9.1 (425 trang, tài liệu giảng dạy lưu cục bộ).
3. **Chưa có bằng chứng (`EVIDENCE_UNAVAILABLE` — 2 nhóm):**
   - Thẩm định độc lập của con người cho chất lượng ngữ nghĩa câu trả lời live (`human_verified = false` trên toàn bộ Chat/Quiz/Roadmap/Tutor/ConvRAG/S8.4).
   - Các ca Live Groq bị chặn bởi hạn mức ngày (`Q024–Q040`, `ROB 22`, `G4-10` 3/12 câu Q40, `Tutor 6–12`).

---

## 3. Kiểm Kê Bảo Toàn Biểu Đồ Lịch Sử & Khử Trùng Lặp

- **Tổng số biểu đồ lịch sử hiện có trong `evaluation/figures/`:** **`44` biểu đồ** (`34` biểu đồ gốc Stage 04/05/AC-04 tại `evaluation/figures/original/` + `10` biểu đồ hợp nhất cũ Stage 01–05 tại `evaluation/figures/consolidated/`).
- **Quyết định bảo toàn có kiểm soát:** Không xóa 44 file này khỏi Git vì chúng được ghim SHA-256 trong các frozen manifests (`stage05_figure_manifest.json`, `ac04_figure_manifest.json`, `consolidated_figure_manifest.json`) và được kiểm tra tự động bởi `tests/unit/test_consolidation.py`, `test_stage05_visualizations.py`, `test_ac04_completion.py`.
- **Không trùng lặp trong bộ deliverables chính thức:** Thư mục `evaluation/final/figures/` chỉ chứa duy nhất **12 biểu đồ hợp nhất mới (`fig01`–`fig12`, 62 panels)**. Toàn bộ `44/44` biểu đồ cũ đều đã được ánh xạ đầy đủ vào [`figure_coverage_mapping.csv`](../data/figure_coverage_mapping.csv) và lưu hồ sơ tại [`historical_evidence_inventory.json`](../manifests/historical_evidence_inventory.json).

---

## 4. Bản Ghi Đối Soát Sai Lệch & Hiệu Chính (`CORR-01` – `CORR-08`)

Thay vì âm thầm chỉnh sửa số liệu lịch sử, toàn bộ 8 điểm dễ gây hiểu nhầm giữa các báo cáo cũ và mới được ghi nhận minh bạch trong [`discrepancies_and_corrections.csv`](../data/discrepancies_and_corrections.csv):
- **`CORR-01` (Khác giao thức `nDCG@5`):** `0,7053` (Stage 04 Q40 v1 nhãn gộp Stage 03) ≠ `0,6592` (State 3 nhãn nhị phân `source_evidence`) ≠ `0,7129` (State 4/6.8.1 Q40 v3 nhãn PO xác nhận `0/1/2/3`). Luôn tách khung khi trực quan hóa.
- **`CORR-02` (Cập nhật tiến độ Q40 v13):** `21/40` (`18/21 = 85,7%` ở báo cáo v13 ban đầu) → `23/40` (`20/23 = 87,0%` ở báo cáo v13 Phase 2 sau khi chạy thêm `Q022–Q023` trước khi chạm TPD).
- **`CORR-03` (Trạng thái Judge0 theo mốc):** `DEFERRED` tại mốc lịch sử State 7 `academic-final-v1` (máy không có VM) → `36/36 Accepted` tại State 8.3 & State 9 (máy có Ubuntu 22.04 VM).
- **`CORR-04` (Lỗi đếm kép telemetry State 8.4):** File JSON `comparison_state84_live_representative.json` ghi `logical_llm_calls` gấp đôi `provider_calls` do lỗi tăng biến đếm 2 nơi (đã sửa trước đợt Post-Fix; vì `retries=0`, số logical calls thực tế bằng đúng `provider_calls`).
- **`CORR-05` (State 8.2 Evidence Safety):** Báo cáo song song gate gốc `93,75%` (`15/16` do mock LLM cắt 420 ký tự ở `S02-T1`) và diagnostic toàn đoạn truy xuất `100,0%` (`16/16`).
- **`CORR-06` (RAGChecker Proxy vs NLI):** Tách bạch `lexical_entailment_proxy = 0,6863` (State 8.2, so trên snippet 250 ký tự) khỏi LLM NLI `80,83%` (State 4).
- **`CORR-07` (Biến động số lượng unit tests):** Ghi rõ phạm vi lọc CI (`912 passed, 9 skipped, 0 failed` trên `921` collected + `13` PG16 tests) để giải thích sự khác biệt với mốc cục bộ `920`/`921`.
- **`CORR-08` (Artifacts untracked):** Gắn nhãn `REPORT_ONLY` cho mọi số liệu xuất phát từ `.local-qa/` và `artifacts/state7_*`.
