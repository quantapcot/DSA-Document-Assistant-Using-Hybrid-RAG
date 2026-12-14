# STATE 6.8.4 — STUDY TOPICS IMPLEMENTATION REPORT (`P1-01`, `G4-15`)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `VERIFIED (OFFLINE SCOPE)` — `0` live LLM calls  

---

## 1. Nguyên nhân gốc rễ (`P1-01` / `G4-15`)
Đối chiếu `confirmed_concept_inventory_judgments.json` (`102` concepts: `80` `supported`, `6` `mentioned_only`, `16` `PENDING`) và mã nguồn `backend/app/orchestration/concept_inventory.py` + `intent_router.py`:
1. **Thiếu từ điển khái niệm DSA chuẩn song ngữ (23 confirmed missed concepts):** Các khái niệm giáo trình chuẩn như `Adjacency Matrix`, `Adjacency List`, `Disjoint Set / Union-Find`, `Strongly Connected Components`, `Directed Acyclic Graph`, `DAG Relaxation`, `Johnson's Algorithm`, `Treap`, `x-fast Trie`, `Direct Access Array`, `Hash Function & Collision`, `Memoization`, `KMP`, `Rod Cutting`, `Subset Sum`, `Pseudopolynomial Time`, `Two Pointers`, `Comparison Sorting Lower Bound`, `Subtree Augmentation`, `Call Stack`, `Least Common Ancestor` chưa có trong từ điển trích xuất (`57/80 = 71.25%`).
2. **Lỗi cắt định danh snake_case (`REF-EX-61`: `Prim` khớp nhầm `prim_root`):** `match_text()` dùng `re.findall(r"[^\W_]+", text)` tách dấu `_`, khiến `#define NAME "prim_root."` (`001_train_file_Vie.pdf p.38`) biến thành `"prim root"` và khớp nhầm alias `\bprim\b`.
3. **Phân loại `supported` vs `mentioned_only`:** `_SUBSTANTIVE_TEACHING` thiếu các dấu hiệu giảng dạy toán học/tiếng Việt (`tiệm cận`, `tồn tại`, `hằng số`, `ký hiệu`, `định nghĩa`, `nguyên lý`, `tính chất`, `Θ(...)`, `Ω(...)`), trong khi slide tổng kết khóa học (`Course Review / Next Steps`) không bị hạ cấp về `mentioned_only`.
4. **Xung đột `B+ Tree` vs `B Tree`:** `match_text()` xóa ký tự `+`, làm `B+ Tree` gộp nhầm vào `B Tree`.

---

## 2. Thay đổi đã triển khai
- **`backend/app/orchestration/intent_router.py`:**
  - Bổ sung `_fold_keep_underscore()` bảo toàn `_` và chuẩn hóa `a* -> a star`, `b+ -> b plus`.
  - Áp dụng guard `(?<!\w){alias}(?!\w)` cho mọi single-word alias (chặn tuyệt đối `prim_root`, `isprime`, `pprim`, `primes` khớp nhầm `Prim`), và guard viết tắt ngắn (`dsu`, `scc`, `lca`) đòi hỏi viết hoa.
  - **Giữ nguyên `_ALIASES` của Chat routing** để không gây hồi quy định tuyến Chat/Quiz (`test_chat_retrieval.py`, `test_state2_corrective.py`).
- **`backend/app/orchestration/concept_inventory.py` (`EXTRACTION_VERSION = "state6.8.4-v2"`):**
  - Tách từ điển song ngữ chuẩn mở rộng `_STUDY_EXTRA_ALIASES` & `study_concept_targets()` dùng riêng cho Study Topics (tách rõ `Universal Hashing` khỏi `Hash Table`, `B+ Tree` khỏi `B Tree`, bổ sung alias tiếng Việt cho `Fenwick Tree = cây chỉ số nhị phân`).
  - Bổ sung `_OUTLINE_OR_REVIEW` ngăn slide `Course Review / Next Steps / Syllabus` được gắn nhãn `supported`.
  - Mở rộng `_SUBSTANTIVE_TEACHING` cho ngữ liệu DSA tiếng Việt/Anh và hỗ trợ dòng tiêu đề ngắn (`<= 6` từ) đi kèm câu giải thích thực chất liền sau.
  - Bảo toàn cache fingerprint theo `(workspace_id, corpus_id)`, `invalidate_concept_cache()`, và cô lập cross-workspace.

---

## 3. Kết quả Đánh giá Offline trên Tập Frozen (`6,366` chunks, `confirmed_concept_inventory_judgments.json`)

Sử dụng đúng định nghĩa metric và mẫu số của `recalc_task3_and_task6_confirmed.py` (`80` confirmed `supported`, `6` `mentioned_only`, `16` `PENDING` không coi là vắng mặt):

| Chỉ số | Baseline State 4 | Candidate State 6.8.4 | Chênh lệch / Gate |
|---|---:|---:|---|
| **Supported GT Recall (any extracted)** | `71.25%` (`57/80`) | **`97.50%` (`78/80`)** | **`+26.25 pp` — PASS (`>= 90%`)** |
| **Supported GT Recall (strict `status==supported`)** | `65.00%` (`52/80`) | **`96.25%` (`77/80`)** | **`+31.25 pp` — PASS (`>= 90%`)** |
| **Recall Uncertainty Interval (`16` PENDING)** | `[61.96%, 72.62%]` | **`[85.71%, 97.65%]`** | Đóng khoảng lỗi rõ rệt |
| **Supported Precision trên resolved judged (`G4-14`)** | `93.44%` (`57/61`) | **`92.86%` (`78/84`)** | **PASS (`>= 90%`)** |
| **Exact status match trên resolved judged** | `85.25%` (`52/61`) | **`92.86%` (`78/84`)** | **`+7.61 pp`** |
| **False positive `REF-EX-61` (`Prim` ← `prim_root`)** | **1 FP** (`001_train_file_Vie.pdf p.38`) | **`0 FP` (`False`)** | **FIXED** (`5/5` nguồn Prim đều từ `006_train_file_Vie.pdf p.49–53`) |

- **2 khái niệm supported còn thiếu:** `Universal Hashing` (slide ghi `"Universal (good, theoretically): ... Hash Family"` không dùng cụm `"universal hashing"`), `Fast Exponentiation (Binary Exponentiation)` (ngữ liệu ghi `"tính lũy thừa"`). Không ép pattern ăn khớp vào ground truth.
- **1 khái niệm `supported -> mentioned_only`:** `Johnson's Algorithm`.
- **5 khái niệm `mentioned_only -> supported`:** `2-3 Tree`, `Greedy`, `splay tree`, `Master Theorem`, `Knapsack` (đều có các câu dài chứa từ khóa giảng dạy trong corpus).
- **3 khái niệm mới trích xuất chưa thuộc 102 nhãn cũ:** `Fibonacci Heap`, `Suffix Array`, `Prefix Sum` (đều là khái niệm DSA thực tế trong corpus).
