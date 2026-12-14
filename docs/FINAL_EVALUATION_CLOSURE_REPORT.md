# FINAL EVALUATION CLOSURE REPORT (STATE 4 FROZEN BASELINE + STATE 7 AUTONOMOUS SEMANTIC CLOSURE)

**Report Date:** `2026-12-14`  
**Branch:** `integration/state-6-final` (`PR #31`)  
**Frozen State 4 Tag:** `state-4-evaluation-closed-v1` → `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` *(untouched)*  
**State 7 Formal Status:** **`EVALUATION COMPLETED WITH KNOWN LIMITATIONS — QUALITY TARGETS NOT FULLY MET`**  
**Canonical Evidence Package:** `artifacts/state7_automated_closure/human_adjudication_package.json` (`57` active units + `5` tracked exceptions = `62` items)  
**Authorized `v5` Live Execution:** `artifacts/state7_live_eval_v5/` (`v5_semantic_closure_summary.json`, `g4_11_negative_controls_live.json`, `human_verified=false`)

> **Methodology & Honesty Boundary:** All `57` active review units + `5` exceptions (`HO4-01`, `HO4-14`, `TUT_05`, `TUT_06`, `TUT_08`) have been evaluated end-to-end via `HYBRID_DETERMINISTIC_AND_AI_JUDGED` (deterministic 6-layer citation validator, Kahn DAG, option/stem checks, independent DSA solving + First-Pass Agent + Blinded Second-Pass Research Subagents). AI/machine verdicts are strictly tagged `human_verified=false` and do **NOT** replace genuine human sign-off. Calibration against item-level State 4 direct human response verdicts is explicitly recorded as `INSUFFICIENT_HUMAN_SEMANTIC_CALIBRATION_DATA` because `.local-qa/state4/STATE4_CONSOLIDATED_QA.jsonl` is untracked and absent from this checkout.

---

## 1. Authoritative 16 Gates (`G4-01` – `G4-16`) & Research Objective (`R4-01`)

Aligned 1-to-1 with frozen `docs/reports/STATE_4_ACCEPTANCE_MATRIX.md`:

