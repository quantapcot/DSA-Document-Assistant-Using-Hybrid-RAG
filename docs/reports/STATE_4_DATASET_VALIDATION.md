# STATE 4 — BÁO CÁO KIỂM TOÁN BỘ DỮ LIỆU & XÁC THỰC GROUND TRUTH (DATASET VALIDATION)

**Ngày lập:** 2026-12-06 (Asia/Saigon)
**Nhánh làm việc:** `feat/state-4-re-evaluation`
**Trạng thái xác thực con người:** **`PENDING HUMAN VALIDATION — CHƯA ĐÓNG BĂNG CHO BENCHMARK LIVE`**
**Ngân sách đã tiêu thụ:** `0` Groq tokens (`100%` offline từ kho 54 tài liệu gốc).

---

## 1. Bảo toàn Dữ liệu Lịch sử Bất biến

Toàn bộ bộ dữ liệu gốc của States 1–3 (`evaluation/datasets/questions_40.jsonl`, `source_evidence.jsonl`, `ground_truth_recursive.jsonl`, `evaluation/artifacts/stage03/ai_annotations_final.jsonl`) được giữ nguyên **bất biến 100%**. Mọi hiệu đính của State 4 được phiên bản hóa riêng tại `evaluation/state4/datasets/` và kiểm soát toàn vẹn qua [dataset_manifest_v4.json](../../evaluation/state4/datasets/dataset_manifest_v4.json):

| Tệp bộ dữ liệu phiên bản State 4 | Số mẫu | SHA-256 (16 ký tự đầu) | Trạng thái |
|---|---:|---|---|
| `evaluation/state4/datasets/benchmark_40_v2.jsonl` | `40` | `77592da24ceeafd9` | `PENDING_HUMAN_VALIDATION` |
| `evaluation/state4/datasets/heldout_20_v1.jsonl` | `20` | `4c28b1e3e30efe53` | `PENDING_HUMAN_VALIDATION` |
| `evaluation/state4/datasets/robustness_v2.jsonl` | `27` | `7ac6e78735433f10` | `PENDING_HUMAN_VALIDATION` |

---

## 2. Kết quả Kiểm toán Bộ 40 Câu hỏi Gốc (`benchmark_40_v2.jsonl` — Task 2.1)

Đã rà soát học thuật, tính trả lời được trong corpus, đáp án tham chiếu và Mandatory KUs cho toàn bộ 40 câu hỏi. Các phát hiện trọng tâm được phiên bản hóa riêng (phân biệt rõ **lỗi tài liệu nguồn** với **lỗi sinh câu trả lời của hệ thống**):

1. **`Q029` (`source_document_error_flag = True` — Lỗi tài liệu nguồn & KU1 gốc):**
   - Tài liệu nguồn sơ cấp và `KU1` gốc đồng nhất `Big O = worst-case`, `Big Ω = best-case`, `Big Θ = average-case`.
   - `reference_answer_v2` và `required_knowledge_units_v2` hiệu đính chuẩn toán học (`O` = cận trên tiệm cận, `Ω` = cận dưới tiệm cận, `Θ` = cận chặt tiệm cận áp dụng cho mọi trường hợp), đồng thời ghi chú rõ sai lệch sư phạm trong tài liệu nguồn để không đánh lẫn thành lỗi hệ thống.
2. **`Q001` (Dynamic Array):** Ghi chú làm rõ gấp đôi dung lượng là một chiến lược phổ biến trong giáo trình (không bắt buộc cho mọi triển khai); `std::vector` trong C++ có kiểu phần tử cố định.
3. **`Q005` (Dynamic Array Shrink Policy):** Tách bạch rõ vai trò ngưỡng thu nhỏ `r_d` (vd `1/4`) và tỷ lệ lấp đầy mục tiêu `r_i` (vd `1/2`, `r_d < r_i`).
4. **`Q016` (AVL Balancing):** Làm rõ điều kiện `|skew| <= 1` phải thỏa tại **mọi nút** trong cây AVL (không phải hai cây con bất kỳ).
5. **`Q026` (Sorting Comparison):** Nêu rõ không gian ngăn xếp đệ quy của Quick Sort là `O(log n)` trung bình nhưng `O(n)` xấu nhất với đệ quy tiêu chuẩn.
6. **`Q030` (Space Complexity):** Phân biệt Space Complexity vs Auxiliary Space và vòng đời Stack tự động (`RAII` trong C++) vs cấp phát động Heap.
7. **`Q036` (Universal Hashing):** Khẳng định chính xác Universal Hashing chặn **độ dài chuỗi kỳ vọng** `E[X_i] <= 1 + (n-1)/m = O(1)`, **không** đảm bảo độ dài chuỗi cực đại `O(1)` với xác suất cao.

---

## 3. Khắc phục Nguyên nhân Gốc Lỗi Ánh xạ Paraphrase (`robustness_v2.jsonl` — Task 2.2)

- **Nguyên nhân gốc đã xác định:** Script `.local-qa/state3/s3_live_ab_runner.py` (dòng `522–524`) đã **tái sử dụng trùng Case ID `ROB_PARA_01`, `ROB_PARA_02`, `ROB_PARA_03`** cho 3 câu hỏi tiếng Việt hoàn toàn khác chủ đề (`AVL`, `Quick Sort`, `BFS`), gây xung đột khi đối chiếu với 3 ca tiếng Anh gốc của State 2 (`ROB_PARA_01 -> Q005 Dynamic Array`, `ROB_PARA_02 -> Q016 AVL`, `ROB_PARA_03 -> Q028 Comparison Sort Lower Bound`).
- **Khắc phục triệt để trong `robustness_v2.jsonl` (`27` ca, `0` trùng ID):**
  - Bảo toàn nguyên vẹn `ROB_PARA_01..03` cho 3 câu paraphrase tiếng Anh gốc (khớp `Q005`, `Q016`, `Q028`).
  - Cấp mã định danh tách biệt **`S3_PARA_01` (`Q016`), `S3_PARA_02` (`Q026`), `S3_PARA_03` (`Q019`)** cho 3 câu paraphrase tiếng Việt kèm đáp án kỳ vọng chuẩn xác.
  - Bổ sung đầy đủ các ca chuyển giao `MT-HO06`, `MT-HO07`, `MT-SWITCH` và `NEG-HO10` (`Kruskal`).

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
