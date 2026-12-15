# STATE 8.3 — CODING WORKSPACE CONTENT EXPANSION & SANDBOX OUTPUT LIMIT REPORT

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `main` (merged from `feat/state-8-3-practice-content`)
- **Base Commit (`main` trước State 8.3):** `de19cd9dc26ee12b120658533bbd5a0070d59b2c` (State 8.2 Conversational RAG — CI `49562559930`: **SUCCESS**)
- **Date:** `2026-12-15`
- **Status:** `ALL MANDATORY GATES PASSED — 36/36 LIVE JUDGE0 SUBMISSIONS (18 PROBLEMS x PYTHON3/C++17) ACCEPTED`

---

## 1. Audit Ngân hàng Bài tập & Tối ưu Giới hạn Output Sandbox (64 KiB → 2 MiB)

1. **Ngân hàng ban đầu (8 bài, 11 chủ đề) & Chuẩn hóa (`v1 -> v2`):**
   - Toàn bộ 8 bài cũ trong [`backend/app/practice/seed_data/golden.json`](../../../backend/app/practice/seed_data/golden.json) đã được chuẩn hóa lại đề bài tiếng Việt trực tiếp, rõ ràng (bỏ câu chuyện giả lập gượng ép), giữ nguyên 100% slug, `Problem.id`, input/output contract, checker `tokens`, starter codes và 88 testcases gốc (gồm cả hidden testcase `588 KiB` của `binary-tree-inorder-traversal`).
   - Bổ sung nhánh `upgrade` trong [`backend/app/practice/seed.py`](../../../backend/app/practice/seed.py) khi `seed.public.version > active_version.version` để phát hành phiên bản mới nguyên tử trong transaction mà không reset PostgreSQL hay làm mất lịch sử `submissions`.
2. **Audit & Đồng bộ Giới hạn Output (Không thu nhỏ testcase, giữ nguyên bảo mật):**
   - Trước tối ưu, `judge0.py` đặt `max_file_size = 64` KiB, `OUTPUT_LIMIT = 64 KiB` và `RESPONSE_LIMIT = 128 KiB`, trong khi `qualification.compose.yaml` đặt `MAX_MAX_FILE_SIZE = 1024` KiB. Mức 64 KiB quá nhỏ đối với các testcase kiểm tra độ phức tạp `O(n)` / `O(n log n)` (`binary-tree-inorder-traversal` 588 KiB, `reverse-linked-list` 519 KiB, `move-zeroes` 333 KiB, `merge-sort` 311 KiB, `shortest-path-dijkstra` 117 KiB, `implement-queue-using-stacks` 98 KiB).
   - **Kiến trúc giới hạn đồng bộ mới (tách bạch chấm bài nội bộ vs. hiển thị người dùng):**
     - **Judge0 VM (`scripts/state65/guest/qualification.compose.yaml` & `/etc/dsa-judge0-local/qualification.compose.yaml`):** nâng `MAX_MAX_FILE_SIZE` từ `"1024"` lên **`"2048"`** (2 MiB). Giữ nguyên tuyệt đối `MAX_CPU_TIME_LIMIT="5"`, `MAX_WALL_TIME_LIMIT="15"`, `MAX_MEMORY_LIMIT="262144"`, `MAX_MAX_PROCESSES_AND_OR_THREADS="60"`, `ALLOW_ENABLE_NETWORK="false"`, `ENABLE_NETWORK="false"`.
     - **Backend Judge0 Adapter ([`backend/app/practice/judge0.py`](../../../backend/app/practice/judge0.py)):** nâng `MAX_FILE_SIZE_KIB = 2048`, `OUTPUT_LIMIT = 2 * 1024 * 1024` (2 MiB decoded stdout cho chấm bài nội bộ) và `RESPONSE_LIMIT = 3 * 1024 * 1024` (3 MiB để chứa đủ base64 của 2 MiB `~2.67 MiB` + JSON metadata mà không bị cắt trước khi chấm).
     - **Public Display Cap ([`backend/app/practice/judging.py`](../../../backend/app/practice/judging.py)):** tách riêng `PUBLIC_OUTPUT_DISPLAY_LIMIT = 64 * 1024` (64 KiB, khớp `CHECK (octet_length(output_summary) <= 65536)` trong PostgreSQL) cho `public_output()`. Output lớn của public testcase bị cắt an toàn ở 64 KiB trước khi lưu DB/trả Frontend; hidden testcase **không bao giờ** đi qua `public_output()` hay trả về Frontend.
   - **Khôi phục đầy đủ 5 hidden testcases quy mô lớn (`v3`):** Khôi phục nguyên vẹn 5 hidden testcases quy mô lớn ban đầu (`move-zeroes` `n=50 000`, `reverse-linked-list` `n=50 000`, `implement-queue-using-stacks` `37 501` ops, `merge-sort` `n=30 000`, `shortest-path-dijkstra` `n=15 000, m=45 000`) và giữ nguyên `binary-tree-inorder-traversal` `588 KiB`.
   - **Audit toàn bộ 218 testcases:** `TOTAL_CASES = 218`, `GLOBAL_MAX_OUT_BYTES = 588,890 B` (`<< 2,097,152 B` giới hạn 2 MiB), toàn bộ 54 public examples có `max_out <= 16 B << 64 KiB`.

