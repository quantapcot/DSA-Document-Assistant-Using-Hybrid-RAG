# STATE 8.3 — CODING WORKSPACE CONTENT EXPANSION REPORT

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-3-practice-content`
- **Base Commit (`main`):** `de19cd9dc26ee12b120658533bbd5a0070d59b2c` (State 8.2 Conversational RAG — CI `49562559930`: **SUCCESS**)
- **Date:** `2026-12-15`
- **Status:** `IMPLEMENTED & VERIFIED OFFLINE/DB/BROWSER E2E — LIVE JUDGE0 EXECUTION BLOCKED BY VM LEFTOVER CONTAINERS (NOT MERGED TO MAIN)`

---

## 1. Audit Ngân hàng Bài tập & Kiến trúc Practice Trước Khi Triển Khai

1. **Ngân hàng ban đầu (8 bài, 11 chủ đề):**
   - Manifest công khai: [`backend/app/practice/seed_data/golden.json`](../../../backend/app/practice/seed_data/golden.json) (`4` Easy, `4` Medium, `0` Hard; `24` public examples; `16` starter codes Python 3 / C++17).
   - Private bundle ngoài Git (ghim SHA-256 trong `golden.json`): `.venv/state633-golden-private/golden-private.json` (`64` hidden testcases + `16` reference solutions).
   - **Vấn đề văn phong ở 8 bài cũ:** Toàn bộ 8 đề bài đều dùng ngữ cảnh giả lập gượng ép (*"thiết bị ghi lại các mức thay đổi năng lượng"*, *"kho lưu trữ mã"*, *"bộ đo ghi lãi hoặc lỗ"*, *"máy thanh toán"*, *"trạm ghi danh sách khoảng"*) khiến sinh viên khó đối chiếu trực tiếp với khái niệm DSA chuẩn; phần giải thích ví dụ ngắn và chưa nhất quán cấu trúc.
   - **Contract & Testcases cũ:** Toàn bộ 8 slug, định dạng stdin/stdout, checker `tokens`, starter codes và 88 testcases (24 public + 64 hidden) đều chính xác và nhất quán — không cần phá vỡ contract hay lịch sử submission.
2. **Phát hiện quan trọng ở Seed Pipeline (`backend/app/practice/seed.py`):**
   - Trước State 8.3, `seed.py` chỉ hỗ trợ `create` (bài mới) và `skip` (khớp tuyệt đối), chưa hỗ trợ nâng cấp phiên bản (`v1 -> v2`) cho bài đã tồn tại.
   - **Giải pháp an toàn đã triển khai:** Bổ sung nhánh `upgrade` trong [`backend/app/practice/seed.py`](../../../backend/app/practice/seed.py) khi `seed.public.version > active_version.version`: chèn `ProblemVersion` mới (`v2`), gắn topic/language/testcase mới, và cập nhật `problem.published_version_id` trong cùng transaction. Giữ nguyên tuyệt đối `Problem.id`, `Problem.slug`, các bản ghi `ProblemVersion v1` cũ và lịch sử `submissions` của người dùng; vẫn báo `conflict` nếu nội dung thay đổi mà không tăng `version`.
3. **Khả năng tương thích UI, Tutor & Learning Progress:**
   - `PracticeBankPage.tsx` (`DEFAULT_PAGE_SIZE = 20`) hiển thị trọn vẹn 18 bài ngay trên trang 1, lọc động theo `/api/practice/topics`, độ khó và từ khóa.
   - `PracticeProblemPage.tsx` hiển thị `v{version}` và nối `CodingWorkspace` + `TutorPanel` theo `(problem.id, problem.version_id)`. Schema `ProblemVersion` không có cột hints riêng (gợi ý theo mức độ do Socratic `TutorPanel` đảm nhiệm).
   - `backend/app/learning/coding_progress.py` theo dõi tiến độ theo `problem.id`, hoàn toàn tương thích khi nâng `v1 -> v2`.

---

## 2. Danh sách 18 Bài Tập Sau Cải Tiến

| # | Slug | Ver | Title | Difficulty | Topics | CPU / Mem | Public | Hidden |
|---:|---|---:|---|---|---|---|---:|---:|
| 1 | `two-sum` | `v2` | Two Sum | Easy | Array, Hash Table | 2s / 256 MiB | 3 | 8 |
| 2 | `binary-search` | `v2` | Binary Search | Easy | Searching, Array | 2s / 256 MiB | 3 | 8 |
| 3 | `valid-parentheses` | `v2` | Valid Parentheses | Easy | Stack, String | 2s / 256 MiB | 3 | 8 |
| 4 | `maximum-subarray` | `v2` | Maximum Subarray | Medium | Array, Dynamic Programming | 2s / 256 MiB | 3 | 8 |
| 5 | `binary-tree-inorder-traversal` | `v2` | Binary Tree Inorder Traversal | Easy | Tree, DFS | 2s / 256 MiB | 3 | 8 |
| 6 | `number-of-islands` | `v2` | Number of Islands | Medium | Graph, BFS, DFS | 3s / 256 MiB | 3 | 8 |
| 7 | `coin-change` | `v2` | Coin Change | Medium | Dynamic Programming | 2s / 256 MiB | 3 | 8 |
| 8 | `merge-intervals` | `v2` | Merge Intervals | Medium | Sorting, Array | 2s / 256 MiB | 3 | 8 |
| 9 | `move-zeroes` | `v1` | Move Zeroes | Easy | Array, Two Pointers | 2s / 256 MiB | 3 | 10 |
| 10 | `reverse-linked-list` | `v1` | Reverse Linked List | Easy | Linked List | 2s / 256 MiB | 3 | 10 |
| 11 | `remove-duplicates-from-sorted-array` | `v1` | Remove Duplicates from Sorted Array | Easy | Array, Two Pointers | 2s / 256 MiB | 3 | 10 |
| 12 | `implement-queue-using-stacks` | `v1` | Implement Queue Using Stacks | Easy | Stack, Queue | 2s / 256 MiB | 3 | 10 |
| 13 | `merge-sort` | `v1` | Merge Sort | Medium | Sorting, Divide and Conquer | 3s / 256 MiB | 3 | 10 |
| 14 | `kth-largest-element` | `v1` | Kth Largest Element | Medium | Heap, Array | 2s / 256 MiB | 3 | 10 |
| 15 | `longest-substring-without-repeating-characters` | `v1` | Longest Substring Without Repeating Characters | Medium | Sliding Window, String, Hash Table | 2s / 256 MiB | 3 | 10 |
| 16 | `lowest-common-ancestor` | `v1` | Lowest Common Ancestor | Medium | Tree, DFS | 2s / 256 MiB | 3 | 10 |
| 17 | `shortest-path-dijkstra` | `v1` | Shortest Path — Dijkstra | Medium | Graph, Heap | 3s / 256 MiB | 3 | 10 |
| 18 | `course-schedule` | `v1` | Course Schedule | Medium | Graph, Topological Sort, BFS | 2s / 256 MiB | 3 | 10 |

- **Tổng cộng:** `18` bài (`36` starter/reference profiles Python 3 + C++17), **`54` public examples + `164` hidden testcases = `218` testcases**.
- Toàn bộ 10 bài mới đều có output xác định duy nhất (canonical output) tương thích checker `tokens` (ví dụ `course-schedule` trả `YES`/`NO` thay vì một thứ tự topo bất kỳ).

---

## 3. Ví dụ Đề Bài Trước và Sau Khi Rewrite

### Ví dụ 1 — `two-sum` (`v1 -> v2`)
- **Trước (`v1`):** *"Một thiết bị ghi lại các mức thay đổi năng lượng theo thứ tự thời gian. Hãy tìm hai lần ghi khác nhau sao cho tổng của chúng đúng bằng mức cần đối soát."*
- **Sau (`v2`):** *"Cho mảng số nguyên `a` gồm `n` phần tử và một số nguyên `target`. Hãy tìm hai chỉ số phân biệt `i` và `j` (`i < j`) sao cho tổng hai phần tử tại đó đúng bằng `target`: `a[i] + a[j] = target`. Dữ liệu bảo đảm luôn tồn tại **duy nhất** một cặp chỉ số thỏa mãn điều kiện."*

### Ví dụ 2 — `coin-change` (`v1 -> v2`)
- **Trước (`v1`):** *"Một máy thanh toán có các mệnh giá cố định. Hãy tạo đúng số tiền cần trả bằng ít đồng xu nhất. Mỗi mệnh giá có thể được dùng nhiều lần."*
- **Sau (`v2`):** *"Cho mảng `coins` gồm `n` mệnh giá tiền xu nguyên dương và một số tiền mục tiêu `amount`. Hãy tìm **số lượng đồng xu ít nhất** cần dùng để có tổng đúng bằng `amount`, biết rằng mỗi mệnh giá có thể được sử dụng **không giới hạn số lần** (Unbounded Knapsack / Coin Change). Nếu không tồn tại cách chọn nào, trả về `-1`."*

---

## 4. Phân bố Độ khó & Độ phủ Chủ đề

- **Difficulty Distribution:** `Easy`: **8** (`44.4%`), `Medium`: **10** (`55.6%`), `Hard`: **0** (`0.0%`).
- **Topic Coverage (18 topics):**
  - `Array` (`7`), `Graph` (`3`), `DFS` (`3`), `BFS` (`2`), `Dynamic Programming` (`2`), `Hash Table` (`2`), `Heap` (`2`), `Sorting` (`2`), `Stack` (`2`), `String` (`2`), `Tree` (`2`), `Two Pointers` (`2`), `Divide and Conquer` (`1`), `Linked List` (`1`), `Queue` (`1`), `Searching` (`1`), `Sliding Window` (`1`), `Topological Sort` (`1`).

---

## 5. Kiểm chứng Reference Solutions, Differential Testing & Lời giải Sai

1. **Reference Solutions & Starters (`python -m app.practice.seed --validate` & `test_practice_seed.py`):**
   - **436 / 436** lượt chạy reference solution (`18` bài × `2` ngôn ngữ Python 3.11 & C++17 `-std=c++17 -pedantic-errors -O2` × toàn bộ public + hidden testcases): **PASS 100%** (`24s`).
   - **Differential Testing (Python 3 == C++17):** 100% đầu ra giữa lời giải tham chiếu Python 3 và C++17 khớp hoàn toàn trên cả `130/130` testcases của 10 bài mới.
   - **Starter Codes:** **36 / 36** starter codes biên dịch và chạy không lỗi trên ví dụ công khai đầu tiên (**PASS**).
2. **Kiểm chứng phân biệt lời giải sai (`tests/practice/test_state83_practice_expansion.py`):**
   - **19 / 19** lời giải sai đặc thù trên cả 10 bài mới đều bị tập testcases từ chối (**PASS**), bao gồm:
     - `move-zeroes`: phá thứ tự tương đối bằng `sorted()`, bỏ rơi số `0`.
     - `reverse-linked-list`: không đảo ngược, rơi phần tử cuối.
     - `remove-duplicates-from-sorted-array`: không khử trùng, bỏ sót số âm.
     - `implement-queue-using-stacks`: hành xử LIFO thay vì FIFO.
     - `merge-sort`: sắp giảm dần, khử trùng khi sắp xếp.
     - `kth-largest-element`: dùng `set()` loại trùng lặp, trả phần tử nhỏ thứ `k`.
     - `longest-substring-without-repeating-characters`: lỗi quên `max(left, ...)` trên chuỗi `"abba"`, đếm ký tự phân biệt thay vì chuỗi con liên tiếp.
     - `lowest-common-ancestor`: luôn trả gốc `0`, sai trường hợp nút là tổ tiên của chính nó (`u == v` hoặc `u` là cha `v`).
     - `shortest-path-dijkstra`: tràn số 32-bit signed int (`dist > 2^31 - 1`), dùng BFS không trọng số.
     - `course-schedule`: bỏ qua self-loop (`a == b`) / chỉ kiểm tra `m < n`, luôn in `YES`.
3. **Phân biệt Yêu cầu Sư phạm vs. Giới hạn Black-Box của Judge0:**
   - Judge0 chấm điểm theo cơ chế **black-box** (chỉ kiểm tra `stdout`, thời gian và bộ nhớ).
   - Các bài `implement-queue-using-stacks`, `reverse-linked-list`, `merge-sort`, `move-zeroes` có yêu cầu sư phạm cụ thể (dùng 2 stack, đảo con trỏ `ListNode`, cài Merge Sort, thao tác in-place Two Pointers). Hệ thống **không** tuyên bố Judge0 có thể xác minh cấu trúc dữ liệu nội bộ; hidden testcases được thiết kế kích thước lớn (`n = 30 000..50 000`) để loại lời giải `O(n^2)` (như Bubble Sort hay chuyển stack mỗi lượt `O(n)`).

---

## 6. Seed Idempotency & Live Judge0 Acceptance Matrix

### 6.1. Live Seed trên PostgreSQL Local (`127.0.0.1:55432`)
- Trước khi seed: `problems=8`, `versions=8`, `submissions=2`.
- Sau `python -m app.practice.seed --apply`: `8 upgraded` (`v1 -> v2`) + `10 created` (`v1`) → `problems=18`, `versions=26` (`8` bản `v1` lịch sử được giữ nguyên), `submissions=2` **nguyên vẹn 100%**.
- Chạy lại `--dry-run`: **`18 skip`, `0 conflict`** (idempotent tuyệt đối).

### 6.2. Judge0 Live Acceptance Matrix (10 bài mới + Verdicts + Isolation)
- **Trạng thái hiện tại:** **BLOCKED / NOT RUN** *(không tuyên bố PASS cho bất kỳ lượt chấm live Judge0 nào)*.
- **Nguyên nhân kỹ thuật xác minh trực tiếp:**
  - VM `dsa-judge0-ubuntu22` khởi động thành công (đã khôi phục adapter NAT), nhưng service `dsa-judge0-local.service` thoát với `status=1/FAILURE` sau 3 giây (`Dec 15 15:05:42 UTC`) do còn container Judge0 cũ từ lần tắt máy không qua `stop-local.ps1` làm kiểm tra `test -z "$(docker ps -aq)"` trong `/etc/dsa-judge0-local/run-judge0.sh` thất bại.
  - Tài khoản SSH `judgeadmin` không có `sudo` không mật khẩu theo thiết kế bảo mật của hệ thống nên không thể tự xóa container từ bên ngoài.
- **Hướng dẫn mở khóa (1 bước trên console VM Ubuntu):**
  ```bash
  sudo docker rm -f $(sudo docker ps -aq) && sudo systemctl restart dsa-judge0-local.service
  ```
  Sau khi service `active (running)`, chạy trên Windows PowerShell:
  ```powershell
  .\start-local.ps1
  ```
  và chạy kịch bản nghiệm thu Judge0 đã chuẩn bị sẵn cho toàn bộ 10 bài mới (Python 3 + C++17), 5 verdicts (`accepted`, `wrong_answer`, `compilation_error`, `runtime_error`, `time_limit_exceeded`), kiểm tra không rò rỉ hidden testcase và cô lập giữa 2 tài khoản.

---

## 7. Kết quả Kiểm thử Regression & Live Browser E2E

| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| Golden CLI `--validate` (18 bài × 2 ngôn ngữ) | Conda `dsa-rag` + MSYS2 `g++` (C++17) | **`Validated 436 reference testcase runs.`** (`24s`) | **PASS** |
| DB-backed Practice Suite (`test_state83_practice_expansion.py`, `test_practice_seed.py`, `test_practice_api.py`) | PostgreSQL cô lập (`127.0.0.1:55432`) | **`13 passed in 137.19s`** *(gồm 19 wrong-solution rejections, 36 starters, v1→v2 upgrade giữ `problem.id`, role `42501`, zero hidden/ref leak)* | **PASS** |
| Full Offline Backend Regression (`tests/`, cô lập `.env`) | Conda `dsa-rag` | **`920 passed, 92 skipped`** (`153.21s`, `0` failures) | **PASS** |
| Frontend `tsc` + Vitest + Vite Production Build | Node `v26.15.0` (`frontend/web`) | `tsc` exit `0`, Vitest **`12 files / 83 passed`**, `vite build` exit `0` (`9.68s`) | **PASS** |
| Live Browser Chrome E2E (`http://127.0.0.1:5173` → `127.0.0.1:8000`) | Playwright Chrome thật | `9/9` kiểm tra **PASS** (`login`, `18` bài, filter Easy=`8`, filter Graph=`3`, search `Dijkstra`, `two-sum v2`, `shortest-path-dijkstra v1`, `reverse-linked-list v1`, không rò rỉ hidden/ref, `0` page errors) | **PASS** |
| Live Judge0 Execution Matrix (Run / Submit / 5 Verdicts / Cross-Account) | Ubuntu VM `dsa-judge0-ubuntu22` | Bị block bởi container cũ trong VM (`dsa-judge0-local.service` exit 1) | **NOT RUN (BLOCKED)** |

