# STATE 4 → STATE 6 & STATE 7 DEFINITIVE TECHNICAL HANDOVER

**Closure Date (UTC):** `2026-12-10`  
**Authoritative Branch:** `feat/state-4-re-evaluation`  
**Annotated Closure Tag:** `state-4-evaluation-closed-v1`  
**Frozen Candidate Evaluated:** `state3_e5_frozen` (`58ee069e35382efc26edaf1f773bad3ba2990bb6`) vs Paired Baseline `state2_minilm_frozen` (`23f96bea87c89ba6358a6efd32849e44ef9046d6`)  
**Formal State 4 Status:** **`CLOSED WITH KNOWN LIMITATIONS — QUALITY NO-GO`**

> **Mandatory Governance Distinction:** Closing State 4 concludes the **comprehensive re-evaluation phase** (`158/158` eligible live cases completed within approved budget). It is **NOT** quality acceptance (`QUALITY NO-GO`) and **NOT** production readiness. Every failed gate, partial gate, pending evidence limitation, and unmet research objective (`R4-01`) is preserved verbatim below as the immutable baseline for State 6 (Update) and State 7 (Final Testing & Deployment).

---

## 1. Frozen State 4 Baseline Metrics (Comparison Reference for State 6 & State 7)

| Evaluation Area | Metric / Gate | Frozen State 4 Baseline (`state3_e5_frozen`) | Paired Baseline (`state2_minilm_frozen`) | Gate / Target | Status |
|---|---|---:|---:|---|---|
| **Embedding Integrity** | Truncation Rate (`G4-03`) | **`0.00%`** (`0/6,366` chunks) | `43.20%` | `= 0%` | **`PASS`** |
| **Core RAG (`Q40 v3`)** | Graded nDCG@5 (`G4-04`) | **`0.7129`** *(sens `[0.7062, 0.7129]`)* | `0.7150` | `≥ 0.70` | **`PASS`** |
| **Core RAG (`HO20 v2`)** | Graded nDCG@5 (`G4-04`) | **`0.7111`** (`20/20` resolved) | `0.7160` | `≥ 0.70` | **`PASS`** |
| **Core RAG (`Q40 v3`)** | Complete Evidence Recall@15 (`G4-05`) | **`77.5%`** (`31/40`) | `65.0%` (`+12.5%`) | `≥ 75%` | **`PASS`** |
| **Core RAG (`HO20 v2`)** | Complete Evidence Recall@15 (`G4-05`) | **`80.0%`** retr / `75.0%` all-KU | `75.0%` / `70.0%` | `≥ 75%` | **`PASS`** |
| **Core RAG (`Q40 v3`)** | Packed Complete Evidence (`G4-06`) | **`60.0%`** (`24/40`) | `45.0%` (`+15.0%`) | `≥ 70%` | **`FAIL (Q40)`** |
| **Core RAG (`HO20 v2`)** | Packed Complete Evidence (`G4-06`) | **`75.0%`** retr / `70.0%` all-KU | `70.0%` / `65.0%` | `≥ 70%` | **`PASS (HO20)`** |
| **Chat Correctness** | `HO20` Direct Human (`G4-07`) | **`40.0%`** (`8/20 PASS`, `12 FAIL`) | — | `≥ 80%` | **`FAIL`** |
| **Chat Correctness** | `Q40` (`5` direct + `35` AI-assisted) | **`35.0%`** (`14/40 PASS`, `26 FAIL`) | — | `≥ 80%` | **`FAIL`** |
| **Chat Correctness** | `ROB` Eligible (`22` AI-assisted) | **`40.9%`** (`9/22 PASS`, `13 FAIL`) | — | `≥ 80%` | **`FAIL`** |
| **Chat Paired (35 cases)** | Paired Subset (AI-assisted) | `31.43%` (`11/35 PASS`) | `34.29%` (`12/35 PASS`) | Comparative | `S2 +1 case` |
| **Chat Abstention** | False Abstention Rate (`G4-08`) | `HO20: 10.0% (2/20)`; `Q40: 5.0% (2/40)` | `HO20: 10.0% (2/20)` | `≤ 10%` | **`PASS`** |
| **Chat Citations** | 6-Layer Automated Label Validity (`G4-09`) | **`94.20%`** (`65/69`; `4` invalid) | — | `= 100%` | **`FAIL`** |
| **Chat Faithfulness** | RAGChecker Sample `n=12` (`G4-10`) | **`80.83%`** (`88.18%` excl. abstention; GT Recall `76.81%`) | — | `≥ 90%` | **`FAIL`** |
| **Negative Controls** | Unanswerable Accuracy (`G4-11`) | Excluded (`5` unvalidated GT `PENDING`, `0` tok) | — | `= 100%` | **`PENDING`** |
| **Quiz (8 Topics A/B)** | Clean `5/5` Sets (`G4-12`) | **`1/8`** (`BST_R2` only) | `1/8` (`Hash Table` only) | `≥ 6/8` | **`FAIL`** |
| **Quiz (8 Topics A/B)** | Accepted / Joint Semantic PASS (`G4-13`) | `22/40` accepted; **`17/40`** corr; **`14/40`** grd; **`13/40`** joint *(AI-assisted)* | `22/40` acc; `17/40` corr; `12/40` grd; `11/40` joint | `≥ 32/40` | **`FAIL`** |
| **Quiz Research Target** | Token Reduction S3 vs S2 (`R4-01`) | `+6.63%` raw *(confounded)* / **`-9.06%`** clean 6-topic (`+12.75%` tok/verified-Q) | `119,237` tok (`95,913` clean 6) | `≥ 30%` | **`NOT MET`** |
| **Quiz Probes (S3)** | `QZ_08` / `QZ_03_RAW_VALIDATION` | `QZ_08: 0/5` (`failed`); `QZ_03_RAW: 4/5` (`4/4` corr, `2/4` grd, `2/4` joint) | — | Diagnostic | `DEFECT CONFIRMED` |
| **Study Topics** | Precision (`G4-14`) / Recall (`G4-15`) | Precision `93.44%` `[87.69%, 93.85%]`; **Recall `71.25%` `[61.96%, 72.62%]`** | — | `≥ 90%` / `≥ 90%` | **`PENDING` / `FAIL`** |
| **Legacy Roadmap** | `RM_02` & `RM_03` (`state3_e5_frozen`) | Structural `2/2` HTTP/DAG, `31/31` cits, `24/26` quotes; **Semantic `0/2` (`FAIL/FAIL` AI-assisted)** | Dec 6 ref: `13`/`11` items | Qualitative | **`FAIL (SEMANTIC)`** |
| **HTTP Edge Cases** | Contract Compliance (`G4-16`) | **`9/9` (`100%`)** *(confirmed status/expected scope)* | — | `= 100%` | **`PASS`** |
| **Budget & Telemetry** | Usage / Calls / Tests | `564,574 / 650,000` tok (`40,000` reserve LOCKED); `167/320` ledger calls (`292` inner HTTP); `23/23` offline tests PASS | — | Within Caps | **`PASS (OBSERVABILITY CAVEAT)`** |

