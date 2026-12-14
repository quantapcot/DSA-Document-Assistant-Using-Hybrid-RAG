# Documentation & Reproducibility Evidence Index

**Updated:** `2026-12-14`  
**Academic Baseline Tag:** `academic-rc-v1` → `main` (`f1e6468d6bbc4dd5ab8019368bbca5ee9f850411`)  
**Frozen State 4 Tag:** `state-4-evaluation-closed-v1` → `b37e13c59c69d6f42ff48d34e6b389fdbde4060e`

---

## 1. Getting Started & Operations

- [README.md](../README.md) — Tổng quan dự án, cài đặt, khởi chạy Core Stack / Judge0 tùy chọn và kiểm thử.
- [FINAL_LOCAL_RUNBOOK.md](FINAL_LOCAL_RUNBOOK.md) — Hướng dẫn vận hành local, preflight, và kịch bản Demo 14 bước.
- [STATE_6_5_JUDGE0_SETUP.md](STATE_6_5_JUDGE0_SETUP.md) & [STATE_6_5_LOCAL_RUNBOOK.md](STATE_6_5_LOCAL_RUNBOOK.md) — Cài đặt và vận hành Judge0 CE VM (tùy chọn).
- [CLEANUP_MANIFEST.md](CLEANUP_MANIFEST.md) — Phân loại kho mã nguồn, kế hoạch dọn dẹp an toàn và kiểm toán `.gitignore`.

## 2. Final Reports (Single Source of Truth)

- [FINAL_MASTER_ROADMAP.md](FINAL_MASTER_ROADMAP.md) — Trạng thái toàn bộ State 1–7 và hậu `academic-rc-v1`.
- [FINAL_EVALUATION_CLOSURE_REPORT.md](FINAL_EVALUATION_CLOSURE_REPORT.md) — Báo cáo đóng đánh giá State 4 & State 7 (`v5`/`v6`, exact ledger).
- [FINAL_INTEGRATION_VERIFICATION_REPORT.md](FINAL_INTEGRATION_VERIFICATION_REPORT.md) — Bằng chứng kiểm thử hạ tầng thực, E2E, bảo mật và CI.
- [FINAL_RELEASE_READINESS_CHECKLIST.md](FINAL_RELEASE_READINESS_CHECKLIST.md) — Ma trận 20 cổng phát hành `RG-01 – RG-20`.
- [FINAL_SYSTEM_AUDIT_REPORT.md](FINAL_SYSTEM_AUDIT_REPORT.md) — Kiểm toán kiến trúc, Git/PR và workspace.

## 3. Architecture, API & Developer Guides

- [STATE_6_PROJECT_BASELINE_AUDIT.md](STATE_6_PROJECT_BASELINE_AUDIT.md) — Kiểm toán baseline kiến trúc State 6.
- [STATE_6_6_TUTOR_API_CONTRACT.md](STATE_6_6_TUTOR_API_CONTRACT.md) — Hợp đồng API AI Code Tutor (9 chế độ).
- [STATE_6_6_IMPLEMENTATION_PLAN.md](STATE_6_6_IMPLEMENTATION_PLAN.md) — Thiết kế kiến trúc AI Code Tutor & Hybrid RAG Adapter.
- [STATE_6_MEMBER_QUICKSTART.md](STATE_6_MEMBER_QUICKSTART.md) — Hướng dẫn nhanh môi trường PostgreSQL & Golden Problem Bank.
- [STATE_6_8_0_TECHNICAL_DEBT_BACKLOG.md](STATE_6_8_0_TECHNICAL_DEBT_BACKLOG.md) — Danh mục nợ kỹ thuật P0/P1/P2 đã phân loại.

## 4. Research, Evaluation & Historical State Reports

- Toàn bộ báo cáo lịch sử State 1–6 (`docs/STATE_*.md`) và tài liệu đánh giá State 4 (`evaluation/state4/*`) được **bảo toàn nguyên trạng** để duy trì khả năng truy vết lịch sử; không dùng số liệu lịch sử làm kết quả hiện hành.

---

## 5. Reproducibility Evidence Index (Phase C7.3)

