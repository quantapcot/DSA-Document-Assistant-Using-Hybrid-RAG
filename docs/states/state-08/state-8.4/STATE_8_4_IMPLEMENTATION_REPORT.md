# STATE 8.4 — TOPIC-BASED QUIZ OPTIMIZATION IMPLEMENTATION REPORT

- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-4-quiz-improvement`
- **Base Commit (`origin/main`):** `056d71602dd362db16c6bab34140a536b39721fe` (State 8.3 Closed / PASS)
- **Audit / Initial Proposal Commit:** `045eb7a9c698d0b41fe71f888e56a3cd0470edb6`
- **Implementation Date:** `2026-12-16`
- **Status:** `FINAL INDEPENDENT REVIEW FIXES COMPLETED & VERIFIED — ALL MANDATORY GATES PASS`
- **Companion Documents:**
  - Technical Audit: [`STATE_8_4A_QUIZ_TECHNICAL_AUDIT.md`](./STATE_8_4A_QUIZ_TECHNICAL_AUDIT.md)
  - Updated Proposal: [`STATE_8_4B_QUIZ_IMPROVEMENT_PROPOSAL.md`](./STATE_8_4B_QUIZ_IMPROVEMENT_PROPOSAL.md)
  - Audit Matrix: [`STATE_8_4_QUIZ_AUDIT_MATRIX.md`](./STATE_8_4_QUIZ_AUDIT_MATRIX.md)
  - Evaluation Report: [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md)

---

## 1. Tóm Tắt Kiến Trúc Cũ (AS-IS) & Mới (TO-BE)

### Kiến trúc cũ (`main @ 056d7160`)
- Mọi yêu cầu Quiz (`POST /api/quiz` và `POST /api/quiz/attempts`) đều bắt buộc đi qua **Hybrid Retrieval** → `29` template solver tĩnh (`slot % 4`, lặp nguyên văn `3/5` câu) → vòng lặp **3 chặng LLM** (`quiz.candidate` → `quiz.checker` → `quiz.explanation`, tối đa `3` passes = tới `9` logical calls/quiz).
- Tồn tại 2 lỗi P0: `POST /api/quiz/attempts` trả HTTP `500` với `num_questions = 6..20` hoặc chủ đề trộn rời rạc (`AUD-01`), và `QuizPage.tsx` mất `serverAttempt` khi chuyển route làm chấm sai `0/N` (`AUD-02`).

### Kiến trúc mới (State 8.4 — Topic-based Default + Document-grounded Preserved)
- **Hai trục chế độ độc lập:**
  - `quiz_generation_mode`: **`"topic_based"` (mặc định)** vs. **`"document_grounded"` (bảo toàn đầy đủ)**.
  - `mode` (chế độ làm bài tài khoản): **`"exam"`** vs. **`"practice"`**.
- **Luồng mặc định (`topic_based`):**
  1. **Unified Schema Validation:** Cả `/api/quiz` và `/api/quiz/attempts` dùng chung `MAX_QUIZ_QUESTIONS = 5` và `validate_quiz_topic_value()` → trả HTTP `422` nhất quán.
  2. **Scoped Concept Inventory & Topic Resolution (`resolve_topic_for_quiz`):** Tái sử dụng `build_study_topics()` (`0` LLM calls, **không gọi Hybrid Retrieval**). Xử lý alias tiếng Việt/Anh, chuẩn hóa canonical topic, từ chối trung thực (`abstained`, `0` LLM calls) với workspace rỗng, topic giả mạo/ngoài domain DSA (`off_domain`), hoặc chủ đề DSA chưa có trong tài liệu (`out_of_scope` trừ khi `allow_out_of_scope=True`).
  3. **Question Blueprint (`build_topic_blueprints`):** Lập kế hoạch cho `9` dạng câu hỏi (`definition`, `complexity`, `trace`, `edge_case`, `comparison`, `code_trace`, `bug_detection`, `ds_selection`, `application`) trên khung Bloom (`recall`, `understand`, `apply`, `analyze`), phân bổ theo nhóm chủ đề và giới hạn tối đa `1` câu `recall` trong bài `5` câu.
  4. **Parameterized Seeded Deterministic Solvers (`build_topic_solver_questions`):** Sinh `0..2` câu truy vết/tính toán với đầu vào ngẫu nhiên hợp lệ (tái lập được bằng `seed`), distractor từ lỗi thuật toán phổ biến, xáo trộn đều A/B/C/D, kiểm chứng kép bằng `verify_deterministic_problem` (không `eval`/`exec`), gắn nhãn `question_source="solver_verified"`.
  5. **Single-Batch LLM Generation (`generate_topic_quiz` + `generate_topic_json`):** `1` logical LLM call sinh toàn bộ các slot còn lại trong một structured JSON response; tối đa `1` targeted refill nếu thiếu slot đạt chuẩn (tối đa `2` logical calls). Dùng nguyên `GROQ_API_KEY_QUIZ` và `ProviderBudget` hiện có (không xoay key, không tách `budget_scope`).
  6. **Lightweight Python Quality Gate:** Kiểm tra JSON/schema, 4 phương án phân biệt, chống trùng lặp từ vựng + tùy chọn E5 local cosine (chỉ tái sử dụng embedder đã tải sẵn trong RAM, không cold-load), Haladyna guards, kiểm tra nhất quán giải thích vs `correct_index`, kiểm tra `ast.parse()` cho khối mã ```python```, bám sát chủ đề, chống hidden-reference và prompt-injection, xáo trộn đáp án an toàn. Trả partial trung thực kèm `warnings` nếu không đủ câu đạt chuẩn; **tuyệt đối không giả tạo citation** (`sources=[]`, `evidence=[]`, `citations=[]`).
- **Luồng bảo toàn (`document_grounded`):** Giữ nguyên toàn bộ Hybrid Retrieval, 3-stage verification, citation/evidence contract và historical evaluation artifacts khi `quiz_generation_mode="document_grounded"`.

---

## 2. Các Lỗi Đã Khắc Phục (Phase 1 – Phase 4)

| Mã | Mức độ | Trạng thái | Cách khắc phục |
|---|---|---|---|
| **AUD-01 (`IMP-01`)** | **P0** | **FIXED** | Đồng bộ `CreateQuizAttemptRequest` với `QuizRequest` (`ge=1, le=5`, dùng chung `validate_quiz_topic_value`) trong `contracts.py` và `learning.py`. Toàn bộ payload ngoài biên trả HTTP `422` thay vì `500`. |
| **AUD-02 (`IMP-02`)** | **P0** | **FIXED** | Chuyển `serverAttempt`, `quizMode`, `quizGenerationMode`, `practiceRevealed` vào `StudyWorkspaceStore` + lưu/khôi phục an toàn qua `sessionStorage` (`dsa_active_quiz_attempt_v1`) theo `workspace_id`, tự xóa khi đổi `sessionEpoch`. Thêm fail-closed guard cấm chấm client với `correct_index = -1`. |
| **AUD-03 (`IMP-03`)** | **P1** | **FIXED** | Nâng cấp `quiz_solvers.py` bổ sung `14` parameterized seeded generators cho `12` nhóm thuật toán DSA, xáo trộn A/B/C/D bằng `rng.shuffle` (khử bias `slot % 4`), giới hạn `<= 2` câu/quiz, gắn `question_source="solver_verified"`. |
| **AUD-04 (`UX`)** | **P1** | **FIXED** | Hoàn thiện `QuizPage.tsx`: Practice Mode có nút `"Kiểm tra đáp án câu này"` hiển thị phản hồi & giải thích tức thì (Exam Mode vẫn ẩn tới khi submit); cảnh báo câu bỏ trống trên cả server & guest submit; bảng `"Lịch sử làm bài gần đây"` + `"Xem lại"` + lọc `"Chỉ xem câu làm sai"`; nút `"Làm bài mới"` xóa sạch `serverAttempt` & `sessionStorage`; render an toàn Markdown/Code/KaTeX qua `MarkdownContent`. |
| **AUD-05 (`IMP-05`)** | **P1** | **FIXED** | Loại bỏ hoàn toàn dead code `PrivateAttr _problem_spec` trên `Candidate` và `_verify_deterministic_candidates()`. |
| **AUD-07 / Diversity** | **P1** | **FIXED** | Thêm `list_recent_quiz_stems()` trong `quiz_grading.py` cô lập tuyệt đối theo `(user_id, workspace_id)` (và session-scoped `recentGuestStemsByTopic` cho guest), truyền tối đa `8` tóm tắt ngắn vào `<avoid_questions>` của prompt và lọc trùng toàn bộ `15` stems trong Quality Gate. |
| **AUD-08 (Cost/Quota)** | **P1** | **FIXED** | Chuyển pipeline mặc định sang Topic-based Single-Batch (`1` logical call mặc định, tối đa `2` kèm targeted refill), giảm mạnh calls/tokens/latency (chi tiết trong [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md)). |
| **Telemetry Bug (Phát hiện trong lúc eval)** | **P2** | **FIXED** | Sửa lỗi double-count `metrics.logical_llm_calls` giữa `quiz_generator._ask/_ask_topic` và `llm_client.generate_answer`. |

---

## 3. Danh Sách Files & Functions Đã Thay Đổi / Tạo Mới

### Backend
- [`backend/app/core/config.py`](../../../backend/app/core/config.py): Thêm `QUIZ_DEFAULT_GENERATION_MODE = "topic_based"` và `QUIZ_ENABLE_E5_DEDUP = True`.
- [`backend/app/schemas/contracts.py`](../../../backend/app/schemas/contracts.py): Thêm `MAX_QUIZ_QUESTIONS = 5`, `QuizGenerationMode`, `QuizQuestionSource`, `validate_quiz_topic_value()`; mở rộng `QuizRequest` (`quiz_generation_mode`, `allow_out_of_scope`, `recent_stems`), `QuizContent`/`QuizQuestion` (`sources` mặc định `[]` để không giả tạo citation, thêm `question_source`, `question_type`, `cognitive_level`), `QuizResponse` (`quiz_generation_mode`, `resolved_topic`, `topic_scope_status`, `warnings`), và `QuestionBlueprint` (`9` dạng câu hỏi + `4` mức Bloom).
- [`backend/app/generation/rag_engine.py`](../../../backend/app/generation/rag_engine.py): Thêm `generate_topic_json()` dùng chung `generate_answer`, `GROQ_API_KEY_QUIZ` và `ProviderBudget`.
- [`backend/app/generation/quiz_blueprint.py`](../../../backend/app/generation/quiz_blueprint.py): Thêm `build_topic_blueprints()` hỗ trợ `9` dạng câu hỏi DSA phân bổ theo nhóm chủ đề & khung Bloom; giữ nguyên `build_question_blueprints()` và `build_compact_evidence_digest()`.
- [`backend/app/generation/quiz_solvers.py`](../../../backend/app/generation/quiz_solvers.py): Thêm `solve_quicksort_partition()`, hỗ trợ `query_key` cho `linear_probing`, xáo trộn đáp án bằng `rng.shuffle` trong `build_deterministic_questions()`, và bổ sung `build_topic_solver_questions()` với `14` parameterized seeded generators.
- [`backend/app/generation/quiz_generator.py`](../../../backend/app/generation/quiz_generator.py): Loại bỏ dead code `PrivateAttr _problem_spec` và `_verify_deterministic_candidates()`; thêm `TopicCandidate`, `_ask_topic()`, `_validate_topic_candidates()`, và `generate_topic_quiz()` (Lightweight Quality Gate + optional already-loaded E5 dedup + option shuffling + prompt-injection & `ast.parse` syntax guards); bảo toàn đầy đủ `generate_quiz()` cho `document_grounded`.
- [`backend/app/orchestration/request_flow.py`](../../../backend/app/orchestration/request_flow.py): Thêm `TopicResolutionResult`, `resolve_topic_for_quiz()` (dùng `build_study_topics` từ `concept_inventory.py`, `0` Hybrid Retrieval calls), và `get_loaded_quiz_embedder()` (chỉ dùng embedder đã nạp sẵn).
- [`backend/app/learning/quiz_grading.py`](../../../backend/app/learning/quiz_grading.py): Bổ sung metadata không phá vỡ DB schema trong `create_quiz_attempt()` và thêm `list_recent_quiz_stems()` cô lập tuyệt đối theo `(user_id, workspace_id)`.
- [`backend/app/api/routes/quiz.py`](../../../backend/app/api/routes/quiz.py): Định tuyến `topic_based` mặc định và bảo toàn `document_grounded`.
- [`backend/app/api/routes/learning.py`](../../../backend/app/api/routes/learning.py): Sửa P0 `CreateQuizAttemptRequest` (`le=5` + `validate_quiz_topic_value`), bổ sung trường tùy chọn trên `QuizAttemptResponse`/`QuizAttemptQuestionView`, nối `resolve_topic_for_quiz` + `list_recent_quiz_stems` + `generate_topic_quiz`, bảo toàn tương thích ngược với `document_grounded` và `C62` exam anti-leakage.

### Frontend
- [`frontend/web/src/types/api.ts`](../../../frontend/web/src/types/api.ts): Bổ sung `QuizGenerationMode`, `QuizQuestionSource` và các trường mở rộng tương thích ngược.
- [`frontend/web/src/api/client.ts`](../../../frontend/web/src/api/client.ts): Hỗ trợ truyền `quiz_generation_mode`, `recent_stems`, `allow_out_of_scope` trong `createQuiz()` và `createQuizAttempt()`.
- [`frontend/web/src/session/StudyWorkspaceStore.tsx`](../../../frontend/web/src/session/StudyWorkspaceStore.tsx): Chuyển `serverAttempt`, `quizMode`, `quizGenerationMode`, `practiceRevealed`, `recentGuestStemsByTopic` vào store + persistence `sessionStorage` theo workspace và dọn sạch theo `sessionEpoch`.
- [`frontend/web/src/pages/QuizPage.tsx`](../../../frontend/web/src/pages/QuizPage.tsx): Hoàn thiện toàn bộ UX Phase 1 & Phase 4 (route retention, reload recovery, fail-closed exam guard, Practice Mode phản hồi tức thì, cảnh báo câu bỏ trống, Attempt History & lọc câu sai, chọn nguồn sinh câu hỏi tách biệt chế độ Exam/Practice, render Markdown/Code/KaTeX an toàn qua `MarkdownContent`, giữ nguyên `"Hỏi thêm AI"` & Learning Progress).

### Tests & Evaluation Artifacts
- [`tests/unit/test_state84_topic_quiz.py`](../../../tests/unit/test_state84_topic_quiz.py) *(mới)*: 17 test cases bao phủ P0 422, Topic Resolution, 1–2 logical calls, Quality Gate, E5 dedup, 50-seed property-based solvers, cross-account isolation và document-grounded preservation.
- [`tests/unit/test_generation_fixes.py`](../../../tests/unit/test_generation_fixes.py), [`tests/unit/test_state3_integration_gaps.py`](../../../tests/unit/test_state3_integration_gaps.py), [`tests/integration/test_state2_contracts_api.py`](../../../tests/integration/test_state2_contracts_api.py), [`tests/integration/test_study_quality_api.py`](../../../tests/integration/test_study_quality_api.py): Cập nhật tối thiểu để các test cũ tiếp tục kiểm thử rõ ràng luồng `document_grounded` được bảo toàn và loại bỏ tham chiếu tới dead code `_problem_spec`.
- [`frontend/web/src/test/quiz.test.tsx`](../../../frontend/web/src/test/quiz.test.tsx): Mở rộng lên 7 test cases (thêm generation mode + Markdown code, route retention `IMP-02` + history review + wrong-only filter + incomplete submit warning, và Practice Mode immediate feedback).
- [`evaluation/state8_quiz/scenarios.json`](../../../evaluation/state8_quiz/scenarios.json), [`evaluation/state8_quiz/runner.py`](../../../evaluation/state8_quiz/runner.py), và các file kết quả trong `evaluation/state8_quiz/results/`.

---

## 4. Kết Quả Kiểm Thử Hồi Quy & Runtime

| Hạng mục kiểm thử | Kết quả | Chi tiết |
|---|---|---|
| **Backend full offline unit regression (`tests/unit`)** | **PASS** | `637 passed, 1 skipped, 0 failed` (`78.87s`, gồm `17/17` test mới trong `test_state84_topic_quiz.py`). |
| **Backend quiz & study integration (`tests/integration/test_state2_contracts_api.py`, `test_study_quality_api.py`)** | **PASS** | `50 passed, 0 failed` (`6.80s`) — xác nhận `document_grounded` bảo toàn 100%. |
| **Live PostgreSQL 16 verification** | **PASS** | Chạy trực tiếp trên PG16: `exam_hide=OK`, `submit_50pct=OK`, `idempotent_replay=OK`, `cross_user_403=OK`, `recent_stems_isolated=OK`, `progress_updated=OK`, đã dọn sạch dữ liệu thử nghiệm. |
| **Frontend Vitest (`npm test`)** | **PASS** | `12/12` files, `86/86` tests PASS (gồm `7/7` trong `quiz.test.tsx`). |
| **Frontend TypeScript (`npm run lint`)** | **PASS** | `0` lỗi TypeScript trên cả `tsconfig.app.json` và `tsconfig.node.json`. |
| **Frontend Vite Production Build (`npm run build`)** | **PASS** | Build sạch (`10.69s`), `docker compose up -d --build --no-deps backend frontend` healthy. |
| **Live Docker Stack HTTP E2E (`http://127.0.0.1:8080`)** | **PASS** | Upload PDF → HTTP `422` mixed topic → `abstained` với `Quantum Astrology` & `Segment Tree` → sinh thành công `3/3` câu `Binary Search Tree` (`['solver_verified', 'ai_generated', 'ai_generated']`, `citations=[]`, `sources=[]`) → xóa session sạch. |
| **Representative Live Groq Comparison** | **PASS (có hạn chế đã ghi nhận)** | Chi tiết tại [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md). |
| **Live Browser UI E2E (Chrome DevTools / Playwright)** | **NOT RUN (BLOCKED)** | `chrome_devtools` báo thiếu `DevToolsActivePort` (Chrome chưa bật remote debugging tại `chrome://inspect/#remote-debugging`) và Playwright headless browser chưa được cài trên máy. Luồng UI tương ứng đã được kiểm chứng qua `86/86` Vitest + React Testing Library + MSW và live Docker HTTP E2E. |

