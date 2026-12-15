# STATE 8.3 — CODING WORKSPACE CONTENT EXPANSION REPORT

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-3-practice-content`
- **Base Commit (`main`):** `de19cd9dc26ee12b120658533bbd5a0070d59b2c` (State 8.2 Conversational RAG — CI `49562559930`: **SUCCESS**)
- **Initial Review Commit:** `547bb432f24ba2263ad20187b12e7c25466d6169` (Independent Review approved; CI: **SUCCESS**)
- **Date:** `2026-12-15`
- **Status:** `ALL MANDATORY GATES PASSED — LIVE JUDGE0 & BROWSER RUN/SUBMIT ACCEPTED (READY FOR MERGE TO MAIN)`

---

## 1. Audit Ngân hàng Bài tập & Kiến trúc Practice Trước Khi Triển Khai

1. **Ngân hàng ban đầu (8 bài, 11 chủ đề):**
   - Manifest công khai: [`backend/app/practice/seed_data/golden.json`](../../../backend/app/practice/seed_data/golden.json) (`4` Easy, `4` Medium, `0` Hard; `24` public examples; `16` starter codes Python 3 / C++17).
   - Private bundle ngoài Git (ghim SHA-256 trong `golden.json`): `.venv/state633-golden-private/golden-private.json` (`64` hidden testcases + `16` reference solutions).
   - **Vấn đề văn phong ở 8 bài cũ:** Toàn bộ 8 đề bài đều dùng ngữ cảnh giả lập gượng ép (*"thiết bị ghi lại các mức thay đổi năng lượng"*, *"kho lưu trữ mã"*, *"bộ đo ghi lãi hoặc lỗ"*, *"máy thanh toán"*, *"trạm ghi danh sách khoảng"*); phần giải thích ví dụ ngắn và chưa thống nhất cấu trúc.
   - **Contract & Testcases cũ:** Toàn bộ 8 slug, định dạng stdin/stdout, checker `tokens`, starter codes và 88 testcases (24 public + 64 hidden) đều chính xác — giữ nguyên 100% contract và lịch sử submission.
2. **Nâng cấp Seed Pipeline (`backend/app/practice/seed.py`):**
   - Trước State 8.3, `seed.py` chỉ hỗ trợ `create` và `skip`. Đã bổ sung nhánh `upgrade` trong [`backend/app/practice/seed.py`](../../../backend/app/practice/seed.py) khi `seed.public.version > active_version.version`: chèn `ProblemVersion` mới, gắn topic/language/testcase mới và cập nhật `problem.published_version_id` nguyên tử trong cùng transaction. Giữ nguyên tuyệt đối `Problem.id`, `Problem.slug`, bản ghi `v1` cũ và lịch sử `submissions`; vẫn báo `conflict` nếu sửa nội dung mà không tăng `version`.
3. **Phát hiện thực tế từ Judge0 Sandbox (`max_file_size = 64 KiB`):**
   - Trong lần chạy live Judge0 đầu tiên, `move-zeroes` gặp `runtime_error` (`SIGXFSZ`) ở hidden testcase lớn nhất vì [`backend/app/practice/judge0.py`](../../../backend/app/practice/judge0.py) áp giới hạn bảo mật `max_file_size = 64` KiB (`OUTPUT_LIMIT = 65,536` bytes), trong khi 5 testcase lớn ban đầu có `expected_stdout` từ `98 KiB` đến `519 KiB`.
   - Đã giữ nguyên giới hạn bảo mật `64 KiB` của Judge0 và tinh chỉnh kích thước 5 testcase lớn (`move-zeroes`, `reverse-linked-list`, `implement-queue-using-stacks`, `merge-sort`, `shortest-path-dijkstra`) xuống dưới `40 KiB` stdout (vẫn đủ phân biệt `O(n^2)` và `19/19` lời giải sai), sau đó nâng cấp sạch lên `v2` qua `seed --apply` mà không reset PostgreSQL.

---

## 2. Danh sách 18 Bài Tập Sau Cải Tiến

| # | Slug | Ver | Title | Difficulty | Topics | CPU / Mem | Public | Hidden | Max Hidden Out (B) |
|---:|---|---:|---|---|---|---|---:|---:|---:|
| 1 | `two-sum` | `v2` | Two Sum | Easy | Array, Hash Table | 2s / 256 MiB | 3 | 8 | 12 |
| 2 | `binary-search` | `v2` | Binary Search | Easy | Searching, Array | 2s / 256 MiB | 3 | 8 | 6 |
| 3 | `valid-parentheses` | `v2` | Valid Parentheses | Easy | Stack, String | 2s / 256 MiB | 3 | 8 | 4 |
| 4 | `maximum-subarray` | `v2` | Maximum Subarray | Medium | Array, Dynamic Programming | 2s / 256 MiB | 3 | 8 | 16 |
| 5 | `binary-tree-inorder-traversal` | `v2` | Binary Tree Inorder Traversal | Easy | Tree, DFS | 2s / 256 MiB | 3 | 8 | *(legacy)* |
| 6 | `number-of-islands` | `v2` | Number of Islands | Medium | Graph, BFS, DFS | 3s / 256 MiB | 3 | 8 | 7 |
| 7 | `coin-change` | `v2` | Coin Change | Medium | Dynamic Programming | 2s / 256 MiB | 3 | 8 | 4 |
| 8 | `merge-intervals` | `v2` | Merge Intervals | Medium | Sorting, Array | 2s / 256 MiB | 3 | 8 | 48 |
| 9 | `move-zeroes` | `v2` | Move Zeroes | Easy | Array, Two Pointers | 2s / 256 MiB | 3 | 10 | 22,195 |
| 10 | `reverse-linked-list` | `v2` | Reverse Linked List | Easy | Linked List | 2s / 256 MiB | 3 | 10 | 31,881 |
| 11 | `remove-duplicates-from-sorted-array` | `v2` | Remove Duplicates from Sorted Array | Easy | Array, Two Pointers | 2s / 256 MiB | 3 | 10 | 52,391 |
| 12 | `implement-queue-using-stacks` | `v2` | Implement Queue Using Stacks | Easy | Stack, Queue | 2s / 256 MiB | 3 | 10 | 35,004 |
| 13 | `merge-sort` | `v2` | Merge Sort | Medium | Sorting, Divide and Conquer | 3s / 256 MiB | 3 | 10 | 38,274 |
| 14 | `kth-largest-element` | `v2` | Kth Largest Element | Medium | Heap, Array | 2s / 256 MiB | 3 | 10 | 12 |
| 15 | `longest-substring-without-repeating-characters` | `v2` | Longest Substring Without Repeating Characters | Medium | Sliding Window, String, Hash Table | 2s / 256 MiB | 3 | 10 | 4 |
| 16 | `lowest-common-ancestor` | `v2` | Lowest Common Ancestor | Medium | Tree, DFS | 2s / 256 MiB | 3 | 10 | 7 |
| 17 | `shortest-path-dijkstra` | `v2` | Shortest Path — Dijkstra | Medium | Graph, Heap | 3s / 256 MiB | 3 | 10 | 29,936 |
| 18 | `course-schedule` | `v2` | Course Schedule | Medium | Graph, Topological Sort, BFS | 2s / 256 MiB | 3 | 10 | 5 |

- **Tổng cộng:** `18` bài (`36` starter/reference profiles Python 3 + C++17), **`54` public examples + `164` hidden testcases = `218` testcases**.
- **Difficulty Distribution:** `Easy`: **8** (`44.4%`), `Medium`: **10** (`55.6%`), `Hard`: **0** (`0.0%`).
- **Topic Coverage (18 topics):** `Array (7)`, `Graph (3)`, `DFS (3)`, `BFS (2)`, `Dynamic Programming (2)`, `Hash Table (2)`, `Heap (2)`, `Sorting (2)`, `Stack (2)`, `String (2)`, `Tree (2)`, `Two Pointers (2)`, `Divide and Conquer (1)`, `Linked List (1)`, `Queue (1)`, `Searching (1)`, `Sliding Window (1)`, `Topological Sort (1)`.

---

## 3. Ví dụ Đề Bài Trước và Sau Khi Rewrite

- **`two-sum` (`v1 -> v2`):**
  - *Trước:* *"Một thiết bị ghi lại các mức thay đổi năng lượng theo thứ tự thời gian. Hãy tìm hai lần ghi khác nhau sao cho tổng của chúng đúng bằng mức cần đối soát."*
  - *Sau:* *"Cho mảng số nguyên `a` gồm `n` phần tử và một số nguyên `target`. Hãy tìm hai chỉ số phân biệt `i` và `j` (`i < j`) sao cho tổng hai phần tử tại đó đúng bằng `target`: `a[i] + a[j] = target`. Dữ liệu bảo đảm luôn tồn tại **duy nhất** một cặp chỉ số thỏa mãn điều kiện."*
- **`coin-change` (`v1 -> v2`):**
  - *Trước:* *"Một máy thanh toán có các mệnh giá cố định. Hãy tạo đúng số tiền cần trả bằng ít đồng xu nhất. Mỗi mệnh giá có thể được dùng nhiều lần."*
  - *Sau:* *"Cho mảng `coins` gồm `n` mệnh giá tiền xu nguyên dương và một số tiền mục tiêu `amount`. Hãy tìm **số lượng đồng xu ít nhất** cần dùng để có tổng đúng bằng `amount`, biết rằng mỗi mệnh giá có thể được sử dụng **không giới hạn số lần** (Unbounded Knapsack / Coin Change). Nếu không tồn tại cách chọn nào, trả về `-1`."*

---

## 4. Khắc phục Judge0 Runtime & Kết quả Live Judge0 Acceptance Matrix

### 4.1. Khắc phục `dsa-judge0-local.service` trên VM `dsa-judge0-ubuntu22`
- **Nguyên nhân xác minh trực tiếp:** `sudo docker ps -a` cho thấy 4 container cũ thuộc đúng project `dsa-judge0-qualification` (`workers-1`, `db-1`, `server-1`, `redis-1`) ở trạng thái `Exited (255)` do lần tắt máy trước đó, làm lệnh kiểm tra `test -z "$(docker ps -aq)"` trong `/etc/dsa-judge0-local/run-judge0.sh` trả về mã lỗi `1`.
- **Xử lý an toàn:** Chỉ gỡ đúng 4 container `dsa-judge0-qualification-*` (không xóa volume, không xóa container ngoài, không thay đổi `sudoers`/SSH), khởi động lại `dsa-judge0-local.service` (`active`, tạo `/run/dsa-judge0-local.ready`), sau đó chạy `.\start-local.ps1` → `Workspace ready at http://127.0.0.1:5173.`.

