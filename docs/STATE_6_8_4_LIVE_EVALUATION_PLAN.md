# STATE 6.8.4 — TARGETED LIVE ROADMAP EVALUATION PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `PLAN READY — NOT EXECUTED` (`0` live calls trong State 6.8.4)  
**Mục tiêu:** Đánh giá chất lượng ngữ nghĩa, độ bao phủ mục tiêu, thứ tự tiên quyết sư phạm và tính trung thực trích dẫn của Learning Roadmap sau các cải tiến State 6.8.4.

---

## 1. Tập đánh giá & Case IDs

| Case ID | Chủ đề mục tiêu | Baseline State 4 | Mục tiêu đánh giá Live |
|---|---|---|---|
| **`RM_02`** | `Tree` (`Binary Tree`, `BST`, `AVL`, `Heap`) | `FAIL` (`AVL` bị thiếu, `T10` ngược thứ tự sư phạm, `12/13` verbatim quotes) | `100%` mandatory KU coverage (`Binary Tree`, `BST`, `AVL`, `Heap`), đúng thứ tự sư phạm, `100%` verbatim quotes |
| **`RM_03`** | `Graph` (`Graph`, `BFS`, `DFS`, `Shortest Path` / `Dijkstra`) | `FAIL` (`BFS` bị thiếu, `T18` từ TOC, trùng `Fibonacci Heap`, `12/13` verbatim, `T21` corpus defect) | `100%` mandatory KU coverage (`Graph`, `BFS`, `DFS`, `Dijkstra`), `0` TOC/trùng lặp, đánh dấu riêng lỗi corpus `T21` cho `6.8.5` |
| **`RM_04`** *(synthetic / compound)* | `Binary Search Tree, AVL` (trên workspace thiếu AVL) | — | Báo coverage gap rõ ràng trong `uncovered_topics` & `warnings`, `0` fabricated items |
| **`RM_05`** *(sorting)* | `Sorting` (`Insertion Sort`, `Merge Sort`, `Quick Sort`, `Heap Sort`) | — | Kiểm chứng tổng quát hóa thứ tự tiên quyết & verbatim grounding |

---

## 2. Rubric Đánh Giá 5 Chiều
1. **Goal-Subtopic Coverage:** Mọi subtopic cốt lõi có bằng chứng đều xuất hiện trong `items`; subtopic thiếu bằng chứng được khai báo trong `uncovered_topics`.
2. **Pedagogical Prerequisite Correctness:** DAG hợp lệ (`0` chu trình) VÀ bảo đảm tiên quyết sư phạm (`Tree Fundamentals < Binary Tree < BST < AVL`; `Graph < BFS/DFS < Dijkstra`).
3. **Academic Correctness:** `objective` và `key_knowledge` chính xác về thuật toán, độ phức tạp và điều kiện tiên quyết.
4. **Citation Faithfulness & Verbatim Quotes:** `100%` citation map tới `passages` thực tế và `100%` `support_quote` là trích đoạn nguyên văn hợp lệ.
5. **Cleanliness:** `0` mục từ TOC/boilerplate và `0` mục trùng lặp trong `items` / `uncovered_topics`.

---

## 3. Ước lượng Ngân sách, Quota & Checkpoint/Resume
- **Số runs:** `4` roadmap runs (`~24–36` inner LLM calls gồm `roadmap.draft` + `roadmap.review`, ước tính **`~45k–65k` tokens**).
- **Ràng buộc Quota Groq:** `concurrency = 1`; admission theo tổng token reservation thực tế; header-driven pacing (`retry-after`, `x-ratelimit-reset-tokens`, `x-ratelimit-reset-requests`).
- **Stop Conditions:** Dừng ngay khi gặp `quota_exceeded` hoặc `2` lỗi `provider_unavailable` liên tiếp; lưu checkpoint JSON sau từng `case_id` để resume an toàn.
