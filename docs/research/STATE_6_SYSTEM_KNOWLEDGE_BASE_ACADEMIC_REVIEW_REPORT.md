# STATE 6 — SYSTEM DSA KNOWLEDGE BASE ACADEMIC REVIEW REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support` *(chờ Project Owner duyệt trước khi commit `docs(knowledge): correct DSA academic content before runtime activation`)*  
**Baseline:** `48f8e1033552d81f8b203a91c63c1167bcff9b0f`  
**Phiên bản corpus:** `1.0.0-draft` → **`1.1.0-draft`**  
**Trạng thái duyệt:** **`DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`** (`runtime_activation_allowed=false`)

---

## 1. Chi tiết Academic Corrections `KB01–KB10` (Trước / Sau)

| ID | Tài liệu | Nội dung trước sửa (`1.0.0-draft`) | Nội dung sau sửa (`1.1.0-draft`) |
|---|---|---|---|
| **KB01** | `sys_dsa_01_algorithm_analysis.md` | Master Theorem chỉ nêu $a \ge 1, b > 1$; stack space luôn $O(d)$. | Bổ sung đầy đủ điều kiện Master Theorem gồm **regularity condition** ($a f(n/b) \le c f(n)$ cho Case 3) và Akra–Bazzi; làm rõ stack space $O(d)$ **với giả định mỗi stack frame dùng $O(1)$ bộ nhớ**. |
| **KB02** | `sys_dsa_02_arrays_and_strings.md` | Khẳng định Two Pointers/Sliding Window đạt $O(n)$. | Nêu rõ điều kiện đạt $O(n)$ (mỗi con trỏ tiến đơn điệu **và** chi phí cập nhật cửa sổ $O(1)$); nêu công thức $O(n \cdot u)$ khi cập nhật tốn $O(u)$; phân biệt **fixed-size** vs **variable-size** sliding window. |
| **KB03** | `sys_dsa_03_hashing.md` | Chưa làm rõ giới hạn `reserve()`/custom hash và điều kiện hashable của `tuple`. | Làm rõ `reserve()` chỉ giảm rehashing chứ **không** chống collision; custom hash **không** bảo đảm worst-case $O(1)$; `tuple` Python chỉ hashable khi **mọi phần tử bên trong hashable đệ quy**; nêu rõ giả định Simple Uniform Hashing & bounded load factor $\alpha$ cho expected/amortized $O(1)$. |
| **KB04** | `sys_dsa_04_searching.md` | Chưa nêu giá trị trả về `n`, xử lý predicate toàn True/False và điều kiện $n > 0$. | `lower_bound` / `upper_bound` trả `n` khi không có vị trí phù hợp; trình bày mảng tăng dần, giảm dần và predicate `False->True` / `True->False`; xử lý tường minh predicate toàn `True` hoặc toàn `False`; giới hạn $\lfloor \log_2 n \rfloor + 1$ chỉ áp dụng khi $n > 0$. |
| **KB05** | `sys_dsa_05_sorting.md` | Gắn `std::sort` dùng Introsort; gộp $O(1)$ và $O(\log n)$ vào in-place. | Nêu Introsort là cài đặt phổ biến chứ **không** bị chuẩn C++ bắt buộc (chuẩn C++11 chỉ quy định worst-case $O(N \log N)$); phân biệt in-place nghiêm ngặt ($O(1)$) với thuật toán dùng recursion stack ($O(\log n)$–$O(n)$); chặn dưới $\Omega(n \log n)$ áp dụng cho **worst-case tổng quát**. |
| **KB06** | `sys_dsa_06_stack_and_queue.md` | Gộp chung $O(1)$ amortized/worst-case cho cả `deque` và `std::queue`. | Làm rõ `Deque` thao tác hai đầu, **không** bắt buộc FIFO; phân biệt `list.append` amortized $O(1)$ (worst-case $O(n)$ resize) với `collections.deque` (block-linked $O(1)$ hai đầu, $O(n)$ index) và `std::deque`; không khẳng định mọi cài đặt có cùng worst-case. |
| **KB07** | `sys_dsa_07_recursion_and_dfs.md` | Chưa phân biệt 3 trạng thái DFS; khẳng định bắt buộc đánh dấu khi push. | Phân biệt **Unvisited / Discovered (Visited) / Processed**; làm rõ recursive DFS $O(h)$ giả định mỗi frame $O(1)$; explicit stack DFS trên cây tổng quát (như cây hình sao) có thể tốn **$O(n)$**; đánh dấu khi `push` là một chiến lược hợp lệ, không phải cách duy nhất. |
| **KB08** | `sys_dsa_08_trees_and_bst.md` | Dùng bất đẳng thức làm tròn $h < 1.44 \log_2(n+2) - 0.328$; chưa tách local vs rebalance. | BST trung bình $O(\log n)$ cần giả định thứ tự chèn ngẫu nhiên/phân bố đều; range reporting $k$ phần tử tốn $O(\log n + k)$; thay bất đẳng thức làm tròn bằng hệ thức Fibonacci $N(h) = F_{h+3} - 1$ ($h = \Theta(\log n)$); phân biệt **local rotation $O(1)$** vs **rebalance $O(\log n)$**; nêu rõ quy ước chiều cao cây (rỗng `-1`, lá `0`). |
| **KB09** | `sys_dsa_09_graphs_bfs_shortest_paths.md` | Thiếu điều kiện `dist[u]` hữu hạn trước khi relax trong Bellman-Ford. | BFS áp dụng cho không trọng số hoặc **trọng số đồng nhất không âm**; bổ sung điều kiện **`dist[u] != INF`** trước khi relax; Bellman-Ford phát hiện chu trình âm **reachable từ nguồn**; nêu giới hạn đường đi ngắn nhất không xác định ($-\infty$) khi có chu trình âm. |
| **KB10** | `sys_dsa_10_dynamic_programming.md` | Nêu Greedy sai thì chuyển sang DP; chưa tách worst vs average transition cost. | Làm rõ Greedy thất bại **không** đồng nghĩa bắt buộc dùng DP; DAG là điều kiện cho mô hình DP **acyclic thông thường**; tách **worst-case** vs **average/amortized** transition cost; nêu đủ điều kiện tối ưu bộ nhớ (cửa sổ phụ thuộc hữu hạn + không cần traceback đầy đủ). |

