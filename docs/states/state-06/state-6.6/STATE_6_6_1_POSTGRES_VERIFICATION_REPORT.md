# STATE 6.6.1 — REAL POSTGRESQL 16 VERIFICATION REPORT

**Ngày xác minh:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Checkpoints đã push trên GitHub:**
- Checkpoint A (`docs(state-6.6.0)`): `1c6c4fcf8c072f79d847e9164659ee1fa174410f`
- Checkpoint B (`feat(state-6.6.1)`): `5de7dd05c3116f02be68dc54bdf4e8f8b0f1b7d4`

**Trạng thái xác minh Real PostgreSQL 16:** **`VERIFIED`** *(Đạt `51/51` kiểm thử PostgreSQL thực thi độc lập với Golden private bundle; `0` lỗi; `6` kiểm thử phụ thuộc `golden-private.json` được tách riêng là `BLOCKED` theo `C11`).*  
**Kỷ luật thực thi:** `0` live LLM API calls; sử dụng PostgreSQL 16 test container cô lập (`postgres:16-alpine` trên `127.0.0.1:55439`, không chạm Docker volumes hiện có hay DB dùng chung).

---

## 1. Môi trường Kiểm chứng PostgreSQL Cô lập

| Hạng mục | Cấu hình thực tế |
|---|---|
| **Docker Desktop Engine** | Đang hoạt động (`Docker 29.8.1`, `Compose v5.5.1`) |
| **PostgreSQL Test Cluster** | Container cô lập `dsa-state6-pg-test` (`postgres:16-alpine`, `127.0.0.1:55439 -> 5432`) |
| **Biến kết nối test** | `AUTH_TEST_POSTGRES_URL=postgresql+psycopg://dsa_test_admin:<local-only>@127.0.0.1:55439/postgres` |
| **Cơ chế cô lập DB** | Fixture `postgres_database` (`tests/auth/conftest.py`) tự động `CREATE DATABASE state6_test_<uuid>` cho mỗi test và `DROP DATABASE ... WITH (FORCE)` sau khi kết thúc |
| **Alembic Migration Chain** | `<base> -> 6a01 -> 6a02 -> 6a03 (head)` (xác minh upgrade/downgrade/re-upgrade không mất dữ liệu Auth & legacy) |

---

## 2. Phân tách Real PostgreSQL Verification vs Golden Seed Verification (`C11`)

| Nhóm kiểm thử | Bộ test | Passed | Failed | Skipped / Blocked | Kết luận |
|---|---|---:|---:|---:|---|
| **A. Real PostgreSQL — Tutor DB & Rate Limiter** | `tests/tutor/test_tutor_postgres.py` | **4** | **0** | **0** | **`VERIFIED`** |
| **B. Real PostgreSQL — Auth, Outbox, Migrations & Practice Grants/API** | `tests/auth/*`, `tests/practice/test_practice_api.py` (không phụ thuộc Golden) | **47** | **0** | **0** | **`VERIFIED`** |
| **C. Golden Private Bundle Verification** | `5` tests trong `tests/auth/test_practice_seed.py` + `1` test trong `tests/practice/test_practice_api.py` | **0** | **0** | **6 (`BLOCKED`)** | **`BLOCKED`** *(thiếu `PRACTICE_GOLDEN_PRIVATE_BUNDLE` / `golden-private.json`)* |
| **TỔNG HỢP REAL POSTGRESQL** | Toàn bộ suites trên PostgreSQL 16 thực | **51** | **0** | **6 (`BLOCKED` — Golden only)** | **`VERIFIED` (ngoại trừ Golden seed)** |

---

## 3. Ma trận Xác minh 15 Hạng mục Phase 2 & `C12`

