# STATE 4 — BÁO CÁO KIỂM TOÁN BỘ DỮ LIỆU & XÁC THỰC GROUND TRUTH (DATASET VALIDATION)

**Ngày lập:** 2026-12-06 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái xác thực con người:** **`PENDING HUMAN VALIDATION — CHƯA ĐÓNG BĂNG CHO BENCHMARK LIVE`**
**Ngân sách đã tiêu thụ:** `0` Groq tokens (`100%` offline từ kho 54 tài liệu gốc).

---

## 1. Bảo toàn Dữ liệu Lịch sử & Phiên bản Hiệu đính Mới nhất (v3/v2)

Toàn bộ dữ liệu gốc (`evaluation/datasets/*`) và các phiên bản trước (`benchmark_40_v2.jsonl`, `heldout_20_v1.jsonl`, `robustness_v2.jsonl`) được giữ nguyên **bất biến 100%**. Các bản hiệu đính học thuật đầy đủ được kiểm soát toàn vẹn tại [dataset_manifest_v4.json](../../evaluation/state4/datasets/dataset_manifest_v4.json):

| Tệp bộ dữ liệu hiệu lực (Active State 4) | Số mẫu | SHA-256 (16 ký tự đầu) | Trạng thái |
|---|---:|---|---|
| `evaluation/state4/datasets/benchmark_40_v3.jsonl` | `40` | `288a57008af4ad73` | `PENDING_HUMAN_VALIDATION` |
| `evaluation/state4/datasets/heldout_20_v2.jsonl` | `20` | `b7b5e6ffa0805a8c` | `PENDING_HUMAN_VALIDATION` |
| `evaluation/state4/datasets/robustness_v3.jsonl` | `27` | `4d3a5822adc8b80c` | `PENDING_HUMAN_VALIDATION` |

> **Công bố chống rò rỉ Held-out (Mandatory Disclosure):** Kết quả truy xuất offline sơ bộ trên `heldout_20_v1` đã được quan sát trong Milestone 1 (`task3_core_rag_offline_report.json`). Các kết quả này **tuyệt đối KHÔNG được dùng** để tinh chỉnh bất kỳ tham số truy xuất, prompt, ngưỡng điểm hay logic sinh câu trả lời nào của ứng viên State 3 đóng băng (`used_for_candidate_tuning = false`).

---

## 2. 12 Hiệu đính Học thuật Trọng điểm & Ánh xạ Evidence-to-KU Toàn văn

Toàn bộ `40` câu trong `benchmark_40_v3.jsonl` và `20` câu trong `heldout_20_v2.jsonl` đều gắn **toàn văn chunk hỗ trợ (`0` cắt ngắn)**, exact `chunk_id`, ánh xạ `evidence_to_ku_map` (phân biệt rõ `alternative` vs `jointly_necessary` vs `single`), cờ `source_document_error_flag` và `unsupported_claim_flags`:
- **Benchmark 40 (`v3`):** `Q002` (điều kiện tiền đề con trỏ tiền nhiệm khi xóa Singly Linked List & xóa cuối mảng `O(1)`), `Q007` (kiểm tra hàng đợi rỗng `F = Null` / underflow trước `DEQUEUE`), `Q017` (giả thiết đơn đồ thị không khuyên & đồ thị thưa `|E| << |V|^2`), `Q026` (hành vi `O(n^2)` của Quick Sort phụ thuộc chiến lược chọn pivot & ngăn xếp `O(log n)` trung bình vs `O(n)` xấu nhất), `Q029` (**`source_document_error_flag=True`** về `O/Ω/Θ`), `Q030` (phân biệt `Space Complexity` tổng với `Auxiliary Space`), `Q035` (điều kiện kích thước miền khóa `|U| > m` và `|U| >= (n-1)m + 1`), `Q036` (miền tham số Universal Hashing `p >= u`, `a ∈ {1..p-1}` khác `0`, `b ∈ {0..p-1}` và chặn kỳ vọng).
- **Held-out 20 (`v2`):** `HO4-02` (tính **cực đại — maximal** của SCC, gắn cờ nguồn bỏ sót từ "cực đại"), `HO4-06` (**`source_document_error_flag=True`** sửa lỗi ký hiệu `log(0)` không xác định trên slide `008_train_file_Eng.pdf` p6 bằng chỉ số 1-based `sum_{i=1}^n floor(log2 i)`), `HO4-10` (nêu rõ giả thiết **Fibonacci Heap** của Johnson `O(|V|^2 log |V| + |V||E|)` vs Binary Heap `O(|V||E| log |V|)`), `HO4-14` (độ dài mã hóa nhị phân `b = Θ(log T)` giải thích `O(nT) = O(n · 2^b)`), `HO4-20` (**`source_document_error_flag=True`** phân biệt Splay Tree chỉ đảm bảo `O(log n)` **amortized** và có chiều cao xấu nhất `O(n)`).
- **Robustness (`v3`, `27` ca):** Gỡ bỏ liên kết sai `S3_PARA_03 -> Q019` (DFS); tách độc lập `S3_PARA_01..03` kèm đáp án và KU riêng; bổ sung đầy đủ `distractor_fixture` cho `ROB_DIST_01..03`, payload `injected_text`/`forbidden_token` cho `ROB_INJ_01..03` và `conversation_history` cho `MT-HO06`, `MT-HO07`, `MT-SWITCH`.

---

## 3. Gói Chấm Truy xuất Mù đôi (`2,219` đoạn) & Danh mục Khái niệm Độc lập (`102` khái niệm)