---

## 5. Giới Hạn Còn Tồn Tại & Bước Tiếp Theo

1. **Chưa có Human Verification (`human_verified = false`):** Toàn bộ chỉ số đánh giá ngữ nghĩa live hiện mới qua kiểm tra tự động + rà soát kỹ thuật của kỹ sư triển khai trên mẫu nhỏ; cần 2 người đánh giá độc lập nếu dùng số liệu cho báo cáo học thuật.
2. **Đánh đổi của Single-Pass LLM Generation:** Không còn chặng LLM Answer Checker bắt buộc nên câu `ai_generated` có thể thỉnh thoảng phát sinh lỗi ngữ nghĩa tinh vi (đã ghi nhận trung thực trong [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md)), trong khi câu `solver_verified` đảm bảo chính xác toán học `100%`.
3. **Live Browser E2E cần bật Chrome Remote Debugging** (hoặc cài Playwright Chromium) để thực hiện xác nhận trực quan cuối cùng trên trình duyệt thật.
---

## 6. Independent Review Fixes & Final Acceptance (`Post-b71f301`)

Sau đợt Independent Code Review tại commit `b71f301585056cba914ddebeeb9253b0010d71a0`, toàn bộ các hạng mục P0/P1 và Live Browser E2E đã được hoàn tất:

