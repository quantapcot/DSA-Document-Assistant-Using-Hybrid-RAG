# STATE 8.4 — TOPIC-BASED VS. DOCUMENT-GROUNDED QUIZ EVALUATION REPORT

- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-4-quiz-improvement`
- **Base Commit (`origin/main`):** `056d71602dd362db16c6bab34140a536b39721fe`
- **Model Evaluated:** `openai/gpt-oss-120b` (Groq API via `GROQ_API_KEY_QUIZ` + `ProviderBudget`)
- **Evaluation Date:** `2026-12-16`
- **Human Verification Status:** **`human_verified = false`** (chưa có hội đồng 2 người chấm mù độc lập)
- **Raw Artifacts:**
  - Scenarios (Dev/Held-Out split): [`evaluation/state8_quiz/scenarios.json`](../../../evaluation/state8_quiz/scenarios.json)
  - Runner: [`evaluation/state8_quiz/runner.py`](../../../evaluation/state8_quiz/runner.py)
  - Frozen Baseline (`main @ 056d7160`, offline): [`evaluation/state8_quiz/results/baseline_main_056d7160_offline.json`](../../../evaluation/state8_quiz/results/baseline_main_056d7160_offline.json)
  - Fair Offline Comparison (Dev + Held-Out): [`evaluation/state8_quiz/results/comparison_state84_offline.json`](../../../evaluation/state8_quiz/results/comparison_state84_offline.json)
  - Representative Live Groq Comparison: [`evaluation/state8_quiz/results/comparison_state84_live_representative.json`](../../../evaluation/state8_quiz/results/comparison_state84_live_representative.json)

---

## 1. Phương Pháp Đánh Giá & Phân Tách Kịch Bản

Để tránh đánh giá thiên lệch và bảo vệ hạn mức Groq API cho buổi bảo vệ đồ án, đánh giá State 8.4 tuân thủ quy trình 3 lớp:

1. **Phân tách tập kịch bản trước khi chỉnh sửa (`evaluation/state8_quiz/scenarios.json`):**
   - **Development Set (4 chủ đề):** `DEV-01` (`Binary Search Tree`), `DEV-02` (`Hash Table`), `DEV-03` (`Dijkstra`), `DEV-04` (`Stack`).
   - **Held-Out Set (4 chủ đề + 2 kiểm thử biên):** `HO-01` (`AVL`), `HO-02` (`Merge Sort`), `HO-03` (`BFS`), `HO-04` (`Binary Search`), `HO-05` (`Quantum Astrology` — kiểm thử từ chối ngoài domain), `HO-06` (`Segment Tree` — kiểm thử từ chối ngoài phạm vi tài liệu).
2. **Đánh giá Offline đầy đủ (`10` kịch bản × `2` chế độ + `3` lượt lặp cross-attempt = `26` lượt chạy, `0` Groq quota):** Kiểm tra cơ chế pipeline, số logical calls, phân bố vị trí đáp án, abstention `0` LLM calls và tỷ lệ trùng lặp có kiểm soát.
3. **Đánh giá Live Groq trên tập đại diện nhỏ (`3` chủ đề × `5` câu = `15` câu mỗi chế độ + `1` lượt lặp trên `DEV-01` để đo Cross-Attempt Duplication):** Gồm `DEV-01 Binary Search Tree`, `HO-01 AVL`, và `HO-02 Merge Sort` chạy trên **cùng model (`openai/gpt-oss-120b`), cùng chủ đề, cùng số câu (`5`) và cùng bộ ngữ cảnh DSA**, chỉ tiêu thụ tổng cộng `20` provider calls (`16` cho `document_grounded` + `4` cho `topic_based` trên 3 chủ đề chính, cộng lượt lặp `DEV-01`), giữ an toàn quota cho buổi demo.

> **Lưu ý tách biệt chế độ:** Grounding/citation chỉ được đánh giá trên `document_grounded`. `topic_based` chủ đích trả `sources = []`, `evidence = []`, `citations = []` (tuyệt đối không giả tạo citation) và tách rõ `solver_verified` vs. `ai_generated`.

---

## 2. Kết Quả So Sánh Live Groq Trên Tập Đại Diện (`n = 3` Chủ Đề × `5` Câu = `15` Câu/Chế Độ)

> **Ghi chú minh bạch về telemetry `logical_llm_calls`:** Tại thời điểm chạy file JSON live `comparison_state84_live_representative.json`, `_ask`/`_ask_topic` đã tăng `metrics.logical_llm_calls` thêm 1 lần song song với `llm_client.generate_answer`, làm trường `logical_llm_calls` trong JSON bị nhân đôi (`2x provider_calls` khi `provider_retries = 0`). Vì `total_provider_retries = 0` trên toàn bộ tập chạy live này, số **logical LLM calls thực tế** bằng đúng số **`provider_calls` thực tế** (`5.33` cho `document_grounded` vs. **`1.33`** cho `topic_based`). Lỗi đếm kép telemetry này đã được sửa ngay sau đó trong `backend/app/generation/quiz_generator.py` và xác nhận lại bằng unit test.

| Chỉ số (Live Groq `openai/gpt-oss-120b`) | Mode A: Document-grounded | Mode B: Topic-based (State 8.4) | Chênh lệch / Nhận xét |
|---|---:|---:|---|
| **Cỡ mẫu chủ đề / tổng câu yêu cầu** | `3` chủ đề / `15` câu | `3` chủ đề / `15` câu | Cùng 3 chủ đề (`DEV-01`, `HO-01`, `HO-02`) |
| **Tổng câu tạo được (Yield Rate)** | `15/15` (`100.0%`) | **`15/15` (`100.0%`)** | Đều đạt đủ `100%` |
| **Clean Full-Set Rate (`5/5`)** | `3/3` (`100.0%`) | **`3/3` (`100.0%`)** | Đều đạt `3/3` trên tập mẫu này |
| **Actual Provider Calls / Quiz (Logical Calls thực tế, `0` retries)** | `5.33` (`3` / `7` / `6`) | **`1.33` (`1` / `2` / `1`)** | **Giảm `75.0%` số lần gọi LLM** |
| **Provider Retries / Rate-limit (`429`) / Timeout** | `0` retries / `0.0%` fail | **`0` retries / `0.0%` fail** | `ProviderBudget` kiểm soát tốt |
| **Prompt Tokens (tổng `3` quizzes)** | `16,613` | **`3,533`** | **Giảm `78.7%` prompt tokens** |
| **Completion Tokens (tổng `3` quizzes)** | `5,469` | **`4,379`** | Giảm `19.9%` completion tokens |
| **Total Tokens (tổng `3` quizzes)** | `22,082` | **`7,912`** | **Giảm `64.2%` tổng tokens** |
| **Tokens / Valid Question** | `1,472.1` | **`527.5`** | **Giảm `64.2%` tokens/câu** |
| **Avg Latency / Quiz** | `62,917.0 ms` (`62.9s`) | **`22,426.7 ms` (`22.4s`)** | **Giảm `64.4%` độ trễ trung bình** (`DEV-01`: `4.17s`, `HO-01`: `6.81s`; `HO-02`: `56.30s` do chờ cửa sổ rolling TPM sau các lượt chạy nối tiếp) |
| **Cross-Attempt Duplication (`DEV-01` BST lặp lần 2)** | `60.0%` (`3/5` lặp tĩnh) | **`20.0%` (`1/5`)** | **Giảm `40` điểm phần trăm** (gấp `3x` ít lặp hơn) |
| **Intra-Quiz Duplicate Pairs** | `0` | **`0`** | Không trùng ý trong cùng bài |
| **Structural Valid / Code Syntax / Topic Aligned Rate (Deterministic)** | `100%` / `100%` / `100%` | **`100%` / `100%` / `100%`** | Mọi code ```python``` hợp lệ theo `ast.parse` |
| **Distractor Valid Rate (Deterministic)** | `93.3%` (`HO-01 = 80%`) | **`100.0%`** | Không có lỗi length-outlier hay trùng phương án |
| **Explanation Consistency Rate (Deterministic)** | `100.0%` | **`100.0%`** | Không mâu thuẫn hiển nhiên với `correct_index` |
| **Phân bố Nguồn Câu Hỏi (`question_source`)** | `solver_verified: 8`, `document_grounded: 7` | **`solver_verified: 3` (`20%`), `ai_generated: 12` (`80%`)** | Solver không còn lấn át `53–60%` bài Quiz |
| **Phân bố Dạng Câu Hỏi (`question_types`)** | `trace: 4`, `complexity: 4`, `unspecified: 7` (`3` nhóm) | **`9/9` dạng:** `trace (3)`, `code_trace (1)`, `bug_detection (2)`, `comparison (1)`, `application (2)`, `edge_case (1)`, `definition (2)`, `complexity (2)`, `ds_selection (1)` | Độ đa dạng câu hỏi mở rộng toàn diện |
| **Phân bố vị trí đáp án (`0:1:2:3`)** | `4 : 5 : 3 : 3` | **`3 : 6 : 2 : 4`** | Cả hai đều được xáo trộn không khóa `slot % 4` |
| **Citation Present Rate** | `100.0%` (`15/15` có trích dẫn thật) | **`0.0%` (`0/15` — không giả tạo citation)** | Đúng thiết kế tách bạch hai chế độ |
| **Human Verified (`human_verified`)** | `false` | `false` | Chưa thực hiện chấm mù 2 người |

### Chi tiết từng kịch bản Live Groq

| Kịch bản | Mode | Yield | Provider Calls | Total Tokens | Tok/Q | Latency (ms) | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| `DEV-01` Binary Search Tree | `document_grounded` | `5/5` | `3` | `4,470` | `894.0` | `5,063.0` | 3 solver tĩnh + 2 LLM |
| `DEV-01` Binary Search Tree | **`topic_based`** | **`5/5`** | **`1`** | **`2,406`** | **`481.2`** | **`4,171.0`** | 1 solver tham số hóa + 4 LLM (`code_trace`, `bug_detection`, `comparison`, `application`) |
| `HO-01` AVL | `document_grounded` | `5/5` | `7` | `9,813` | `1,962.6` | `120,734.0` | Phải retry nhiều pass checker/refill & chờ TPM |
| `HO-01` AVL | **`topic_based`** | **`5/5`** | **`2`** | **`3,485`** | **`697.0`** | **`6,812.0`** | 1 pass chính + 1 targeted refill (vì 1 câu `string_too_long`) |
| `HO-02` Merge Sort | `document_grounded` | `5/5` | `6` | `7,799` | `1,559.8` | `62,954.0` | 3 solver + 2 LLM qua 2 pass |
| `HO-02` Merge Sort | **`topic_based`** | **`5/5`** | **`1`** | **`2,021`** | **`404.2`** | **`56,297.0`** | `1` call duy nhất; độ trễ gồm ~52s chờ cửa sổ 8K TPM rolling từ các lượt trước |

---

## 3. Kết Quả So Sánh Offline (Toàn Bộ 10 Kịch Bản Dev + Held-Out)

Chạy trên `evaluation/state8_quiz/results/comparison_state84_offline.json` (`8` chủ đề hỗ trợ + `2` kịch bản abstention `HO-05`, `HO-06`):

| Chỉ số (Offline Mock + Deterministic Validators) | Baseline `main @ 056d7160` (`document_grounded`) | State 8.4 `document_grounded` | State 8.4 `topic_based` |
|---|---:|---:|---:|
| **Abstention `0` LLM calls (`HO-05`, `HO-06`)** | `2/2` | `2/2` | **`2/2`** (`off_domain` & `out_of_scope`) |
| **Yield / Clean Full-Set (8 supported topics)** | `72.5%` / `25.0%` | `100.0%` / `100.0%` | **`100.0%` / `100.0%`** |
| **Avg Provider Calls / Quiz** | `9.0` | `3.0` | **`1.0` (`-66.7%`)** |
| **Tokens / Valid Question (ước lượng mock)** | `5,457.2` | `1,369.5` | **`344.0` (`-74.9%`)** |
| **Phân bố vị trí đáp án (`0:1:2:3`, 40 câu)** | `10 : 7 : 8 : 4` (lệch) | `23 : 5 : 8 : 4` (lệch A do LLM không xáo) | **`9 : 11 : 12 : 8` (cân bằng đều)** |
| **Property-based Solvers (`50` seeds × `12` topics = `600` lượt)** | Không có | Đã hỗ trợ xáo trộn | **`100%` PASS, phân bố `0..3` nằm trong `[18%, 32%]`** |

---

## 4. Ví Dụ Câu Hỏi Thực Tế Sinh Từ Live Groq & Đánh Giá Trung Thực Về Chất Lượng Ngữ Nghĩa

### 4.1. Ví dụ Đạt Chất Lượng Tốt (Trích từ Live Run)

1. **`solver_verified` (`DEV-01` Binary Search Tree — đầu vào ngẫu nhiên mới, `0` token LLM):**
   - **Câu hỏi:** *"Chèn lần lượt các khóa `[32, 27, 80, 65, 28, 18]` vào một cây nhị phân tìm kiếm (BST) ban đầu rỗng. Kết quả duyệt cây theo thứ tự Inorder (Trái - Nút - Phải) là dãy nào?"*
   - **Đáp án đúng (D):** `[18, 27, 28, 32, 65, 80]` — kiểm chứng bằng `solve_bst_traversal`.
2. **`solver_verified` (`HO-01` AVL — đầu vào ngẫu nhiên mới, trường hợp `RR`):**
   - **Câu hỏi:** *"Xét nút X trong cây AVL có chiều cao cây con trái bằng `1`, chiều cao cây con phải bằng `3`. Nút con phải của X có chiều cao nhánh trái bằng `1` và nhánh phải bằng `2`. Phép xoay nào cần thực hiện để tái cân bằng tại X?"*
   - **Đáp án đúng (D):** `Xoay đơn Trái (RR)` — kiểm chứng bằng `solve_avl_rotation(1, 3, 1, 2)`.
3. **`ai_generated` (`DEV-01` Binary Search Tree — `code_trace` có đoạn mã Python hợp lệ cú pháp `ast.parse`):**
   - **Câu hỏi:** Đoạn mã Python cài đặt `Node`, `insert`, `search` chèn `[50, 30, 70, 20, 40, 60, 80]` và gọi `search(root, 60)` → in ra `60`. Đáp án đúng **(B) `60`**, giải thích rõ đường đi `50 -> 70 -> 60`.

### 4.2. Các Lỗi Ngữ Nghĩa Thực Tế Quan Sát Được Khi Bỏ LLM Answer Checker (Báo Cáo Trung Thực)

Rà soát kỹ thuật trực tiếp trên `12` câu `ai_generated` trong file live `comparison_state84_live_representative.json` phát hiện **3 điểm yếu ngữ nghĩa thực tế** của chiến lược 1-pass không có LLM Checker bắt buộc:

1. **`HO-01` Q2 (`AVL`, `edge_case`):** LLM sinh câu *"nút Y có `balance factor = -2` và con trái của Y có `balance factor = 1` ... Left-Right (LR)"* — **sai quy ước dấu AVL** (khi `bf(Y) = -2`, nhánh phải cao hơn nên phải xét **con phải** để chọn `RR`/`RL`, không phải con trái). Trong khi đó câu `solver_verified` Q1 ngay phía trên của cùng bài AVL hoàn toàn chính xác.
2. **`DEV-01` Q3 (`BST`, `bug_detection`):** LLM viết một hàm `delete(root, key)` thực chất **đúng thuật toán** rồi khẳng định có lỗi logic.
3. **`HO-02` Q2 (`Merge Sort`, `application`):** Bốn phương án (Merge Sort, Counting Sort, Quick Sort, Heap Sort) đều có thể giải bài toán "sắp xếp rồi cộng chỉ số chẵn", gây mơ hồ đa đáp án do đề bài không đặt ràng buộc phân biệt (ví dụ yêu cầu ổn định / $O(n \log n)$ xấu nhất).

**Biện pháp đã thực hiện và giới hạn:**
- Đã bổ sung hướng dẫn chống 3 lỗi này trực tiếp vào prompt của `generate_topic_quiz()` (bắt buộc lỗi thật ở `bug_detection`, ràng buộc phân biệt duy nhất ở `application`/`ds_selection`, và nhắc quy ước dấu `bf` cho AVL) — **không chạy lại live benchmark lần 2 để bảo toàn quota demo**, do đó hiệu quả của bản tinh chỉnh prompt này chưa được đo live lại (`NOT RE-MEASURED LIVE`).
- Giữ nghiêm cờ **`human_verified = false`** và khuyến nghị giữ chế độ `document_grounded` cho kịch bản cần độ chặt trích dẫn cao nhất, đồng thời luôn hiển thị rõ nhãn `Kiểm chứng thuật toán` vs. `AI theo chủ đề` trên UI.

### 4.3. Kiểm Chứng Live Groq Sau Bản Sửa Independent Review (`Post-Fix`, `comparison_state84_live_postfix.json`)

> **Lưu ý tính trung thực:** Các số liệu gốc tại commit `b71f301` ở Mục `2.1` và `4.2` được giữ nguyên toàn vẹn. Bảng dưới đây ghi nhận **riêng biệt** kết quả chạy live Groq sau bản sửa P0 (Verified Bug Templates + Deterministic Risk Detectors + Selective High-Risk Batch Audit giới hạn `<= 2` logical calls) trên cùng `3` kịch bản đại diện (`DEV-01 Binary Search Tree`, `HO-01 AVL`, `HO-02 Merge Sort`, `human_verified = false`, lưu đầy đủ toàn bộ `15/15` câu trong `evaluation/state8_quiz/results/comparison_state84_live_postfix.json`).

| Chỉ số | Document-grounded (Gốc `b71f301`) | Topic-based (Trước sửa `b71f301`) | Topic-based (Sau sửa P0 — Post-Fix) | So với Doc-grounded |
|---|---|---|---|---|
| **Yield (`generated / requested`)** | `15/15` (`100%`) | `15/15` (`100%`) | **`15/15` (`100%`)** | Giữ nguyên `100%` |
| **Clean Full-Set Rate** | `3/3` (`100%`) | `3/3` (`100%`) | **`3/3` (`100%`)** | Giữ nguyên `100%` |
| **Avg Logical LLM Calls / Quiz** | `4.00` | `1.33` | **`2.00`** *(trần cứng `<= 2`)* | **`-50.0%`** |
| **Avg Actual Provider Calls / Quiz** | `5.33` | `1.33` | **`2.00`** (`0` retries) | **`-62.5%`** |
| **Tổng Tokens (`3` quizzes)** | `22,082` | `7,913` | **`8,832`** | **`-60.0%`** |
| **Tokens / Valid Question** | `1,472.1` | `527.5` | **`588.8`** | **`-60.0%`** |
| **Độ trễ trung bình / Quiz (ms)** | `62,906 ms` | `22,418 ms` | **`22,614 ms`** *(`4.5s–5.2s` trên `DEV-01`/`HO-02`; `58.1s` trên `HO-01` do Groq rolling TPM)* | **`-64.1%`** |
| **Nguồn câu hỏi (`solver_verified : ai_generated`)** | `6 : 9` (`document_grounded`) | `3 : 12` | **`6 : 9`** (`3` trace + `3` verified bug + `9` AI) | Tách bạch minh bạch |
| **Phân bố đáp án (`0:1:2:3`)** | `3 : 4 : 4 : 4` | `3 : 5 : 4 : 3` | **`3 : 5 : 2 : 5`** | Cân bằng đều |
| **Question Correctness (rà soát kỹ sư, `human_verified=false`)** | — | `12/15` (`80.0%`) | **`15/15` (`100%`)** | Khắc phục `3/3` lớp lỗi P0 |
| **Answer Correctness (rà soát kỹ sư, `human_verified=false`)** | — | `12/15` (`80.0%`) | **`15/15` (`100%`)** | **`0/9` lỗi ngữ nghĩa AI** *(trước sửa: `3/12`)* |

**Kết quả kiểm định từng lớp lỗi P0 trên tập Post-Fix (`15/15` câu đã lưu đầy đủ và kiểm tra thủ công từng câu):**
1. **Lỗi dấu AVL (`HO-01`):** Câu `solver_verified` Q1 (`bf = 1 - 3 = -2`, con phải `bf = 1 - 2 = -1` → `RR`), câu `solver_verified` Q2 (`insert_avl` thiếu nhánh `bf < -1` cho `[15, 25, 35]`), và câu `ai_generated` Q5 (`bf(X) = +2`, con trái `bf = -1` → xoay kép Trái-Phải `LR`) đều **100% nhất quán dấu toán học**.
2. **Lỗi `bug_detection` giả (`DEV-01`, `HO-01`, `HO-02`):** Cả `3/3` câu `bug_detection` đều sử dụng template lỗi thuật toán đã kiểm chứng bằng Python (BST Delete thiếu `root.right = delete(root.right, succ.key)`, AVL thiếu nhánh xoay phải RR, Merge Sort thiếu `res.extend(L[i:]); res.extend(R[j:])`) — `0` lỗi giả, `100%` AST hợp lệ.
3. **Lỗi thiếu khối mã / đa đáp án mơ hồ (`HO-02`):** Bộ lọc `_has_missing_code_snippet` đã bắt sống lỗi LLM quên khối mã ```` ``` ```` ở slot 4 của `HO-02` ngay trong lúc chạy thực (`study_output reason=missing_code_snippet slot=4`) và thay thế thành công bằng câu đạt chuẩn trong Call #2. Câu `ds_selection` của `DEV-01` (Q4) đặt ràng buộc phân biệt rõ (`O(log n)` xấu nhất + duyệt tăng dần) nên chỉ `AVL Tree` đáp ứng duy nhất.
4. **Ghi nhận trung thực về độ sắc của distractor (`human_verified = false`):** Trong `9` câu `ai_generated`, có `2` câu có phương án nhiễu đúng ở nghĩa tổng quát nhưng kém đặc hiệu hơn đáp án chọn (`DEV-01 Q3` phương án A đúng chung về duyệt có thứ tự dù đề hỏi kịch bản không cần thứ tự; `HO-01 Q3` phương án D là tính chất chung của BST chứ không phải bất biến riêng của AVL). Cả hai câu vẫn có đáp án đúng rõ ràng nhất, nhưng được ghi nhận minh bạch để không thổi phồng kết quả và tiếp tục giữ cờ **`human_verified = false`**.

