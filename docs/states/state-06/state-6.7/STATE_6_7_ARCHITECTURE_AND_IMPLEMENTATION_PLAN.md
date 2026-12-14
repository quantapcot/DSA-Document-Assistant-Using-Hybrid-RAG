# STATE 6.7 — LEARNING INTEGRATION ARCHITECTURE & IMPLEMENTATION PLAN

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Verified `origin/main` HEAD:** `df9cb3c33fca62edeb8e45db9b98bcc3403d6709`  
**Baseline Support HEAD:** `24e1444cc84ae36fecae11965ff0dc89e0f98163`  

---

## 1. Phạm vi & Quyết định Kiến trúc
Theo quyết định của Project Owner, State 6.4 (Coding Workspace) và State 6.5 (Judge) tạm hoãn tích hợp (`6.6.2B`, `6.6.5`, `6.6.6` hoãn). State 6.7 triển khai trước các hạng mục **Learning Integration độc lập**, đồng thời hấp thụ các hạng mục còn thiếu của **State 6.2** (`C08`):
- **Account-scoped Study Data** → **State 6.7.1** (triển khai ngay).
- **Quiz Backend Grading** → **State 6.7.2** (triển khai ngay).
- **Persistent Chat History, Learning History, Learning Progress, Roadmap Progress & Tutor Interaction History** → **State 6.7.3 – 6.7.6** (thiết kế schema tổng thể tại `6.7.0`, không triển khai trước phạm vi).
- **Coding Practice & Judge Submissions Integration:** Chỉ định nghĩa interface contract (read-only foreign key / external reference `problem_slug` / `submission_id`), **không** tạo bảng giả trùng với State 6.5.

---

## 2. Phân tách Thành phần Độc lập vs Phụ thuộc Tích hợp

| Hạng mục | Nhánh Triển khai | Phụ thuộc | Ghi chú |
|---|---|---|---|
| **6.7.0** Architecture & DB Design | Độc lập | `6.1`, `6.3`, `6.8` | Hoàn tất trong nhiệm vụ này |
| **6.7.1** Account-scoped Study Workspaces | Độc lập | `6.1` (`auth_users`, JWT) | Triển khai ngay (`account-<sha256_prefix>` + `account-study`) |
| **6.7.2** Quiz Backend Grading | Độc lập | `6.1`, `6.7.1`, `6.8.3` | Triển khai ngay (`POST /api/quiz/attempts`, `POST /api/quiz/attempts/{id}/submit`, `GET /api/quiz/attempts/{id}`) |
| **6.7.3** Persistent Chat & Study History | Độc lập (giai đoạn sau) | `6.7.1` | Ngoài phạm vi nhiệm vụ hiện tại |
| **6.7.4** Learning Progress & Roadmap Progress | Độc lập (giai đoạn sau) | `6.7.1`, `6.7.2` | Ngoài phạm vi nhiệm vụ hiện tại |
| **6.7.5** Tutor Interaction History | Độc lập một phần | `6.6.1–6.6.4`, `6.7.1` | Chờ tích hợp Frontend Tutor (`6.6.5`) |
| **6.7.6** Practice & Judge Progress Sync | Phụ thuộc tích hợp | **State 6.4 & State 6.5** | Chỉ định nghĩa contract read-only |

---

## 3. Data Model Tổng thể & Schema PostgreSQL (`6c01_learning_foundation.py`)

### 3.1. Bảng triển khai ngay trong Migration `6c01` (`down_revision = "6a03"`)
Tất cả bảng thuộc State 6.7 dùng tiền tố `learning_` trong schema `public`, khóa ngoại tới `auth_users(id) ON DELETE CASCADE`, **không đụng vào schema `practice`** (giảm thiểu tối đa xung đột với migration State 6.5):

1. **`learning_workspaces`** (`6.7.1`):
   - `id` (`UUID` PK), `user_id` (`UUID` FK `auth_users.id` UNIQUE), `workspace_id` (`VARCHAR(64)` UNIQUE, định dạng `acct-<32hex>`), `corpus_id` (`VARCHAR(64)`, cố định `"account-study"`), `created_at`, `updated_at`.
2. **`learning_quiz_attempts`** (`6.7.2`):
   - `id` (`UUID` PK), `user_id` (`UUID` FK `auth_users.id`, indexed), `workspace_id` (`VARCHAR(64)`), `topic` (`VARCHAR(200)`), `mode` (`VARCHAR(16)` CHECK `IN ('exam', 'practice')`), `status` (`VARCHAR(16)` CHECK `IN ('created', 'submitted')`), `requested_count` (`INT`), `generated_count` (`INT`), `answered_count` (`INT`), `correct_count` (`INT`), `score_percent` (`DOUBLE PRECISION`), `created_at`, `submitted_at` (`TIMESTAMPTZ NULL`).
