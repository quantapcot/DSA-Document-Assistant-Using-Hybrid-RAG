# STATE 6.8.8 — CONSOLIDATED OFFLINE REGRESSION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Số lần gọi Live LLM:** `0` | **Số lần chạy lại State 4 / HO20:** `0`  

---

## 1. Kết quả Kiểm thử Follow-up `C60–C61` & `P1-03`
Tệp `tests/unit/test_state688_audit_and_c60_c61.py`: **`3/3 PASS` (`3.61s`)**:
1. `test_c60_runtime_tpd_shared_across_chat_and_tutor_gateway` — **PASS** (`GROQ_TOKENS_PER_DAY` chia sẻ qua `llm_client.generate_answer` và `GroqTutorGateway`).
2. `test_c61_orphan_cleanup_preserves_other_workspaces_active_files_and_corrupt_registry` — **PASS** (bảo toàn bản ghi workspace khác, không xóa file đang active, atomic write, không ghi đè mất registry hỏng).
3. `test_p1_03_opt_in_audit_observability_for_quiz_and_roadmap` — **PASS** (`audit_enabled=False` lưu `0` traces; `audit_enabled=True` xuất đủ `quiz.candidate`, `roadmap.draft`, `roadmap.review`).

---

## 2. Tổng hợp Kết quả Regression Toàn Hệ thống (Offline Scope)

| Bộ Kiểm thử | Lệnh / Phạm vi | Kết quả | Ghi chú |
|---|---|---|---|
| **Backend Full Offline Regression** | `tests/unit`, `tests/integration`, `tests/practice/test_schemas.py`, `tests/tutor`, `tests/test_state4_*.py` *(loại trừ `test_tutor_postgres.py`)* | **`741 passed, 0 failed, 0 errors`** | Tăng `+3` tests so với baseline `738`, `0` hồi quy trên Chat/Quiz/Roadmap/Study Topics/Tutor/Retrieval/State 4 |
| **Frontend TypeScript Check** | `npx tsc --noEmit` | **PASS (`0` errors)** | `frontend/web` |
| **Frontend Vitest Unit & Component Suite** | `npm test -- --run` (MSW mock API) | **`8/8` files, `62/62` tests PASS** (`17.15s`) | Gồm Auth, Practice, Chat, Quiz, Documents/Session, Study Topics/Roadmap |
| **Frontend Production Build** | `npm run build` (`tsc -b && vite build`) | **PASS** (`8.07s`) | `2,501` modules transformed |
| **Real Qdrant `v1.20.3` & Real PG16 Evidence** | Đã kiểm chứng ở `6.8.1`, `6.6.4B`, `6.8.5` | **PASS (preserved)** | System KB v1.1.0 (`152` chunks), isolation, restart persistence & deletion |