---

## 2. Prioritized P0 / P1 Improvement Backlog for State 6 & State 7

> **Strict Epistemic Separation:** Every item below explicitly separates **Confirmed Defects** (directly observed in State 4 artifacts) from **Proposed Root Causes** (hypotheses to validate via controlled experiments in State 6/7).

### P0-01 — Chat Academic Correctness, Completeness & False Abstention (`G4-07 FAIL`, `G4-10 FAIL`)
- **Confirmed Defects:**
  - `HO20` direct human correctness is **`40.0%` (`8/20 PASS`)**; `Q40` is **`35.0%` (`14/40 PASS`)**; eligible `ROB` is **`40.9%` (`9/22 PASS`)**.
  - Answers frequently omit mandatory KUs even when the supporting evidence is retrieved in Top-15 (`CER@15 = 77.5%–80.0%`).
  - Output length truncation (`finish_reason="length"` → `truncated_text`) forced extractive fallbacks on `HO4-03`, `HO4-08`, `Q018`, `Q034`, `Q037`, `Q039`.
  - False abstentions on answerable questions (`HO4-01`, `HO4-14`, `Q014`, `Q025`) caused `0.00` faithfulness on `HO4-14` (`RAGChecker`).
- **Proposed Root Causes:**
  - Overly aggressive abstention triggers on high-precision queries when single-chunk reranker confidence dips despite sufficient multi-chunk support.
  - Chat prompt lacks explicit sub-question / KU decomposition instructions and `max_completion_tokens` ceiling truncates multi-part Vietnamese DSA explanations.
