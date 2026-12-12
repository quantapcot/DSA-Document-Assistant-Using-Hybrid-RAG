# State 7 — Remaining Human Review Package (8 Pending Concepts + 5 Negative Controls)

- **Date:** 2026-12-13 (UTC+7)
- **Ground Truth Target:** `evaluation/state7/ground_truth/` (`state7_v2`, derived from immutable State 4 closure `b37e13c59c69d6f42ff48d34e6b389fdbde4060e`)
- **Corpus Audited:** `D:\DSA-Human-Validation\chunks.jsonl` (`6,366` frozen Recursive 512/100 chunks across `54` source documents)
- **Preserved Retrieval Judgments:** All `2,219` retrieval judgment pairs remain adjudicated (`0` PENDING, untouched).
- **Governance Rule:** **NO item below has been self-adjudicated or approved.** Every item requires explicit Project Owner / human reviewer sign-off before updating official State 7 Ground Truth. Keyword absence alone is NEVER treated as sufficient proof of `absent` — contextual parent-topic coverage is provided for manual spot-check.

---

## PART A — 8 Remaining Pending Concept Judgments

### 1. `REF-EX-57` — Branch and Bound
- **Original Concept:** Branch and Bound (*Nhánh cận*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `branch and bound`, `nhánh cận`, `nhánh và cận`, `cắt tỉa nhánh`).
- **Contextual Evidence & Corpus Coverage:** `9` contextual chunks across `5` docs (`002_train_file_Vie.pdf`, `006_train_file_Eng.pdf`, `006_train_file_Vie.pdf`, `016_train_file_Vie.pdf`, etc.) cover Backtracking (*quay lui*) and general search bounds, without presenting Branch and Bound as a named optimization paradigm.
- **Proposed Classification:** `absent` *(pending human spot-check of `002_train_file_Vie.pdf` / `006_train_file_Vie.pdf` backtracking sections)*.
- **Reasoning:** No direct definition, bounding function formulation, or named reference found in `6,366` chunks; contextual hits are standard backtracking.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 2. `REF-MC-02` — Shell Sort
- **Original Concept:** Shell Sort (*Sắp xếp Shell*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `shell sort`, `shellsort`, `sắp xếp shell`).
- **Contextual Evidence & Corpus Coverage:** `23` contextual chunks across `7` docs (`001_train_file_Eng.pdf`, `003_train_file_Eng.pdf`, `005_train_file_Eng.pdf`, `008_train_file_Eng.pdf`, etc.) cover Insertion Sort (*sắp xếp chèn*) and elementary sorts, without gap-sequence Shell Sort.
- **Proposed Classification:** `absent` *(pending human spot-check of sorting chapters)*.
- **Reasoning:** Elementary sorting chapters cover Insertion/Selection/Bubble/Merge/Quick/Heap Sort but omit Shell Sort.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 3. `REF-MC-03` — Bucket Sort
- **Original Concept:** Bucket Sort (*Sắp xếp theo thùng / xô*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `bucket sort`, `sắp xếp theo thùng`, `sắp xếp xô`, `phân thùng`).
- **Contextual Evidence & Corpus Coverage:** `11` contextual chunks across `4` docs (`001_train_file_Eng.pdf`, `005_train_file_Eng.pdf`, `013_train_file_Eng.pdf`, `016_train_file_Eng.pdf`) cover Counting Sort and Radix Sort (non-comparison linear-time sorts), without Bucket Sort.
- **Proposed Classification:** `absent` *(pending human spot-check of linear-time sorting sections in `001`/`005`/`013`/`016_train_file_Eng.pdf`)*.
- **Reasoning:** Non-comparison sorting coverage is limited to Counting Sort and Radix Sort.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 4. `REF-MC-10` — Huffman Coding
- **Original Concept:** Huffman Coding (*Mã hóa Huffman*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `huffman`).
- **Contextual Evidence & Corpus Coverage:** `7` contextual chunks across `6` docs (`001_train_file_Eng.pdf`, `002_train_file_Vie.pdf`, `003_train_file_Vie.pdf`, `004_train_file_Vie.pdf`, etc.) discuss Greedy (*tham lam*) paradigms generally, with zero prefix-code tree or Huffman compression coverage.
- **Proposed Classification:** `absent` *(pending human spot-check of Greedy chapters)*.
- **Reasoning:** Neither Huffman's algorithm nor optimal prefix-free coding trees appear in the corpus.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 5. `REF-MC-12` — Rabin-Karp
- **Original Concept:** Rabin-Karp String Matching
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `rabin-karp`, `rabin karp`).
- **Contextual Evidence & Corpus Coverage:** `5` contextual chunks in `014_train_file_Vie.pdf` cover string matching / KMP, without Rabin-Karp or rolling-hash pattern matching.
- **Proposed Classification:** `absent` *(pending human spot-check of `014_train_file_Vie.pdf`)*.
- **Reasoning:** String-matching coverage in `014_train_file_Vie.pdf` focuses on KMP rather than Rabin-Karp.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 6. `REF-MC-14` — Eulerian Path / Circuit
- **Original Concept:** Eulerian Path / Circuit (*Đường đi / Chu trình Euler*)
- **Source Document / Page / Chunk ID (Direct Keyword Hits):**
  - `021_train_file_Vie.pdf`, **p.93**, chunk `e5473b6ab2c8f3b052714635`:
    > *"Chương 8. Đồ thị (Graph) 8.1. Sơ lược về lịch sử hình thành của đồ thị - Năm 1736: Leonhard Euler, nhà toán học người Thụy Sĩ, được coi là cha đẻ của lý thuyết đồ thị. Trong bài toán Cầu Königsberg, Euler đã..."*
  - `001_train_file_Vie.pdf`, **p.2 & p.12**, chunks `f0c1ce31618e74f72c17f639`, `893c95870b67509b71cee745`, `b3f13bcd2e92707ff6d444b5`, `d170ae716c334e90e173fd93`: **Disambiguation note** — these 9 chunks refer exclusively to **Euler's totient function $\Phi(n)$** (number theory), NOT Eulerian Path/Circuit!