---

## 2. Danh sách 18 Bài Tập & Live Judge0 Acceptance Matrix (`36 / 36` Accepted)

Toàn bộ `36 / 36` lượt chấm dưới đây chạy trực tiếp qua `POST /api/practice/submit` trên `http://127.0.0.1:8000` → Execution Worker → SSH Tunnel (`127.0.0.1:12358`) → Judge0 trên Ubuntu 22.04 VM (`MAX_MAX_FILE_SIZE=2048`), chấm đầy đủ tất cả public + hidden testcases (`436` lượt thực thi sandbox):

| # | Slug | Ver | Difficulty | Topics | Pub / Hid | Max Hid Out (B) | Python 3 (Judge0) | C++17 (Judge0) |
|---:|---|---:|---|---|---:|---:|---|---|
| 1 | `two-sum` | `v2` | Easy | Array, Hash Table | 3 / 8 | 12 | **`accepted`** (`125 ms`, `8,200 KiB`) | **`accepted`** (`7 ms`, `34,396 KiB`) |
| 2 | `binary-search` | `v2` | Easy | Searching, Array | 3 / 8 | 6 | **`accepted`** (`16 ms`, `3,268 KiB`) | **`accepted`** (`5 ms`, `1,224 KiB`) |
| 3 | `valid-parentheses` | `v2` | Easy | Stack, String | 3 / 8 | 4 | **`accepted`** (`13 ms`, `3,208 KiB`) | **`accepted`** (`5 ms`, `792 KiB`) |
| 4 | `maximum-subarray` | `v2` | Medium | Array, Dynamic Programming | 3 / 8 | 16 | **`accepted`** (`12 ms`, `3,188 KiB`) | **`accepted`** (`4 ms`, `804 KiB`) |
| 5 | `binary-tree-inorder-traversal` | `v2` | Easy | Tree, DFS | 3 / 8 | **588,890** | **`accepted`** (`15 ms`, `3,260 KiB`) | **`accepted`** (`5 ms`, `840 KiB`) |
| 6 | `number-of-islands` | `v2` | Medium | Graph, BFS, DFS | 3 / 8 | 7 | **`accepted`** (`14 ms`, `3,300 KiB`) | **`accepted`** (`4 ms`, `980 KiB`) |
| 7 | `coin-change` | `v2` | Medium | Dynamic Programming | 3 / 8 | 4 | **`accepted`** (`30 ms`, `3,184 KiB`) | **`accepted`** (`4 ms`, `804 KiB`) |
| 8 | `merge-intervals` | `v2` | Medium | Sorting, Array | 3 / 8 | 48 | **`accepted`** (`17 ms`, `3,168 KiB`) | **`accepted`** (`5 ms`, `876 KiB`) |
| 9 | `move-zeroes` | `v3` | Easy | Array, Two Pointers | 3 / 10 | **333,346** | **`accepted`** (`15 ms`, `3,248 KiB`) | **`accepted`** (`4 ms`, `808 KiB`) |
| 10 | `reverse-linked-list` | `v3` | Easy | Linked List | 3 / 10 | **519,495** | **`accepted`** (`15 ms`, `3,300 KiB`) | **`accepted`** (`5 ms`, `800 KiB`) |
| 11 | `remove-duplicates-from-sorted-array` | `v3` | Easy | Array, Two Pointers | 3 / 10 | 52,402 | **`accepted`** (`19 ms`, `3,216 KiB`) | **`accepted`** (`4 ms`, `792 KiB`) |
| 12 | `implement-queue-using-stacks` | `v3` | Easy | Stack, Queue | 3 / 10 | **97,930** | **`accepted`** (`14 ms`, `3,316 KiB`) | **`accepted`** (`4 ms`, `828 KiB`) |
| 13 | `merge-sort` | `v3` | Medium | Sorting, Divide and Conquer | 3 / 10 | **311,681** | **`accepted`** (`17 ms`, `3,300 KiB`) | **`accepted`** (`4 ms`, `800 KiB`) |
| 14 | `kth-largest-element` | `v3` | Medium | Heap, Array | 3 / 10 | 12 | **`accepted`** (`22 ms`, `3,292 KiB`) | **`accepted`** (`5 ms`, `820 KiB`) |
| 15 | `longest-substring-without-repeating-characters` | `v3` | Medium | Sliding Window, String, Hash Table | 3 / 10 | 4 | **`accepted`** (`20 ms`, `3,188 KiB`) | **`accepted`** (`5 ms`, `784 KiB`) |
| 16 | `lowest-common-ancestor` | `v3` | Medium | Tree, DFS | 3 / 10 | 7 | **`accepted`** (`15 ms`, `3,304 KiB`) | **`accepted`** (`5 ms`, `868 KiB`) |
| 17 | `shortest-path-dijkstra` | `v3` | Medium | Graph, Heap | 3 / 10 | **117,377** | **`accepted`** (`18 ms`, `3,324 KiB`) | **`accepted`** (`4 ms`, `848 KiB`) |
| 18 | `course-schedule` | `v3` | Medium | Graph, Topological Sort, BFS | 3 / 10 | 5 | **`accepted`** (`20 ms`, `3,556 KiB`) | **`accepted`** (`5 ms`, `824 KiB`) |