| Gate | Official State 4 Definition | Target | Classification | Method | Evidence / Machine-Readable Result |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **G4-01** | Mandatory evidence persistence | `100%` | **`PASS_WITH_CAVEAT`** | `MACHINE_VERIFIED` | `33/33` `EXACT_HASH_MATCH`, `0` missing/corrupt; State 4 legacy `NOT_PERSISTED` traces & Wave 3 7-call aborted audit gap preserved transparently |
| **G4-02** | Human-validated benchmark Ground Truth | `100%` | **`PASS`** | `HUMAN_VERIFIED` | `state7_v2` GT frozen with genuine PO human sign-off (`13` PO decisions + `2,219` retrieval + `102` concept judgments) |
| **G4-03** | Embedding truncation | `0%` | **`PASS`** | `MACHINE_VERIFIED` | `0.00%` (`0 / 6,366` chunks E5-small `<= 512` tokens) |
| **G4-04** | Graded nDCG@5 | `>= 0.70` | **`PASS`** | `MACHINE_VERIFIED` | `Q40 = 0.7129`, `HO20 = 0.7111` |
| **G4-05** | Complete Evidence Recall@15 | `>= 75%` | **`PASS`** | `MACHINE_VERIFIED` | `Q40 = 77.5%` (`31/40`), `HO20 = 80.0%` retrievable / `75.0%` all-KU |
| **G4-06** | Packed Complete Evidence Recall | `>= 70%` | **`PASS`** | `MACHINE_VERIFIED` | State 6.8.2 `Q40` Packed CER = `75.0%` (up from State 4 `60.0%`), `HO20 = 75.0%` |
| **G4-07** | Chat correctness and completeness | `>= 80%` | **`FAIL`** | `AI_JUDGED` | `HO20` denominator `= 20`: **`10/20 (50.0%) < 80%`** (`2` false abstentions `HO4-01`/`HO4-14`, `5` raw/truncated extractive dumps `HO4-05/06/10/15/19`, `3` grounding/accuracy fails `HO4-04/16/20`) |
| **G4-08** | False abstention | `<= 10%` | **`PASS`** | `MACHINE_VERIFIED` | `HO20` denominator `= 20`: **`2/20 (10.0%) <= 10%`** (`HO4-01`, `HO4-14`) |
| **G4-09** | Citation-label validity (6-layer) | `= 100%` | **`FAIL_WITH_CODE_SYNTAX_NOTE`** | `MACHINE_VERIFIED` | Frozen 6-layer `citation_validator.py` on `18` non-abstained: **`17/18 (94.44%)`** — `HO4-07` triggers `_MALFORMED_MARKER_RE` on Python inline code ``D = [[] for i in range(u)]``; excluding code-syntax artifact = `18/18 (100%)` |
| **G4-10** | Citation faithfulness | `>= 90%` | **`FAIL`** | `AI_JUDGED` | `HO20`-only claim-level entailment: **`78.55%`** (all `20` incl. abstentions) / **`87.28%`** (`18` answered) `< 90%`; Q40+HO20 benchmark-wide closure not claimed |
| **G4-11** | Negative controls | `= 100%` | **`PASS`** *(with UTC TPD note on `NEG-HO10`)* | `MACHINE_VERIFIED` | **`4/4 (100.0%)`** on confirmed unanswerable controls (`ROB_UNANS_02`, `ROB_UNANS_03`, `ROB_UNANS_04` abstained at retrieval with `0` calls; `NEG-HO10` abstained `calls=1, err=None`; `ROB_UNANS_01` excluded per PO re-adjudication) |
| **G4-12** | Clean complete Quiz sets | `>= 6/8` | **`FAIL`** | `HYBRID_DETERMINISTIC_AND_AI_JUDGED` | Historical Wave 2: **`0/8` clean `5/5` sets `< 6/8`** (Phase C fix `d6b3491` offline-verified; live rerun not authorized) |
| **G4-13** | Joint semantic PASS Quiz slots | `>= 32/40` | **`FAIL`** | `HYBRID_DETERMINISTIC_AND_AI_JUDGED` | Historical Wave 2 (denominator `= 40` Core slots, structural ceiling `20/40`): **`16/40 (40.0%) < 32/40`** (`4` Core fails: `QZ_01:Q2/Q3`, `QZ_04:Q2`, `QZ_05:Q3`; Probes `7/8 PASS`, `PROBE_QZ_03:Q4` FAIL) |
| **G4-14** | Study Topics Precision | `>= 90%` | **`PASS`** | `MACHINE_VERIFIED` | State 6.8.4 offline Precision = **`92.86% >= 90%`** on resolved `state7_v2` concepts |
| **G4-15** | Study Topics Recall | `>= 90%` | **`PASS`** | `MACHINE_VERIFIED` | State 6.8.4 offline Recall = **`97.50% >= 90%`** on resolved `state7_v2` concepts |
| **G4-16** | HTTP edge cases | `= 100%` | **`PASS`** | `HUMAN_VERIFIED` | **`9/9 = 100% PASS`** confirmed by PO in State 4 + verified in backend API regression |
| **R4-01** | Quiz token reduction *(research objective)* | `>= 30%` | **`NOT MET`** | `MACHINE_VERIFIED` | Historical State 4 A/B result: `+12.75%` per verified question (`< 30%`); `NOT MET` preserved |

---

## 2. Roadmap (`RM_02`, `RM_03`) & Tutor (`wave4_tutor_non_judge`, `wave4_tutor_judge`)