- **Affected Components & Source Files:**
  - `backend/app/generation/rag_engine.py`
  - `backend/app/generation/abstention.py`
  - `backend/app/generation/prompts/dsa_prompts.py`
  - `backend/app/generation/llm_client.py`
  - `backend/app/orchestration/chat_retrieval.py`
  - `backend/app/orchestration/query_rewriter.py`
- **Required Regression Tests:**
  - Unit tests covering multi-part query preservation, non-abstention on answerable high-overlap evidence (`HO4-01`, `HO4-14`, `Q014`, `Q025`), and non-truncation on long algorithmic derivations (`HO4-03`, `Q018`, `Q034`).
  - Live State 7 re-evaluation on frozen `HO20 v2` (`20`), `Q40 v3` (`40`), and `ROB` (`22`).
- **Acceptance Criteria:**
  - `G4-07`: `≥ 80%` academic correctness & completeness on `HO20`, `Q40`, and `ROB` (human-audited).
  - `G4-08`: False abstention strictly `≤ 10%` (target `≤ 5%`), resolving `HO4-01` & `HO4-14`.
  - Zero `truncated_text` extractive fallbacks on standard benchmark queries.

---

### P0-02 — Context Packing & Post-Rerank Evidence Loss (`G4-06 FAIL` on `Q40`)
- **Confirmed Defects:**
  - On `Q40 v3`, Complete Evidence drops **`17.5` percentage points** from `CER@15 = 77.5% (31/40)` down to `Packed CER = 60.0% (24/40)` (`< 70%` gate).
  - Multi-evidence (`jointly_necessary`) questions lose secondary chunks during fixed-budget top-k packing.
- **Proposed Root Causes:**
  - Contiguous top-k packing selects redundant/overlapping chunks from the same page or section, exhausting the context character/token budget before secondary KU chunks from ranks `6–15` are packed.
- **Affected Components & Source Files:**
  - `backend/app/orchestration/chat_retrieval.py`
  - `backend/app/retrieval/hybrid_search.py`
  - `backend/app/retrieval/reranker.py`
  - `backend/app/retrieval/config.py`
- **Required Regression Tests:**
  - Offline retrieval/packing test suite on `Q40 v3` (`40`) and `HO20 v2` (`20`) asserting KU-level `single`/`alternative`/`jointly_necessary` packed coverage without tuning on held-out answers.
  - Unit tests for MMR / section-diverse deduplicating context packing.
- **Acceptance Criteria:**
  - `G4-06`: `Packed Complete Evidence ≥ 70%` on **`Q40 v3`** AND maintained `≥ 70%` on **`HO20 v2`** without regressing `Graded nDCG@5 ≥ 0.70` (`G4-04`) or `CER@15 ≥ 75%` (`G4-05`).

---

### P0-03 — Citation-Label Validity, Semantic Grounding & Faithfulness (`G4-09 FAIL`, `G4-10 FAIL`)
- **Confirmed Defects:**
  - Automated 6-layer citation-label validity is **`94.20%` (`65/69`)** (`4` invalid: `Q003`, `Q007`, `Q015`, `MT-SWITCH`).
  - `RAGChecker` Mean Faithfulness (`n=12`) is **`80.83%`** (`88.18%` even excluding `HO4-14` abstention; both `< 90%`).
  - Quiz semantic grounding is only **`58.33%` (`28/48`)** (`14/22` S3 primary, `12/22` S2 primary, `2/4` `QZ_03_RAW`); multiple answers are academically correct from external knowledge but cite irrelevant or insufficient passages (`#11`, `#13`, `#18`, `#19`, `#21`, `#22`, `#31`, `#33`).
  - Roadmap `support_quote` verbatim check failed on `T10` in both `RM_02` and `RM_03` (`24/26`).
