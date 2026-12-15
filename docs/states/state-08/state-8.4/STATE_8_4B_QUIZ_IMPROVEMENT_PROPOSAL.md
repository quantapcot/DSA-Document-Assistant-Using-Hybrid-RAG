# STATE 8.4B — TOPIC-BASED QUIZ OPTIMIZATION PROPOSAL & EVALUATION DESIGN (UPDATED)

- **Repository:** `quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-4-quiz-improvement`
- **Base Commit (`origin/main`):** `056d71602dd362db16c6bab34140a536b39721fe` (State 8.3 Closed / PASS)
- **Audit Baseline Commit:** `045eb7a9c698d0b41fe71f888e56a3cd0470edb6`
- **Revision Date:** `2026-12-16`
- **Status:** `APPROVED ARCHITECTURAL PIVOT — IMPLEMENTATION IN PROGRESS`
- **Companion Documents:**
  - Technical Audit: [`STATE_8_4A_QUIZ_TECHNICAL_AUDIT.md`](./STATE_8_4A_QUIZ_TECHNICAL_AUDIT.md)
  - Audit Matrix: [`STATE_8_4_QUIZ_AUDIT_MATRIX.md`](./STATE_8_4_QUIZ_AUDIT_MATRIX.md)
  - Implementation Report: [`STATE_8_4_IMPLEMENTATION_REPORT.md`](./STATE_8_4_IMPLEMENTATION_REPORT.md) *(created after implementation)*
  - Evaluation Report: [`STATE_8_4_EVALUATION_REPORT.md`](./STATE_8_4_EVALUATION_REPORT.md) *(created after evaluation)*

---

## 1. Quyết Định Kiến Trúc Đã Phê Duyệt (Architectural Pivot)

Sau khi kiểm duyệt độc lập bản `STATE_8_4A_QUIZ_TECHNICAL_AUDIT.md` và đề xuất ban đầu tại commit `045eb7a9`, Project Owner và Independent Reviewer chấp thuận các phát hiện về lỗi P0, lặp câu hỏi tĩnh, chi phí API và trải nghiệm người dùng, đồng thời phê duyệt **quyết định kiến trúc cốt lõi mới**:

> **Topic-based Quiz trở thành pipeline mặc định (`quiz_generation_mode="topic_based"`), thay vì tiếp tục tối ưu hóa sâu pipeline Document-grounded Quiz nhiều chặng LLM.**
> **Document-grounded Quiz (`quiz_generation_mode="document_grounded"`) được bảo toàn nguyên vẹn như một chế độ riêng phục vụ nghiên cứu và ôn tập sát trích dẫn tài liệu.**

### Lý do kỹ thuật của quyết định
1. Pipeline Document-grounded 3 chặng LLM (`candidate → checker → explanation` × tối đa `3` pass = `5–9` calls/quiz, `~9,967` tok/quiz ở `v13` Run 1) bị giới hạn nặng bởi hạn mức miễn phí Groq (`8,000` TPM / `100` RPD), dễ gây `429`/timeout và chỉ đạt `2/8` clean `5/5` sets.
2. Trong bối cảnh học tập môn DSA, tài liệu tải lên đóng vai trò **xác định phạm vi kiến thức của môn học trong phiên** (thông qua Shared Concept Inventory — `P05` adaptation, `0` LLM calls), còn câu hỏi trắc nghiệm cần độ đa dạng cao, đủ số câu yêu cầu (`1–5`), độ trễ thấp, và phân biệt rõ ràng giữa **câu kiểm chứng bằng thuật toán Python (`solver_verified`)** với **câu do LLM sinh theo chủ đề (`ai_generated`)** mà **tuyệt đối không giả tạo citation**.
3. **Hai trục chế độ hoàn toàn độc lập:**
   - **Generation Mode (`quiz_generation_mode`):** `topic_based` (mặc định) vs. `document_grounded` (ôn sát tài liệu có trích dẫn).
   - **Attempt Mode (`mode`):** `exam` (ẩn đáp án, máy chủ chấm điểm, tính Learning Progress) vs. `practice` (xem đáp án/giải thích ngay sau khi xác nhận từng câu).

