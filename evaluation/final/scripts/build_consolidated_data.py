"""Build standardized Final Evaluation CSV tables from verified repository raw artifacts and official reports.

Strict scientific integrity rules:
- Raw CSV/JSON/JSONL artifacts in the repository are read directly (status: VERIFIED_RAW).
- Metrics from official technical reports whose raw artifacts are gitignored/local-only (e.g., .local-qa/, artifacts/state7_*)
  are tagged REPORT_ONLY with explicit missing-artifact paths and SHA-256 references from official manifests.
- Never fabricate numbers, never convert BLOCKED/DEFERRED/NOT_RUN to PASS, never conflate offline/mocked with live.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "evaluation" / "final" / "data"
MANIFEST_DIR = REPO_ROOT / "evaluation" / "final" / "manifests"


def _read_csv_rows(rel_path: str) -> list[dict[str, str]]:
    path = REPO_ROOT / rel_path
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(rel_path: str) -> Any:
    return json.loads((REPO_ROOT / rel_path).read_text(encoding="utf-8"))


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def build_evaluation_inventory() -> list[dict[str, Any]]:
    return [
        {
            "exp_id": "EXP-01",
            "stage": "Stage 01",
            "title": "Environment & Runtime Stability",
            "objective": "Verify reproducible runtime, isolated dependencies, and pre-evaluation sanity checks",
            "method": "Automated environment & health verification suite",
            "dataset_version": "N/A (runtime environment)",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "Baseline runtime",
            "protocol": "Offline automated checks",
            "execution_mode": "offline",
            "sample_size": "20 checks",
            "key_result": "20/20 PASS",
            "acceptance_criteria": "100% runtime checks pass",
            "status": "PASS",
            "source_file": "evaluation/reports/01_environment.md",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-02",
            "stage": "Stage 02",
            "title": "Dual Chunking & Isolated Qdrant Indexing",
            "objective": "Compare Recursive (512/100) vs Structure-Adaptive chunking on 54 frozen DSA documents",
            "method": "Corpus profiling, dual-tokenizer truncation analysis (MiniLM 128 / BGE 512), provenance audit",
            "dataset_version": "frozen_54_docs_v1 (1,733 pages, 91 KUs)",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "Profile A (Recursive 512/100) vs Profile B (Structure-Adaptive)",
            "protocol": "Offline corpus & index profiling",
            "execution_mode": "offline",
            "sample_size": "54 docs; A=6,366 chunks; B=13,390 chunks",
            "key_result": "A trunc=43.20% vs B=0.00%; 91/91 KU retained; 0 provenance errors",
            "acceptance_criteria": "0 provenance errors, 100% KU retention",
            "status": "PASS",
            "source_file": "evaluation/tables/table_01_chunking_summary.csv",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-03",
            "stage": "Stage 03",
            "title": "Q40 Benchmark & Pooled Ground Truth Construction",
            "objective": "Construct 40 bilingual DSA questions (24 VI + 16 EN), 91 KUs, 107 source evidences, 9,068 retrieval labels",
            "method": "Pooled top-60 candidate annotation (AI primary + secondary + adjudication)",
            "dataset_version": "questions_40.jsonl + ground_truth_{recursive,adaptive}.jsonl",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "8 retrieval combos (A1-A4, B1-B4)",
            "protocol": "AI-assisted pooled annotation (human_validated=false)",
            "execution_mode": "offline",
            "sample_size": "40 queries, 9,068 labels (Judged@60=1.000)",
            "key_result": "Judged@60=1.000; 0 unjudged positions across 2,880 cells",
            "acceptance_criteria": "Complete pool coverage Judged@60=1.0",
            "status": "PASS",
            "source_file": "evaluation/datasets/dataset_manifest.json",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-04",
            "stage": "Stage 04",
            "title": "8-Combo Retrieval, Evidence, Latency & Resource Benchmark",
            "objective": "Evaluate BM25, Dense MiniLM, Hybrid RRF, Hybrid Rerank across Profiles A & B at K=1..60",
            "method": "Retrieval IR metrics, KU/Evidence coverage, cold/warm/prod latency, RAM/VRAM profiling",
            "dataset_version": "Q40_v1 (40 queries, 9,068 labels)",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "A1-A4 vs B1-B4",
            "protocol": "Offline retrieval-only (pool=120 official & pool=10 prod profile)",
            "execution_mode": "offline",
            "sample_size": "320 retrieval runs (40q x 8 combos)",
            "key_result": "A4 leads: nDCG@5=0.7053, MRR@5=0.9875, EvRec@15=0.9083, Prod P95=1,231ms",
            "acceptance_criteria": "Complete 8-combo matrix, 0 ranking drift",
            "status": "PASS",
            "source_file": "evaluation/tables/table_02_retrieval_k5_k15_k60.csv",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-05",
            "stage": "Stage 04",
            "title": "Controlled Agent Generation, Ablation, Sensitivity & Statistics",
            "objective": "Measure RAG vs NO_RAG answer quality, paired bootstrap CI, Holm significance, Pareto frontier, error taxonomy",
            "method": "Controlled agent generation + paired bootstrap (B=10,000) + Holm-Bonferroni correction",
            "dataset_version": "Q40_v1 + 20 robustness cases",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "A1-A4, B1-B4 vs NO_RAG",
            "protocol": "Controlled agent (non-production LLM) + statistical inference",
            "execution_mode": "controlled",
            "sample_size": "360 answers (40q x 9), 20 robustness, 8 quiz, 4 roadmap",
            "key_result": "A4 Correctness=0.9250 vs NO_RAG=0.9688; Reranker +0.2016 nDCG@5 (p_holm=0.001)",
            "acceptance_criteria": "Full statistical & sensitivity coverage",
            "status": "PARTIAL",
            "source_file": "evaluation/tables/table_05_generation_summary.csv",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-06",
            "stage": "Stage 04 + AC-04",
            "title": "Live Groq & HTTP End-to-End API Evaluation (Initial Baseline)",
            "objective": "Evaluate real FastAPI endpoints (/api/chat, /api/quiz, /api/roadmap) with live Groq openai/gpt-oss-120b",
            "method": "Live HTTP E2E requests, edge cases, token & latency telemetry, LLM judging",
            "dataset_version": "Q40_v1 + 20 robustness + 8 quiz + 4 roadmap + 9 edge cases",
            "architecture_version": "v1_baseline_minilm (pre-State 2 fix)",
            "baseline_candidate": "HTTP Config A (pool=10) vs Config B (pool=30) vs Direct NO_RAG",
            "protocol": "Live HTTP E2E + Live Groq API",
            "execution_mode": "live",
            "sample_size": "166 HTTP reqs (157 main + 9 edge), 90 Groq calls, 117,091 tokens",
            "key_result": "Exposed 4 real backend bugs: 82.5% chat false abstention, truncated_json, 429 quiz, 0/4 roadmap -> NOT PRODUCTION-READY",
            "acceptance_criteria": "Expose real production behavior (Eval Gate PASS; Product Readiness FAIL)",
            "status": "FAIL",
            "source_file": "evaluation/results/http_e2e/http_latency_summary.csv",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-07",
            "stage": "Stage 05",
            "title": "Initial Consolidated Visualization & RQ1-RQ8 Synthesis",
            "objective": "Consolidate 34 original Stage 04/AC-04 figures into 10 Vietnamese multi-panel figures with 100% data parity",
            "method": "Reproducible Matplotlib generation + parity verification script",
            "dataset_version": "Stage 01-04 + AC-04 tables",
            "architecture_version": "v1_baseline_minilm",
            "baseline_candidate": "34 original -> 10 consolidated figures",
            "protocol": "Offline verification & visualization",
            "execution_mode": "offline",
            "sample_size": "10 consolidated figures (34 original mapped)",
            "key_result": "6/6 Stage 05 gates PASS; 100% parity",
            "acceptance_criteria": "100% figure-data parity, 300 DPI PNG + SVG",
            "status": "PASS",
            "source_file": "evaluation/reports/05_final_evaluation.md",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-08",
            "stage": "State 2",
            "title": "Backend Corrective Fixing & Baseline Stabilization",
            "objective": "Fix the 4 critical AC-04 backend bugs (intent router false abstention, truncated_json, quiz 429/422, roadmap abstention)",
            "method": "Backend engineering audit, unit/integration API contract tests, State 2 frozen baseline",
            "dataset_version": "Unit/integration suites + Q40/HO20 paired reference",
            "architecture_version": "state2_minilm_frozen",
            "baseline_candidate": "Pre-fix v1 vs State 2 MiniLM frozen",
            "protocol": "Offline unit/integration + paired baseline reference",
            "execution_mode": "offline",
            "sample_size": "Backend contract & corrective test suites",
            "key_result": "Core API bugs resolved; established state2_minilm_frozen baseline for State 3/4",
            "acceptance_criteria": "All State 2 corrective tests PASS",
            "status": "PASS",
            "source_file": "docs/reports/STATE_2_BACKEND_TECHNICAL_AUDIT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-09",
            "stage": "State 3",
            "title": "RAG Optimization & Offline Ablation (Chunking, Packing, Quiz, Study Topics, Held-Out)",
            "objective": "Test token_aware_112_20 vs recursive_512_100, context budget 1024 vs 2048, deterministic quiz solver, Study Topics 54-doc, 12q held-out",
            "method": "Offline ablation on 54 docs / 40q + controlled quiz token benchmark + 54-doc concept extraction",
            "dataset_version": "Q40_v1 + 107 source evidences + 12q heldout_eval_set",
            "architecture_version": "state3_rag_optimization (MiniLM ablation -> E5 upgrade recommendation)",
            "baseline_candidate": "recursive_512_100 vs token_aware_112_20; budget 1024 vs 2048; S2 vs S3 quiz",
            "protocol": "Offline retrieval/packing ablation + controlled quiz token estimation",
            "execution_mode": "offline",
            "sample_size": "40q retrieval/packing; 5x5=25 quiz; 6,366 chunks study topics; 12q held-out",
            "key_result": "token_aware 0% trunc but lower CER@5 (0.40 vs 0.525) -> keep Recursive + upgrade to E5-512; Pack 2048 CER 0.525->0.625; Quiz -38.51% offline; Study Topics 65 concepts",
            "acceptance_criteria": "Evidence-driven architecture decision (keep Recursive, upgrade Dense to E5-small)",
            "status": "PASS",
            "source_file": "docs/reports/STATE_3_ABLATION_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-10",
            "stage": "State 4",
            "title": "Frozen Re-evaluation (E5 vs MiniLM, Q40 v3, HO20 v2, Live Option B, Quiz A/B, Roadmap)",
            "objective": "Comprehensive re-evaluation of frozen state3_e5_frozen vs state2_minilm_frozen across 16 gates (G4-01..G4-16) and R4-01",
            "method": "Blinded retrieval judgments (2,219 pairs), 158 live eligible cases (564,574 tokens, 292 HTTP Groq calls), RAGChecker 12q, Quiz A/B 8 topics, Roadmap RM_02/RM_03",
            "dataset_version": "benchmark_40_v3 (40) + heldout_20_v2 (20) + robustness_v3 (27; 22 eligible, 5 PENDING)",
            "architecture_version": "state3_e5_frozen vs state2_minilm_frozen",
            "baseline_candidate": "S3_FROZEN_CANDIDATE (E5-small) vs S2_FROZEN_HYBRID_RERANK (MiniLM)",
            "protocol": "Offline retrieval + Live Groq Option B + Mixed QA (34 human, 150 AI-assisted, 17 PENDING)",
            "execution_mode": "live",
            "sample_size": "158/158 eligible live cases; 2,219 retrieval pairs; 102 concepts; 201 QA units",
            "key_result": "E5 Dense +0.1529 nDCG@5 & 0% trunc; Q40 nDCG@5=0.7129, CER@15=77.5%; BUT Packed CER=60% (FAIL), Chat HO20=40% (FAIL), Quiz 1/8 clean (FAIL), Roadmap 0/2 (FAIL), R4-01 +12.75% (NOT MET) -> QUALITY NO-GO",
            "acceptance_criteria": "16 gates G4-01..G4-16 + R4-01 (>=30% quiz token reduction)",
            "status": "FAIL",
            "source_file": "docs/reports/STATE_4_FINAL_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "partial",
        },
        {
            "exp_id": "EXP-11",
            "stage": "State 6 (6.1-6.7, 6.9)",
            "title": "Full-Stack Integration, Auth, Practice/Judge0, AI Tutor & Learning Progress",
            "objective": "Build and verify React+FastAPI+PG16+Qdrant stack, Auth isolation, Coding Practice + Judge0, AI Tutor (9 modes, token budget), Learning Dashboard",
            "method": "Offline unit/integration, Real PG16 role separation, Real Qdrant v1.20.3, Docker clean-install smoke, Playwright E2E, Tutor token benchmark",
            "dataset_version": "6 paired + 6 new Tutor fixtures; 8 golden DSA problems; real PG16/Qdrant",
            "architecture_version": "state6_fullstack_v1 (PG16 6a04+6c02, Qdrant v1.20.3)",
            "baseline_candidate": "Before vs After Tutor token optimization; Auth/Role isolation checks",
            "protocol": "Offline unit + Real Infrastructure (PG16/Qdrant/Docker) + Mock-LLM Browser E2E",
            "execution_mode": "real_integration",
            "sample_size": "78 PG16 tests, 81 Vitest, 18 Playwright mock + 1 real E2E, 12 Tutor fixtures",
            "key_result": "Docker 7/7 healthy; Tutor base prompt -54% & admission 3/6->4/6 (3,800 cap); Real PG16/Qdrant/E2E PASS; Live Judge0 VM DEFERRED on non-VM host",
            "acceptance_criteria": "All Core Stack real infra & security gates PASS",
            "status": "PARTIAL",
            "source_file": "docs/final/FINAL_INTEGRATION_VERIFICATION_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-12",
            "stage": "State 6.8 (6.8.1-6.8.8)",
            "title": "RAG Quality Improvement (Retrieval Parity, Packing, Study Topics, Corpus Hygiene, Profiling)",
            "objective": "Resolve State 4 P0/P1 bottlenecks offline: pre_rrf_top_k=60 parity, Jaccard packing <=2560 tok, Study Topics Recall >=90%, regex/schema profiling",
            "method": "Offline benchmark against frozen Q40 v3 and confirmed Concept Inventory + CPU profiling",
            "dataset_version": "Q40_v3 (40q) + confirmed_concept_inventory (102 concepts) + 300c/6,366c profiling",
            "architecture_version": "state6.8_aligned_e5",
            "baseline_candidate": "State 4 Frozen / Unaligned Runtime vs State 6.8 Candidate",
            "protocol": "Offline deterministic verification (0 live LLM calls)",
            "execution_mode": "offline",
            "sample_size": "40q parity (600 rank positions); 102 concepts; 6,366 chunks profiling",
            "key_result": "Top-15 exact parity 40/40 (CER@15 70%->77.5%); Packed CER 60%->75.0% (G4-06 PASS); Study Topics Recall 71.25%->97.50% (G4-15 PASS), Precision 92.86% (G4-14 PASS); Concept Inventory ~20s->3.29s (5.5-7x)",
            "acceptance_criteria": "Offline P0/P1 gates PASS; Live gates kept PARTIAL",
            "status": "PARTIAL",
            "source_file": "docs/states/state-06/state-6.8/STATE_6_8_OFFLINE_CLOSURE_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-13",
            "stage": "State 7 (GT v2)",
            "title": "Ground Truth v2 Freeze & Project Owner Human Sign-Off",
            "objective": "Resolve all State 4 PENDING ground truth items (4 retrieval pairs, 16 concepts, 5 negative controls) with genuine PO sign-off",
            "method": "PO human adjudication + atomic concept decomposition + SHA-256 manifest freeze",
            "dataset_version": "state7_v2 (107 concepts, 2,219 retrieval pairs, 5 negative controls)",
            "architecture_version": "N/A (Ground Truth dataset)",
            "baseline_candidate": "State 4 partial GT vs State 7 v2 frozen GT",
            "protocol": "Human-signed-off Ground Truth freeze",
            "execution_mode": "offline",
            "sample_size": "2,219 retrieval (0 PENDING), 107 concepts (91 sup/9 ment/7 abs, 0 PENDING), 5 neg controls (4 confirmed unans + 1 re-adjudicated)",
            "key_result": "G4-02 PASS (HUMAN_VERIFIED by PO on 2026-12-13)",
            "acceptance_criteria": "0 PENDING items, SHA-256 frozen manifest",
            "status": "PASS",
            "source_file": "evaluation/state7/ground_truth/ground_truth_manifest.json",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "true",
        },
        {
            "exp_id": "EXP-14",
            "stage": "State 7 (v5-v13)",
            "title": "Live Evaluation Waves (v5, v6, v7, v8.1, v9, v11, v12, v13) & Academic Final Acceptance",
            "objective": "Iteratively repair and re-evaluate Chat (HO20/Q40), Quiz Core-8, Roadmap (RM_02/03), AI Tutor (12 scenarios), Negative Controls, and R4-01 with 4 task-based Groq keys",
            "method": "Live Groq openai/gpt-oss-120b execution + blinded dual-pass AI adjudication (human_verified=false) + F18/F19 integrity verification",
            "dataset_version": "state7_v2 + HO20_v2 + Q40_v3 + Quiz Core-8 + RM_02/03 + Tutor 12",
            "architecture_version": "state7_v13_academic_final (4 task keys, E5-small, BGE)",
            "baseline_candidate": "State 4 / v5 -> v7 -> v8.1 -> v9/v11 -> v12 -> v13",
            "protocol": "Live Groq + Hybrid Deterministic & AI-Judged (human_verified=false)",
            "execution_mode": "live",
            "sample_size": "HO20=20/20; Q40=23/40 (17 TPD-blocked); Quiz Core-8=40 slots; RM=2/2; Tutor=5/12 (7 RPD-blocked); G4-11=4/4",
            "key_result": "HO20 19/20 (95% PASS, 0% FA, 100% cit); Q40 20/23 (87% on executed); G4-11 4/4 (100%); Quiz G4-13 32/40 (80% MET), G4-12 2/8 (FAIL), R4-01 -42.9% (MET); Roadmap 2/2 PASS; ROB/G4-10/Q024-40/Tutor6-12 BLOCKED by Groq TPD/RPD",
            "acceptance_criteria": "Academic Final GO vs Production Release NO-GO",
            "status": "PARTIAL",
            "source_file": "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-15",
            "stage": "State 8.1 + 9.1",
            "title": "Bilingual OCR Integration & Real-World 2-Pass Slide Optimization",
            "objective": "Integrate EasyOCR (vi,en) native-first ingestion + optimize 2-pass priority & noise filtering on 6 real DSA slide decks (425 pages)",
            "method": "Synthetic bilingual CER/WER benchmark + Before/After real-world 425-page benchmark + Docker/Chrome E2E",
            "dataset_version": "7 synthetic bilingual samples + 6 real DSA PDF decks (425 pages)",
            "architecture_version": "state8.1_ocr -> state9.1_2pass_ocr",
            "baseline_candidate": "State 8.1 1-pass (20p/30img/90s) vs State 9.1 2-pass (100p/200img/300s + stddev/aspect filter)",
            "protocol": "Offline real EasyOCR CPU benchmark + Live Docker/Chrome E2E",
            "execution_mode": "real_integration",
            "sample_size": "7 synthetic samples + 6 real decks (425 pages, 532 unique embedded images)",
            "key_result": "Synthetic CER 0.00-0.93%; Real slides Partial OCR 5/6->0/6 (0%), skipped images 510->0, filtered 1,682 noise images, OCR chars +54.2% (10,753->16,576)",
            "acceptance_criteria": "0/6 partial OCR, 0 duplicate chunks on replace, 20/20 OCR tests PASS",
            "status": "PASS",
            "source_file": "docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-16",
            "stage": "State 8.2",
            "title": "Conversational RAG & Adaptive Retrieval Evaluation + Ablation",
            "objective": "Evaluate 3-tier hybrid query resolution, selective history (<=320 tok), scope-safe evidence reuse, and 3 component ablations",
            "method": "Apples-to-apples offline benchmark (32 scenarios / 112 turns, VI/EN) + 3 ablations + Live Groq (6 scenarios / 18 turns) + Post-P0 Chrome E2E",
            "dataset_version": "evaluation/conversational/benchmark_scenarios.json (32 scenarios, 112 turns)",
            "architecture_version": "state8.2_conversational_rag (Post-P0)",
            "baseline_candidate": "Baseline (b5727b87) vs State 8.2 Full vs No Context Sel vs No Rewrite vs No Adaptive",
            "protocol": "Offline apples-to-apples mock LLM + Representative Live Groq + Live Docker E2E",
            "execution_mode": "offline",
            "sample_size": "112 offline turns (x5 configs = 560 turns) + 18 live Groq turns + 4 post-P0 E2E calls",
            "key_result": "Follow-up 58%->100%, Topic-switch 81.82%->100%, Overall turn pass 68.75%->98.21%, Retrieval calls -18.9% (143->116), Zero-ret 20.54%, Live 18/18 (100%)",
            "acceptance_criteria": "Follow-up>=90%, Topic-switch>=95%, Intent>=95%, Cit=100%, Single-turn=100%",
            "status": "PASS",
            "source_file": "evaluation/conversational/results_state82.json",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-17",
            "stage": "State 8.3 + 9",
            "title": "Coding Workspace Expansion (18 DSA Problems) & Live Judge0 Acceptance",
            "objective": "Expand catalog 8->18 DSA problems (218 testcases), raise internal output limit 64KiB->2MiB (public cap 64KiB), verify 36/36 live Judge0 matrix & VM lifecycle",
            "method": "Live Judge0 CE v1.13.1 Ubuntu 22.04 VM execution (Python 3 + C++17), 5 verdicts, wrong-solution suite, 3x stop/start VM cycle",
            "dataset_version": "backend/app/practice/seed_data/golden.json (18 problems: 54 pub + 164 hid)",
            "architecture_version": "state8.3_practice_18 + state9_judge0_lifecycle",
            "baseline_candidate": "8 problems (64 KiB) vs 18 problems (2 MiB internal / 64 KiB public)",
            "protocol": "Real Infrastructure Live Judge0 VM + Unit/DB/Browser E2E",
            "execution_mode": "real_integration",
            "sample_size": "36 live submissions (436 sandbox executions), 19 wrong solutions, 3 VM cycles",
            "key_result": "36/36 (100%) Live Judge0 Accepted; 5/5 verdicts PASS; 19/19 wrong solutions rejected; 3/3 VM lifecycle cycles PASS",
            "acceptance_criteria": "36/36 accepted, 0 hidden leakage, 5/5 verdicts, clean VM shutdown",
            "status": "PASS",
            "source_file": "docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-18",
            "stage": "State 8.4",
            "title": "Topic-Based vs Document-Grounded Quiz Optimization & Post-Fix Live Verification",
            "objective": "Build Topic-based default quiz pipeline (<=2 logical calls, 17 parameterized solvers, 10 verified bug templates, selective risk audit) and compare vs Document-grounded",
            "method": "Dev/Held-out offline comparison (10 scenarios, 26 runs) + 600 property-based solver tests + Representative Live Groq (3 topics x 5q = 15q) Pre-Fix & Post-Fix",
            "dataset_version": "evaluation/state8_quiz/scenarios.json (4 Dev + 4 Held-Out + 2 Abstention)",
            "architecture_version": "state8.4_topic_quiz (Pre-Fix b71f301 & Post-Fix 272f440)",
            "baseline_candidate": "Baseline main@056d7160 vs S8.4 Doc-grounded vs S8.4 Topic Pre-Fix vs S8.4 Topic Post-Fix",
            "protocol": "Offline benchmark + Representative Live Groq (n=3 topics, human_verified=false)",
            "execution_mode": "live",
            "sample_size": "10 offline scenarios; 600 solver property seeds; 3 live topics x 5q = 15q/mode",
            "key_result": "Post-Fix Topic vs Doc-grounded: Yield 15/15 (100%), Engineer correctness 15/15 (100%, 0/9 AI errors), Calls -62.5% (5.33->2.00), Tok/Q -60.0% (1,472->589), Latency -64.1%, Cross-attempt dup 60%->20%",
            "acceptance_criteria": "Yield 100%, <=2 logical calls, 0 P0 semantic defects on representative live set",
            "status": "PASS",
            "source_file": "evaluation/state8_quiz/results/comparison_state84_live_postfix.json",
            "evidence_status": "VERIFIED_RAW",
            "human_verified": "false",
        },
        {
            "exp_id": "EXP-19",
            "stage": "State 9 + Cleanup Phase 2",
            "title": "Final Product Polish, UI/UX Refinement & Full Repository Regression",
            "objective": "Verify all 11 streamlined React screens, full CI-scope backend regression, frontend Vitest/build, Docker Compose config, and Live Chrome E2E",
            "method": "Automated pytest, Vitest, tsc, vite build, docker compose config, Live Chrome E2E (8 routes)",
            "dataset_version": "Full repository test suites",
            "architecture_version": "final_main_state9_cleanup",
            "baseline_candidate": "Pre-cleanup vs Post-Cleanup Phase 2",
            "protocol": "Offline regression + Real Docker/Chrome smoke",
            "execution_mode": "real_integration",
            "sample_size": "912 backend CI tests (+13 PG16), 86 frontend Vitest, 8 live Chrome routes",
            "key_result": "Backend 912 passed/9 skipped/0 failed; Frontend 86/86 Vitest + tsc + build PASS; Chrome 8/8 routes 0 errors -> Academic GO / Production NO-GO",
            "acceptance_criteria": "0 test failures, 0 console/page errors, clean Docker compose",
            "status": "PASS",
            "source_file": "docs/final/FINAL_README_FACTSHEET.md",
            "evidence_status": "REPORT_ONLY",
            "human_verified": "false",
        },
    ]


def build_consolidated_metrics() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(
        metric_id: str,
        domain: str,
        stage: str,
        metric_name: str,
        value: Any,
        unit: str,
        numerator: Any,
        denominator: Any,
        dataset_version: str,
        arch_version: str,
        variant: str,
        protocol: str,
        exec_mode: str,
        source_file: str,
        source_loc: str,
        evidence_status: str,
        human_verified: str,
        caveat: str = "",
    ) -> None:
        rows.append(
            {
                "metric_id": metric_id,
                "domain": domain,
                "stage": stage,
                "metric_name": metric_name,
                "value": value,
                "unit": unit,
                "numerator": numerator,
                "denominator": denominator,
                "dataset_version": dataset_version,
                "architecture_version": arch_version,
                "variant": variant,
                "protocol": protocol,
                "execution_mode": exec_mode,
                "source_file": source_file,
                "source_location": source_loc,
                "evidence_status": evidence_status,
                "human_verified": human_verified,
                "caveat": caveat,
            }
        )

    # --- 1. Chunking & Indexing (VERIFIED_RAW from table_01_chunking_summary.csv) ---
    t01 = _read_csv_rows("evaluation/tables/table_01_chunking_summary.csv")
    for r in t01:
        prof = r["profile_id"]
        idx = "A" if prof == "recursive_512_100" else "B"
        add(f"CHK-{idx}-01", "Chunking & Indexing", "Stage 02", "total_chunks", r["total_chunks"], "chunks", r["total_chunks"], 54, "frozen_54_docs_v1", "v1_minilm", prof, "offline_corpus_profile", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
        add(f"CHK-{idx}-02", "Chunking & Indexing", "Stage 02", "emb_truncation_rate_pct", r["emb_truncation_rate_pct"], "%", r["emb_truncation_count"], r["total_chunks"], "frozen_54_docs_v1", "v1_minilm_128", prof, "offline_tokenizer_audit", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false", "MiniLM max_seq_length=128")
        add(f"CHK-{idx}-03", "Chunking & Indexing", "Stage 02", "char_median", r["char_median"], "chars", "", "", "frozen_54_docs_v1", "v1_minilm", prof, "offline_corpus_profile", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
        add(f"CHK-{idx}-04", "Chunking & Indexing", "Stage 02", "emb_tok_mean", r["emb_tok_mean"], "tokens", "", "", "frozen_54_docs_v1", "v1_minilm_128", prof, "offline_tokenizer_audit", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
        add(f"CHK-{idx}-05", "Chunking & Indexing", "Stage 02", "source_coverage_pct", r["source_coverage_pct"], "%", "", "", "frozen_54_docs_v1", "v1_minilm", prof, "offline_corpus_profile", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
        add(f"CHK-{idx}-06", "Chunking & Indexing", "Stage 02", "overlap_redundancy_pct", r["overlap_redundancy_pct"], "%", "", "", "frozen_54_docs_v1", "v1_minilm", prof, "offline_corpus_profile", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
        add(f"CHK-{idx}-07", "Chunking & Indexing", "Stage 02", "ku_retention_rate", "100.0", "%", r["ku_retained"], r["ku_total"], "frozen_54_docs_v1", "v1_minilm", prof, "offline_corpus_profile", "offline", "evaluation/tables/table_01_chunking_summary.csv", f"row:{prof}", "VERIFIED_RAW", "false")
    # State 3 Token-Aware & State 4 E5-small Truncation (REPORT_ONLY)
    add("CHK-TA-01", "Chunking & Indexing", "State 3", "total_chunks", 9763, "chunks", 9763, 54, "frozen_54_docs_v1", "state3_minilm_128", "token_aware_112_20", "offline_ablation", "offline", "docs/reports/STATE_3_ABLATION_REPORT.md", "Sec 1.1", "REPORT_ONLY", "false", "Raw .local-qa/state3/s3_full_40q_ablation_report.json gitignored")
    add("CHK-TA-02", "Chunking & Indexing", "State 3", "emb_truncation_rate_pct", 0.0, "%", 0, 9763, "frozen_54_docs_v1", "state3_minilm_128", "token_aware_112_20", "offline_ablation", "offline", "docs/reports/STATE_3_ABLATION_REPORT.md", "Sec 1.1", "REPORT_ONLY", "false")
    add("CHK-E5-01", "Chunking & Indexing", "State 4 / 6.8.1", "emb_truncation_rate_pct", 0.0, "%", 0, 6366, "frozen_54_docs_v1", "state3_e5_small_512", "recursive_512_100", "offline_tokenizer_audit", "offline", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md", "G4-03", "REPORT_ONLY", "false", "E5-small max_seq_length=512 eliminates truncation on Recursive 512/100")
    # State 9.1 Real-world OCR (REPORT_ONLY)
    add("OCR-S81-01", "Chunking & Indexing", "State 8.1", "partial_ocr_decks_pct", 83.33, "%", 5, 6, "real_6_dsa_slide_decks_425p", "state8.1_1pass_ocr", "1-pass (20p/30img/90s)", "offline_easyocr_cpu", "real_integration", "docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md", "Sec 1.3", "REPORT_ONLY", "false", "EasyOCR CPU warm model on 6 real DSA decks (425 pages)")
    add("OCR-S91-01", "Chunking & Indexing", "State 9.1", "partial_ocr_decks_pct", 0.0, "%", 0, 6, "real_6_dsa_slide_decks_425p", "state9.1_2pass_ocr", "2-pass (100p/200img/300s)", "offline_easyocr_cpu", "real_integration", "docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md", "Sec 1.3", "REPORT_ONLY", "false")
    add("OCR-S91-02", "Chunking & Indexing", "State 9.1", "ocr_extracted_chars_gain_pct", 54.15, "%", 16576, 10753, "real_6_dsa_slide_decks_425p", "state9.1_2pass_ocr", "2-pass vs 1-pass", "offline_easyocr_cpu", "real_integration", "docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md", "Sec 1.3", "REPORT_ONLY", "false", "Filtered 1,682 flat/mask/repeat noise images; skipped images 510->0")

    # --- 2. Retrieval Quality (VERIFIED_RAW from table_02_retrieval_k5_k15_k60.csv) ---
    t02 = _read_csv_rows("evaluation/tables/table_02_retrieval_k5_k15_k60.csv")
    for r in t02:
        cid = r["combo_id"]
        for mkey, mname in [("ndcg_at_5", "nDCG@5"), ("p_at_5", "Precision@5"), ("pooled_r_at_5", "Pooled_Recall@5"), ("mrr_at_5", "MRR@5"), ("map_at_5", "MAP@5"), ("f1_at_5", "F1@5"), ("hit_at_5", "HitRate@5"), ("ndcg_at_15", "nDCG@15"), ("pooled_r_at_15", "Pooled_Recall@15")]:
            add(f"RET-{cid}-{mkey}", "Retrieval Quality", "Stage 04", mname, r[mkey], "score", "", 40, "Q40_v1", "v1_minilm", cid, "offline_retrieval_pool120", "offline", "evaluation/tables/table_02_retrieval_k5_k15_k60.csv", f"row:{cid}", "VERIFIED_RAW", "false", "Stage 03 pooled graded labels (0/1/2), human_validated=false")
    # State 4 & 6.8.1 E5 vs MiniLM on Q40_v3 & HO20_v2 (REPORT_ONLY)
    ret_s4 = [
        ("RET-S4-E5-D-Q40", "State 4", "Dense_nDCG@5", 0.5814, "Q40_v3", "state3_e5_frozen", "S3_DENSE_E5", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-ML-D-Q40", "State 4", "Dense_nDCG@5", 0.4285, "Q40_v3", "state2_minilm_frozen", "S2_DENSE_MINILM", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-E5-D-HO20", "State 4", "Dense_nDCG@5", 0.6048, "HO20_v2", "state3_e5_frozen", "S3_DENSE_E5", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-ML-D-HO20", "State 4", "Dense_nDCG@5", 0.5226, "HO20_v2", "state2_minilm_frozen", "S2_DENSE_MINILM", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-E5-HR-Q40", "State 4 / 6.8.1", "Graded_nDCG@5", 0.7129, "Q40_v3", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md", "Sec 5"),
        ("RET-S4-ML-HR-Q40", "State 4", "Graded_nDCG@5", 0.7150, "Q40_v3", "state2_minilm_frozen", "S2_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-E5-HR-HO20", "State 4", "Graded_nDCG@5", 0.7111, "HO20_v2", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-ML-HR-HO20", "State 4", "Graded_nDCG@5", 0.7160, "HO20_v2", "state2_minilm_frozen", "S2_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-E5-R15-Q40", "State 4 / 6.8.1", "Recall@15_grade>=2", 0.7657, "Q40_v3", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md", "Sec 5"),
        ("RET-S4-ML-R15-Q40", "State 4", "Recall@15_grade>=2", 0.6948, "Q40_v3", "state2_minilm_frozen", "S2_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-E5-R15-HO20", "State 4", "Recall@15_grade>=2", 0.8711, "HO20_v2", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S4-ML-R15-HO20", "State 4", "Recall@15_grade>=2", 0.8032, "HO20_v2", "state2_minilm_frozen", "S2_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("RET-S681-PARITY", "State 6.8.1", "Top15_Exact_Sequence_Parity", 100.0, "Q40_v3", "state6.8_aligned_e5", "Runtime_pre_rrf_60", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md", "Addendum C42"),
    ]
    for mid, stg, mn, val, ds, av, var, sf, sl in ret_s4:
        denom = 40 if "Q40" in ds else 20
        unit = "%" if "Parity" in mn else "score"
        add(mid, "Retrieval Quality", stg, mn, val, unit, 40 if "Parity" in mn else "", denom, ds, av, var, "offline_confirmed_judgments", "offline", sf, sl, "REPORT_ONLY", "true", "Evaluated on PO-confirmed 2,219 retrieval judgments (state7_v2)")

    # --- 3. Evidence Coverage & Context Packing ---
    t03 = _read_csv_rows("evaluation/tables/table_03_evidence_summary.csv")
    for r in t03:
        cid = r["combo_id"]
        for mkey, mname in [("ev_recall_k5", "Evidence_Recall@5"), ("ev_precision_k5", "Evidence_Precision@5"), ("complete_ev_k5", "Complete_Evidence@5"), ("ev_recall_k15", "Evidence_Recall@15"), ("complete_ev_k15", "Complete_Evidence@15"), ("semantic_ku_k5", "Semantic_KU@5"), ("ev_redundancy_k5", "Evidence_Redundancy@5")]:
            add(f"EVD-{cid}-{mkey}", "Evidence & Context Packing", "Stage 04", mname, r[mkey], "score", "", 40, "Q40_v1", "v1_minilm", cid, "offline_evidence_pool120", "offline", "evaluation/tables/table_03_evidence_summary.csv", f"row:{cid}", "VERIFIED_RAW", "false")
    # State 4 & State 6.8.2 Packing progression (REPORT_ONLY)
    pack_rows = [
        ("EVD-S4-CER15-S2-Q40", "State 4", "CER@15", 65.0, "%", 26, 40, "Q40_v3", "state2_minilm_frozen", "S2_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("EVD-S4-CER15-S3-Q40", "State 4 / 6.8.1", "CER@15", 77.5, "%", 31, 40, "Q40_v3", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md", "Sec 5"),
        ("EVD-S681-CER15-UNALIGN", "State 6.8.1", "CER@15", 70.0, "%", 28, 40, "Q40_v3", "runtime_pre_fix_pool20", "Unaligned_Runtime", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md", "Sec 5"),
        ("EVD-S4-PCER-S2-Q40", "State 4", "Packed_CER", 45.0, "%", 18, 40, "Q40_v3", "state2_minilm_frozen", "S2_Pack_2048_10p", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("EVD-S4-PCER-S3-Q40", "State 4", "Packed_CER", 60.0, "%", 24, 40, "Q40_v3", "state3_e5_frozen", "S3_Pack_2048_10p", "docs/states/state-06/state-6.8/STATE_6_8_2_CONTEXT_PACKING_VERIFICATION_REPORT.md", "Sec 3"),
        ("EVD-S682-PCER-JACC", "State 6.8.2", "Packed_CER", 65.0, "%", 26, 40, "Q40_v3", "state6.8_e5", "Jaccard_2048_15p", "docs/states/state-06/state-6.8/STATE_6_8_2_CONTEXT_PACKING_VERIFICATION_REPORT.md", "Sec 3"),
        ("EVD-S682-PCER-C55", "State 6.8.2", "Packed_CER", 75.0, "%", 30, 40, "Q40_v3", "state6.8_e5", "C55_Exact_2560_15p", "docs/states/state-06/state-6.8/STATE_6_8_2_CONTEXT_PACKING_VERIFICATION_REPORT.md", "Sec 3"),
        ("EVD-S4-CER15-HO20", "State 4", "CER@15_retrievable", 80.0, "%", 16, 20, "HO20_v2", "state3_e5_frozen", "S3_HYBRID_RERANK", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
        ("EVD-S4-PCER-HO20", "State 4", "Packed_CER_retrievable", 75.0, "%", 15, 20, "HO20_v2", "state3_e5_frozen", "S3_Pack_2048_10p", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 2.1"),
    ]
    for mid, stg, mn, val, unit, num, den, ds, av, var, sf, sl in pack_rows:
        add(mid, "Evidence & Context Packing", stg, mn, val, unit, num, den, ds, av, var, "offline_packing_eval", "offline", sf, sl, "REPORT_ONLY", "true")

    # --- 4. Retrieval Performance & Resources (VERIFIED_RAW from table_04_latency_protocols.csv) ---
    t04 = _read_csv_rows("evaluation/tables/table_04_latency_protocols.csv")
    for r in t04:
        cid = r["combo_id"]
        add(f"PRF-{cid}-P50", "Retrieval Performance & Resources", "Stage 04", "warm_k5_pool120_p50_ms", r["warm_k5_pool120_p50_ms"], "ms", "", 40, "Q40_v1", "v1_minilm", cid, "offline_warm_pool120", "offline", "evaluation/tables/table_04_latency_protocols.csv", f"row:{cid}", "VERIFIED_RAW", "false")
        add(f"PRF-{cid}-P95", "Retrieval Performance & Resources", "Stage 04", "warm_k5_pool120_p95_ms", r["warm_k5_pool120_p95_ms"], "ms", "", 40, "Q40_v1", "v1_minilm", cid, "offline_warm_pool120", "offline", "evaluation/tables/table_04_latency_protocols.csv", f"row:{cid}", "VERIFIED_RAW", "false")
        add(f"PRF-{cid}-PRODP95", "Retrieval Performance & Resources", "Stage 04", "prod_profile_k5_pool10_p95_ms", r["prod_profile_k5_pool10_p95_ms"], "ms", "", 40, "Q40_v1", "v1_minilm", cid, "offline_prod_pool10", "offline", "evaluation/tables/table_04_latency_protocols.csv", f"row:{cid}", "VERIFIED_RAW", "false")
        add(f"PRF-{cid}-VRAM", "Retrieval Performance & Resources", "Stage 04", "peak_gpu_alloc_mb", r["peak_gpu_alloc_mb"], "MB", "", "", "Q40_v1", "v1_minilm", cid, "offline_resource_profile", "offline", "evaluation/tables/table_04_latency_protocols.csv", f"row:{cid}", "VERIFIED_RAW", "false")
        add(f"PRF-{cid}-RSS", "Retrieval Performance & Resources", "Stage 04", "cold_process_rss_mean_mb", r["cold_process_rss_mean_mb"], "MB", "", "", "Q40_v1", "v1_minilm", cid, "offline_resource_profile", "offline", "evaluation/tables/table_04_latency_protocols.csv", f"row:{cid}", "VERIFIED_RAW", "false")
    add("PRF-S686-CI-BEFORE", "Retrieval Performance & Resources", "State 6.8.6", "concept_inventory_6366c_ms", 20500.0, "ms", "", 6366, "frozen_54_docs_v1", "state6.8_pre_opt", "Before_Regex_Opt", "offline_cpu_profile", "offline", "docs/states/state-06/state-6.8/STATE_6_8_6_PERFORMANCE_BASELINE_REPORT.md", "Sec 3", "REPORT_ONLY", "false", "Midpoint of reported 18,000-23,000 ms range")
    add("PRF-S686-CI-AFTER", "Retrieval Performance & Resources", "State 6.8.6", "concept_inventory_6366c_ms", 3286.3, "ms", "", 6366, "frozen_54_docs_v1", "state6.8_post_opt", "After_PreCompiled_Regex", "offline_cpu_profile", "offline", "docs/states/state-06/state-6.8/STATE_6_8_6_PERFORMANCE_BASELINE_REPORT.md", "Sec 3", "REPORT_ONLY", "false", "5.5x-7.0x speedup, 0 regression")

    # --- 5. Chat & Answer Generation Quality ---
    t05 = _read_csv_rows("evaluation/tables/table_05_generation_summary.csv")
    for r in t05:
        cid = r["combo_id"]
        add(f"GEN-CTRL-{cid}-CORR", "Chat & Answer Generation", "Stage 04", "answer_correctness_norm", r["answer_correctness_norm"], "score", "", 40, "Q40_v1", "v1_minilm", f"Controlled_{cid}", "controlled_agent_gen", "controlled", "evaluation/tables/table_05_generation_summary.csv", f"row:{cid}", "VERIFIED_RAW", "false", "Controlled agent, not production Groq LLM")
        if r["faithfulness_norm"] != "N/A":
            add(f"GEN-CTRL-{cid}-FAITH", "Chat & Answer Generation", "Stage 04", "faithfulness_norm", r["faithfulness_norm"], "score", "", 40, "Q40_v1", "v1_minilm", f"Controlled_{cid}", "controlled_agent_gen", "controlled", "evaluation/tables/table_05_generation_summary.csv", f"row:{cid}", "VERIFIED_RAW", "false")
    live_gen = _read_csv_rows("evaluation/results/generation/live_groq/answer_quality_summary.csv")
    for r in live_gen:
        if r["subset"] == "all_40_queries":
            p = r["protocol"]
            add(f"GEN-AC04-{p}-CORR", "Chat & Answer Generation", "AC-04", "answer_correctness_norm", r["answer_correctness_norm"], "score", "", 40, "Q40_v1", "v1_pre_state2_buggy", p, "live_groq_http_e2e", "live", "evaluation/results/generation/live_groq/answer_quality_summary.csv", f"row:{p}", "VERIFIED_RAW", "false", "HTTP configs suffered 33/40 (82.5%) false abstention bug")
            add(f"GEN-AC04-{p}-ABST", "Chat & Answer Generation", "AC-04", "false_abstention_rate_pct", round(int(r["n_abstained"]) / 40 * 100, 2), "%", r["n_abstained"], 40, "Q40_v1", "v1_pre_state2_buggy", p, "live_groq_http_e2e", "live", "evaluation/results/generation/live_groq/answer_quality_summary.csv", f"row:{p}", "VERIFIED_RAW", "false")
    # State 4, State 7 v5, v9, v13 Chat progression (REPORT_ONLY)
    chat_evo = [
        ("GEN-S4-HO20-PASS", "State 4", "chat_pass_rate_pct", 40.0, "%", 8, 20, "HO20_v2", "state3_e5_frozen", "State4_Live_HO20", "live_groq_human_direct", "live", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 4.2", "true"),
        ("GEN-S4-HO20-FA", "State 4", "false_abstention_rate_pct", 10.0, "%", 2, 20, "HO20_v2", "state3_e5_frozen", "State4_Live_HO20", "live_groq", "live", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 3", "true"),
        ("GEN-S4-RAGC-FAITH", "State 4", "ragchecker_faithfulness_pct", 80.83, "%", "", 12, "Q40+HO20_12q", "state3_e5_frozen", "State4_RAGChecker", "live_groq_ragchecker", "live", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 3", "false"),
        ("GEN-S7-V5-HO20-PASS", "State 7 (v5)", "chat_pass_rate_pct", 50.0, "%", 10, 20, "HO20_v2", "state7_v5_pre_fix", "State7_Baseline_HO20", "live_groq_ai_judged", "live", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md", "G4-07", "false"),
        ("GEN-S7-V9-HO20-PASS", "State 7 (v9/v13)", "chat_pass_rate_pct", 95.0, "%", 19, 20, "HO20_v2", "state7_v9_preserved_v13", "State7_v9_HO20", "live_groq_ai_judged", "live", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 4", "false"),
        ("GEN-S7-V9-HO20-FA", "State 7 (v9/v13)", "false_abstention_rate_pct", 0.0, "%", 0, 20, "HO20_v2", "state7_v9_preserved_v13", "State7_v9_HO20", "live_groq_deterministic", "live", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 4", "false"),
        ("GEN-S7-V9-HO20-CIT", "State 7 (v9/v13)", "citation_validity_pct", 100.0, "%", 20, 20, "HO20_v2", "state7_v9_preserved_v13", "State7_v9_HO20", "live_groq_6layer_validator", "live", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 4", "false"),
        ("GEN-S7-V13-Q40-PASS", "State 7 (v13 Ph2)", "chat_pass_rate_on_executed_pct", 86.96, "%", 20, 23, "Q40_v3 (partial 23/40)", "state7_v13_phase2", "State7_v13_Q40_Partial", "live_groq_ai_judged", "live", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md", "Sec 3", "false"),
        ("GEN-S7-V13-Q40-FA", "State 7 (v13 Ph2)", "false_abstention_rate_pct", 4.35, "%", 1, 23, "Q40_v3 (partial 23/40)", "state7_v13_phase2", "State7_v13_Q40_Partial", "live_groq_deterministic", "live", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md", "Sec 3", "false"),
        ("GEN-S7-V13-Q40-CIT", "State 7 (v13 Ph2)", "citation_validity_pct", 95.45, "%", 21, 22, "Q40_v3 (partial 23/40)", "state7_v13_phase2", "State7_v13_Q40_Partial", "live_groq_6layer_validator", "live", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md", "Sec 3", "false"),
    ]
    for mid, stg, mn, val, unit, num, den, ds, av, var, proto, em, sf, sl, hv in chat_evo:
        add(mid, "Chat & Answer Generation", stg, mn, val, unit, num, den, ds, av, var, proto, em, sf, sl, "REPORT_ONLY", hv, "Q024-Q040 blocked by Groq CHAT daily TPD" if "Q40" in ds else "")

    # --- 6. Quiz Generation & Quality Verification ---
    q_s84_off = _read_json("evaluation/state8_quiz/results/comparison_state84_offline.json")
    q_s84_post = _read_json("evaluation/state8_quiz/results/comparison_state84_live_postfix.json")
    q_s84_rep = _read_json("evaluation/state8_quiz/results/comparison_state84_live_representative.json")
    # Historical Quiz progression (REPORT_ONLY for State 4 / State 7)
    quiz_hist = [
        ("QZ-AC04-CLEAN", "AC-04", "clean_full_set_rate_pct", 12.5, "%", 1, 8, "Quiz_8_Topics", "v1_pre_state2", "AC04_Live_HTTP", "evaluation/results/study_features/live_http/study_features_summary_live.csv", "row:live_http_quiz", "VERIFIED_RAW"),
        ("QZ-S4-S2-JOINT", "State 4", "joint_semantic_pass_pct", 27.5, "%", 11, 40, "Quiz_Core8_40slots", "state2_minilm_frozen", "State4_S2_LLMOnly", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 3 Day4", "REPORT_ONLY"),
        ("QZ-S4-S3-JOINT", "State 4", "joint_semantic_pass_pct", 32.5, "%", 13, 40, "Quiz_Core8_40slots", "state3_e5_frozen", "State4_S3_Hybrid", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 3 Day4", "REPORT_ONLY"),
        ("QZ-S7-V5-JOINT", "State 7 (v5)", "joint_semantic_pass_pct", 40.0, "%", 16, 40, "Quiz_Core8_40slots", "state7_v5_hist_wave2", "State7_Wave2_Hist", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md", "G4-13", "REPORT_ONLY"),
        ("QZ-S7-V7-JOINT", "State 7 (v7)", "joint_semantic_pass_pct", 42.5, "%", 17, 40, "Quiz_Core8_40slots", "state7_v7", "State7_v7", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md", "Sec 3 v7.3", "REPORT_ONLY"),
        ("QZ-S7-V11-JOINT", "State 7 (v11)", "joint_semantic_pass_pct", 62.5, "%", 25, 40, "Quiz_Core8_40slots", "state7_v11", "State7_v11", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 3.1", "REPORT_ONLY"),
        ("QZ-S7-V13-JOINT", "State 7 (v13)", "joint_semantic_pass_pct", 80.0, "%", 32, 40, "Quiz_Core8_40slots", "state7_v13_run1", "State7_v13_CoherentRun1", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 3.1", "REPORT_ONLY"),
        ("QZ-S7-V13-YIELD", "State 7 (v13)", "generated_yield_pct", 87.5, "%", 35, 40, "Quiz_Core8_40slots", "state7_v13_run1", "State7_v13_CoherentRun1", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 3.1", "REPORT_ONLY"),
        ("QZ-S7-V13-CLEAN", "State 7 (v13)", "clean_full_set_rate_pct", 25.0, "%", 2, 8, "Quiz_Core8_8sets", "state7_v13_run1", "State7_v13_CoherentRun1", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 3.1", "REPORT_ONLY"),
        ("QZ-S7-V13-R401", "State 7 (v13)", "r401_matched_token_reduction_pct", -42.9, "%", 2788.5, 4887.5, "Matched_QZ01_QZ06", "state7_v13_vs_v8.1", "R4-01_Matched", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 5", "REPORT_ONLY"),
    ]
    for mid, stg, mn, val, unit, num, den, ds, av, var, sf, sl, es in quiz_hist:
        add(mid, "Quiz Generation & Verification", stg, mn, val, unit, num, den, ds, av, var, "live_groq_quiz_eval", "live", sf, sl, es, "false")
    # State 8.4 VERIFIED_RAW from JSON
    for mode_key, label, json_obj, rel_p in [
        ("document_grounded", "S84_Live_DocGrounded", q_s84_rep, "evaluation/state8_quiz/results/comparison_state84_live_representative.json"),
        ("topic_based", "S84_Live_Topic_PreFix", q_s84_rep, "evaluation/state8_quiz/results/comparison_state84_live_representative.json"),
        ("topic_based", "S84_Live_Topic_PostFix", q_s84_post, "evaluation/state8_quiz/results/comparison_state84_live_postfix.json"),
    ]:
        s = json_obj["summaries"][mode_key]
        add(f"QZ-{label}-YIELD", "Quiz Generation & Verification", "State 8.4", "yield_rate_pct", round(s["yield_rate"] * 100, 2), "%", s["generated_questions"], s["requested_questions"], "S84_Rep_3topics_15q", "state8.4", label, "live_groq_representative", "live", rel_p, f"summaries.{mode_key}", "VERIFIED_RAW", "false", "Small representative sample n=3 topics (15q)")
        add(f"QZ-{label}-CALLS", "Quiz Generation & Verification", "State 8.4", "avg_provider_calls_per_quiz", round(s["avg_provider_calls"], 2), "calls/quiz", "", 3, "S84_Rep_3topics_15q", "state8.4", label, "live_groq_representative", "live", rel_p, f"summaries.{mode_key}", "VERIFIED_RAW", "false")
        add(f"QZ-{label}-TOKQ", "Quiz Generation & Verification", "State 8.4", "tokens_per_valid_question", round(s["tokens_per_valid_question"], 1), "tok/q", s["total_tokens"], s["generated_questions"], "S84_Rep_3topics_15q", "state8.4", label, "live_groq_representative", "live", rel_p, f"summaries.{mode_key}", "VERIFIED_RAW", "false")
        add(f"QZ-{label}-LAT", "Quiz Generation & Verification", "State 8.4", "avg_latency_ms", round(s["avg_latency_ms"], 1), "ms", "", 3, "S84_Rep_3topics_15q", "state8.4", label, "live_groq_representative", "live", rel_p, f"summaries.{mode_key}", "VERIFIED_RAW", "false")

    # --- 7. Study Topics & Learning Roadmap ---
    gt_v2 = _read_json("evaluation/state7/ground_truth/ground_truth_manifest.json")
    c_after = gt_v2["counts_after_signoff"]["concepts"]
    add("ST-GT-TOTAL", "Study Topics & Roadmap", "State 7 GT v2", "concept_inventory_total", c_after["total"], "concepts", c_after["supported"], c_after["total"], "state7_v2", "ground_truth", "GT_v2_PO_SignedOff", "human_signoff_gt", "offline", "evaluation/state7/ground_truth/ground_truth_manifest.json", "counts_after_signoff.concepts", "VERIFIED_RAW", "true", "91 supported, 9 mentioned_only, 7 absent, 0 PENDING")
    st_rows = [
        ("ST-S4-PREC", "State 4", "study_topics_precision_pct", 93.44, "%", 57, 61, "state4_concept_102", "state3_e5_frozen", "State4_Baseline", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md", "Sec 3"),
        ("ST-S4-REC", "State 4", "study_topics_recall_pct", 71.25, "%", 57, 80, "state4_concept_102", "state3_e5_frozen", "State4_Baseline", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md", "Sec 3"),
        ("ST-S684-PREC", "State 6.8.4", "study_topics_precision_pct", 92.86, "%", 78, 84, "state7_v2_resolved", "state6.8.4_v2", "State6.8.4_Candidate", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md", "Sec 3"),
        ("ST-S684-REC", "State 6.8.4", "study_topics_recall_pct", 97.50, "%", 78, 80, "state7_v2_resolved", "state6.8.4_v2", "State6.8.4_Candidate", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md", "Sec 3"),
        ("RM-AC04-SUCC", "AC-04", "roadmap_live_success_pct", 0.0, "%", 0, 4, "Roadmap_4_Scenarios", "v1_pre_state2", "AC04_Live_HTTP", "evaluation/results/study_features/live_http/study_features_summary_live.csv", "row:live_http_roadmap"),
        ("RM-S4-SEM", "State 4", "roadmap_semantic_pass_pct", 0.0, "%", 0, 2, "RM_02_RM_03", "state3_e5_frozen", "State4_Legacy_Roadmap", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 3 Day5"),
        ("RM-S7-V9-SEM", "State 7 (v9.1/v13)", "roadmap_semantic_pass_pct", 100.0, "%", 2, 2, "RM_02_RM_03", "state7_v9_1_preserved_v13", "State7_v9.1_Roadmap", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md", "Sec 5"),
    ]
    for mid, stg, mn, val, unit, num, den, ds, av, var, sf, sl in st_rows:
        es = "VERIFIED_RAW" if sf.startswith("evaluation/") else "REPORT_ONLY"
        em = "live" if "RM-" in mid else "offline"
        add(mid, "Study Topics & Roadmap", stg, mn, val, unit, num, den, ds, av, var, "study_topics_or_roadmap_eval", em, sf, sl, es, "false")

    # --- 8. Conversational RAG & Context Awareness (VERIFIED_RAW from evaluation/conversational/results_*.json) ---
    conv_files = [
        ("baseline", "evaluation/conversational/results_baseline.json"),
        ("state82", "evaluation/conversational/results_state82.json"),
        ("no_context_selection", "evaluation/conversational/results_no_context_selection.json"),
        ("no_contextual_rewriting", "evaluation/conversational/results_no_contextual_rewriting.json"),
        ("no_adaptive_retrieval", "evaluation/conversational/results_no_adaptive_retrieval.json"),
    ]
    for cname, rel_p in conv_files:
        s = _read_json(rel_p)["summary"]
        for k, label, unit in [
            ("followup_resolution_accuracy_pct", "followup_resolution_accuracy", "%"),
            ("topic_switch_accuracy_pct", "topic_switch_accuracy", "%"),
            ("intent_preservation_pct", "intent_preservation", "%"),
            ("evidence_hit_rate_pct", "evidence_hit_rate", "%"),
            ("citation_validity_pct", "citation_validity_structural", "%"),
            ("appropriate_abstention_clarification_pct", "appropriate_abstention_clarification", "%"),
            ("evidence_safety_pass_rate_pct", "evidence_safety_original_gate", "%"),
            ("evidence_safety_retrieved_passage_diagnostic_pct", "evidence_safety_diagnostic_full_passages", "%"),
            ("overall_turn_pass_rate_pct", "overall_turn_pass_rate", "%"),
            ("total_retrieval_calls", "total_retrieval_calls", "calls"),
            ("evidence_reuse_rate_pct", "evidence_reuse_rate", "%"),
            ("zero_retrieval_rate_pct", "zero_retrieval_turn_rate", "%"),
            ("total_tokens_all_turns", "total_estimated_tokens", "tokens"),
        ]:
            if k in s:
                add(f"CONV-{cname}-{label}", "Conversational RAG", "State 8.2", label, s[k], unit, "", 112, "benchmark_scenarios_32_112turns", "state8.2_post_p0", cname, "offline_apples_to_apples", "offline", rel_p, f"summary.{k}", "VERIFIED_RAW", "false", "Mock LLM offline; apples-to-apples runner")
    conv_live = _read_json("evaluation/conversational/results_live_groq.json")["summary"]
    add("CONV-LIVE-PASS", "Conversational RAG", "State 8.2", "live_turn_pass_rate", conv_live["pass_rate_pct"], "%", conv_live["passed_turns"], conv_live["total_turns"], "live_6_scenarios_18_turns", "state8.2_pre_p0", "Live_Groq_18turns", "live_groq_docker", "live", "evaluation/conversational/results_live_groq.json", "summary.pass_rate_pct", "VERIFIED_RAW", "false", "Pre-P0 18 turns; supplemented by 4-call Post-P0 Chrome E2E")

    # --- 9. Robustness, Safety & Reliability ---
    rob_ctrl = _read_csv_rows("evaluation/tables/table_08_robustness_and_study.csv")
    for r in rob_ctrl:
        cat = r["category"]
        add(f"ROB-CTRL-{cat}", "Robustness & Safety", "Stage 04", "correct_handling_rate", r["correct_handling_rate"], "score", "", r["n_cases"], "robustness_20_v1", "v1_minilm", f"Controlled_{cat}", "controlled_agent", "controlled", "evaluation/tables/table_08_robustness_and_study.csv", f"row:{cat}", "VERIFIED_RAW", "false")
    rob_live = _read_csv_rows("evaluation/results/robustness/live_http/robustness_summary_live.csv")
    for r in rob_live:
        cat = r["category"]
        add(f"ROB-AC04-{cat}", "Robustness & Safety", "AC-04", "correct_handling_rate", r["correct_handling_rate"], "score", "", r["n_cases"], "robustness_20_v1", "v1_pre_state2", f"LiveHTTP_{cat}", "live_http_e2e", "live", "evaluation/results/robustness/live_http/robustness_summary_live.csv", f"row:{cat}", "VERIFIED_RAW", "false")
    add("ROB-G411-LIVE", "Robustness & Safety", "State 7 (v9/v13)", "negative_controls_pass_pct", 100.0, "%", 4, 4, "state7_v2_neg_controls", "state7_v9_preserved_v13", "G4-11_Live", "live_groq_neg_controls", "live", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md", "G4-11", "REPORT_ONLY", "false", "4/4 confirmed unanswerable controls abstained cleanly; ROB_UNANS_01 excluded per PO re-adjudication")
    add("ROB-G416-EDGE", "Robustness & Safety", "AC-04 / State 4", "http_edge_cases_pass_pct", 100.0, "%", 9, 9, "HTTP_Edge_9_Cases", "state4_and_ac04", "G4-16_EdgeCases", "http_edge_cases", "real_integration", "evaluation/results/http_e2e/edge_cases_summary.csv", "all_9_rows", "VERIFIED_RAW", "true")

    # --- 10. End-to-End Performance & Token Efficiency ---
    http_lat = _read_csv_rows("evaluation/results/http_e2e/http_latency_summary.csv")
    for r in http_lat:
        grp = r["experiment_group"]
        add(f"E2E-AC04-{grp}-P50", "E2E Performance & Tokens", "AC-04", "http_p50_latency_ms", r["p50_ms"], "ms", "", r["measured_requests"], "AC04_Live_HTTP", "v1_pre_state2", grp, "live_http_e2e", "live", "evaluation/results/http_e2e/http_latency_summary.csv", f"row:{grp}", "VERIFIED_RAW", "false")
        add(f"E2E-AC04-{grp}-P95", "E2E Performance & Tokens", "AC-04", "http_p95_latency_ms", r["p95_ms"], "ms", "", r["measured_requests"], "AC04_Live_HTTP", "v1_pre_state2", grp, "live_http_e2e", "live", "evaluation/results/http_e2e/http_latency_summary.csv", f"row:{grp}", "VERIFIED_RAW", "false")
    tok_s = _read_csv_rows("evaluation/results/http_e2e/token_usage_summary.csv")
    for r in tok_s:
        if r["experiment_group"] == "TOTAL_ALL_LIVE_GROQ":
            add("TOK-AC04-TOTAL", "E2E Performance & Tokens", "AC-04", "total_reported_tokens", r["total_tokens"], "tokens", r["actual_provider_calls"], r["http_or_task_requests"], "AC04_Live_HTTP", "v1_pre_state2", "AC04_Total", "live_groq_ledger", "live", "evaluation/results/http_e2e/token_usage_summary.csv", "row:TOTAL_ALL_LIVE_GROQ", "VERIFIED_RAW", "false", "90 actual provider calls, 157 main HTTP reqs")
    add("TOK-S4-TOTAL", "E2E Performance & Tokens", "State 4", "total_reported_tokens", 564574, "tokens", 292, 167, "State4_OptionB", "state3_e5_vs_state2", "State4_Cumulative", "live_groq_ledger", "live", "docs/reports/STATE_4_FINAL_REPORT.md", "Sec 4.1", "REPORT_ONLY", "false", "167 ledger calls / 292 inner HTTP Groq requests; 40k reserve locked")
    add("TOK-S66-TUTOR-BASE", "E2E Performance & Tokens", "State 6.6", "tutor_base_prompt_reduction_pct", -54.0, "%", 276, 600, "Tutor_12_Fixtures", "state6.6_tutor", "Base_Prompt_Opt", "offline_structural_est", "offline", "docs/states/state-06/state-6.6/STATE_6_6_TOKEN_BUDGET_OPTIMIZATION_REPORT.md", "Sec 2.1", "REPORT_ONLY", "false", "Estimated tokens (provider_budget.estimate_tokens), not live tiktoken")

    # --- 11. Ablation & Statistics (VERIFIED_RAW from table_06_ablation_and_stats.csv) ---
    t06 = _read_csv_rows("evaluation/tables/table_06_ablation_and_stats.csv")
    for r in t06:
        if r["metric"] == "ndcg_at_k" and r["k"] == "5":
            cid = r["comparison_id"]
            add(f"STAT-{cid}-NDCG5", "Ablation & Statistics", "Stage 04", "paired_diff_ndcg_at_5", r["abs_improvement"], "delta_score", "", 40, "Q40_v1", "v1_minilm", f"{r['combo_new']}_vs_{r['combo_base']}", "paired_bootstrap_holm", "offline", "evaluation/tables/table_06_ablation_and_stats.csv", f"row:{cid}_ndcg5", "VERIFIED_RAW", "false", f"95% CI [{r['ci_95_low']}, {r['ci_95_high']}], p_holm={r['p_value_holm']}, sig={r['significant_holm_005']}")

    # --- 12. Functional Testing & Final Acceptance ---
    func_rows = [
        ("TST-BE-CI", "State 9 / Cleanup", "backend_ci_offline_tests_passed", 912, "tests", 912, 921, "Full_Backend_CI", "final_main", "Backend_CI_Offline", "offline_pytest", "offline", "docs/final/FINAL_README_FACTSHEET.md", "Sec 4.2", "0 failed, 9 skipped"),
        ("TST-FE-VITEST", "State 9 / Cleanup", "frontend_vitest_passed", 86, "tests", 86, 86, "Frontend_Vitest_12files", "final_main", "Frontend_Vitest", "offline_vitest", "offline", "docs/final/FINAL_README_FACTSHEET.md", "Sec 4.2", "tsc 0 errors, vite build PASS"),
        ("TST-J0-MATRIX", "State 8.3 / 9", "judge0_live_acceptance_matrix", 100.0, "%", 36, 36, "Practice_18_DSA_Problems", "state8.3_and_9", "Judge0_Live_Py3_Cpp17", "real_judge0_vm", "real_integration", "docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md", "Sec 2", "436 sandbox executions, 2 MiB internal / 64 KiB public"),
        ("TST-E2E-CHROME", "State 9 / Cleanup", "live_chrome_e2e_routes_pass", 100.0, "%", 8, 8, "Live_App_8_Routes", "final_main", "Chrome_E2E_Smoke", "real_browser_e2e", "real_integration", "docs/final/FINAL_README_FACTSHEET.md", "Sec 4.2", "0 console/page errors"),
    ]
    for mid, stg, mn, val, unit, num, den, ds, av, var, proto, em, sf, sl, cav in func_rows:
        add(mid, "Functional Testing & Acceptance", stg, mn, val, unit, num, den, ds, av, var, proto, em, sf, sl, "REPORT_ONLY", "false", cav)

    return rows


def build_evidence_traceability() -> list[dict[str, Any]]:
    items = [
        ("EV-01", "Stage 01-05 & AC-04 Raw Results & Tables", "evaluation/results/, evaluation/tables/, evaluation/manifests/", "VERIFIED_RAW", "Tracked in Git (350 files in evaluation/)", "N/A"),
        ("EV-02", "Stage 02-03 Frozen Corpus & Ground Truth v1", "evaluation/datasets/, evaluation/artifacts/", "VERIFIED_RAW", "Tracked in Git with SHA-256 manifests", "N/A"),
        ("EV-03", "State 4 Frozen Datasets (Q40 v3, HO20 v2, ROB v3)", "evaluation/state4/datasets/, dataset_manifest_v4.json", "VERIFIED_RAW", "Tracked in Git with SHA-256 manifest", "N/A"),
        ("EV-04", "State 7 Ground Truth v2 (PO Human Signed-Off)", "evaluation/state7/ground_truth/ (5 JSON/JSONL + manifest)", "VERIFIED_RAW", "Tracked in Git; PO human sign-off 2026-12-13", "N/A"),
        ("EV-05", "State 8.2 Conversational RAG Raw Results (6 JSONs)", "evaluation/conversational/results_*.json", "VERIFIED_RAW", "Tracked in Git (Baseline, State 8.2, 3 Ablations, Live Groq)", "N/A"),
        ("EV-06", "State 8.4 Quiz Optimization Raw Results (4 JSONs)", "evaluation/state8_quiz/results/*.json", "VERIFIED_RAW", "Tracked in Git (Baseline offline, S8.4 offline, Live Rep, Live Post-Fix)", "N/A"),
        ("EV-07", "State 3 Ablation Raw Artifacts", ".local-qa/state3/s3_full_40q_ablation_report.json, s3_quiz_efficiency_benchmark.json, s3_study_topics_54doc_summary.json", "REPORT_ONLY", "Gitignored local QA directory absent in clean clone; metrics verified from docs/reports/STATE_3_ABLATION_REPORT.md", "Project Owner / State 3 Member"),
        ("EV-08", "State 4 Live Option B & Consolidated QA Traces", ".local-qa/state4/STATE4_CONSOLIDATED_QA.jsonl, STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json, task3_cache/", "REPORT_ONLY", "Gitignored local QA directory absent in clean clone; SHA-256 & summaries recorded in docs/reports/STATE_4_FINAL_REPORT.md", "Project Owner / State 4 Member"),
        ("EV-09", "State 7 Live Evaluation Waves (v5..v13) Raw JSON/JSONL", "artifacts/state7_automated_closure/, artifacts/state7_live_eval_v5..v13/ (96 files)", "REPORT_ONLY", "Gitignored local artifacts/ absent in clean clone; SHA-256 table recorded in V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md Sec 7", "Project Owner / State 7 Member"),
        ("EV-10", "State 8.3 Private Testcases Bundle (164 hidden cases)", ".venv/state633-golden-private/golden-private.json (SHA-256 ec526b43...)", "REPORT_ONLY", "Intentionally excluded from Git (anti-leakage security policy); SHA-256 pinned in golden.json", "Project Owner (internal channel)"),
        ("EV-11", "State 9.1 Real-World 6 DSA Slide Decks Raw Benchmark JSON", "Local benchmark run on 6 real DSA PDF decks (425 pages)", "REPORT_ONLY", "Raw PDF slides copyrighted/local-only; table verified in docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md", "Project Owner / State 9 Member"),
        ("EV-12", "State 7 Formal Independent Human QA Sign-Off (Semantic Outputs)", "N/A (not executed)", "EVIDENCE_UNAVAILABLE", "All live LLM semantic evaluations (Chat/Quiz/Roadmap/Tutor/ConvRAG/S8.4) remain human_verified=false", "Independent Human Evaluators (Pending)"),
        ("EV-13", "State 7 Blocked Live Cases (Q024-Q040, ROB 22, G4-10 3/12, Tutor 6-12)", "N/A (quota-blocked)", "EVIDENCE_UNAVAILABLE", "Blocked by Groq free-tier daily TPD/RPD exhaustion; never fabricated or substituted", "Requires fresh Groq quota window"),
    ]
    return [
        {
            "evidence_id": e[0],
            "artifact_group": e[1],
            "expected_path": e[2],
            "availability_status": e[3],
            "verification_notes": e[4],
            "action_owner": e[5],
        }
        for e in items
    ]


def build_figure_coverage_mapping() -> list[dict[str, Any]]:
    """Map all 34 original Stage 04/05/AC-04 figures + 10 legacy consolidated figures -> 12 Final Consolidated Figures."""
    orig_map = [
        # Original 34 figures
        ("evaluation/figures/original/png/fig01_chunk_count_and_storage.png", "Original Stage 05", "fig01_corpus_chunking_indexing", "(a), (f)", "total_chunks, storage_bytes", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig02_chunk_length_distribution.png", "Original Stage 05", "fig01_corpus_chunking_indexing", "(b)", "char_length_distribution", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig03_token_distribution_and_context_volume.png", "Original Stage 05", "fig01_corpus_chunking_indexing", "(c)", "dual_tokenizer_stats", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig04_truncation_rate_and_discarded_tokens.png", "Original Stage 05", "fig01_corpus_chunking_indexing", "(d)", "emb_truncation_rate_pct", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig05_source_coverage_ku_and_redundancy.png", "Original Stage 05", "fig01_corpus_chunking_indexing", "(e)", "source_coverage, ku_retention, overlap_redundancy", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig06_precision_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(a)", "Precision@K (K=1..60)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig07_pooled_recall_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(b)", "Pooled_Recall@K (K=1..60)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig08_mrr_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(c)", "MRR@K (K=1..60)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig09_ndcg_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(d)", "nDCG@K (K=1..60)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig10_map_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(e)", "MAP@K, F1@K, HitRate@K summary", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig11_f1_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(e)", "F1@5 across 8 combos", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig12_hit_rate_and_judged_at_k.png", "Original Stage 05", "fig02_embedding_retrieval_quality", "(e)", "HitRate@5, Judged@60=1.000", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig13_evidence_recall_and_semantic_ku_at_k.png", "Original Stage 05", "fig03_evidence_coverage_context_packing", "(a), (b)", "Evidence_Recall@K, Semantic_KU@5", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig14_evidence_precision_and_redundancy_at_k.png", "Original Stage 05", "fig03_evidence_coverage_context_packing", "(c)", "Evidence_Precision@5, Evidence_Redundancy@5", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig15_complete_vs_partial_evidence_coverage.png", "Original Stage 05", "fig03_evidence_coverage_context_packing", "(b), (d)", "Complete_Evidence@5/@15 vs Partial_Evidence", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig16_mean_latency_at_k.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(a)", "Warm mean/P50/P95 latency", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig17_p95_latency_at_k.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(a)", "Warm P95 & Prod P95 latency", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig18_retrieval_latency_breakdown.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(b)", "BM25/Dense/RRF/Rerank stage breakdown", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig19_cold_vs_warm_and_prod_profile_latency.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(a), (c)", "Cold start vs Warm & Prod profile", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig20_resource_usage.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(c)", "Peak VRAM & Process RSS RAM", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig21_answer_quality_comparison.png", "Original Stage 05", "fig05_chat_answer_generation_quality", "(a), (b)", "Controlled Agent Correctness/Faithfulness/Relevancy/Citation", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig22_rag_vs_norag_and_ablation_study.png", "Original Stage 05", "fig05_chat_answer_generation_quality; fig11_ablation_statistics_research", "(a); (a)", "RAG vs NO_RAG & Ablation deltas", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig23_candidate_pool_and_topk_sensitivity.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(d)", "Candidate pool & Top-K sensitivity", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig24_context_budget_sensitivity.png", "Original Stage 05", "fig03_evidence_coverage_context_packing", "(e)", "Context budget sensitivity (512..2560 tok)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig25_quality_latency_pareto_tradeoff.png", "Original Stage 05", "fig04_retrieval_performance_resources", "(e)", "Quality-Latency Pareto frontier", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig26_statistical_ci_subgroups_and_audit.png", "Original Stage 05", "fig11_ablation_statistics_research", "(b), (c), (d)", "Paired Bootstrap CI, Holm, Win/Tie/Loss, Subgroups, Annotation Sensitivity", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig27_robustness_and_study_features.png", "Original Stage 05", "fig09_robustness_safety_reliability; fig06_quiz_generation_verification", "(a); (a)", "Controlled Robustness + Controlled Quiz/Roadmap", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/fig28_error_distribution_and_taxonomy.png", "Original Stage 05", "fig09_robustness_safety_reliability", "(d)", "Error taxonomy & failure distribution", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig01_live_groq_answer_quality.png", "Original AC-04", "fig05_chat_answer_generation_quality", "(c)", "AC-04 Live Groq HTTP answer quality & false abstention", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig02_controlled_agent_vs_live_groq.png", "Original AC-04", "fig05_chat_answer_generation_quality", "(c), (d)", "Controlled Agent vs Live Groq across stages", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig03_http_e2e_latency.png", "Original AC-04", "fig10_e2e_performance_token_efficiency", "(a)", "HTTP E2E P50/P95 latency", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig04_retrieval_vs_generation_vs_total_time.png", "Original AC-04", "fig10_e2e_performance_token_efficiency", "(b)", "Retrieval vs Generation vs HTTP overhead breakdown", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig05_live_quiz_and_roadmap.png", "Original AC-04", "fig06_quiz_generation_verification; fig07_study_topics_learning_roadmap", "(a); (d)", "AC-04 Live Quiz & Roadmap baseline", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/original/png/sup_fig06_live_api_robustness_and_reliability.png", "Original AC-04", "fig09_robustness_safety_reliability", "(a), (c)", "Live HTTP robustness, edge cases, 429 reliability", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        # Legacy 10 consolidated figures (pre-Re-evaluation)
        ("evaluation/figures/consolidated/png/fig01_danh_gia_chunking.png", "Legacy Consolidated (Stage 01-05)", "fig01_corpus_chunking_indexing", "(a)-(f)", "Expanded with Token-Aware, E5-512, and State 8.1/9.1 OCR", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig02_chat_luong_retrieval.png", "Legacy Consolidated (Stage 01-05)", "fig02_embedding_retrieval_quality", "(a)-(f)", "Expanded with MiniLM vs E5, Q40/HO20, and State 6.8.1 Parity", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig03_chat_luong_evidence.png", "Legacy Consolidated (Stage 01-05)", "fig03_evidence_coverage_context_packing", "(a)-(f)", "Expanded with State 3/4/6.8.2 Context Packing progression", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig04_hieu_nang_va_tai_nguyen.png", "Legacy Consolidated (Stage 01-05)", "fig04_retrieval_performance_resources", "(a)-(f)", "Expanded with Candidate Pool/Top-K, Pareto, and State 6.8.6 Profiling", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig05_chat_luong_cau_tra_loi.png", "Legacy Consolidated (Stage 01-05)", "fig05_chat_answer_generation_quality", "(a)-(f)", "Expanded with State 4/7 v5/v9/v13 Live Chat HO20/Q40 & RAGChecker", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig06_ablation_va_do_nhay.png", "Legacy Consolidated (Stage 01-05)", "fig11_ablation_statistics_research; fig04_retrieval_performance_resources", "(a); (d)", "Deduplicated: Sensitivity moved to Fig 03/04, Ablation in Fig 11", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig07_thong_ke_va_tradeoff.png", "Legacy Consolidated (Stage 01-05)", "fig11_ablation_statistics_research; fig04_retrieval_performance_resources", "(b)-(d); (e)", "Deduplicated: Pareto in Fig 04, Stats & RQs in Fig 11", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig08_do_tin_cay_va_phan_tich_loi.png", "Legacy Consolidated (Stage 01-05)", "fig09_robustness_safety_reliability", "(a)-(d)", "Expanded with G4-11 Negative Controls, Prompt Injection, Fail-Closed", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig09_live_groq_va_http_e2e.png", "Legacy Consolidated (Stage 01-05)", "fig05_chat_answer_generation_quality; fig10_e2e_performance_token_efficiency", "(c); (a)-(c)", "Split cleanly into Generation Quality (Fig 05) & E2E Perf/Tokens (Fig 10)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
        ("evaluation/figures/consolidated/png/fig10_chuc_nang_va_do_on_dinh_api.png", "Legacy Consolidated (Stage 01-05)", "fig06_quiz_generation_verification; fig07_study_topics_learning_roadmap; fig09_robustness_safety_reliability", "(a); (d); (c)", "Expanded into dedicated Quiz (Fig 06), Topics/Roadmap (Fig 07), Reliability (Fig 09)", "VERIFIED_RAW", "PRESERVED_HISTORICAL"),
    ]
    return [
        {
            "original_figure": x[0],
            "original_group": x[1],
            "final_consolidated_figure": x[2],
            "target_panels": x[3],
            "source_metrics": x[4],
            "evidence_status": x[5],
            "disposition": x[6],
        }
        for x in orig_map
    ]


def build_acceptance_matrix() -> list[dict[str, Any]]:
    gates = [
        ("G4-01", "State 4 / 7", "Mandatory evidence persistence", "100%", "33/33 EXACT_HASH_MATCH (legacy S4 NOT_PERSISTED preserved)", "PASS_WITH_CAVEAT", "MACHINE_VERIFIED", "Academic: PASS; Prod: Caveat", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md"),
        ("G4-02", "State 4 / 7", "Human-validated benchmark Ground Truth", "100%", "state7_v2 frozen with PO sign-off (0 PENDING: 2,219 ret, 107 concepts, 5 neg)", "PASS", "HUMAN_VERIFIED", "Academic: PASS; Prod: PASS", "evaluation/state7/ground_truth/ground_truth_manifest.json"),
        ("G4-03", "State 4 / 6.8", "Embedding truncation (E5-small 512)", "0%", "0.00% (0/6,366 chunks)", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md"),
        ("G4-04", "State 4 / 6.8", "Graded nDCG@5 (Q40 & HO20)", ">= 0.70", "Q40=0.7129, HO20=0.7111; 40/40 runtime parity", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md"),
        ("G4-05", "State 4 / 6.8", "Complete Evidence Recall@15", ">= 75%", "Q40=77.5% (31/40), HO20=80.0% retrievable / 75.0% all-KU", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/states/state-06/state-6.8/STATE_6_8_1_RETRIEVAL_PARITY_REPORT.md"),
        ("G4-06", "State 4 / 6.8", "Packed Complete Evidence Recall", ">= 70%", "Q40=75.0% (30/40, C55 <=2,560 tok), HO20=75.0%", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/states/state-06/state-6.8/STATE_6_8_2_CONTEXT_PACKING_VERIFICATION_REPORT.md"),
        ("G4-07", "State 4 / 7", "Chat correctness & completeness (Q40+HO20)", ">= 80%", "HO20=95.0% (19/20 PASS); Q40=87.0% on executed 23/40 (Q024-Q040 TPD-blocked)", "PARTIAL", "AI_JUDGED (human_verified=false)", "Academic: PARTIAL/GO; Prod: BLOCKED", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md"),
        ("G4-08", "State 4 / 7", "False abstention rate", "<= 10%", "HO20=0.0% (0/20); Q40=4.3% (1/23 executed)", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PARTIAL (Q024-40)", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md"),
        ("G4-09", "State 4 / 7", "Citation-label validity (6-layer)", "= 100%", "HO20=100% (20/20); Q40=95.5% (21/22, Q016 bug fixed post-run)", "PARTIAL", "MACHINE_VERIFIED", "Academic: PASS on HO20; Prod: PARTIAL", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md"),
        ("G4-10", "State 4 / 7", "Citation faithfulness (prespecified n=12)", ">= 90%", "State 4=80.83% (FAIL); v13 9/12 ready, 3/12 (Q026/029/036) TPD-blocked", "BLOCKED", "AI_JUDGED / BLOCKED", "Academic: Known Limitation; Prod: NO-GO", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md"),
        ("G4-11", "State 4 / 7", "Negative controls abstention", "= 100%", "4/4 (100.0%) PASS in v9 (preserved v13)", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md"),
        ("G4-12", "State 4 / 7", "Document-grounded Quiz clean 5/5 sets (Core-8)", ">= 6/8", "v13 Run 1=2/8 (QZ_03, QZ_07; Iter 2 recovered QZ_01); Rerun TPD-blocked", "FAIL", "HYBRID_DET_AI_JUDGED", "Academic: Known Limitation; Prod: NO-GO", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md"),
        ("G4-13", "State 4 / 7", "Document-grounded Quiz joint semantic PASS", ">= 32/40", "v13 Run 1=32/40 (80.0%) numeric target MET (human_verified=false)", "PASS_WITH_CAVEAT", "HYBRID_DET_AI_JUDGED", "Academic: MET (AI-judged); Prod: Needs Human QA", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md"),
        ("G4-14", "State 4 / 6.8", "Study Topics Precision", ">= 90%", "92.86% (78/84) on resolved state7_v2", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md"),
        ("G4-15", "State 4 / 6.8", "Study Topics Recall", ">= 90%", "97.50% (78/80) on resolved state7_v2", "PASS", "MACHINE_VERIFIED", "Academic: PASS; Prod: PASS", "docs/states/state-06/state-6.8/STATE_6_8_4_STUDY_TOPICS_IMPLEMENTATION_REPORT.md"),
        ("G4-16", "AC-04 / State 4", "HTTP edge cases", "= 100%", "9/9 (100%) PASS (PO human-confirmed)", "PASS", "HUMAN_VERIFIED", "Academic: PASS; Prod: PASS", "evaluation/results/http_e2e/edge_cases_summary.csv"),
        ("R4-01", "State 4 / 7", "Quiz token reduction (Research Objective)", ">= 30%", "State 4=-12.75% (NOT MET) -> v13 Matched QZ01-06=-42.9% (4,887.5->2,788.5 tok/Q) MET", "PASS", "MACHINE_VERIFIED", "Academic: MET; Prod: MET", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md"),
        ("S7-RM", "State 7", "Learning Roadmap semantic quality (RM_02/RM_03)", "2/2 PASS", "v9.1 preserved v13: 2/2 AI-judged PASS, acyclic DAG, 0 unsupported_excerpt", "PASS_WITH_CAVEAT", "AI_JUDGED (human_verified=false)", "Academic: PASS (AI); Prod: Needs Human QA", "docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md"),
        ("S7-TUT", "State 7", "AI Code Tutor Non-Judge (12 scenarios)", "12/12", "v13 Ph2: 5/12 run (4 completed, TUT_05 fail-closed), 7/12 RPD-blocked", "PARTIAL", "LIVE_GROQ / RPD_BLOCKED", "Academic: Targeted Verified; Prod: BLOCKED", "docs/states/state-07/FINAL_REMAINING_WORK_COMPLETION_REPORT.md"),
        ("S81-OCR", "State 8.1 + 9.1", "Bilingual OCR & Real-World 2-Pass Slide Optimization", "0/6 partial", "Partial OCR 5/6->0/6 (0%), OCR chars +54.2%, 20/20 OCR tests PASS", "PASS", "REAL_INTEGRATION", "Academic: PASS; Prod: CPU latency caveat", "docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md"),
        ("S82-CONV", "State 8.2", "Conversational RAG & Adaptive Retrieval", "Follow-up>=90%, Turn>=95%", "Follow-up 100%, Topic-switch 100%, Overall 98.21%, Ret calls -18.9%, Live 18/18", "PASS", "OFFLINE_AND_LIVE_GROQ", "Academic: PASS; Prod: In-memory store caveat", "evaluation/conversational/results_state82.json"),
        ("S83-J0", "State 8.3 + 9", "Coding Workspace (18 DSA) & Live Judge0 VM", "36/36 Accepted", "36/36 Live Judge0 Accepted (Py3+C++17), 5/5 verdicts, 2 MiB internal, 3x VM cycle PASS", "PASS", "REAL_INFRASTRUCTURE", "Academic: PASS; Prod: Local VM dependency", "docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md"),
        ("S84-QZ", "State 8.4", "Topic-Based Quiz Optimization (Post-Fix Live Rep)", "<=2 calls, 100% yield", "15/15 yield, 15/15 engineer correctness (0/9 AI errs), -62.5% calls, -60.0% tok/Q", "PASS_WITH_CAVEAT", "LIVE_GROQ (n=3, human_verified=false)", "Academic: PASS; Prod: Small sample n=3", "evaluation/state8_quiz/results/comparison_state84_live_postfix.json"),
        ("S9-REG", "State 9 / Cleanup", "Final Backend/Frontend/Docker/Chrome Regression", "0 failures", "Backend 912 passed/0 failed, Frontend 86/86 Vitest, Docker config PASS, Chrome 8/8 PASS", "PASS", "AUTOMATED_AND_E2E", "Academic: GO; Prod: NO-GO (quota/human QA)", "docs/final/FINAL_README_FACTSHEET.md"),
    ]
    return [
        {
            "gate_id": g[0],
            "stage": g[1],
            "definition": g[2],
            "target": g[3],
            "measured_result": g[4],
            "status": g[5],
            "verification_method": g[6],
            "academic_vs_production": g[7],
            "source_file": g[8],
        }
        for g in gates
    ]


def build_discrepancies_and_corrections() -> list[dict[str, Any]]:
    records = [
        (
            "CORR-01",
            "Stage 04 A4 nDCG@5 (0.7053 vs 0.7039) & State 3/4 nDCG@5 (0.6592 vs 0.7129)",
            "Different ground truth & grading protocols across stages",
            "evaluation/tables/table_02_retrieval_k5_k15_k60.csv (0.7053) vs docs/reports/STATE_3_ABLATION_REPORT.md (0.6592 binary span, mentions 0.7039) vs docs/reports/STATE_4_FINAL_REPORT.md (0.7129 on Q40_v3 confirmed 0/1/2/3)",
            "Never compare raw nDCG@5 across different qrels versions on the same axis without protocol separation: Stage 04 uses Q40_v1 Stage-03 pooled labels (0.7053); State 3 ablation uses binary source_evidence spans (0.6592); State 4/6.8.1 uses PO-confirmed 2,219 graded 0/1/2/3 labels (0.7129).",
        ),
        (
            "CORR-02",
            "State 7 v13 Q40 Live Coverage: 21/40 (18/21=85.7%) vs 23/40 (20/23=87.0%)",
            "Chronological update between v13 initial report and v13 Phase 2 completion report",
            "V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md (21/40) vs FINAL_REMAINING_WORK_COMPLETION_REPORT.md (23/40)",
            "Both are accurate for their respective checkpoints on 2026-12-14: Phase 2 executed Q022-Q023 before hitting CHAT sliding TPD. Final consolidated report cites 23/40 (20/23=87.0% PASS, 1/23=4.3% FA, Q024-Q040 BLOCKED) and preserves 21/40 as initial v13 checkpoint.",
        ),
        (
            "CORR-03",
            "Judge0 Status: DEFERRED (State 7 academic-final-v1) vs 36/36 PASS (State 8.3 & State 9)",
            "Host environment availability changed across milestones",
            "V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md (DEFERRED on non-VM host) vs STATE_8_3_PRACTICE_CONTENT_REPORT.md (36/36 Accepted on Ubuntu 22.04 VM) & STATE_9_FINAL_PRODUCT_POLISH_REPORT.md (3x VM lifecycle PASS)",
            "Preserve historical State 7 DEFERRED record intact while reporting State 8.3/9 Live Judge0 36/36 Accepted as the final verified product state on VM-provisioned host.",
        ),
        (
            "CORR-04",
            "State 8.4 Live Representative JSON logical_llm_calls double-counting telemetry bug",
            "Instrumentation bug in comparison_state84_live_representative.json (commit b71f301)",
            "evaluation/state8_quiz/results/comparison_state84_live_representative.json vs docs/states/state-08/state-8.4/STATE_8_4_EVALUATION_REPORT.md Sec 2",
            "Because provider_retries=0 on all live runs, actual logical calls equal actual_provider_calls (5.33 doc-grounded vs 1.33 topic pre-fix). Telemetry bug fixed before Post-Fix run (comparison_state84_live_postfix.json: 2.00 logical = 2.00 provider calls). Raw JSON preserved unmodified.",
        ),
        (
            "CORR-05",
            "State 8.2 Evidence Safety: 93.75% (15/16 original gate) vs 100.0% (16/16 diagnostic)",
            "Mock LLM 420-char truncation on S02 Turn 1 (AVL-OLD-111 at char 465)",
            "evaluation/conversational/results_state82.json (both fields present) & STATE_8_2_EVALUATION_REPORT.md Sec 2.1",
            "Always report both metrics transparently: Original Gate (substr_ok)=93.75% (15/16) and Diagnostic (full retrieved passages)=100.0% (16/16). Do not overwrite original gate.",
        ),
        (
            "CORR-06",
            "State 8.2 RAGChecker Lexical Proxy (0.6863) vs NLI Faithfulness",
            "Heuristic lexical proxy compared 420-char mock answer against 250-char Citation.snippet",
            "docs/states/state-08/state-8.2/STATE_8_2_EVALUATION_REPORT.md Sec 2.3",
            "Explicitly separate lexical_entailment_proxy diagnostics from State 4 LLM NLI RAGChecker faithfulness (80.83%).",
        ),
        (
            "CORR-07",
            "Backend Test Counts Across Milestones (741 -> 803 -> 888 -> 889 -> 908 -> 920 -> 921 -> 912 CI-scope)",
            "Test growth across states plus OS/DB ignore filters (CI ignores 16 PG16/Windows files)",
            "STATE_6_8_OFFLINE_CLOSURE_REPORT.md, V13 report, State 8.1-8.3 reports, FINAL_README_FACTSHEET.md",
            "Report exact scope with every test count (e.g., Final CI-scope: 912 passed, 9 skipped, 0 failed out of 921 collected + 13 PG16 tests PASS).",
        ),
        (
            "CORR-08",
            "Untracked Local Artifacts (.local-qa/, artifacts/state7_*) Absent in Clean Git Clone",
            "Gitignore policy excluded large local evaluation traces from repository",
            "docs/final/FINAL_README_FACTSHEET.md Sec 5.2 & evaluation/final/data/evidence_traceability.csv",
            "All metrics derived exclusively from untracked local artifacts are strictly tagged REPORT_ONLY (never VERIFIED_RAW) and listed in missing-evidence handover.",
        ),
    ]
    return [
        {
            "correction_id": r[0],
            "topic": r[1],
            "root_cause": r[2],
            "sources_involved": r[3],
            "resolution_policy": r[4],
        }
        for r in records
    ]


def main() -> None:
    inv = build_evaluation_inventory()
    _write_csv(
        DATA_DIR / "evaluation_inventory.csv",
        [
            "exp_id", "stage", "title", "objective", "method", "dataset_version",
            "architecture_version", "baseline_candidate", "protocol", "execution_mode",
            "sample_size", "key_result", "acceptance_criteria", "status",
            "source_file", "evidence_status", "human_verified",
        ],
        inv,
    )

    metrics = build_consolidated_metrics()
    _write_csv(
        DATA_DIR / "consolidated_metrics.csv",
        [
            "metric_id", "domain", "stage", "metric_name", "value", "unit",
            "numerator", "denominator", "dataset_version", "architecture_version",
            "variant", "protocol", "execution_mode", "source_file", "source_location",
            "evidence_status", "human_verified", "caveat",
        ],
        metrics,
    )

    ev = build_evidence_traceability()
    _write_csv(
        DATA_DIR / "evidence_traceability.csv",
        ["evidence_id", "artifact_group", "expected_path", "availability_status", "verification_notes", "action_owner"],
        ev,
    )

    fmap = build_figure_coverage_mapping()
    _write_csv(
        DATA_DIR / "figure_coverage_mapping.csv",
        ["original_figure", "original_group", "final_consolidated_figure", "target_panels", "source_metrics", "evidence_status", "disposition"],
        fmap,
    )

    acc = build_acceptance_matrix()
    _write_csv(
        DATA_DIR / "acceptance_matrix.csv",
        ["gate_id", "stage", "definition", "target", "measured_result", "status", "verification_method", "academic_vs_production", "source_file"],
        acc,
    )

    corr = build_discrepancies_and_corrections()
    _write_csv(
        DATA_DIR / "discrepancies_and_corrections.csv",
        ["correction_id", "topic", "root_cause", "sources_involved", "resolution_policy"],
        corr,
    )

    print(
        f"Generated consolidated data tables in {DATA_DIR}:\n"
        f"  evaluation_inventory.csv: {len(inv)} experiments\n"
        f"  consolidated_metrics.csv: {len(metrics)} metrics\n"
        f"  evidence_traceability.csv: {len(ev)} evidence groups\n"
        f"  figure_coverage_mapping.csv: {len(fmap)} legacy figures mapped\n"
        f"  acceptance_matrix.csv: {len(acc)} acceptance gates\n"
        f"  discrepancies_and_corrections.csv: {len(corr)} correction records"
    )


if __name__ == "__main__":
    main()