- **Proposed Root Causes:**
  - Missing strict post-generation citation-label sanitizer/validator in Chat (allowing out-of-range, unmapped, or dangling labels).
  - Quiz and Roadmap quote/explanation verifiers check superficial lexical overlap rather than claim-level entailment against the cited chunk.
- **Affected Components & Source Files:**
  - `backend/app/generation/citations.py`
  - `backend/app/generation/rag_engine.py`
  - `backend/app/generation/study_output.py`
  - `backend/app/generation/quiz_generator.py`
  - `backend/app/generation/revision_generator.py`
- **Required Regression Tests:**
  - Unit tests covering all 6 citation-validation layers (out-of-range labels, missing citation map entries, multi-turn topic switch `MT-SWITCH`, abstention citation suppression).
  - Quote substring & entailment regression tests on previously failing Chat/Quiz/Roadmap fixtures.
- **Acceptance Criteria:**
  - `G4-09`: Automated 6-layer citation-label validity **`= 100%`** across all non-abstained Chat outputs.
  - `G4-10`: `RAGChecker` Mean Faithfulness **`≥ 90%`** on the prespecified 12-case sample (with `0` contradicted claims).
  - Quiz & Roadmap semantic grounding **`≥ 85%`** and verbatim `support_quote` match **`= 100%`**.

---

### P0-04 — Quiz Completion, Answer Uniqueness, Preconditions & Computational Accuracy (`G4-12 FAIL`, `G4-13 FAIL`)
- **Confirmed Defects:**
  - Clean `5/5` set rate is **`1/8`** on both `state3_e5_frozen` and `state2_minilm_frozen` (`< 6/8` gate `G4-12`).
  - Only **`22/40` (`55.0%`)** questions accepted on `state3_e5_frozen`, with **`17/40`** Correctness PASS, **`14/40`** Grounding PASS, **`13/40`** Joint PASS (`< 32/40` gate `G4-13`).
  - Specific recurring semantic failures confirmed in Day 3 & Day 4 QA:
    - **Simultaneously valid / duplicate correct options:** `#03` (Dijkstra initialization options A & C), `#28` (Hash Table average-case A vs worst-case D without specifying regime).
    - **Missing algorithm preconditions/assumptions:** `#02` (heap type unspecified), `#05` (BFS isolated source vertex), `#19` (Quick Sort partitioning/distinct keys), `#23` (general vs single-source DFS), `#27` (hash bucket/query/load distribution).
    - **Computational/mathematical explanation errors:** `#10` (BST insert comparing against newly inserted key `60`), `#15` (confusing $\log_2 n$ with $\log^2 n$), plus Day 3 `AVL.Q3` & `QuickSort.Q3`.
  - Broad-topic probe `QZ_08` (`Algorithm Design Techniques`) failed **`0/5`** (`missing_question_context` on every candidate).
- **Proposed Root Causes:**
  - `quiz.checker` does not explicitly verify option mutual exclusivity across complexity regimes (best/average/worst) or require explicit precondition clauses.
  - Refill loop (`MAX_PASSES = 3`) exhausts retries when strict quote/self-contained rejections cascade without repairing rejected slots or diversifying blueprints.
- **Affected Components & Source Files:**
  - `backend/app/generation/quiz_generator.py`
  - `backend/app/generation/quiz_blueprint.py`
  - `backend/app/generation/quiz_solvers.py`
  - `backend/app/generation/study_output.py`
  - `backend/app/schemas/quiz_topics.py`
  - `backend/app/orchestration/request_flow.py`
- **Required Regression Tests:**
  - Deterministic unit tests verifying option uniqueness, complexity-regime disambiguation, precondition enforcement, and arithmetic trace checks on `#02/#03/#05/#10/#15/#23/#27/#28`.
  - Broad-topic blueprint test for `QZ_08` (`Algorithm Design Techniques`) and comma-topic test for `QZ_03_RAW_VALIDATION`.