| # | Hạng mục kiểm tra | Trạng thái | Bằng chứng thực thi trên PostgreSQL 16 |
|---|---|---|---|
| 1 | Docker Desktop readiness | **PASS** | `docker info` OK; container `dsa-state6-pg-test` healthy |
| 2 | PostgreSQL 16 connectivity | **PASS** | `pg_isready` chấp nhận kết nối trên `127.0.0.1:55439` |
| 3 | Alembic migration graph & current revision | **PASS** | `test_migrations.py` & `test_practice_migrations.py` xác minh `6a01 -> 6a02 -> 6a03 (head)` |
| 4 | Authentication API tests | **PASS** | `tests/auth/test_api.py`, `test_core.py`, `test_configuration.py` PASS |
| 5 | Email Outbox tests | **PASS** | `tests/auth/test_outbox.py` (5/5 PASS: Fernet encrypt, rollback, lease recovery, retry) |
| 6 | Practice schema & grants (`practice_grants.sql`) | **PASS** | `test_practice_migrations.py` (4/4 PASS: triggers, draft-before-publish, role separation) |
| 7 | Practice reader role validation (`is_practice_reader`) | **PASS** | `test_practice_api.py` & `test_tutor_postgres.py`: chấp nhận `dsa_practice_api`, từ chối `dsa_practice_content`/superuser (`503 practice_unavailable`) |
| 8 | Real PostgreSQL Tutor Rate Limiter (`PostgresTutorRateLimiter`) | **PASS** | `test_postgres_tutor_rate_limiter_minute_day_atomicity_and_user_isolation` PASS |
| 9 | Concurrent rate-limit requests qua nhiều DB connections (`C12`) | **PASS** | `test_postgres_tutor_rate_limiter_concurrent_multi_connection_cap`: 8 threads × 16 requests với limit `5/min` → chính xác **5 HTTP 200** và **11 HTTP 429** |
| 10 | Minute / Day bucket boundaries (`C12`) | **PASS** | Vượt ngưỡng phút (`2/min`) và vượt ngưỡng ngày (`1/day`) đều trả `429 tutor_rate_limited` kèm `Retry-After >= 1` |
| 11 | Rollback & transaction atomicity (`C12`) | **PASS** | Khi `minute` đạt nhưng `day` vượt ngưỡng trong cùng `with self.sessions.begin()`, exception `429` rollback toàn bộ transaction — bucket phút giữ nguyên `attempts=1` (không bị tăng oan) |
| 12 | User isolation & HMAC namespace separation | **PASS** | User A hết quota không ảnh hưởng User B; `AuthRateLimiter` và `PostgresTutorRateLimiter` dùng chung `public.auth_rate_limits` với 2 HMAC domain độc lập, 0 xung đột |
| 13 | Fail-closed khi PostgreSQL không khả dụng | **PASS** | `test_postgres_tutor_rate_limiter_fails_closed_when_db_unreachable`: trả `503 tutor_rate_limit_unavailable`, không bỏ qua rate limit |
| 14 | Tutor API integration với synthetic public problem fixtures | **PASS** | `test_tutor_api_end_to_end_with_real_postgres_synthetic_problem_and_least_privilege`: login lấy JWT thực → gọi `/modes` & `/assist` qua `dsa_practice_api` → `200`, `Cache-Control: private, no-store`, `0` rò rỉ `reference_source` & hidden testcase |
| 15 | Không cấp quyền ghi Practice Catalog cho Tutor runtime | **PASS** | `INSERT INTO practice.practice_topics` bằng `dsa_practice_api` bị PostgreSQL chặn bằng `DBAPIError` (`InsufficientPrivilege`) |

---

## 4. Kết luận Nghiệm thu State 6.6.1

- Với `43/43` offline/unit/API tests + `4/4` real PostgreSQL Tutor tests + `47/47` real PostgreSQL Auth/Outbox/Practice tests đều **PASS** (`0` failures, `0` live LLM calls), **State 6.6.1** đủ điều kiện nâng trạng thái từ `IMPLEMENTED` lên **`VERIFIED`** trên `docs/STATE_6_PROGRESS_TRACKER.md`.
- 6 kiểm thử phụ thuộc `golden-private.json` được theo dõi tách biệt ở trạng thái **`BLOCKED (Golden private bundle only)`** và không làm sai lệch kết luận xác minh hạ tầng PostgreSQL của State 6.6.1.