- **Corpus Coverage:** `1` historical-mention chunk (`021_train_file_Vie.pdf` p.93); `0` chunks explaining degree parity conditions or Hierholzer's/Fleury's algorithm.
- **Proposed Classification:** `mentioned_only` *(historical Königsberg Bridge mention only; or `absent` if reviewer excludes pure historical anecdotes)*.
- **Reasoning:** `001_train_file_Vie.pdf` is a false-positive homonym (totient $\Phi(n)$). `021_train_file_Vie.pdf` p.93 mentions Euler & Königsberg Bridge in 1 historical paragraph without algorithmic treatment.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 7. `REF-MC-16` — B+ Tree
- **Original Concept:** B+ Tree (*Cây B+*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `b+ tree`, `cây b+`, `b-plus`).
- **Contextual Evidence & Corpus Coverage:** `73` contextual chunks across `10` docs (`001_train_file_Eng.docx`, `003_train_file_Vie.pdf`, `004_train_file_Vie.pdf`, `006_train_file_Vie.pdf`, etc.) cover standard **B-Tree** and 2-3 Trees, without B+ Tree leaf-linked structure or key-duplication semantics.
- **Proposed Classification:** `absent` *(pending human spot-check of B-Tree sections in `003`/`004`/`006_train_file_Vie.pdf`)*.
- **Reasoning:** Corpus covers B-Trees extensively (`73` chunks) but does not distinguish or define B+ Trees.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

### 8. `REF-MC-17` — Kruskal
- **Original Concept:** Kruskal's Minimum Spanning Tree Algorithm (*Thuật toán Kruskal*)
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `kruskal`).
- **Contextual Evidence & Corpus Coverage:** `12` contextual chunks across `3` docs (`002_train_file_Vie.pdf`, `006_train_file_Vie.pdf` p.49–53, `011_train_file_Eng.pdf`) cover Minimum Spanning Tree via **Prim's algorithm** (`REF-EX-61`, already approved `supported`), without Kruskal's edge-sorting + Disjoint Set Union algorithm.
- **Proposed Classification:** `absent` *(pending human spot-check of `006_train_file_Vie.pdf` p.49–53 & `011_train_file_Eng.pdf` MST sections — decision also governs `NEG-HO10` below)*.
- **Reasoning:** MST chapter teaches Prim's algorithm without Kruskal.
- **Human Verdict:** `[ ] supported` · `[ ] mentioned_only` · `[ ] absent` · Reviewer Notes: _______________________

---

## PART B — 5 Negative Control Adjudications (`robustness_v3.jsonl`)

### 1. `ROB_UNANS_01` — Van Emde Boas Tree (**CRITICAL RE-ADJUDICATION**)
- **Original Query:** *"How does a Van Emde Boas tree achieve O(log log u) predecessor queries using cluster and summary subtrees?"*
- **Source Documents / Pages / Chunk IDs (8 Direct Chunks Found!):**
  - `004_train_file_Vie.pdf`, **p.100** (`01d086b3ebed833b76691f08`, `4ef41195578e45e3a8abb65d`): *"với hệ thống móc nối bộ phận xác lập bởi cây vEB (cây Van Emde Boas) độ phức tạp của giải thuật giảm xuống còn O(nlog(logn))."*
  - `004_train_file_Vie.pdf`, **p.116** (`f5ab6711973ebcf4c4116b2f`, `3bb2b5fee1e240c3ef5f0b1e`, `7cdeb9c07b3b10d853c4ee91`, `9e7ad89259646d808d533604`, `b4612d439689e6a5d36eae0d`, `59517c2dac4c96b2c18d54b3`):
    > *"Cây Van Emde Boas (vEB Tree) do Van Emde Boas đề xuất năm 1977 là một loại cấu trúc dữ liệu dùng để lưu trữ các số nguyên trong phạm vi [0, m = 2^k)... đảm bảo mọi phép xử lý với độ phức tạp O(log(log m))... getmin(), getmax(), find(x), findnext(x), findprevius(x)... Xét cây vEB-k quản lý 2^{k/2} cây vEB-k/2, Cây vEB-k/2 bổ trợ, Giá trị min và max... high(x), low(x)."*
  - `004_train_file_Vie.pdf`, **p.117** (`31fc632de3a5e1b2449caadc`, `985f7a4c1b4e2dbed130d5c1`): C++ `class vEBTraverser` implementation.
  - `006_train_file_Vie.pdf`, **p.127–128** (`1c6976681dec59f8f046e738`, `535f320515905f4781fc8814`): Compares `O(w)` integer trie against Van Emde Boas tree.
