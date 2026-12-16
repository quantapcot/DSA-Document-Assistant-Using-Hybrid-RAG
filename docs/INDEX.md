# Documentation & Reproducibility Evidence Index

**Updated:** `2026-12-16`
**Academic Final Tag:** `academic-final-v1` → `988ef586da40315b25f3dd9e2b58e4ca123b7447` *(Defense Final: `defense-final-v1`)*  
**Historical Baselines:** `academic-rc-v1` (`f1e6468`) · `state-4-evaluation-closed-v1` (`b37e13c`) · `state-1-5-unified-baseline-v1` (`c771b9c`)

---

## 1. Final Reports (`docs/final/` — Single Source of Truth)

- [FINAL_MASTER_ROADMAP.md](final/FINAL_MASTER_ROADMAP.md) — Lộ trình tổng thể State 1–7.
- [FINAL_EVALUATION_CLOSURE_REPORT.md](final/FINAL_EVALUATION_CLOSURE_REPORT.md) — Báo cáo đánh giá State 4 & State 7 (`v5`–`v8.2`).
- [FINAL_INTEGRATION_VERIFICATION_REPORT.md](final/FINAL_INTEGRATION_VERIFICATION_REPORT.md) — Kiểm chứng hạ tầng thực, E2E, bảo mật & CI.
- [FINAL_RELEASE_READINESS_CHECKLIST.md](final/FINAL_RELEASE_READINESS_CHECKLIST.md) — 20 cổng phát hành `RG-01 – RG-20`.
- [FINAL_LOCAL_RUNBOOK.md](final/FINAL_LOCAL_RUNBOOK.md) — Hướng dẫn cài đặt, chạy local & kịch bản Demo 14 bước.
- [FINAL_SYSTEM_AUDIT_REPORT.md](final/FINAL_SYSTEM_AUDIT_REPORT.md) — Kiểm toán Git, PR, Workspace & Kiến trúc.
- [CLEANUP_MANIFEST.md](final/CLEANUP_MANIFEST.md) — Phân loại kho mã nguồn & kiểm toán `.gitignore` (Phase C4).
- [FINAL_ARCHITECTURE_AUDIT.md](final/FINAL_ARCHITECTURE_AUDIT.md) — Kiểm toán kiến trúc runtime 11 phân hệ & thành phần nghiên cứu bảo toàn (Final).
- [FINAL_REPOSITORY_CLEANUP_PLAN.md](final/FINAL_REPOSITORY_CLEANUP_PLAN.md) — Kế hoạch phân loại A–I & dọn dẹp repository (Phase 1).
- [FINAL_REPOSITORY_CLEANUP_REPORT.md](final/FINAL_REPOSITORY_CLEANUP_REPORT.md) — Báo cáo nghiệm thu cleanup Phase 2, kiểm chứng nghiên cứu & đóng Git.
- [FINAL_README_FACTSHEET.md](final/FINAL_README_FACTSHEET.md) — Nguồn sự thật đã xác minh từ mã nguồn cho Final `README.md`.
- [V12_PHASE_1_2_EXECUTION_AND_ACCEPTANCE_REPORT.md](states/state-07/V12_PHASE_1_2_EXECUTION_AND_ACCEPTANCE_REPORT.md) — Cấu hình 4 dedicated Groq API keys & kiểm chứng Phase 1–2.
- [V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md](states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md) — Nghiệm thu Academic Final v13 (`academic-final-v1`).
- [FINAL_REMAINING_WORK_COMPLETION_REPORT.md](states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md) — Tổng kết Phase 1 (`DEFERRED`) & Phase 2 (`citations.py`, `quiz_generator.py`, `Q40` `23/40`, `Tutor` `5/12`).

## 2. Architecture, Setup, Features & Research