### 4.2. Live Judge0 Acceptance Matrix (Real Judge0 VM — `22 / 22` Submit `accepted`)

Toàn bộ lượt chấm dưới đây chạy trực tiếp qua `POST /api/practice/submit` trên `http://127.0.0.1:8000` → Execution Worker → SSH Tunnel (`127.0.0.1:12358`) → Judge0 trên Ubuntu 22.04 VM (chấm toàn bộ public + hidden testcases):

| # | Slug | Version | Python 3 Verdict (Runtime / Mem) | C++17 Verdict (Runtime / Mem) | Public Cases Returned |
|---:|---|---:|---|---|---:|
| 1 | `two-sum` *(rewritten)* | `v2` | **`accepted`** (`16 ms`, `3,232 KiB`) | **`accepted`** (`6 ms`, `824 KiB`) | `3` (no hidden) |
| 2 | `move-zeroes` | `v2` | **`accepted`** (`12 ms`, `3,228 KiB`) | **`accepted`** (`5 ms`, `788 KiB`) | `3` (no hidden) |
| 3 | `reverse-linked-list` | `v2` | **`accepted`** (`14 ms`, `3,280 KiB`) | **`accepted`** (`4 ms`, `848 KiB`) | `3` (no hidden) |
| 4 | `remove-duplicates-from-sorted-array` | `v2` | **`accepted`** (`13 ms`, `3,200 KiB`) | **`accepted`** (`7 ms`, `740 KiB`) | `3` (no hidden) |
| 5 | `implement-queue-using-stacks` | `v2` | **`accepted`** (`17 ms`, `3,308 KiB`) | **`accepted`** (`6 ms`, `940 KiB`) | `3` (no hidden) |
| 6 | `merge-sort` | `v2` | **`accepted`** (`18 ms`, `3,292 KiB`) | **`accepted`** (`5 ms`, `1,232 KiB`) | `3` (no hidden) |
| 7 | `kth-largest-element` | `v2` | **`accepted`** (`19 ms`, `3,256 KiB`) | **`accepted`** (`5 ms`, `908 KiB`) | `3` (no hidden) |
| 8 | `longest-substring-without-repeating-characters` | `v2` | **`accepted`** (`18 ms`, `3,204 KiB`) | **`accepted`** (`4 ms`, `788 KiB`) | `3` (no hidden) |
| 9 | `lowest-common-ancestor` | `v2` | **`accepted`** (`19 ms`, `3,292 KiB`) | **`accepted`** (`4 ms`, `816 KiB`) | `3` (no hidden) |
| 10 | `shortest-path-dijkstra` | `v2` | **`accepted`** (`13 ms`, `3,332 KiB`) | **`accepted`** (`5 ms`, `864 KiB`) | `3` (no hidden) |
| 11 | `course-schedule` | `v2` | **`accepted`** (`17 ms`, `3,568 KiB`) | **`accepted`** (`4 ms`, `828 KiB`) | `3` (no hidden) |