### 6.1. P0 — Risk-Aware Semantic Quality Validation (`quiz_solvers.py`, `quiz_generator.py`)
1. **Verified Parameterized Bug-Detection Templates (`_VERIFIED_BUG_REGISTRY`, `build_verified_bug_questions`):** Bổ sung `10` mẫu bài `bug_detection` có lỗi logic thật đã kiểm chứng bằng Python cho `10` nhóm thuật toán DSA cốt lõi (BST Delete thiếu xóa successor, AVL thiếu nhánh xoay phải RR, Merge Sort quên nối phần dư, Binary Search vòng lặp vô hạn `left = mid`, BFS dùng `pop()` thay `popleft()`, Dijkstra sai dấu giãn cạnh `>`, Linear Probing dừng tại tombstone `'DELETED'`, Stack dấu ngoặc quên kiểm tra stack rỗng, Min-Heap `sift_down` chọn con lớn hơn, QuickSort thiếu điều kiện dừng). Không dùng `eval`/`exec`, xáo trộn đáp án A/B/C/D không lệch, gắn nhãn `question_source="solver_verified"`, kết hợp tối đa `2` câu solver/quiz (`1` trace + `1` bug_detection).
2. **Deterministic Structural Risk Detectors (`_validate_topic_candidates`):**
   - `_has_avl_sign_contradiction()`: Chặn mâu thuẫn dấu hệ số cân bằng AVL chuẩn (`bf = -2` nhưng xét con trái/LR hoặc `bf = +2` nhưng xét con phải/RR), đồng thời tôn trọng nếu đề nêu rõ quy ước ngược `height(right) - height(left)`.
   - `_has_ambiguous_application_options()`: Chặn các câu `application`/`ds_selection` liệt kê `>= 3` thuật toán ngang hàng (nhóm Sorting, Graph, Balanced Tree) mà đề không đặt ràng buộc phân biệt duy nhất.
   - `_has_missing_code_snippet()`: Chặn câu `code_trace`/`bug_detection` hoặc stem nhắc `"đoạn mã sau"` nhưng quên chèn khối mã ```` ``` ```` (lỗi thực tế bắt được trong live run `HO-02`).
3. **Selective Independent High-Risk Batch Audit (`_audit_high_risk_topic_questions`):** Khi Call #1 đã điền đủ slot nhưng vẫn còn câu `ai_generated` thuộc nhóm rủi ro cao (`bug_detection`, `code_trace`, `application`, `ds_selection`, `trace`, `edge_case` có yếu tố dấu/xoay/code, hoặc `comparison` chọn thuật toán), hệ thống sử dụng Call #2 (`temperature=0.0`, stage `quiz.topic_risk_audit`) để kiểm định độc lập trong một batch duy nhất (`answer_correct`, `unique_answer`, `bug_is_real`, `reasoning_valid`). Câu bị loại được thay bằng solver dự phòng (`0` LLM calls) hoặc trả partial trung thực. **Giữ cứng trần `<= 2` logical LLM calls tổng cộng** (không quay lại pipeline 3-stage).

### 6.2. P1 — Metadata Persistence & Migration `6c03` (`models.py`, `schema.py`, `quiz_grading.py`, `history.py`, `learning.py`, Frontend)
- Thêm migration tương thích ngược **`6c03`** (`_PG_UPGRADE_6C03`, nâng `EXPECTED_LEARNING_SCHEMA_VERSION = "6c03"`): bổ sung `6` cột nullable trên PostgreSQL/SQLite:
  - `learning_quiz_attempts`: `quiz_generation_mode`, `resolved_topic`, `topic_scope_status`.
  - `learning_quiz_questions`: `question_source`, `question_type`, `cognitive_level`.
- Bảo đảm cả `6` trường metadata bền vững qua trọn vòng đời `POST /api/quiz/attempts` → `GET /api/quiz/attempts/{id}` (Exam vẫn ẩn đáp án theo `C62`) → `POST .../submit` → idempotent replay → `GET /api/learning/quiz-history` → xem lại lịch sử & tải lại trang (`F5`).
- Các bản ghi lịch sử cũ có giá trị `NULL` giữ nguyên `None` (tuyệt đối không gán mặc định sai `"topic_based"` hay `"solver_verified"`).
- Đã nâng cấp & xác minh thực tế trên cả host PG16 (`127.0.0.1:55432`) và Docker PG16 (`docker exec dsa_backend python -m app.learning.schema status` → `ready: true`, `current_version: "6c03"`).

### 6.3. P1 — Topic Resolution Hardening (`resolve_topic_for_quiz` trong `request_flow.py`)
- `_is_domain_pure_dsa_topic()`: Từ chối chủ đề ngoài domain DSA ngay cả khi chứa một alias DSA (ví dụ `"Nấu phở bò kiểu Stack"`, `"Bitcoin Queue trading"`, `"Stack of pancakes recipe"`) → trả `off_domain` ngay cả khi `allow_out_of_scope=True`.
- Loại bỏ substring matching mơ hồ (`"in"`, `"Binary Search"` không còn khớp nhầm `"Binary Search Tree"`).
- Kiểm tra đủ **tất cả** concept bắt buộc với truy vấn đa khái niệm (`"BST & AVL"` khi thiếu `AVL` → trả `out_of_scope` nêu rõ concept thiếu; chỉ cho phép `confirmed_out_of_scope` với chủ đề DSA hợp lệ khi người dùng bật `allow_out_of_scope=True`).
- Nhóm danh mục tường minh (`"Trees & Heaps"`, `"Sorting"`, `"Graphs"`) được nhận diện ưu tiên trước bước kiểm tra đa khái niệm.

### 6.4. Real Browser Hard-Reload Fixes Caught During Live Chrome E2E
Khi chạy trình duyệt Google Chrome thật (`page.reload()` trên `/quiz` trong chế độ Exam), Live Browser E2E phát hiện và khắc phục thêm 2 lỗi thực tế mà unit test chưa chạm tới:
1. [`frontend/web/src/session/SessionContext.tsx`](../../../frontend/web/src/session/SessionContext.tsx): Lưu `dsa_account_workspace_user` theo đúng `user.id` trong `sessionStorage` để tự khôi phục đúng Account Workspace sau `F5` (xóa ngay khi chuyển về Guest hoặc đăng xuất/đổi tài khoản theo `C63`).
2. [`frontend/web/src/session/StudyWorkspaceStore.tsx`](../../../frontend/web/src/session/StudyWorkspaceStore.tsx): Không xóa `dsa_active_quiz_attempt_v1` trên lần mount khởi tạo (`sessionEpoch 0 → 1 → 2` khi hydrate sau `F5`); chỉ xóa khi người dùng rời/xóa workspace đang sở hữu attempt.

### 6.5. Bảng Kết Quả Nghiệm Thu Cuối Cùng (Post-Fix)

| Hạng mục kiểm thử | Kết quả | Chi tiết xác minh |
|---|---|---|
| **Backend `tests/unit/test_state84_topic_quiz.py`** | **PASS** | `23/23` passed (bao gồm regression tái hiện chính xác 3 lớp lỗi ngữ nghĩa P0 + biến thể held-out, `6c03` metadata & legacy NULL safety, và Topic Resolution hardening). |
| **Backend Full `tests/unit` + `tests/integration`** | **PASS** | `750/750` passed, `1` skipped (`test_study_sessions.py` 3/3 PASS khi dùng host PG16 DSN). |
| **PostgreSQL 16 Live Schema `6c03` + Metadata Verification** | **PASS** | Host PG16 (`127.0.0.1:55432`) & Docker PG16 (`dsa_backend`): `applied_versions=['6c01','6c02','6c03']`, `create/get/submit/history_meta=OK`, `legacy_null_safe=OK`, `isolation=OK`, `progress=OK`. |
| **Frontend Vitest + `tsc` Lint + Vite Build** | **PASS** | `12/12` files, `86/86` tests PASS; `0` lỗi TypeScript; production build & Docker `backend`/`frontend` healthy (`/ready` HTTP `200`, `learning_schema_version="6c03"`). |
| **Post-Fix Live Groq Verification (`n=3`, `15` câu)** | **PASS** | `15/15` yield (`100%`), `3/3` clean sets, `2.0` avg logical/provider calls (`0` retries), `588.8` tokens/q, **`15/15` Question & Answer Correctness** (`0/9` lỗi ngữ nghĩa AI vs `3/12` trước sửa; `human_verified=false`). Chi tiết tại [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md). |
| **Live Browser E2E (Playwright + Google Chrome thật trên `http://127.0.0.1:8080`)** | **PASS (`10/10`)** | Đăng ký & xác thực email qua Mailpit → Login UI → chuyển Account Workspace → upload `e2e_dsa_sample.pdf` → **Practice Mode** phản hồi tức thì + giải thích + source badge → **Exam Mode** ẩn đáp án + chuyển route `/quiz → /chat → /quiz` giữ nguyên `1/2` + **hard reload `F5`** khôi phục từ server giữ nguyên `6c03` badges & anti-leakage + submit server grading → **Attempt History** hiển thị nhãn `"Theo chủ đề"` + `"Xem lại"` → **Dashboard Learning Progress** cập nhật → **Document-grounded Mode** (`"Bám sát tài liệu"`). `0` page errors; đã dọn sạch `6` tài khoản & Qdrant scopes thử nghiệm. |