| Track | Scope | Result | Method | Summary |
| :--- | :--- | :---: | :--- | :--- |
| **Roadmap (`wave3_roadmap`)** | `RM_02` (Tree), `RM_03` (Graph) | **`0/2` Semantic PASS (`FAIL`)** *(DAG acyclic `2/2`)* | `HYBRID_DETERMINISTIC_AND_AI_JUDGED` | `RM_02`: `6` items, `7` edges, noisy `T12`, duplicate BST, Heap depending on BST, missing mandatory Tree KUs (`77` noisy uncovered). `RM_03`: `12` items, **`0` prerequisite edges**, duplicates, OCR/off-topic headings, missing BFS/Dijkstra/Bellman-Ford (`23` uncovered). |
| **Tutor Non-Judge (`wave4_tutor_non_judge`)** | `12` scenarios (`9` valid + `3` `truncated_json`) | **`7/12` overall (`77.78%` of `9` valid)** | `HYBRID_DETERMINISTIC_AND_AI_JUDGED` | `7` PASS (`TUT_01..04, 07, 10, 11`); `3` historical `truncated_json` FAIL (`TUT_05, 06, 08`, bounded retry `de77e34` awaits live rerun); `TUT_09` FAIL (`std::inplace_merge` complexity contradiction); `TUT_12` FAIL (Two Sum context leak on Link-Cut Tree — **root cause fixed in Phase D `TutorQueryBuilder`**). |
| **Tutor Judge-Aware (`wave4_tutor_judge`)** | `6` scenarios (`TUT_J01`–`TUT_J06`) | **`DEFERRED — ENVIRONMENT UNAVAILABLE`** *(dry-run `6/6 PASS`)* | `DEFERRED` | Excluded from current live evaluation budget (`-8` calls / `-28,000` tok) per Project Owner State 6.5 Scope Update (Judge0 Ubuntu VM unavailable before Final). |

---

## 3. Independent Blinded Cross-Check, F18/F19/F20 Remediation & Revised Non-Judge Budget

- **Cross-Check Agreement (`cross_check_report.json`):** `49/57 (85.96%)` exact First-Pass vs Blinded Second-Pass agreement across all `57` active units (`100%` on Tutor `9/9` and Roadmap `2/2`; `8` disagreements in Chat/Quiz adjudicated conservatively as `FAIL`).
- **Evaluation Integrity Remediation (Phase D):**
  - **F18 (Replay vs Evaluator):** `evaluation/state7_semantic/replay_and_evaluator.py` binds every replayed verdict to `(item_id, input_sha256, gt_version, rubric_version)`. Any changed output/explanation/citation invalidates the old verdict (`STALE_OUTPUT_CHANGED` → `INCONCLUSIVE`); missing items return `NOT_EVALUATED` (ZERO default semantic PASS).
  - **F19 (Evidence Verifier & Ledger Reconciliation):** `verify_hash_strict()` returns `HASH_RECORDED` when `expected_sha256=None` (never `EXACT_HASH_MATCH` without an independent baseline), verifies the explicit 6-ZIP inventory, and reconciles all `8` historical `checkpoint_live.json` files to **`143` attempts / `440,571` reserved tokens / `265,218` reported tokens**.
  - **F20 (Judge0 Handover):** `scripts/run_judge0_vm_qualification.ps1` + `scripts/ingest_judge0_qualification.py` verified offline (`6/6` required live test IDs, zero skipped, JUnit XML + Playwright JSON + SHA-256 checksums); live execution **DEFERRED — ENVIRONMENT UNAVAILABLE** per PO Scope Update.