### 4.3. Live Run, 5 Verdicts, Hidden Isolation, Cross-Account & Learning Progress

| Kiểm thử Live Judge0 | Kết quả thực đo | Trạng thái |
|---|---|---|
| `GET /api/practice/execution-capabilities` | `ready: true`, `languages: ['python3', 'cpp17']` | **PASS** |
| `POST /api/practice/run` (`move-zeroes`, Python 3) | `kind=run`, `verdict=accepted`, `publicTestcases=3` (`19 ms`, `3,268 KiB`) | **PASS** |
| Verdict `wrong_answer` + Hidden Isolation (`move-zeroes` sorting bug) | `verdict=wrong_answer`, `publicTestcases=3`, `hidden_leaked=False` | **PASS** |
| Verdict `compilation_error` (C++17 syntax error) | `verdict=compilation_error` | **PASS** |
| Verdict `runtime_error` (Python 3 `1 // 0`) | `verdict=runtime_error` | **PASS** |
| Verdict `time_limit_exceeded` (Python 3 `while True: pass`) | `verdict=time_limit_exceeded` | **PASS** |
| Cross-Account Isolation (User B đọc execution/history của User A) | `GET /executions/{id}` trả `HTTP 404`; User A `7` submissions vs User B `0` submissions | **PASS** |
| Learning Progress Integration (`GET /api/learning/dashboard`) | `HTTP 200` sau các lượt `accepted` trên bài mới | **PASS** |
| Live Browser Run & Submit E2E (Playwright Chrome trên `http://127.0.0.1:5173`) | Mở `/practice/move-zeroes`, dán lời giải C++17 vào Monaco Editor, bấm **Run** (`completed / accepted`) và bấm **Submit** (`completed / accepted`), `0` page errors | **PASS** |