- **Architecture (`docs/architecture/`):** [architecture.md](architecture/architecture.md), [data_contracts.md](architecture/data_contracts.md), [folder_structure.md](architecture/folder_structure.md), [STATE_6_REACT_DOCKER_ARCHITECTURE.md](architecture/STATE_6_REACT_DOCKER_ARCHITECTURE.md), [ownership.md](architecture/ownership.md), [structure_changes.md](architecture/structure_changes.md)
- **Setup (`docs/setup/`):** [setup.md](setup/setup.md), [STATE_6_LOCAL_DOCKER_GUIDE.md](setup/STATE_6_LOCAL_DOCKER_GUIDE.md), [STATE_6_MEMBER_QUICKSTART.md](setup/STATE_6_MEMBER_QUICKSTART.md), [STATE_6_5_JUDGE0_SETUP.md](setup/STATE_6_5_JUDGE0_SETUP.md), [STATE_6_5_LOCAL_RUNBOOK.md](setup/STATE_6_5_LOCAL_RUNBOOK.md)
- **Features & API Contracts (`docs/features/`):** [STATE_6_1_AUTH_API_CONTRACT.md](features/STATE_6_1_AUTH_API_CONTRACT.md), [STATE_6_1_AUTH_SETUP.md](features/STATE_6_1_AUTH_SETUP.md), [STATE_6_1_FRONTEND_AUTH_INTEGRATION.md](features/STATE_6_1_FRONTEND_AUTH_INTEGRATION.md), [STATE_6_6_TUTOR_API_CONTRACT.md](features/STATE_6_6_TUTOR_API_CONTRACT.md), [MVP_V2_IMPLEMENTATION_PLAN.md](features/MVP_V2_IMPLEMENTATION_PLAN.md)
- **Research & Evaluation (`docs/research/`):** [failure_catalogue.md](research/failure_catalogue.md), [STATE_6_CONSOLIDATED_LIVE_EVALUATION_PLAN.md](research/STATE_6_CONSOLIDATED_LIVE_EVALUATION_PLAN.md), [STATE_6_LIVE_RUNNER_READINESS_REPORT.md](research/STATE_6_LIVE_RUNNER_READINESS_REPORT.md), [STATE_6_SYSTEM_KNOWLEDGE_BASE_PLAN.md](research/STATE_6_SYSTEM_KNOWLEDGE_BASE_PLAN.md)

## 3. State-by-State Documentation (`docs/states/`)

- [State 01 — Foundation & Hybrid RAG MVP](states/state-01/README.md)
- [State 02 — Backend Quality & Study Features](states/state-02/README.md)
- [State 03 — Retrieval Optimization & Reranking](states/state-03/README.md)
- [State 04 — Frozen Benchmark & Re-Evaluation](states/state-04/README.md)
- [State 05 — React + Vite + TypeScript Frontend](states/state-05/README.md)
- [State 06 — Full Learning Platform (6.0 – 6.9)](states/state-06/README.md)
- [State 07 — Ground Truth V2 & Autonomous/Live Evaluation](states/state-07/README.md)
- **State 08 — Product Expansion (`docs/states/state-08/`):**
  - [State 8.1 — Bilingual OCR Integration (`COMPLETED / PASS`)](states/state-08/state-8.1/STATE_8_1_OCR_INTEGRATION_REPORT.md)
  - [State 8.2 — Conversational RAG (`COMPLETED / PASS`)](states/state-08/state-8.2/STATE_8_2_EVALUATION_REPORT.md)
  - [State 8.3 — Coding Workspace Content Expansion & 2 MiB Sandbox Output Limit (`COMPLETED / PASS`)](states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md)
  - [State 8.4 — Topic-Based Quiz Optimization (`COMPLETED / PASS`)](states/state-08/state-8.4/STATE_8_4_EVALUATION_REPORT.md) · [Implementation Report](states/state-08/state-8.4/STATE_8_4_IMPLEMENTATION_REPORT.md)
- **State 09 — Final Product Polish & Judge0 Lifecycle (`docs/states/state-09/`):**
  - [State 9 — Real-World OCR Optimization, Global UI/UX Refinement & Judge0 Lifecycle Fix (`COMPLETED / PASS`)](states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md)
- **Historical Reports (`docs/reports/`):** Lưu trữ toàn bộ báo cáo kỹ thuật State 2–6 và [BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md](reports/BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md) *(chuyển từ thư mục gốc ở Phase 2)*.

---

## 4. Reproducibility Evidence Index