3. **`learning_quiz_questions`** (`6.7.2`):
   - `id` (`UUID` PK), `attempt_id` (`UUID` FK `learning_quiz_attempts.id ON DELETE CASCADE`), `question_index` (`INT`, UNIQUE `(attempt_id, question_index)`), `topic` (`VARCHAR(200)`), `question_text` (`TEXT`), `options_json` (`JSONB`), `correct_index` (`INT` CHECK `0 <= correct_index <= 3` — **chỉ lưu server-side, không trả về trước khi nộp ở chế độ `exam`**), `explanation` (`TEXT`), `evidence_json` (`JSONB`).
4. **`learning_quiz_answers`** (`6.7.2`):
   - `id` (`UUID` PK), `attempt_id` (`UUID` FK `learning_quiz_attempts.id ON DELETE CASCADE`), `question_index` (`INT`, UNIQUE `(attempt_id, question_index)`), `selected_index` (`INT NULL` CHECK `selected_index IS NULL OR (selected_index >= 0 AND selected_index <= 3)`), `is_correct` (`BOOLEAN`), `submitted_at` (`TIMESTAMPTZ`).

### 3.2. Thiết kế Schema mở rộng cho `6.7.3 – 6.7.6` (Chưa tạo migration trong nhiệm vụ này)
- `learning_document_records` (metadata đồng bộ Qdrant + `document_sha256` + `user_id`), `learning_conversations` & `learning_messages`, `learning_progress_snapshots`, `learning_roadmap_progress`, `learning_tutor_interactions`, và read-only contract `PracticeSubmissionSummary(user_id, problem_slug, submission_id, verdict, judged_at)` (do State 6.5 cung cấp sau).

---

## 4. Chính sách Quyền sở hữu, Riêng tư & Guest Session Policy
- **Ownership xác định phía Backend:** Khi request mang Account JWT hợp lệ (`Authorization: Bearer <jwt>` và không truyền `X-Study-Session-Token` khách), Backend suy ra `(workspace_id, corpus_id) = ("acct-<deterministic_user_hex>", "account-study")` từ `principal.user.id` — **tuyệt đối không tin `user_id` hay `workspace_id` do client gửi lên**.
- **Tách biệt Guest vs Account:**
  - Guest tiếp tục dùng `X-Study-Session-Token` / `session-<32hex>` trong corpus `"study-sessions"` (TTL 8 giờ, dọn bởi `SessionRegistry`).
  - Đăng xuất tài khoản (`POST /api/auth/logout`) chỉ thu hồi auth session/refresh token, **không bao giờ xóa tài liệu hay quiz attempts của `acct-*`**.
  - `SessionRegistry.cleanup()` chỉ quét bảng SQLite `study_sessions` (`session-*` / `study-sessions`), **không bao giờ chạm tới `acct-*` hay `system_dsa_v1`**.
  - **Không tự động gộp dữ liệu guest vào tài khoản** khi đăng nhập vì chưa có cơ chế xác nhận ownership rõ ràng của người dùng.
- **Privacy:** Không log raw JWT, password, nội dung tài liệu cá nhân hay đáp án bài làm vào log chuẩn.

---

## 5. Chiến lược Migration & Rollback
- Migration mới `backend/alembic/versions/6c01_learning_foundation.py` kế thừa `down_revision = "6a03"`, không sửa bất kỳ migration nào đã publish (`6a01`, `6a02`, `6a03`).
- Kiểm chứng đầy đủ `upgrade 6c01` → `downgrade 6a03` → `upgrade 6c01` trên PostgreSQL 16 cô lập (không dùng DB production).
- Khi State 6.5 bàn giao migration mới trên `6a03`, chỉ cần tạo một merge revision (`alembic merge heads`) mà không xảy ra xung đột bảng hay schema.
- Rollback an toàn: `alembic downgrade 6a03` xóa sạch 4 bảng `learning_*` mà giữ nguyên 100% bảng `auth_*` và `practice.*`.

---

## 6. Tiêu chí Nghiệm thu (Acceptance Criteria `6.7.1` & `6.7.2`)
1. Tài khoản đăng nhập nhận workspace ổn định `acct-<32hex>`, dữ liệu tồn tại qua logout/login, bị cô lập tuyệt đối giữa User A và User B (Qdrant, BM25, Concept Inventory, uploads).
2. `POST /api/quiz/attempts` (`mode="exam"`) không trả `correct_index` và `explanation` trước khi nộp; `POST /api/quiz/attempts/{attempt_id}/submit` chấm tất định phía server, idempotent khi nộp lặp/đồng thời, từ chối `403`/`404` với tài khoản khác, từ chối `422` với `selected_index` không hợp lệ, xử lý đúng câu bỏ trống và partial quiz sets.
3. `0` live LLM calls; full Backend offline regression + Real PostgreSQL 16 + Real Qdrant + Frontend Vitest/tsc/build đều PASS.