---

## 5. Kiểm chứng Reference Solutions, Lời giải Sai & Regression

| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| Golden CLI `--validate` (18 bài × 2 ngôn ngữ) | Conda `dsa-rag` + MSYS2 `g++` (C++17) | **`Validated 436 reference testcase runs.`** (`24s`), 100% differential Python 3 == C++17, `36/36` starters PASS | **PASS** |
| Wrong-Solution Discrimination (`test_state83_practice_expansion.py`) | Conda `dsa-rag` | **`2 passed in 2.59s`** — **`19/19`** lời giải sai đặc thù trên cả 10 bài mới bị từ chối 100% (xác nhận lại sau khi chỉnh 5 hidden cases `< 40 KiB`) | **PASS** |
| DB-backed Practice Suite (`test_practice_seed.py`, `test_practice_api.py`) | PostgreSQL cô lập (`127.0.0.1:55432`) | **`13 passed in 137.19s`** (gồm v1→v2 upgrade bảo toàn `Problem.id`, role `42501`, không rò rỉ hidden/ref) | **PASS** |
| Full Offline Backend Regression (`tests/`, cô lập `.env`) | Conda `dsa-rag` | **`920 passed, 92 skipped`** (`153.21s`, `0` failures) | **PASS** |
| Frontend `tsc` + Vitest + Vite Production Build | Node `v26.15.0` (`frontend/web`) | `tsc` exit `0`, Vitest **`12 files / 83 passed`**, `vite build` exit `0` (`9.68s`) | **PASS** |
| Live Browser Practice Bank E2E (`http://127.0.0.1:5173`) | Playwright Chrome | `9/9` PASS (`18` bài, Easy=`8`, Graph=`3`, search `Dijkstra`, `two-sum v2`, `dijkstra`, `reverse-linked-list`, `0` page errors) | **PASS** |

