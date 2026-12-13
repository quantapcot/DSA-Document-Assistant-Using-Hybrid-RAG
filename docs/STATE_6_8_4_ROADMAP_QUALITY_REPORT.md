# STATE 6.8.4 — LEARNING ROADMAP QUALITY REPORT (`P0-05`)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái:** `PARTIAL` (`OFFLINE VERIFIED`, Live Roadmap Semantic Quality `NOT VERIFIED`)  
**Số lần gọi Live LLM:** `0`  

---

## 1. Phân tách Lỗi Implementation vs Lỗi Source Corpus (`STATE4_ROADMAP_SEMANTIC_QA_ADJUDICATIONS.json`)

| Hạng mục lỗi State 4 (`RM_02` / `RM_03`) | Phân loại gốc | Xử lý tại State 6.8.4 |
|---|---|---|
| `RM_02` thiếu `AVL` (`KU3 FAIL`); `RM_03` thiếu `BFS` (`KU2 FAIL`) | **Implementation bug** (`ordered[:ROADMAP_MAX_TOPICS]` cắt mất chủ đề cốt lõi khi bị tiêu đề phụ/trôi phạm vi chiếm chỗ) | **FIXED:** `priority_subtopics_for_goal()` + `select_roadmap_topics()` bảo toàn chủ đề mục tiêu và toàn bộ tiên quyết trước giới hạn `ROADMAP_MAX_TOPICS`. |
| `RM_02 T10` (weighted-tree access) bị xếp làm tiên quyết trước `T2 Tree Fundamentals` | **Implementation bug** (regex phụ thuộc không kiểm tra bậc độ khó sư phạm) | **FIXED:** `pedagogical_tier()` + guard `tier(parent) <= tier(child)` trong `curriculum_dependencies()`, mở rộng `FOUNDATIONS` & thêm `validate_prerequisite_dag()`. |
| Trùng lặp chủ đề (`Fibonacci Heap` `T5`/`T9`, `T1`/`T4`) & `uncovered_topics` chứa trùng/boilerplate | **Implementation bug** | **FIXED:** `_canonical_topic_key()` chuẩn hóa số ít/nhiều, lọc trùng & loại chủ đề đã bao phủ khỏi `uncovered_topics`. |
| `RM_03 T18` lấy từ Mục lục (TOC) & boilerplate (`Studeersnel`, `Tips`, `Goal`, `void createTree(...)`) | **Implementation + Corpus Hygiene** | **FIXED (runtime filter):** `_TOC_CHUNK`, `_PLACEHOLDERS`, `_BOILERPLATE_HEADING`, `_CODE_OR_FRAGMENT`. Ingestion cleanup lớn chuyển sang **State 6.8.5**. |
| `RM_03 T21` nhầm lẫn FIFO Queue, Stack & Priority Queue | **Source Corpus Defect** (tài liệu nguồn chứa phát biểu sai lệch, không phải lỗi thuần LLM) | **DEFERRED TO STATE 6.8.5** (không sửa frozen evaluation corpus trong 6.8.4). |
| Non-verbatim `support_quote` (`24/26`, `T10` ở `RM_02`/`RM_03`) | **Strict verification / Live LLM** | Giữ chặt `supports_quote()` trong `_valid_drafts()`; đánh giá live tại `STATE_6_8_4_LIVE_EVALUATION_PLAN.md`. |

---

## 2. Kết quả Kiểm chứng Offline trên Frozen Corpus (`6,366` chunks, `0` Live Calls)

Chạy trực tiếp `build_curriculum` → `curriculum_dependencies` → `validate_prerequisite_dag` → `order_topics` → `select_roadmap_topics(..., max_topics=13)`:

| Kịch bản | Trước (`naive[:13]`) | Sau (`select_roadmap_topics[:13]`) | Kiểm tra DAG & Thứ tự sư phạm |
|---|---|---|---|
| **`RM_02` (`topic="Tree"`)** | **`1/5`** (`Tree Fundamentals`; thiếu `Binary Tree`, `BST`, `AVL Tree`, `Heap`) | **`5/5` (`100%`)**: `Tree Fundamentals`, `Binary Tree`, `Tree Traversal`, `Binary Search Tree`, `Heap`, `AVL Tree`, ... | `is_dag=True`, `cycles=[]`; **`Tree Fundamentals < Binary Tree < Binary Search Tree < AVL Tree`** |
| **`RM_03` (`topic="Graph"`)** | Thiếu `Dijkstra`, `Bellman Ford`, `Floyd Warshall` do bị tiêu đề demo DFS chiếm slot | **`4/4` (`100%`)**: `Đồ thị`, `Biểu diễn đồ thị`, `BFS`, `DFS`, `Topological Sort`, `Bellman Ford`, `Dijkstra`, `Floyd Warshall` | `is_dag=True`, `cycles=[]`; **`Đồ thị < BFS/DFS` & `BFS < Dijkstra`** |

---

## 3. Báo cáo Coverage Gap & Grounding
- Với mục tiêu ghép tường minh (ví dụ `"Binary Search Tree, AVL"`), nếu workspace thiếu bằng chứng cho `AVL Tree`, `generate_roadmap()` **không tự bịa chủ đề hay gán citation giả**; thay vào đó ghi nhận `AVL Tree` vào `uncovered_topics` và phát cảnh báo tiếng Việt rõ ràng trong `warnings`.
- Citations do Backend tạo từ `passages` thực tế qua `grounded_fields()`.
- **Hạng mục chưa xác minh:** Chất lượng ngữ nghĩa, `learning_objectives`, `key_knowledge` và `support_quote` verbatim live trên `RM_02`/`RM_03` vẫn ở trạng thái **`NOT VERIFIED`** chờ thực thi live evaluation có ngân sách.
