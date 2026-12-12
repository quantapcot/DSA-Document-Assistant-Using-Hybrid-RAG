# STATE 6.6.4B — RUNTIME ACTIVATION & ACCEPTANCE REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Live LLM API Calls:** **`0`** *(Live LLM output quality vẫn giữ `NOT VERIFIED` chờ State 6.6.6)*  
**State 4 Evaluation Reruns:** **`0`**

---

## 1. Real Qdrant Server `v1.20.3` Runtime Activation Verification
Kiểm chứng trên container cô lập `qdrant/qdrant:v1.20.3` (`127.0.0.1:6339`, đã dọn dẹp sau test) với **real `intfloat/multilingual-e5-small`** + **real `BAAI/bge-reranker-v2-m3`** (`pre_rrf_top_k=60`, `rrf_k=60`, `candidate_top_k=20`, `final_top_k=5`, `reranker_max_length=256`, `Recursive 512/100`):

| Hạng mục kiểm chứng | Kết quả | Chi tiết |
|---|---|---|
| Approved manifest `1.1.0` & `validate_approved_system_manifest()` | **PASS** | `10 / 10` docs `APPROVED`, `runtime_activation_allowed=True` |
| Runtime indexing (`index_approved_system_knowledge_base`) | **PASS** | **`152` chunks** vào `dsa_chunks_v2_e5` (`system_dsa_v1` / `system_dsa_knowledge`) |
| No stale draft chunks | **PASS** | `152 / 152` points mang `corpus_version="1.1.0"` |
| `check_model_exhaustive()` | **PASS** | `100%` `intfloat/multilingual-e5-small`, `0` mixed-model |
| `9 / 9` Tutor Modes active & `8 / 9` rollback | **PASS** | `rag_active=True` → `9/9`; `rag_active=False` → `8/9` |
| `8 / 8` Golden scenarios trên runtime index | **PASS** | `two-sum`, `binary-search`, `valid-parentheses`, `maximum-subarray`, `binary-tree-inorder-traversal`, `number-of-islands`, `coin-change`, `merge-intervals` đều `rag_grounded`, `expected_file_hit=True`, `personal_leaked=False` |
| Cross-workspace isolation & Session cleanup protection | **PASS** | Xóa `session_ephemeral_01` → `0` session points còn lại, `152 / 152` system points nguyên vẹn |
| Qdrant server restart persistence | **PASS** | Sau `docker restart`, `152 / 152` points còn nguyên, `build_runtime_tutor_rag_adapter()` PASS, top-1 AVL chính xác |

---

## 2. Automated Test & Regression Summary
- `tests/tutor/test_rag_foundation.py`: **`11 / 11` PASS** (`13.47s`).
- `tests/tutor/test_tutor_postgres.py` (Real PostgreSQL 16 cô lập): **`4 / 4` PASS** (`8.50s`).
- **Full Offline Regression Suite:** **`707 passed, 0 failed, 0 errors`** (`0` regressions).
- `ALL_664B_QDRANT_CHECKS_PASSED=True`.
