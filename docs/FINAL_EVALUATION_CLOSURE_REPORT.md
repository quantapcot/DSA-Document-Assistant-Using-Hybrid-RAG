# FINAL EVALUATION CLOSURE REPORT (STATE 4 BASELINE & STATE 7 STATUS)

**Report Date:** `2026-12-14`  
**Frozen State 4 Tag:** `state-4-evaluation-closed-v1` → `b37e13c59c69d6f42ff48d34e6b389fdbde4060e` *(immutable)*  
**State 7 Ground Truth:** `state7_v2` *(frozen, PO-signed 13 judgments)*  
**Reproducible Scorer:** `scripts/score_state7_automated.py` (`tests/unit/test_state7_automated_scorer.py`: `4/4 PASS`)  
**Human Adjudication Package:** `artifacts/state7_automated_closure/human_adjudication_package.json` (`57` active units, `human_adjudication_fabricated = false`)

---

## 1. Historical State 7 Non-Judge Evaluation Preservation (`44 / 44` Scenarios Untouched)

All 5 external review packages in `D:\DSA-State7-External-Review\` passed exact SHA-256 verification (`5/5 PASS`). Total historical Non-Judge consumption: **`143 / 159` calls**, **`440,571 / 495,000` reserved tokens**, **`265,218` reported tokens** (`1` unreported call).

| Gate | Official State 4 Definition & Target | Historical State 4 Baseline | Historical State 7 Non-Judge Result | Current Status / Verdict | Evidence & Notes |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **G4-03** | `0%` embedding truncation | `0.00%` (`0/6,366`) | `0.00%` (`0/6,366` E5-small) | **`PASS`** | Frozen corpus + runtime `dsa_chunks_v2_e5` (`6,518` pts) |
| **G4-04** | Graded `nDCG@5 ≥ 0.70` | Q40 `0.7129`, HO20 `0.7111` | Q40 `0.7129` (exact parity) | **`PASS`** | State 6.8.1 retrieval parity verified |
| **G4-05** | `Complete Evidence Recall@15 ≥ 75%` | Q40 `77.5%`, HO20 `80.0%/75.0%` | Q40 `77.5%` (exact parity) | **`PASS`** | State 6.8.1 retrieval parity verified |
| **G4-06** | `Packed Complete Evidence ≥ 70%` | Q40 `60.0%` (`FAIL`) | Q40 `75.0%` (`30/40`, `max=2,560 tok`) | **`PASS`** *(offline parity)* | State 6.8.2 C55 exact formatted budget |
| **G4-07** | Chat correctness `≥ 80%` (`n=20` HO20 incl. abstained) | HO20 `40.0%` (`8/20` human) | `18` answered + `2` abstained (`HO4-01`, `HO4-14`) | **`HUMAN_ADJUDICATION_PENDING`** | `18` units in `human_adjudication_package.json` (`n=20` denominator) |
| **G4-08** | Chat false abstention `≤ 10%` (`n=20`) | HO20 `10.0%` (`2/20`) | `10.0%` (`2/20`: `HO4-01`, `HO4-14`) | **`PASS`** *(ceiling observed)* | Both abstained items preserved in denominator |
| **G4-09** | Citation-label validity `= 100%` | `94.20%` (`65/69`) | **`100.0%` (`20/20` HO20)** | **`PASS`** *(machine-verifiable)* | `score_state7_automated.py` (`0` dangling labels) |
| **G4-10** | Citation faithfulness `≥ 90%` | `80.83%` (`n=12`) | `18` answered items awaiting human review | **`HUMAN_ADJUDICATION_PENDING`** | `18` units in `human_adjudication_package.json` |
| **G4-12** | **Clean complete `5/5` Quiz sets `≥ 6/8`** (Core 8) | `1/8` (`FAIL`) | **`0/8`** complete sets *(historical Wave 2)* | **`STRUCTURAL FAIL`** *(Phase C fixed offline `d6b3491`; live rerun `NOT RUN`)* | Exact State 4 definition restored in `ad91209` |
| **G4-13** | **Joint semantic PASS Quiz slots `≥ 32/40`** (Core 8) | `13/40` (`FAIL`) | Ceiling **`20/40 (50.0%) < 32/40`** *(28/28 structural valid only — NOT semantic PASS)* | **`STRUCTURAL FAIL`** *(Phase C fixed offline `d6b3491`; `28` historical Qs in review pkg)* | Structural validity strictly separated from semantic PASS |
| **G4-14 / G4-15** | Study Topics Precision & Recall `≥ 90%` | Prec `93.44%` (provisional), Rec `71.25%` (`FAIL`) | Offline Recall `97.50%` (`78/80`), Precision `92.86%` (`78/84`) | **`PASS`** *(offline verified)* | State 6.8.4 offline verified on frozen concept inventory |
| **Wave 3 Roadmap** | DAG + mandatory KU + pedagogical order (`RM_02`, `RM_03`) | `0/2` semantic (`2/2` DAG) | `2/2` DAG acyclic (`RM_03` flagged: `0` prereq edges & `uncovered_topics`) | **`HUMAN_ADJUDICATION_PENDING`** | `2` units in `human_adjudication_package.json` |
| **Wave 4 Tutor Non-Judge** | `12` scenarios (schema, provenance, anti-spoiler, pedagogy) | N/A (new in State 6.6) | **`9/12` valid**, **`3/12` `truncated_json`** (`TUT_05/06/08`), `0` provenance violations | **`FAIL` (completion) / `PENDING` (9 units)** | Bounded retry fixed in `de77e34` (offline PASS); `9` valid units in review pkg |
| **Wave 4 Tutor Judge** | `6` scenarios (`wave4_tutor_judge`) | N/A (new in State 6.6.2B) | Dry-run **`6/6 PASS`** (`0` live calls) | **`NOT RUN` (LIVE)** | Awaits Judge0 VM + PO Groq budget approval |

---

## 2. Consolidated Groq Live Budget Proposals (NOT Authorized Yet — Zero Live Spend)

| Proposed Run | Target Scenarios | Proposed Max Calls (incl. bounded retries) | Proposed Max Reserved Tokens | Dependency |
| :--- | :---: | :---: | :---: | :--- |
| **1. `wave4_tutor_judge`** | 6 (`TUT_J01`..`TUT_J06`) | `8` | `28,000` | Next UTC TPD reset + PO approval |
| **2. Wave 4 Tutor Truncation Rerun (`de77e34`)** | 3 (`TUT_05`, `TUT_06`, `TUT_08`) | `6` | `22,000` | Next UTC TPD reset + PO approval |
| **3. Wave 2 Quiz Phase C Rerun (`d6b3491`)** | 8 Core (`QZ_01`..`QZ_08`) | `64` | `180,000` | Next UTC TPD reset + PO approval (or PO waiver) |

---

## 3. State 7 Closure Status

**State 7 Formal Status:** **`PARTIAL — NOT CLOSED`**. Closure requires Project Owner completion of the `57`-unit Human Adjudication Package (`artifacts/state7_automated_closure/human_adjudication_package.json`) plus a formal PO decision on authorizing live reruns above vs scoped academic acceptance.