| Run / Evidence ID | Source Commit | Dataset / GT Version | Artifact Path | Key Metric / Outcome | Verification Level |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **State 4 Frozen Baseline** | `b37e13c` (`state-4-evaluation-closed-v1`) | `benchmark_40_v3`, `heldout_20_v2`, `robustness_v3` | `evaluation/state4/` | Closed `QUALITY NO-GO` (immutable baseline) | `FROZEN BASELINE` |
| **State 6.8.1 Retrieval Parity** | `48f8e10` / `f1e6468` | Frozen `Q40` + System KB `1.1.0` | `data/corpus/system_dsa_v1/manifest.json` | `nDCG@5 = 0.7129`, `CER@15 = 77.5%`, `0%` truncation | `REAL INFRASTRUCTURE` |
| **State 7 Ground Truth V2** | `8ad4082` / `f1e6468` | `state7_v2` (`2,219` retrieval + `13` PO-signed verdicts) | `evaluation/state7_ground_truth/` | Manifest SHA-256 `6fb11dbd34d38b43` | `HUMAN_VERIFIED_GT` |
| **State 7 Autonomous Closure** | `67d4ff0` | `state7_v2` (`57` units) | `artifacts/state7_autonomous_closure/20261214_state7_autonomous_v1/` | `49/57` (`85.96%`) blinded agreement; `human_verified=false` | `AI_JUDGED` |
| **State 7 Live `v5` + `G4-11`** | `5bb79bb` / `d3f5666` | `HO20`, `QZ_01..06`, `RM_02..03`, `TUT_01..12`, `G4-11` | `artifacts/state7_live_eval_v5/` | `99` calls / `~307k` res / `186,242` rep; `G4-11 4/4 PASS`; `G4-12/13 FAIL` | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Refinement Live `v6` Targeted** | `2582dbd` / `b959c47` | `RM_02`, `TUT_05`, `TUT_06`, `QZ_01` | `artifacts/state7_live_eval_v6/` | `11` calls / `40,544` res / `22,285` rep; `RM_02` `4` calls `PARTIAL`; `TUT_05/06` `PASS` | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Authorized Live `v7` Evaluation** | `e6132f2` | `TUT_12`, `RM_02..03`, `QZ_01..07`, `HO4-01/06/14/16/20` | `artifacts/state7_live_eval_v7/` | `65` calls / `212,213` res / `125,718` rep; `TUT_12 PASS`, `RM_02 PARTIAL`, `RM_03 FAIL`, Quiz `17/21 (80.95%)` (`G4-12/13 FAIL`), Chat residual `0/5 PASS` (`1 PARTIAL`) | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Authorized Live `v8.1` Quiz** | `7b7e69b` | `QZ_01..06` (stopped at Groq `HTTP 429`) | `artifacts/state7_live_eval_v8/wave2_quiz_core8_v8/` | `47` calls / `144,871` res / `85,116` rep; `24/30 (80%)` yield, `12/12 (100%)` det. PASS, `17/24 (70.83%)` strict PASS (`G4-12/13 FAIL`) | `LIVE PROVIDER` + `AI_JUDGED` (`human_verified=false`) |
| **Academic Baseline Release** | `f1e6468` (`academic-rc-v1`) | Core Stack + Non-Judge E2E | `docs/FINAL_INTEGRATION_VERIFICATION_REPORT.md` | Real Docker Smoke PASS, Real Browser E2E `1/1` PASS, PG16 roles PASS | `REAL INFRASTRUCTURE` + `REAL E2E` |

---

## 6. Git Branch Hygiene Inventory (Phase C7.2 — Read-Only, No Deletions)

| Category | Branches | Recommended Action (Requires PO Approval) |
| :--- | :--- | :--- |
| **Active Release / Work** | `main` (`f1e6468` / `academic-rc-v1`), `feat/final-quality-improvement` (`9e31406`), `chore/final-project-cleanup` | Keep active; open/review PRs toward `main` |
| **Merged into `main`** | `integration/state-6-final`, `feat/state-6-support`, `feat/state-6-coding-workspace`, `feat/state-6-authentication`, `feat/state-6-coding-practice`, `feat/state-5-frontend`, `feat/state-4-re-evaluation`, `feat/state-3-rag-optimization`, `integration/state-1-5-sync` | Candidate for archival/cleanup ONLY after Final Defense |
| **Historical Backup / Legacy** | `origin/backup-main`, `origin/data_preprocessing`, `origin/docker`, `origin/chore/qdrant-config`, `origin/don-dep-ui-frontend`, `origin/feat/*` (week 4–5 & state 2), `origin/fix/*`, `origin/docs/*`, `origin/week5-c2-llm-docmgmt`, `origin/phutrong666777-oss-patch-A-Week04` | Preserve until post-submission archive; do NOT delete before `17/12/2026` |