### Các hạng mục bị hủy bỏ / điều chỉnh so với đề xuất cũ
- **KHÔNG triển khai** A/B 2-stage Consolidated Verifier cho Document-grounded Quiz làm đường chính; thay bằng **Single-Batch Topic-based Generation** (`1` logical LLM call mặc định, tối đa `2` gồm `1` targeted refill) + **Lightweight Python Quality Gate**.
- **KHÔNG tách `budget_scope` theo API key (`IMP-12` hủy bỏ):** Giữ nguyên `ProviderBudget` và `GROQ_API_KEY_QUIZ` hiện tại vì chưa xác minh độc lập hạn mức ở cấp tổ chức; tuyệt đối không xoay vòng sang key của Chat, Roadmap hoặc Tutor.
- **KHÔNG chạy benchmark 160 live calls:** Ưu tiên offline, mock LLM, deterministic validators, security tests và chỉ chạy live Groq trên một **tập đại diện nhỏ** để bảo vệ quota cho buổi bảo vệ đồ án.

---

## 2. Kiến Trúc Mục Tiêu (TO-BE)

```mermaid
flowchart LR
  U[User Request<br/>topic, num_questions 1..5,<br/>mode: exam/practice,<br/>quiz_generation_mode] --> V[Unified Schema Validation<br/>HTTP 422 on invalid]
  V --> M{quiz_generation_mode}

  M -->|topic_based default| CI[Scoped Concept Inventory<br/>build_study_topics · 0 LLM calls]
  CI --> TR[Topic Resolution<br/>Bilingual VI/EN aliases & scope check]
  TR -->|Empty / Off-domain / Out-of-scope| AB[Abstain honestly · 0 LLM calls]
  TR -->|Resolved Topic| BP[Question Blueprint<br/>9 DSA types · Bloom recall→analyze]
  BP --> PS[Parameterized Seeded Solvers<br/>0..2 verified algorithmic items]
  BP --> LLM[Single-Batch LLM Generation<br/>1 logical call · max 1 targeted refill<br/>GROQ_API_KEY_QUIZ + ProviderBudget]
  PS --> QG[Lightweight Python Quality Gate<br/>schema, dedup, AST syntax, injection, consistency]
  LLM --> QG
  QG --> RES[QuizResponse / QuizAttemptResponse<br/>question_source: solver_verified / ai_generated<br/>sources=[], evidence=[] — NO fake citations]

  M -->|document_grounded preserved| DR[Existing Hybrid Retrieval +<br/>3-stage Grounded Verification]
  DR --> GRES[QuizResponse with verified Citations<br/>question_source: document_grounded / solver_verified]
```

---

## 3. Kế Hoạch Triển Khai 4 Pha (State 8.4)

| Pha | Trọng tâm | Hạng mục chính | Tiêu chí hoàn thành |
|---|---|---|---|
| **Phase 1 — Critical Bug Fixes** | Khắc phục triệt để `AUD-01` & `AUD-02` | (1) Đồng bộ `CreateQuizAttemptRequest` với `QuizRequest` (`1–5` câu + `coherent_quiz_topic`, trả `422` thay vì `500`); (2) Chuyển `serverAttempt`, `quizMode`, `quizGenerationMode` vào `StudyWorkspaceStore` + khôi phục an toàn qua `sessionStorage` + fail-closed khi thiếu `attempt_id` của bài Exam (không bao giờ chấm `-1`); (3) Giữ nguyên server grading, idempotency, Exam anti-leakage & Learning Progress. | Regression tests Backend + Vitest route-retention & reload PASS `100%`. |
| **Phase 2 — Topic-Based Quiz Pipeline** | Triển khai pipeline mặc định tốc độ cao, tiết kiệm token | (1) `resolve_topic_for_quiz` tái sử dụng `concept_inventory.py` (`0` Hybrid Retrieval calls mặc định, xử lý alias VI/EN, chặn topic giả mạo/ngoài domain/ngoài phạm vi workspace khi không có xác nhận); (2) Mở rộng `quiz_blueprint.py` cho `9` dạng câu hỏi DSA (`definition`, `complexity`, `trace`, `edge_case`, `comparison`, `code_trace`, `bug_detection`, `ds_selection`, `application`); (3) Single-Batch structured JSON (`1` logical call, tối đa `1` targeted refill = tối đa `2` logical calls, tách riêng `logical_llm_calls` và `provider_calls`/`provider_retries`); (4) Lightweight Python Quality Gate (schema, 4 options, lexical + optional E5 dedup, explanation consistency, topic alignment, `ast.parse` cho Python code, bounded size, prompt-injection resistance; trả partial trung thực nếu thiếu). | Đạt 1–2 logical calls/quiz; không giả tạo citation; bảo toàn nguyên vẹn `document_grounded` mode. |
| **Phase 3 — Parameterized Deterministic Solvers** | Khắc phục `AUD-03` & `AUD-05` | (1) Nâng cấp `quiz_solvers.py` từ template cứng sang **Parameterized Seeded Generators** (12 nhóm thuật toán DSA cốt lõi với random seed tái lập được, distractor từ lỗi thuật toán phổ biến, xáo trộn đều A/B/C/D); (2) Không dùng `eval`/`exec`; (3) Xóa dead code `PrivateAttr _problem_spec` trong `Candidate`; (4) Giới hạn solver `<= 2` câu trong bài `5` câu và gắn nhãn rõ `question_source="solver_verified"`. | Randomized/property-based tests (`50+` seeds/solver) PASS; phân bố A/B/C/D cân bằng; không lặp tĩnh giữa các lượt. |
| **Phase 4 — Diversity & Frontend UX** | Chống lặp cross-attempt & hoàn thiện trải nghiệm học tập | (1) Truy vấn `recent_stems` của đúng `(user_id, workspace_id, topic)` từ PostgreSQL (account) và giới hạn theo session store (guest), truyền tối đa `8` tóm tắt ngắn cho prompt (không đổ toàn bộ lịch sử, không chia sẻ chéo tài khoản); (2) Cải thiện `QuizPage.tsx`: Practice Mode xem đáp án/giải thích ngay sau khi xác nhận lựa chọn, Exam Mode ẩn đáp án tới khi submit, cảnh báo câu bỏ trống, xem lại lịch sử Quiz & lọc câu sai (`listQuizHistory` + `getQuizAttempt`), `"Làm bài mới"` xóa sạch state/attempt, render an toàn Markdown/Code/KaTeX bằng `MarkdownContent`, giữ nút `"Hỏi thêm AI"`, Learning Progress, `AbortController`, `sessionEpoch`, và phân tách gọn `generation_mode` vs `exam/practice`. | Vitest + TypeScript + Vite build + Live Browser E2E PASS. |