- **Difficulty Distribution:** `Easy`: **8** (`44.4%`), `Medium`: **10** (`55.6%`), `Hard`: **0** (`0.0%`).
- **Topic Coverage (18 topics):** `Array (7)`, `Graph (3)`, `DFS (3)`, `BFS (2)`, `Dynamic Programming (2)`, `Hash Table (2)`, `Heap (2)`, `Sorting (2)`, `Stack (2)`, `String (2)`, `Tree (2)`, `Two Pointers (2)`, `Divide and Conquer (1)`, `Linked List (1)`, `Queue (1)`, `Searching (1)`, `Sliding Window (1)`, `Topological Sort (1)`.

---

## 3. Kiểm thử Giới hạn Output, 5 Verdicts, Isolation & Live Browser E2E

| Hạng mục Kiểm thử | Kết quả thực đo | Trạng thái |
|---|---|---|
| **Output hợp lệ > 64 KiB (< 2 MiB)** | 6 bài (`588 KiB`, `519 KiB`, `333 KiB`, `311 KiB`, `117 KiB`, `98 KiB`) đều **`accepted`** trên cả Python 3 & C++17 | **PASS** |
| **Public Display Cap (`200 KiB` stdout trên Run)** | `verdict=wrong_answer`, `publicTestcases[0].stdout` cắt chính xác ở **`65,536 bytes` (`<= 64 KiB`)**, không trả 200 KiB về Frontend | **PASS** |
| **Chương trình in output vô hạn (`while True: print("A"*10000)`)** | Judge0 `max_file_size=2048` KiB ngắt tức thì trong **`16 ms`** (`verdict=runtime_error`), không treo worker/VM | **PASS** |
| **Đủ 5 Judge0 Verdicts** | `accepted`, `wrong_answer` (`hidden_leaked=False`), `compilation_error`, `runtime_error`, `time_limit_exceeded` | **PASS** |
| **Cross-Account Isolation & Learning Progress** | User B đọc execution của User A trả `HTTP 404` & `0` submissions; `GET /api/learning/dashboard` `HTTP 200` | **PASS** |
| **Live Browser Run & Submit E2E** (Playwright Chrome trên `http://127.0.0.1:5173`) | Mở `/practice/move-zeroes`, dán C++17 vào Monaco Editor → **Run** (`completed / accepted`) → **Submit** (`completed / accepted`), `0` page errors | **PASS** |
| **Wrong-Solution & Output-Limit Unit Tests** ([`test_state83_practice_expansion.py`](../../../tests/practice/test_state83_practice_expansion.py)) | `18` bài + **`19/19`** lời giải sai bị từ chối + đồng bộ `2 MiB / 3 MiB / 64 KiB` | **PASS** |
| **DB-backed Practice Suite & Full Offline Backend Regression** | DB-backed **`13/13` PASS** (`137.19s`); Offline Regression **`921 passed, 92 skipped`** (`0` failures) | **PASS** |
| **Frontend `tsc` + Vitest + Vite Build** | `tsc` exit `0`, Vitest **`12 files / 83 passed`**, `vite build` exit `0` (`9.68s`) | **PASS** |