| Run / Evidence ID | Source Commit | Dataset / GT Version | Artifact Path | Key Metric / Outcome | Verification Level |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **State 4 Frozen Baseline** | `b37e13c` (`state-4-evaluation-closed-v1`) | `benchmark_40_v3`, `heldout_20_v2`, `robustness_v3` | `evaluation/state4/` | Closed `QUALITY NO-GO` (immutable baseline) | `FROZEN BASELINE` |
| **State 6.8.1 Retrieval Parity** | `48f8e10` / `f1e6468` | Frozen `Q40` + System KB `1.1.0` | `data/corpus/system_dsa_v1/manifest.json` | `nDCG@5 = 0.7129`, `CER@15 = 77.5%`, `0%` truncation | `REAL INFRASTRUCTURE` |
| **State 7 Ground Truth V2** | `8ad4082` / `f1e6468` | `state7_v2` (`2,219` retrieval + `13` PO-signed verdicts) | `evaluation/state7/ground_truth/ground_truth_manifest.json` | Manifest SHA-256 `6fb11dbd34d38b43` | `HUMAN_VERIFIED_GT` |
| **State 7 Autonomous Closure** | `67d4ff0` | `state7_v2` (`57` units) | `artifacts/state7_autonomous_closure/20261214_state7_autonomous_v1/` | `49/57` (`85.96%`) blinded agreement; `human_verified=false` | `AI_JUDGED` |
| **State 7 Live `v5` + `G4-11`** | `5bb79bb` / `d3f5666` | `HO20`, `QZ_01..06`, `RM_02..03`, `TUT_01..12`, `G4-11` | `artifacts/state7_live_eval_v5/` | `99` calls / `~307k` res / `186,242` rep; `G4-11 4/4 PASS`; `G4-12/13 FAIL` | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Refinement Live `v6` Targeted** | `2582dbd` / `b959c47` | `RM_02`, `TUT_05`, `TUT_06`, `QZ_01` | `artifacts/state7_live_eval_v6/` | `11` calls / `40,544` res / `22,285` rep; `RM_02` `4` calls `PARTIAL`; `TUT_05/06` `PASS` | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Authorized Live `v7` Evaluation** | `e6132f2` | `TUT_12`, `RM_02..03`, `QZ_01..07`, `HO4-01/06/14/16/20` | `artifacts/state7_live_eval_v7/` | `65` calls / `212,213` res / `125,718` rep; `TUT_12 PASS`, `RM_02 PARTIAL`, `RM_03 FAIL`, Quiz `17/21 (80.95%)`, Chat residual `0/5 PASS` | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Authorized Live `v8.1` Quiz** | `7b7e69b` | `QZ_01..06` (stopped at Groq `HTTP 429`) | `artifacts/state7_live_eval_v8/wave2_quiz_core8_v8/` | `47` calls / `144,871` res / `85,116` rep; `24/30 (80%)` yield, `12/12 (100%)` det. PASS, `17/24 (70.83%)` strict PASS | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Academic Baseline Release** | `f1e6468` (`academic-rc-v1`) | Core Stack + Non-Judge E2E | [FINAL_INTEGRATION_VERIFICATION_REPORT.md](final/FINAL_INTEGRATION_VERIFICATION_REPORT.md) | Real Docker Smoke PASS, Real Browser E2E `1/1` PASS, PG16 roles PASS | `REAL INFRASTRUCTURE` + `REAL E2E` |
| **V13 Academic Final & Phase 2 Closure** | `988ef58` (`academic-final-v1`) → `20c3624` | 4 Dedicated Groq Keys, Quiz Core-8, `Q40` (`23/40`), Tutor (`5/12`), Live Rehearsal | `artifacts/state7_live_eval_v13/` | Quiz `G4-13 32/40` numeric MET, `R4-01 -42.9%` MET, `Q40 20/23 (87.0%)`, `889/889` backend + `81/81` frontend PASS, `Judge0 DEFERRED`, `Production NO-GO` | `LIVE PROVIDER` + `REAL INFRASTRUCTURE` (`human_verified=false`) |
| **State 8.3 — Practice Content Expansion** | `575a1a6` | 18 DSA Problems (`54` public + `164` hidden), 2 MiB internal / 3 MiB HTTP / 64 KiB public cap | [STATE_8_3_PRACTICE_CONTENT_REPORT.md](states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md) | **`36/36` Live Judge0 Accepted** (`18` bài × Python 3/C++17), `19/19` wrong-solution rejections, `921/921` backend + `83/83` frontend PASS, Independent Review **PASS** | `REAL JUDGE0 VM` + `REAL E2E` (`COMPLETED / PASS`) |