---

## 4. Thiết Kế Đánh Giá Công Bằng Trước / Sau

### 4.1. Đóng băng Baseline & Phân tách Tập Kịch bản
- Trước khi chỉnh sửa generator, đóng băng cấu hình baseline trên `main @ 056d7160` và tạo tập kịch bản tại `evaluation/state8_quiz/scenarios.json` tách riêng:
  - **Development Set (4 chủ đề):** `Binary Search Tree`, `Hash Table`, `Dijkstra`, `Stack`.
  - **Held-Out Set (4 chủ đề + 2 kiểm thử biên):** `AVL`, `Merge Sort`, `BFS`, `Binary Search`, cộng `1` kịch bản topic ngoài phạm vi (`Quantum Astrology` / `Segment Tree` ngoài tài liệu) và `1` kịch bản cross-attempt repetition (tạo 2 lần liên tiếp cùng chủ đề).
- So sánh trực tiếp **Mode A (`document_grounded`)** vs. **Mode B (`topic_based`)** trên cùng model (`GROQ_MODEL`), cùng chủ đề, cùng số câu (`5`), và cùng workspace.

### 4.2. Chỉ số Đo lường & Ranh giới Trung thực
- **Đo đầy đủ cho cả hai chế độ:** Question correctness, Answer correctness, Topic relevance, Explanation consistency, Distractor quality, Question diversity (dạng câu hỏi + mức Bloom), Cross-attempt duplication, Requested/generated count, Clean full-set rate, Logical LLM calls vs. Actual provider attempts/retries, Prompt/completion tokens, Tokens per valid question, Latency (ms), Rate-limit/timeout/invalid-output rate.
- **Tách riêng theo ngữ nghĩa:** Grounding/citation **chỉ** đánh giá trên `document_grounded`; không đánh đồng `topic_based` với `document_grounded`, và giữ `human_verified = false` trừ khi có đánh giá thủ công của con người được ghi nhận.
- **Kỷ luật quota Groq:** Chạy toàn bộ ma trận đầy đủ bằng offline/mock/deterministic harness (`0` quota), và chỉ chạy live Groq trên một **tập đại diện nhỏ** (`3` chủ đề × `2` chế độ + `1` lượt lặp cross-attempt = `7` quizzes, ước tính `~15–25` calls tổng cộng) để giữ an toàn quota cho buổi bảo vệ đồ án.

---

## 5. Ranh Giới Không Xâm Phạm (Non-Regression)

- Không thay đổi Auth, OCR (State 8.1), Conversational RAG (State 8.2), Coding Workspace & Judge0 (State 8.3), Roadmap, E5 embedding, BGE reranker, Qdrant corpus hiện có, hoặc các historical evaluation artifacts.
- Không deploy cloud, không thay đổi Alembic migration của Auth/Practice/Learning hiện hành theo hướng phá vỡ tương thích ngược.
- Mọi thay đổi thực hiện trên branch `feat/state-8-4-quiz-improvement`, commit & push chờ independent review trước khi merge vào `main`.