---

## 2. Manifest & Corpus Integrity (`1.1.0-draft`)
- Bảo toàn nguyên vẹn toàn bộ `10` Document IDs (`sys_dsa_01` – `sys_dsa_10`) và `100%` topic coverage cho `8` bài Golden.
- `0` hidden testcases, `0` reference solutions, `0` tài liệu từ 54 research documents.
- `manifest.json` đã cập nhật `corpus_version="1.1.0-draft"`, `byte_size` và `content_sha256` mới cho cả `10` file; giữ nguyên `runtime_activation_allowed=false` và `approval_status="DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW"`.

---

## 3. Staging Verification & Regression Evidence
- **Isolated Staging (`Recursive 512/100` via `chunk_text` + real `E5-small` + real `BGE-reranker-v2-m3`):**
  - `154` chunks indexed, `check_model_exhaustive()` = **PASS**, `manifest_guard_rejected_draft` = **True**.
  - **All 8 Golden Problems (`two-sum`, `binary-search`, `valid-parentheses`, `maximum-subarray`, `binary-tree-inorder-traversal`, `number-of-islands`, `coin-change`, `merge-intervals`):** **`8 / 8` PASS** (`grounding_status="rag_grounded"`, `total_admission_tokens` từ `3,573` đến `3,715 <= 3,800`, `expected_file_hit=True`, `personal_leaked=False`, `citation_valid=True`).
  - Required-RAG empty corpus → `abstained_no_evidence`; Optional-RAG empty corpus → `fallback_static`.
- **Full Offline Regression Suite:** **`706 passed, 0 failed, 0 errors`** (`49.03s`, `0` regressions, `0` live LLM calls, `0` State 4 evaluation reruns).

---

## 4. Vấn đề Còn Tồn tại (Remaining Blockers)
1. **Phê duyệt học thuật & bản quyền bởi Project Owner (`PENDING_PO_REVIEW`):** Chặn cập nhật `approval_status="APPROVED"` và kích hoạt runtime State 6.6.4B.
2. **State 6.5 Handover (`HANDOVER PENDING`):** Chặn State 6.6.2B.
3. **State 6.4 Merge (`bf84a34d58`):** Chặn State 6.6.5.