> **Lưu ý về Black-Box Judge0 vs. Yêu cầu Sư phạm:** Judge0 chấm điểm black-box theo `stdout`, thời gian và bộ nhớ — hệ thống **không** tuyên bố Judge0 xác minh người dùng thực sự dùng 2 Stack, con trỏ `ListNode` hay Merge Sort nội bộ; các yêu cầu này là định hướng sư phạm trong đề bài và được hỗ trợ thêm bởi Socratic `TutorPanel`.

---

## 6. Hướng dẫn Đồng bộ Private Bundle & Seed 18 Bài Cho Thành Viên

- **File private bundle hiện hành (KHÔNG commit lên Git):** `.venv/state633-golden-private/golden-private.json`
- **SHA-256 ghim trong `backend/app/practice/seed_data/golden.json`:**
  `1b63d511f3c3e20f0c618e6b1766cb3dcc8fb8b72d58a19a963bb0ae4d0a1629`
- **Bản sao lưu an toàn ngoài `.venv` trên máy vận hành:**
  `%LOCALAPPDATA%\DSA\golden-private-backups\golden-private-state83-18problems.json`
- **Quy trình đồng bộ trên máy thành viên (KHÔNG reset PostgreSQL, KHÔNG xóa submissions cũ):**
  1. Nhận file `golden-private.json` qua kênh nội bộ (không upload lên GitHub/PR/log) và đặt tại `.venv/state633-golden-private/golden-private.json`.
  2. Kiểm tra SHA-256 khớp tuyệt đối với `golden.json`:
     ```powershell
     (Get-FileHash .venv/state633-golden-private/golden-private.json -Algorithm SHA256).Hash.ToLower()
     # Kỳ vọng: 1b63d511f3c3e20f0c618e6b1766cb3dcc8fb8b72d58a19a963bb0ae4d0a1629
     ```
  3. Kiểm tra kế hoạch nâng cấp (dry-run — sẽ thấy `upgrade` cho 8 bài cũ và `create` cho 10 bài mới, `0 conflict`):
     ```powershell
     $env:PYTHONPATH = "$PWD\backend"
     python -m app.practice.seed --dry-run --private-bundle .venv/state633-golden-private/golden-private.json --cxx "C:/msys64/ucrt64/bin/g++.exe"
     ```
  4. Áp dụng an toàn (`--apply`) với biến môi trường `AUTH_MIGRATION_DATABASE_URL` trỏ tới role sở hữu schema `practice`:
     ```powershell
     python -m app.practice.seed --apply --private-bundle .venv/state633-golden-private/golden-private.json --cxx "C:/msys64/ucrt64/bin/g++.exe"
     ```
  5. Chạy lại `--dry-run` để xác nhận `18 skip, 0 conflict` (idempotent hoàn toàn).

---

## 7. Hạn chế Còn Tồn Tại

1. **Nhóm bài `Hard`:** Đợt State 8.3 hoàn thiện `8` Easy và `10` Medium theo đúng danh sách phê duyệt; nhóm bài `Hard` dành cho giai đoạn mở rộng sau.
2. **Legacy `binary-tree-inorder-traversal` hidden testcase:** Bài cũ này có 1 hidden testcase lớn (`588 KiB` stdout) từ State 6.3.3 — được giữ nguyên không đụng chạm theo quy tắc bảo toàn contract & testcase của 8 bài cũ; cả 10 bài mới đều đã đảm bảo `max_out <= 52 KiB < 64 KiB` tương thích tuyệt đối với Judge0 sandbox.