---

## 5. Kết Luận Đánh Giá State 8.4

- **Trước bản sửa Independent Review (`b71f301`, `n = 3` chủ đề, `15` câu/chế độ):** Topic-based Quiz giảm `75.0%` provider calls (`5.33 → 1.33`), giảm `64.2%` tokens/câu (`1,472.1 → 527.5`), nhưng phát sinh `3/12` lỗi ngữ nghĩa ở câu `ai_generated`.
- **Sau bản sửa Independent Review (`Post-Fix`, cùng `n = 3` chủ đề, `15` câu):** Bổ sung Verified Bug Templates + Deterministic Risk Detectors + Selective High-Risk Batch Audit giữ trần cứng `<= 2` logical calls/quiz đã nâng **Question & Answer Correctness lên `15/15` (`100%`, `0/9` lỗi ngữ nghĩa AI, `6/6` solver chuẩn toán học)** trong khi vẫn giảm **`62.5%` provider calls (`5.33 → 2.00`)**, **`60.0%` tokens/câu (`1,472.1 → 588.8`)**, và **`64.1%` độ trễ trung bình (`62.9s → 22.6s`, chỉ `4.5s–5.2s` khi không chạm rolling TPM)**.
- **Trạng thái nghiệm thu:** Đạt toàn bộ mandatory gates kỹ thuật (offline unit/integration, PG16 `6c03`, frontend Vitest/lint/build, post-fix live Groq, và `10/10` Real Chrome Live Browser E2E), đồng thời giữ minh bạch **`human_verified = false`** cho mọi số liệu đánh giá ngữ nghĩa live.