> **Lưu ý Black-Box Judge0:** Judge0 kiểm tra hành vi vào/ra, CPU và bộ nhớ. Các yêu cầu sư phạm như cài 2 Stack, con trỏ `ListNode`, Merge Sort hay Two Pointers được giữ trong mô tả đề bài và hỗ trợ bởi Socratic `TutorPanel`; hidden testcases quy mô lớn (`n = 30 000..50 000`) giúp loại lời giải `O(n^2)` kém hiệu quả.

---

## 4. Hướng dẫn Đồng bộ Private Bundle & Seed 18 Bài Cho Thành Viên

- **File private bundle hiện hành (KHÔNG commit lên Git):** `.venv/state633-golden-private/golden-private.json`
- **SHA-256 ghim trong `backend/app/practice/seed_data/golden.json`:**
  `ec526b4302b5f218df34978d9bad7ffb8a9a35a2081e1810140eaccd168491d7`
- **Bản sao lưu an toàn ngoài `.venv`:**
  `%LOCALAPPDATA%\DSA\golden-private-backups\golden-private-state83-18problems.json`
- **Quy trình đồng bộ trên máy thành viên (KHÔNG reset PostgreSQL, KHÔNG xóa submissions cũ):**
  1. Đặt file `golden-private.json` nhận qua kênh nội bộ tại `.venv/state633-golden-private/golden-private.json`.
  2. Xác minh SHA-256:
     ```powershell
     (Get-FileHash .venv/state633-golden-private/golden-private.json -Algorithm SHA256).Hash.ToLower()
     # Kỳ vọng: ec526b4302b5f218df34978d9bad7ffb8a9a35a2081e1810140eaccd168491d7
     ```
  3. Chạy `--dry-run` rồi `--apply` với `AUTH_MIGRATION_DATABASE_URL` của role sở hữu schema `practice`:
     ```powershell
     $env:PYTHONPATH = "$PWD\backend"
     python -m app.practice.seed --dry-run --private-bundle .venv/state633-golden-private/golden-private.json --cxx "C:/msys64/ucrt64/bin/g++.exe"
     python -m app.practice.seed --apply --private-bundle .venv/state633-golden-private/golden-private.json --cxx "C:/msys64/ucrt64/bin/g++.exe"
     ```
  4. Chạy lại `--dry-run` để xác nhận `18 skip, 0 conflict`.
  5. Cập nhật `MAX_MAX_FILE_SIZE: "2048"` trong `/etc/dsa-judge0-local/qualification.compose.yaml` trên VM Judge0 (khớp [`scripts/state65/guest/qualification.compose.yaml`](../../../scripts/state65/guest/qualification.compose.yaml)) và khởi động lại `dsa-judge0-local.service`.