- **Acceptance Criteria:**
  - `G4-12`: **`≥ 6/8`** clean `5/5` sets passing semantic QA on the 8 primary topics.
  - `G4-13`: **`≥ 32/40`** accepted questions passing joint semantic correctness + grounding QA.
  - Zero duplicate-correct-option failures in audited quiz sets.

---

### P0-05 — Legacy Roadmap Mandatory Topic Coverage, Pedagogical Sequencing, Scope Drift & Corpus Hygiene (`RM_02` & `RM_03` Semantic `FAIL`)
- **Confirmed Defects:**
  - Both `RM_02` and `RM_03` failed **all 5 qualitative rubric dimensions** (`Semantic Correctness: FAIL`, `Semantic Grounding: FAIL`), despite passing structural checks (`HTTP 2/2`, `DAG 2/2`, `31/31` citations resolved).
  - **Mandatory topic omissions:** `RM_02` omitted **`AVL`** (`KU3 FAIL`) and had incomplete Binary Tree traversals / BST / Heapify (`KU1/KU2/KU4 PARTIAL`); `RM_03` omitted **`BFS`** (`KU2 FAIL`) and lacked full graph representations & shortest-path preconditions (`KU1/KU4 PARTIAL`).
  - **Pedagogical prerequisite inversion:** `RM_02` placed advanced weighted-tree access (`T10`) as a prerequisite before `T2` Tree Fundamentals; `RM_03` lacked foundational prerequisites for advanced DFS/shortest-path.
  - **Scope drift & duplication:** `RM_02` drifted into `T8–T11` advanced topics and duplicated `T1`/`T4`; `RM_03` duplicated Fibonacci Heap (`T5`/`T9`), relied on a Table of Contents (`T18`), and drifted into computational complexity (`T12`/`T13`).
  - **Corpus source-quality defect:** `RM_03.T21` failed to distinguish FIFO Queue, Stack, and Priority Queue because **its cited source chunk itself contains misleading statements** (confirmed corpus-quality defect, not solely LLM hallucination).
  - **Boilerplate noise:** `uncovered_topics` leaked PDF/slide boilerplate (`Scan to open on Studeersnel`, `ĐỗBích Diệp - Khoa CNTT`, `Become A Better Developer`, `G NGHỆ THÔNG TIN - ĐHQG-HCM`, `Tips 💡`) and already-covered topics.
- **Proposed Root Causes:**
  - `inventory_for_roadmap` / `study_planner` ranks candidate headings without hard goal-subtopic coverage constraints, without difficulty-tier pedagogical ordering, and without boilerplate/TOC heading filtering.
  - No corpus hygiene filter flags or quarantines low-quality / erroneous slide chunks during ingestion.
- **Affected Components & Source Files:**
  - `backend/app/generation/revision_generator.py`
  - `backend/app/generation/study_planner.py`
  - `backend/app/orchestration/request_flow.py`
  - `backend/app/orchestration/study_evidence.py`
  - `backend/app/document_processing/document_parser.py`
  - `backend/app/document_processing/text_cleaner.py`
  - `backend/app/document_processing/metadata.py`
- **Required Regression Tests:**
  - Unit tests asserting mandatory subtopic coverage (`Binary Tree`, `BST`, `AVL`, `Heap` for `RM_02`; `Representation`, `BFS`, `DFS`, `Shortest Path` for `RM_03`), boilerplate heading stripping, deduplication, and difficulty-tier prerequisite validation.
  - Corpus hygiene audit test flagging/remediating the misleading Queue/Stack/Priority Queue passage cited in `RM_03.T21`.
- **Acceptance Criteria:**
  - `100%` of explicitly requested goal subtopics present in generated Roadmap items (not dropped to `uncovered_topics`).
  - `0` pedagogical foundational-after-advanced inversions; `0` boilerplate/TOC items; `100%` verbatim `support_quote` match; corpus defect in `RM_03.T21` remediated or flagged.

---

