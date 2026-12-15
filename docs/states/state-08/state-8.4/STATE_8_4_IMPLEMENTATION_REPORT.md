# STATE 8.4 — TOPIC-BASED QUIZ OPTIMIZATION IMPLEMENTATION REPORT

- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-4-quiz-improvement`
- **Base Commit (`origin/main`):** `056d71602dd362db16c6bab34140a536b39721fe` (State 8.3 Closed / PASS)
- **Audit / Initial Proposal Commit:** `045eb7a9c698d0b41fe71f888e56a3cd0470edb6`
- **Implementation Date:** `2026-12-16`
- **Status:** `IMPLEMENTATION & VERIFICATION COMPLETED — AWAITING INDEPENDENT REVIEW (NOT MERGED TO MAIN)`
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
4. **Không thay đổi ngoài phạm vi:** Auth, OCR (State 8.1), Conversational RAG (State 8.2), Coding Workspace & Judge0 (State 8.3), Roadmap, E5/BGE models và Qdrant corpus được bảo toàn nguyên vẹn.