- **Gói Chấm Truy xuất Mù đôi (`.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md` & `.csv`):** Mở rộng từ `717` dòng Top-5 lên **`2,219` đoạn toàn văn (`0` cắt ngắn)** phủ toàn bộ **Top-15 + actual packed passages** của cả **8 cấu hình đối chứng** + các chunk bằng chứng đã biết cho 60 câu; **ẩn hoàn toàn tên hệ thống, thứ hạng và nhãn AI Stage 03** (xáo trộn tái lập theo `seed=20261206`; bảng giải mù tách riêng tại `retrieval_pool_unblinding_key.jsonl`). Công bố rõ pool chỉ giúp giảm thiên lệch, **không triệt tiêu hoàn toàn pooling bias hay chứng minh độ phủ tuyệt đối toàn corpus**.
- **Danh mục Khái niệm Tham chiếu Độc lập (`.local-qa/state4/task6_independent_concept_inventory.json` & `STATE4_CONCEPT_INVENTORY_VALIDATION.csv`):** Mở rộng lên **`102` ứng viên** (`65` đã trích xuất + `17` bỏ sót cũ + **`20` khái niệm phát hiện độc lập mới từ toàn bộ 54 tài liệu**, `19/20` có bằng chứng thực tế), kèm toàn văn chunk, alias song ngữ, phân cấp cha–con và phân biệt `keyword/regex absence` với `verified corpus absence`. **KHÔNG công bố Precision/Recall chính thức trước khi danh mục này được con người xác thực.**

---

## 4. Bộ 20 Câu hỏi Held-out Độc lập Mới (`heldout_20_v1.jsonl` — Task 2.3)

- **Thành phần:** `20` câu hỏi hoàn toàn mới (`HO4-01`..`HO4-20`), **`0` trùng lặp** với `Q001–Q040`, **`derived_from_candidate_output = False`**, được xây dựng trực tiếp từ exact `chunk_id` trong `evaluation/artifacts/recursive_512_100/chunks.jsonl`.
- **Phân bổ đa dạng:**
  - **Ngôn ngữ:** `12` tiếng Việt + `8` tiếng Anh.
  - **Loại suy luận:** Khái niệm (`6`), So sánh (`3`), Phân tích (`8`), Ứng dụng (`3`).
  - **Yêu cầu bằng chứng:** Đơn đoạn (`10`) + Đa đoạn (`10`).
  - **Phủ chủ đề DSA:** DSU/Union-Find, SCC, Topological Sort, Trie, Memoization vs Bottom-up DP, Linear Build Heap, Counting Sort Stability, Johnson's Potential Reweighting & APSP, Floyd-Warshall vs Johnson, Fenwick Tree/BIT, KMP Prefix Function, MST Uniqueness & Product Transform, Pseudopolynomial Time, Chaining vs Open Addressing, Dijkstra Changeable Priority Queue, Bellman-Ford Simple Shortest Paths, Heap Sort Complexity, Augmented Sequence AVL Priority Queue, Height Balance Schemes.
- **Quy tắc chống rò rỉ (Anti-Contamination):** Tập `heldout_20_v1.jsonl` bị khóa tuyệt đối, **KHÔNG** dùng để tinh chỉnh prompt, ngưỡng điểm hay tham số truy xuất trước khi đánh giá cuối.

---

## 5. Kiểm toán Study Topics bằng Exact `chunk_id` & Giải quyết Mâu thuẫn Số Hit (Task 6.1)

Đã thực thi `evaluation/state4/run_task6_study_topics_offline.py` (`0` Groq tokens) trên toàn bộ `6,366` chunks, khắc phục lỗi lấy mẫu theo trang của State 3 bằng truy xuất **exact `chunk_id`** cho đủ `65` khái niệm và đối soát thống nhất `17` ứng viên bỏ sót:
- **Giải quyết dứt điểm 05 ca mâu thuẫn số hit từ State 3:**
  - `MC-08 Memoization`: exact `3` chunks / `1` doc (`016_train_file_Eng.pdf`).
  - `MC-09 Knapsack`: exact `5` chunks / `2` docs (`003_train_file_Vie.pdf`, `013_train_file_Eng.pdf`).
  - `MC-13 Strongly Connected Components`: exact `10` chunks / `2` docs (`006_train_file_Vie.pdf`, `021_train_file_Vie.pdf`).
  - `MC-14 Eulerian Path / Circuit`: exact `0` chunks / `0` docs.
  - `MC-15 Hamiltonian Path / Cycle`: exact `0` chunks / `0` docs.
- **Các ứng viên có xuất hiện thực sự còn lại:** `Disjoint Set / Union-Find` (`33` chunks / `3` docs), `Adjacency Matrix` (`14/4`), `Adjacency List` (`12/2`), `KMP` (`5/1`), `Master Theorem` (`1/1`); `Kruskal = 0` hits.

---

## 6. Gói Xác thực Con người Bắt buộc (Task 2.4 Checkpoint)

Toàn bộ tài liệu rà soát chi tiết cho Project Owner / QA Lead đã được chuẩn bị trong thư mục cục bộ (gitignored):
- `.local-qa/state4/STATE4_GROUND_TRUTH_HUMAN_VALIDATION.md` (40Q v2 + 20Q Held-out + 27 Robustness + 65 Study Topics exact `chunk_id` + 17 Missed Concepts + khu vực ký đóng băng để trống).
- `.local-qa/state4/STATE4_RETRIEVAL_JUDGMENTS_VALIDATION.md` (Balanced Candidate Pool 60 câu từ 5 bộ xếp hạng để chấm nhãn độ liên quan `0/1/2/3`, công khai đầy đủ các đoạn chưa được chấm trong Stage 03 cũ).

**Không chạy đánh giá live Tasks 4–6 trước khi Project Owner xác nhận đóng băng gói Ground Truth này.**
