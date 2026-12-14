# STATE 6.8.4 — OFFLINE VERIFICATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Số lần gọi Live LLM:** `0`  
**Số lần chạy lại State 4 Evaluation / HO20:** `0`  

---

## 1. Kiểm thử Follow-up `C54–C56`
- **`C54` (`quiz_generator.py` & `quiz_solvers.py`):**
  - Đồng bộ ngưỡng lexical overlap thực tế `Jaccard >= 0.85` trong báo cáo `6.8.3` và nêu rõ giới hạn giữa heuristic overlap và semantic uniqueness thực sự.
  - Bổ sung `_require_int()` / `_require_int_seq()` từ chối `float` và `bool` trong solver specs, đồng thời ghi rõ giả định complexity trong `_CANONICAL_COMPLEXITY`.
- **`C55` (`chat_retrieval.py`):**
  - `_pack()` đo token trên toàn bộ chuỗi đã format (`format_evidence_for_prompt(candidate_selected, max_chunks=len(candidate_selected))`).
  - Xác minh trên Q40 `S3_FROZEN_CANDIDATE`: **Q40 Packed CER = `75.00%` (`30/40 >= 70%` PASS)**, **Avg = `2,399.7` tokens**, **Max = `2,560` tokens** (`<= 2,560`, `0` overshoot!).
- **`C56` (Quiz Metric Consistency):**
  - Đồng bộ theo State 4 authoritative matrix: `G4-12 >= 6/8` clean complete 5-question sets, `G4-13 >= 32/40` (`>= 80%`) joint PASS, `0` duplicate options, `QZ_08` regression; giữ toàn bộ live gates `NOT VERIFIED`.

---

## 2. Kiểm thử Unit Test State 6.8.4 (`tests/unit/test_state684_study_and_roadmap.py`)
`6/6 PASS` (`1.12s`):
1. `test_bilingual_aliases_and_b_plus_tree_separation` — **PASS**
2. `test_prim_vs_prim_root_false_substring_and_abbreviation_guards` — **PASS**
3. `test_mention_only_toc_outline_dedup_cache_invalidation_and_workspace_isolation` — **PASS**
4. `test_rm02_avl_and_rm03_bfs_coverage_and_boilerplate_toc_dedup` — **PASS**
5. `test_prerequisite_tier_guard_and_cycle_detection` — **PASS**
6. `test_roadmap_invalid_quote_rejection_and_missing_subtopic_gap_reporting` — **PASS**

---

## 3. Kiểm thử Offline Corpus & Regression Toàn Hệ thống
- **Study Topics Frozen Corpus Eval (`6,366` chunks, `80` confirmed supported GT):** Recall **`97.50%` (`78/80`)** (`96.25%` strict `supported`), Precision **`92.86%` (`78/84`)**, `REF-EX-61` (`prim_root`) FP = **`0`**.
- **Roadmap Frozen Corpus Eval (`RM_02` & `RM_03`):** `RM_02 = 5/5` (`100%` gồm `AVL Tree`), `RM_03 = 4/4` (`100%` gồm `BFS`, `Dijkstra`), `2/2` valid DAG & đúng thứ tự sư phạm.
- **Full Offline Regression Suite (`tests/unit`, `tests/integration`, `tests/practice/test_schemas.py`, `tests/tutor`, `tests/test_state4_*.py`, loại trừ `tests/tutor/test_tutor_postgres.py`):** **`729 passed, 0 failed, 0 errors` (`33.12s`)** (tăng `+8` tests so với baseline `721`, `0` hồi quy trên Chat, Quiz, Tutor, Retrieval, State 4 infra).