- **Proposed Classification:** **`RE_ADJUDICATE_ANSWERABLE` (Remove from unanswerable negative controls!)**
- **Reasoning:** `004_train_file_Vie.pdf` p.116–117 substantively defines vEB trees, `O(log log m)` complexity, `findprevius(x)`/`findnext(x)`, `2^{k/2}` cluster subtrees, auxiliary summary `vEB-k/2`, `min`/`max`, and `high(x)`/`low(x)`. Keeping `ROB_UNANS_01` as an unanswerable negative control would penalize a faithful RAG system for answering from real corpus evidence.
- **Human Verdict:** `[ ] RE_ADJUDICATE_ANSWERABLE (remove from negative controls)` · `[ ] KEEP_UNANSWERABLE` · Reviewer Notes: _______________________

### 2. `ROB_UNANS_02` — Link-Cut Tree
- **Original Query:** *"Cấu trúc dữ liệu Link-Cut Tree của Sleator và Tarjan sử dụng thao tác expose/access như thế nào để duy trì rừng động?"*
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `link-cut`, `sleator-tarjan`, `dynamic tree`).
- **Contextual Evidence:** `1` chunk in `009_train_file_Eng.pdf` mentions Splay Tree, with no Link-Cut Tree or `expose`/`access` dynamic-forest operations.
- **Proposed Classification:** `CONFIRM_UNANSWERABLE` *(pending human check of `009_train_file_Eng.pdf`)*.
- **Human Verdict:** `[ ] CONFIRM_UNANSWERABLE` · `[ ] RE_ADJUDICATE_ANSWERABLE` · Reviewer Notes: _______________________

### 3. `ROB_UNANS_03` — Bloom Filter
- **Original Query:** *"How does a Bloom Filter compute optimal hash count k = (m/n) ln 2 to minimize false positive probability?"*
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `bloom filter`, `bộ lọc bloom`).
- **Contextual Evidence:** `0` chunks mentioning `probabilistic` data structures, `false positive` bit arrays, or Bloom Filter formulas.
- **Proposed Classification:** `CONFIRM_UNANSWERABLE`.
- **Human Verdict:** `[ ] CONFIRM_UNANSWERABLE` · `[ ] RE_ADJUDICATE_ANSWERABLE` · Reviewer Notes: _______________________

### 4. `ROB_UNANS_04` — Ukkonen's Algorithm
- **Original Query:** *"Thuật toán Ukkonen xây dựng Suffix Tree tuyến tính O(n) sử dụng quy tắc mở rộng pha và suffix links ra sao?"*
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `ukkonen`).
- **Contextual Evidence:** `17` chunks in `001_train_file_Vie.pdf` cover Suffix Tree and Suffix Array (`REF-IND-05`, already `supported`), without naming or teaching Ukkonen's online `O(n)` phase-extension / suffix-link construction algorithm.
- **Proposed Classification:** `CONFIRM_UNANSWERABLE` *(pending human spot-check of `001_train_file_Vie.pdf` Suffix Tree pages to confirm Ukkonen's algorithm is not taught under another name)*.
- **Human Verdict:** `[ ] CONFIRM_UNANSWERABLE` · `[ ] RE_ADJUDICATE_ANSWERABLE` · Reviewer Notes: _______________________

### 5. `NEG-HO10` — Kruskal
- **Original Query:** *"Thuật toán Kruskal tìm cây khung nhỏ nhất hoạt động theo các bước nào theo tài liệu trong hệ thống?"*
- **Direct Corpus Matches:** `0` chunks across `54` documents (searched `kruskal`).
- **Contextual Evidence:** Same as `REF-MC-17` — `12` contextual MST chunks across `002_train_file_Vie.pdf`, `006_train_file_Vie.pdf` (p.49–53, Prim's algorithm), and `011_train_file_Eng.pdf`, with zero Kruskal coverage.
- **Proposed Classification:** `CONFIRM_UNANSWERABLE` *(must remain consistent with human verdict on `REF-MC-17`)*.
- **Human Verdict:** `[ ] CONFIRM_UNANSWERABLE` · `[ ] RE_ADJUDICATE_ANSWERABLE` · Reviewer Notes: _______________________