- **Live Groq Consumption (Authorized `v5` Non-Judge Targeted-First Execution on `5bb79bb` / `9acf905`):**
  - **Approved Cap:** `119` calls / `348,000` reserved tokens (`wave4_tutor_judge` deferred per PO Scope Update).
  - **Actual `v5` Consumption:** **`97` calls / `304,090` reserved tokens / `186,242` reported tokens** (`0` unreported calls; stopped cleanly within both the `119/348k` approved cap and Groq's `200,000` UTC TPD limit; `artifacts/state7_live_eval_v5/v5_semantic_closure_summary.json`).
  - **Measured `v5` Current Results (`human_verified=false`, Blinded Subagent Cross-Checked):**
    - **Chat Targeted 10 Historical Failed Cases (`9` calls / `29,741` res / `19,554` rep):** **`5/10` repaired to `PASS`** (`HO4-04, 05, 10, 15, 19`; `8/8` non-abstained `100%` 6-layer citation validity; mean answered faithfulness `87.75%`); residual `5/10` FAIL (`HO4-01, 06, 14, 16, 20`). Status: `TARGETED VERIFIED — FULL HO20 GATE NOT CLAIMED PASS`.
    - **Tutor 5 Historical Failed Cases (`10` calls / `36,836` res / `25,044` rep):** **`2/5` repaired to `PASS`** (`TUT_08_ALGO_EXPLANATION` fixed `truncated_json`; `TUT_09_COMPLEXITY_ANALYSIS` fixed `std::inplace_merge` conditional complexity); `TUT_05` fixed JSON truncation but failed L1 anti-spoiler; `TUT_06` fail-closed `502 truncated_json`; `TUT_12` still `FAIL`.
    - **Roadmap `RM_02` & `RM_03` (`24` calls / `61,695` res / `36,758` rep):** Structural progress (`RM_02` eliminated `Heap->BST`, uncovered `77->53`; `RM_03` edges `0->3`, OCR/DP noise removed, uncovered `23->12`), but **`0/2` semantic PASS (`FAIL`)** preserved honestly.
    - **Quiz Core `QZ_01..QZ_06` (`54` calls / `175,818` res / `104,886` rep; `QZ_07..08` not run after hitting `180k` Quiz cap):** Yield rose **`+42.9%`** (`20/30` vs `14/30` historical; `QZ_01` off-topic bug eliminated `3/3 PASS`); **`13/20` generated questions PASS** (`13/40` over Core 8 denominator, `0/8` clean `5/5` sets → `G4-12` & `G4-13` remain `FAIL`).
- **Post-`academic-rc-v1` Refinement Verification (`feat/final-quality-improvement` @ `b959c47`, `v6` within remaining PO budget — `11` calls / `40,544` reserved / `22,285` reported tokens; cumulative `110/119` calls, `347,544/348,000` reserved tokens; `> 177k` fresh-day TPD preserved for Final Demo; all blinded verdicts `human_verified=false`):**
  - **Offline Regression:** Backend **`867 passed, 0 failed`** (`90` real-PG/live skipped), Frontend **`81/81` Vitest PASS** + `tsc -b` + `vite build` PASS. CI workflow updated to run on `main`, `integration/state-6-final`, and `feat/**`.
  - **Roadmap (`RM_02`):** Calls cut **`-67%`** (`4` vs `12` calls in `v5`, `8,496` reported tokens); **single connected acyclic DAG rooted at `T2 Tree Fundamentals`** (vs `7` disconnected roots in `v5`), `0` noisy slide headings in active items, `0` forbidden `Heap -> BST` edges (`raw_sha256=c8039ca63f68100f`, blinded AI verdict **`PARTIAL`** — core Tree units covered; AVL/B-Tree/Tree Traversal rejected on strict `unsupported_excerpt` quote gate; `RM_03` stopped cleanly at token cap).
  - **AI Code Tutor (`TUT_05_HINT_L1`, `TUT_06_HINT_L2`, `TUT_12`):** `TUT_05` (`raw_sha256=e6dd576a3d6e6ff0`) and `TUT_06` (`raw_sha256=e7832b5e6a33d0a5`) upgraded from `v5 FAIL` → blinded AI **`PASS`** in `2` calls / `5,282` reserved / `3,298` reported tokens. In C0.1 (`9e31406`), `TUT_12` required-RAG admission overflow was fixed cleanly by measuring final `prompt_builder.build()` messages inside `EvidencePacker.pack()` (verified offline across boundary/overflow/unsupported cases; live rerun NOT executed to preserve Final Demo budget).
  - **Roadmap C0.2 (`9e31406`):** Added strict PDF ligature normalization (`ﬁ/ﬂ/ﬀ/ﬃ/ﬄ`) in `study_output.py` (without relaxing contiguous quote verification) and OCR/fragment filtering in `study_planner.py` `_heading()` for `uncovered_topics` (verified offline).
  - **Quiz (`QZ_01`):** Expanded deterministic Python templates (`bst_traversal` preorder, `bst_search` worst-case `O(n)`, `quick_sort` stack space `O(log n)`, `dijkstra` Binary Min-Heap, `bfs`/`dfs`, `hash_table` expected/worst, `stack_push_pop`, plus fixed Linear Probing duplicate-distractor bug) committed `3/5` verified BST slots at `0` LLM calls; slots `4–5` stopped cleanly at the conservative `9,000`-token smoke cap (`3` calls / `8,823` reserved / `4,493` reported). Full `G4-12`/`G4-13` live re-evaluation remains pending future budget.
- **Authorized Live Evaluation `v7` (`chore/final-project-cleanup` @ `e6132f2`, `65` calls / `212,213` reserved / `125,718` reported tokens, `1` unreported transient `rate_limit` call; today's total `v6+v7` = `148,003 / 200,000` reported tokens, preserving `~51,997 >= 50,000` tokens for Final Demo; all blinded verdicts `human_verified=false`):**
  - **V7.1 Tutor (`TUT_12_DSA_KNOWLEDGE_ABSTENTION`, `2` calls / `7,340` res / `4,679` rep):** **`PASS`** (`raw_sha256=bf24379dabaaf524`) — C0.1 exact final-message admission budgeting eliminated `413`; honest abstention on unsupported Link-Cut Tree with valid citations `[1][2][3]` and zero ambient Two Sum leakage. Combined with `v6` `TUT_05`/`TUT_06` `PASS`, all 3 previously failing Tutor scenarios are now live-verified `PASS` (`human_verified=false`).
  - **V7.2 Roadmap (`RM_02` + `RM_03`, `8` calls / `29,372` res / `16,564` rep — `-67%` calls & `-55%` reported tokens vs `v5` `24` calls / `36,758` rep):** `RM_02` **`PARTIAL`** (`raw_sha256=5241f0664f40bd04`, `4` calls, `4` clean active items, valid acyclic DAG, `0` forbidden `Heap->BST` edges; missing AVL/B-Tree/Traversal); `RM_03` **`FAIL`** (`raw_sha256=fa92b28f7b4591f5`, `4` calls, `3` items; `T8 Directed Graph` misgrounded on Suffix Automaton, `T1 BFS` syllabus-only stub).
  - **V7.3 Quiz Core 8 (`QZ_01..QZ_07` completed, `QZ_08` stopped at `165k` cap; `51` calls / `162,472` res / `96,627` rep, export `sha256=e21271812d9c5e3b`):** Semantic PASS rate over generated questions rose from **`65.0%` (`13/20` in `v5`) → `80.95%` (`17/21` in `v7`)** (`QZ_01 4/4`, `QZ_03 3/3`, `QZ_04 4/4`, `QZ_07 4/4` all `100%` PASS!); formal gates **`G4-12` (`0/8` clean `5/5` sets)** and **`G4-13` (`17/40 = 42.5%`)** remain **`FAIL`**.
  - **V7.4 Chat 5 Residual Failed Cases (`HO4-01, 06, 14, 16, 20`; `4` calls / `13,029` res / `7,848` rep):** `0/5 PASS`, `1/5 PARTIAL` (`HO4-16`), `4/5 FAIL` (`HO4-01` DSU `off_topic` false abstention `0` calls, `HO4-06` `truncated_text` extractive math stripping, `HO4-14` false abstention, `HO4-20` AVL-vs-balanced-BST conflation); citation label validity `5/5 (100%)`. Remaining 15 `HO20` cases not rerun to preserve `>= 50,000` tokens for Final Demo; `G4-07`/`G4-10` remain **`FAIL`**.
