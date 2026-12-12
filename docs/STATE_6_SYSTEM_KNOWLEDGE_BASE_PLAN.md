# STATE 6 — SYSTEM DSA KNOWLEDGE BASE MVP PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** **`DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`**  
**Vị trí corpus draft:** `data/corpus/system_dsa_v1/`  
**Manifest:** `data/corpus/system_dsa_v1/manifest.json`

---

## 1. Phân tách 3 Lớp Corpus (Governance Architecture)

| Lớp Corpus | Mục đích | Phạm vi `(corpus_id, workspace_id)` | Trạng thái sử dụng trong Tutor |
|---|---|---|---|
| **A. Frozen Evaluation Corpus** | Đánh giá học thuật State 3/4 (`6,366` chunks từ `54` file research) | `e5_small_recursive_512` / `eval_state3` | **CẤM** dùng làm System Knowledge Base sản phẩm (chứa slide bên thứ 3 chưa có license phân phối & lỗi học thuật `RM_03.T21`) |
| **B. System DSA Knowledge Base** | Kho tri thức DSA chuẩn, nguyên tác phục vụ AI Code Tutor (`dsa_knowledge` & RAG tùy chọn) | **`system_dsa_v1` / `system_dsa_knowledge`** *(cố định phía server, client không được truyền)* | **`DRAFT — PENDING REVIEW`** (chỉ dùng cho staging/test cô lập; **chưa kích hoạt runtime** trước State 6.6.4B) |
| **C. Personal Document Corpus** | Tài liệu người học tự upload trong Study Session | Per-session `(corpus_id, workspace_id)` | **CẤM** truy cập từ AI Code Tutor trong State 6.6 (dời sang State 6.7 khi có account ownership) |

---

## 2. Problem-to-Topic Coverage Matrix (8 Golden Problems)

Chỉ đọc metadata công khai từ `backend/app/practice/seed_data/golden.json` (tuyệt đối không truy cập hidden testcases hay reference solutions):

| # | Golden Problem (`slug`) | Difficulty | Published Topics | System Knowledge Base Docs Bao phủ |
|---|---|---|---|---|
| 1 | `two-sum` | `easy` | `array`, `hash-table` | `sys_dsa_01`, `sys_dsa_02`, `sys_dsa_03` |
| 2 | `binary-search` | `easy` | `searching`, `array` | `sys_dsa_01`, `sys_dsa_02`, `sys_dsa_04` |
| 3 | `valid-parentheses` | `easy` | `stack`, `string` | `sys_dsa_01`, `sys_dsa_02`, `sys_dsa_06` |
| 4 | `maximum-subarray` | `medium` | `array`, `dynamic-programming` | `sys_dsa_01`, `sys_dsa_02`, `sys_dsa_10` |
| 5 | `binary-tree-inorder-traversal` | `easy` | `tree`, `dfs` | `sys_dsa_01`, `sys_dsa_06`, `sys_dsa_07`, `sys_dsa_08` |
| 6 | `number-of-islands` | `medium` | `graph`, `bfs`, `dfs` | `sys_dsa_01`, `sys_dsa_06`, `sys_dsa_07`, `sys_dsa_09` |
| 7 | `coin-change` | `medium` | `dynamic-programming` | `sys_dsa_01`, `sys_dsa_10` |
| 8 | `merge-intervals` | `medium` | `sorting`, `array` | `sys_dsa_01`, `sys_dsa_02`, `sys_dsa_05` |

**Độ phủ topic:** `100%` (`11/11` published topics của 8 bài tập Golden + nền tảng `algorithm-analysis`) được bao phủ bởi `10` tài liệu nguyên tác.

---

## 3. Chiến lược Lập chỉ mục & Vận hành (Staging vs Production)
- **Chunking:** Giữ nguyên Recursive `512/100` (không thay đổi chiến lược chunking đã đóng băng).
- **Embedding & Reranker:** `intfloat/multilingual-e5-small` (`passage:`/`query:`, dim `384`, `Cosine`) + `BAAI/bge-reranker-v2-m3` (`max_length=256`).
- **Collection:** `dsa_chunks_v2_e5` (tách biệt hoàn toàn bằng filter `(corpus_id="system_dsa_v1", workspace_id="system_dsa_knowledge")`).
- **Session Cleanup Protection:** Cơ chế dọn dẹp Study Session chỉ xóa các workspace thuộc `SessionRegistry`, tuyệt đối không chạm `workspace_id="system_dsa_knowledge"`.
- **Cổng kích hoạt (State 6.6.4B Gate):** Chỉ được phép nạp vào runtime Qdrant và bật `TUTOR_RAG_ENABLED=true` sau khi Project Owner ký duyệt học thuật & bản quyền cho `system_dsa_v1/manifest.json`.