---

## 8. Danh sách File Thay Đổi & Tạo Mới

- [`backend/app/practice/seed_data/golden.json`](../../../backend/app/practice/seed_data/golden.json) *(cập nhật 8 bài lên `v2` với đề bài chuẩn hóa + thêm 10 bài mới, 7 topic mới và `private_sha256` mới)*
- [`backend/app/practice/seed.py`](../../../backend/app/practice/seed.py) *(bổ sung nhánh `upgrade` an toàn khi `seed.version > active.version`, giữ nguyên `Problem.id` và phiên bản cũ)*
- [`tests/auth/test_practice_seed.py`](../../../tests/auth/test_practice_seed.py) *(cập nhật kiểm chứng 18 bài / 436 lượt và thêm test nâng cấp `v1 -> v2` bảo toàn `Problem.id`)*
- [`tests/practice/test_practice_api.py`](../../../tests/practice/test_practice_api.py) *(cập nhật assertion số lượng bài/độ khó/chủ đề theo ngân hàng 18 bài)*
- [`tests/practice/test_state83_practice_expansion.py`](../../../tests/practice/test_state83_practice_expansion.py) *(tạo mới — kiểm chứng manifest 18 bài và 19 lời giải sai trên 10 bài mới)*
- [`docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md`](STATE_8_3_PRACTICE_CONTENT_REPORT.md) *(báo cáo bàn giao State 8.3)*
- *(Ngoài Git, không commit)* `.venv/state633-golden-private/golden-private.json` *(cập nhật 10 bài mới, SHA-256 `ec526b4302b5f218df34978d9bad7ffb8a9a35a2081e1810140eaccd168491d7`)*.

---

## 9. Hạn chế & Các Mục Chưa Chạy (`NOT RUN`)

1. **Live Judge0 Acceptance (`NOT RUN / BLOCKED`):** Cần người vận hành dọn container cũ trên VM `dsa-judge0-ubuntu22` bằng `sudo` và chạy lại `start-local.ps1` để chạy nghiệm thu live Judge0 trước khi merge vào `main`.
2. **Phân phối bài Hard:** Đợt State 8.3 mở rộng lên 8 Easy và 10 Medium đúng theo danh sách phê duyệt; nhóm bài Hard để dành cho giai đoạn tiếp theo.
3. **Private Bundle Distribution:** Thành viên cần đồng bộ file `.venv/state633-golden-private/golden-private.json` mới (SHA-256 `ec526b4302b5f218df34978d9bad7ffb8a9a35a2081e1810140eaccd168491d7`) qua kênh nội bộ để chạy `seed --apply` trên máy khác (không commit file này vào Git).