### P1-01 — Study Topics Extraction Recall & Bilingual Alias Coverage (`G4-15 FAIL`, `G4-14 PROVISIONAL`)
- **Confirmed Defects:**
  - Confirmed `supported` recall is **`71.25%` (`57/80`)**, with uncertainty interval **`[61.96%, 72.62%]`** — strictly below the `≥ 90%` gate even at the upper bound (`23` confirmed `supported` concepts missed).
  - Precision (`supported` only) is `93.44%` (`57/61`), but lower uncertainty bound (`87.69%`) falls below `90%` due to `4` unresolved extracted concepts (`G4-14 PROVISIONAL`).
- **Proposed Root Causes:**
  - Section/heading-driven extraction misses concepts taught inside body paragraphs without dedicated headings, and misses Vietnamese–English synonym aliases (e.g., compound/bilingual concept names).
- **Affected Components & Source Files:**
  - `backend/app/orchestration/concept_inventory.py`
  - `backend/app/api/routes/study_topics.py`
  - `backend/app/document_processing/metadata.py`
- **Required Regression Tests:**
  - Offline extraction evaluation against the confirmed `102`-concept inventory (with atomic splitting of `REF-IND-03`, `REF-IND-05`, `REF-IND-09` evaluated separately from the frozen baseline denominator).
- **Acceptance Criteria:**
  - `G4-14`: Precision `≥ 90%` (including lower uncertainty bound).
  - `G4-15`: Recall `≥ 90%` on confirmed `supported` concepts.

---

### P1-02 — Quiz Token Efficiency (`R4-01 NOT MET`) & Provider Resilience
- **Confirmed Defects:**
  - `R4-01` (`≥ 30%` token reduction) is **`NOT MET`**: raw 8-topic reduction `+6.63%` is confounded by two early `err=provider` terminations (`QZ_S4_07_Hash_Table` `2/5`, `QZ_S4_08_Stack_and_Queue` `0/5`); clean 6-topic comparison shows **`-9.06%`** total tokens (`104,605` vs `95,913`) and **`+12.75%`** tokens/verified-Q (`5,230.3` vs `5,994.6`).
  - Deterministic templates activated on only **`3/8` topics** (`5/22` accepted S3 questions: `BST`, `Quick Sort`, `Merge Sort`).
  - Multi-call workflows (`6–12` inner calls under `8,000` TPM) experienced transient `err=provider` failures (S3 `Hash Table`, `Stack and Queue`) and `timeout` (S2 `Merge Sort`).
- **Proposed Root Causes:**
  - Narrow deterministic template coverage (`quiz_solvers.py`) forces most topics through full multi-pass LLM candidate + checker + explanation loops (`~16k–20k` tok/topic).
  - Fixed pacing / retry logic does not dynamically adapt to Groq `x-ratelimit-remaining-tokens` / `x-ratelimit-reset-tokens` headers or distinguish transient provider 5xx from quota exhaustion.
- **Affected Components & Source Files:**
  - `backend/app/generation/quiz_solvers.py`
  - `backend/app/generation/quiz_generator.py`
  - `backend/app/generation/llm_client.py`
  - `backend/app/generation/provider_budget.py`
  - `backend/app/core/config.py`
- **Required Regression Tests:**
  - Unit tests for deterministic solvers across all 8 core DSA topics (`BST`, `AVL`, `Quick Sort`, `Merge Sort`, `Dijkstra`, `BFS/DFS`, `Hash Table`, `Stack/Queue`).
  - Mocked rate-limit/5xx resilience tests verifying header-driven pacing and bounded transient retry without ever retrying `quota_exceeded`.
- **Acceptance Criteria:**
  - Deterministic template activation on `≥ 6/8` topics; `0` transient `provider` or `timeout` failures during State 7 8-topic validation; measurable token/verified-Q reduction reported transparently against State 4 baseline (`5,230.3` tok/Q clean 6-topic).

---

### P1-03 — Verification & Audit Observability (`G4-01` Observability Caveat: `NOT_PERSISTED`)
- **Confirmed Defects:**
  - Frozen backend did not persist `deterministic_problem_spec`, step-by-step solver execution traces, `llm_verification_result` payloads, or Roadmap rejected candidate/quote logs (`NOT_PERSISTED` across all `48` Quiz questions and `2` Roadmap runs).
