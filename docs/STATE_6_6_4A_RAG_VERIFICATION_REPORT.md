# STATE 6.6.4A — HYBRID RAG VERIFICATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Phạm vi:** Unit/Contract tests (mocked retrieval & LLM) + Representative Real E5-small / Real BGE-reranker-v2-m3 Staging Verification trên 10 tài liệu draft `data/corpus/system_dsa_v1/` + Real PostgreSQL 16 Tutor tests.  
**Live LLM API Calls:** **`0`**

---

## 1. Mocked Unit & Contract Verification (`tests/tutor/test_rag_foundation.py`)
**Kết quả:** **`8 / 8` PASS** (`0.26s`):
1. `test_trusted_system_scope_rejects_personal_or_empty_scopes`: xác nhận chặn workspace cá nhân (`session_*`, `user_*`) và scope rỗng.
2. `test_deterministic_query_builder_excludes_raw_source_code`: xác nhận truy vấn chỉ lấy metadata công khai + câu hỏi, không rò rỉ biến/code từ `source_code`.
3. `test_evidence_packer_deduplicates_filters_injections_and_enforces_3800_budget`: khử trùng lặp, lọc chunk thiếu metadata và prompt injection, giữ nghiêm ngặt trần `<= 3800` tokens.
4. `test_citation_validator_checks_labels_completeness_and_rejects_out_of_range`: xác nhận kiểm tra nhãn `[1]..[k]`, từ chối nhãn vượt biên `[9]` và tách bạch `semantic_faithfulness="not_verified_offline"`.
5. `test_default_runtime_feature_gate_keeps_dsa_knowledge_and_rag_disabled`: xác nhận runtime mặc định giữ `8/9` modes, `dsa_knowledge` trả `422 tutor_mode_not_available`, `include_rag_knowledge=true` trả `422 rag_integration_unavailable`.
6. `test_gated_dsa_knowledge_success_abstention_and_forged_citation_rejection`: xác nhận end-to-end grounded citations, required-RAG abstention (`0` LLM calls), optional-RAG static fallback, retrieval unavailable fail-closed (`503`), và bảo toàn anti-spoiler.
7. `test_draft_system_dsa_knowledge_base_manifest_integrity_and_governance`: xác minh SHA-256 của cả `10` file draft trong `data/corpus/system_dsa_v1/manifest.json`, `runtime_activation_allowed=false`, `100%` phủ `8` bài Golden, `0` rò rỉ hàm lời giải Golden.
8. `test_gated_rag_budget_exceeded_abstention_timeout_and_forged_metadata_rejection`: xác nhận `abstained_budget_exceeded` (`0` LLM calls), `504 tutor_timeout`, từ chối LLM tự khai `rag_grounded`, và từ chối nhãn `[5]` ngoài phạm vi trong `next_steps`.

---

## 2. Representative Real E5-small + Real BGE Staging Verification (Draft System KB)
Lập chỉ mục `10` tài liệu draft (`110` chunks) vào Qdrant in-memory cô lập với **real `intfloat/multilingual-e5-small`** + **real `BAAI/bge-reranker-v2-m3` (`max_length=256`)** (không đụng runtime Qdrant/volumes), kèm `1` sentinel chunk trong workspace cá nhân `session_private_user`:

| Bài tập kiểm thử | Ngôn ngữ | Grounding Status | Packed / Dropped | Total Admission Tokens | Top-1 File | Personal Leak | Citation Valid |
|---|---|---|---:|---:|---|---|---|
| Binary Tree Inorder Traversal | `python3` | `rag_grounded` | `3 / 2` | **`3,740`** (`<= 3,800`) | `sys_dsa_08_trees_and_bst.md` | `False` | `True` |
| Number of Islands | `cpp17` | `rag_grounded` | `4 / 1` | **`3,675`** (`<= 3,800`) | `sys_dsa_09_graphs_bfs_shortest_paths.md` | `False` | `True` |

- `check_model_exhaustive()`: **PASS** (`100%` E5-small, `0` mixed-model).
- Lưu ý: Đây là **staging/representative verification** trên bộ tài liệu draft (`PENDING ACADEMIC AND RIGHTS REVIEW`), **chưa** phải kích hoạt runtime State 6.6.4B.

---

## 3. Regression & Real PostgreSQL 16 Verification
- **Full Offline Regression Suite:** **`703 passed, 0 failed, 0 errors`** (`51.05s`, `+9` tests mới so với baseline `694`, `0` regressions).
- **Real PostgreSQL 16 Tutor Suite (`tests/tutor/test_tutor_postgres.py`):** **`4 / 4` PASS** (`10.64s`) trên container `postgres:16-alpine` cô lập (đã dọn dẹp sau test).


---

## Addendum (`2026-12-12` — `C45` & `C46` Verification Results)
- `tests/tutor/test_rag_foundation.py`: **`10 / 10` PASS** (bổ sung `test_c45_low_relevance_chunks_trigger_abstention_or_static_fallback` và `test_c46_manifest_guard_rejects_unapproved_draft_missing_and_tampered_manifest`).
- **Full Offline Regression Suite:** **`706 passed, 0 failed, 0 errors`** (`31.07s`, `+3` tests mới so với `703`, `0` regressions).
- **Real PostgreSQL 16 Tutor Suite:** **`4 / 4` PASS** (`6.94s`).