- **Proposed Root Causes:**
  - `StudyMetrics` (`telemetry.py`) tracks aggregate counts (`deterministic_verified`, `content_retries`, `provider_calls`, `token_usage`) but discards per-slot verification traces after request completion.
- **Affected Components & Source Files:**
  - `backend/app/core/telemetry.py`
  - `backend/app/generation/quiz_generator.py`
  - `backend/app/generation/quiz_solvers.py`
  - `backend/app/generation/revision_generator.py`
  - `backend/app/api/middleware/observability.py`
- **Required Regression Tests:**
  - Integration tests verifying opt-in structured trace persistence (problem spec, solver trace, checker verdict, rejection reason) without leaking secrets or inflating production responses.
- **Acceptance Criteria:**
  - `100%` of State 7 audited Quiz and Roadmap runs persist verifiable solver specs, execution traces, and checker/rejection logs (`0` `NOT_PERSISTED` audit gaps).

---

## 3. Remaining Evidence Limitations (Explicitly Preserved — NOT Claimed Resolved)

1. **Unvalidated Ground Truth Negative Controls (`5` `PENDING`):** `ROB_UNANS_01`, `ROB_UNANS_02`, `ROB_UNANS_03`, `ROB_UNANS_04`, `NEG-HO10` remain unvalidated and excluded from live execution (`0` tokens). `G4-02` and `G4-11` remain **`PENDING`**.
2. **Unresolved Concept Inventory Units (`12` `PENDING`):** `REF-EX-57`, `REF-EX-61`, `REF-MC-02/03/04/10/12/14/15/16/17`, `REF-IND-05` remain **`PENDING`** (`G4-14` provisional).
3. **Original Blind Retrieval Judgments (`4` `PENDING`):** `Q025` (#30, #33) and `Q037` (#38, #43) remain **`PENDING`** in the frozen blind judgment set; their 4 contextual proposals (`0, 0, 1, 1`) are stored separately in `STATE4_CONTEXTUAL_RETRIEVAL_ADJUDICATIONS.json`.
4. **Provenance Composition (`201` combined QA units):** `34` `human_direct_confirmed` (`20` S3 HO20, `5` S3 Q001–Q005, `9` HTTP edge cases) vs `150` `ai_assisted_authorized` (`148` in `STATE4_CONSOLIDATED_QA.jsonl` + `2` in `STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`) + `17` `pending`. AI-assisted proposals are never relabeled as independent human reviews.
5. **Observability & Corpus Hygiene Gaps:** Historical verification traces remain `NOT_PERSISTED` (never fabricated), and `RM_03.T21` documents an underlying corpus-quality defect in the training materials.
6. **Pooling Scope:** Core RAG metrics reflect Top-15 pooled relevance across 8 configurations + packed + known evidence (`2,219` pairs; pool-relative recall, not exhaustive corpus recall).

---

## 4. Recommended Branch Integration Strategy (Executed Separately Upon Owner Authorization)

> **Do NOT merge into `main` during State 4 closure.** Execute the following sequence only after explicit Project Owner authorization:

1. **Pre-Integration Audit:** Fetch latest `origin/main` and `origin/feat/state-5-frontend`; verify whether State 5 has advanced and coordinate with the Frontend contributor.
2. **Non-Destructive Merge of State 4 into `main`:** Create a clean integration branch from `origin/main` (e.g., `integration/state-4-closure-sync`), merge `feat/state-4-re-evaluation` (at tag `state-4-evaluation-closed-v1`) using standard `--no-ff` merge (preserving full evaluation commit ancestry and zero `.local-qa/` leakage).
3. **Verify Unified Baseline:** Run full offline Backend/RAG/State-4 tests (`pytest`) and Frontend build/tests on the integration branch before fast-forwarding/merging into `main`, then tag the unified baseline (e.g., `state-4-merged-baseline-v1`).
4. **Synchronize State 5 & Initialize State 6:** Rebase/merge updated `main` into `feat/state-5-frontend` (if still active) and cut `feat/state-6-updates` cleanly from the new `main` checkpoint to execute the P0/P1 backlog above.
