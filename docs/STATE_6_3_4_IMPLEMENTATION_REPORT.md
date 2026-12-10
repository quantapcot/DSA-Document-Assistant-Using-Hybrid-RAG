# State 6.3.4 implementation report

## 1. Overview

State 6.3.4 exposes the read-only Coding Practice catalog through the existing FastAPI application. The starting commit was `6653e0c`, which contains the eight Golden problems. The routes reuse the catalog service and Alembic revision `6a03`.

## 2. API endpoints

| Endpoint | Query or path parameters | Successful response |
| --- | --- | --- |
| `GET /api/practice/problems` | Optional `q`, `difficulty` and `topic`. `page` defaults to 1 and `page_size` defaults to 20, with a maximum of 50. | `{items, total, page, page_size}`. Search matches title or slug case-insensitively. Filters combine and results sort by title then slug. |
| `GET /api/practice/problems/{slug}` | Published problem slug. | The current published version, including statement, input/output format, constraints, limits, topics, language-specific starter code and explained public examples. |
| `GET /api/practice/topics` | None. | An array of `{slug, label, problem_count}` sorted by slug. A single grouped catalog query counts the active published versions and omits topics with no available problems. |

Errors use the Auth envelope `{"detail":{"code":"…","message":"…"}}`. A missing or invalid token returns `401 invalid_access_token`. An insufficient account role returns `403 forbidden`. A missing, archived, unpublished or withdrawn problem returns `404 problem_not_found`. Invalid list query parameters return `422 invalid_input`. Missing credentials, rejected database roles and catalog database failures return `503 practice_unavailable`. Auth service availability retains the existing `503 auth_unavailable` behavior. Practice route responses carry `Cache-Control: private, no-store`.

## 3. Authentication integration

Every Practice endpoint reuses `require_role(Role.USER, Role.ADMIN)` and the `AccountBearer` security scheme. The Auth dependency checks the access JWT and its account session. Study Session tokens cannot authorize Practice requests.

## 4. Database connection and role configuration

Set `PRACTICE_API_DATABASE_URL` in the backend process environment or the existing backend settings file. Use a PostgreSQL DSN with the `postgresql+psycopg` driver and a dedicated Practice API login.

```dotenv
PRACTICE_API_DATABASE_URL=postgresql+psycopg://dsa_practice_api:<url-encoded-password>@postgres:5432/dsa_auth
```

The schema owner provisions this login using the existing Practice grant script. Run it with the dedicated login name as `practice_api_role` and the configured worker role as `practice_worker_role`. Reserve Auth, Worker and Migration/Content credentials for their existing purposes. [Role setup and grants](STATE_6_3_1_PRACTICE_SCHEMA.md#database-roles).

The app lifespan creates a separate connection pool and disposes it on shutdown. The pool uses read-only PostgreSQL transactions. Before running catalog queries, the app checks that the effective role is the actual login and evaluates its privileges and roles reachable through `SET ROLE`. A superuser, catalog owner or login with Auth user reads, catalog writes, raw testcase reads or reference solution access is rejected. A missing or unusable Practice credential leaves the other application routes available.

## 5. Hidden testcase security

The catalog reads public examples from `practice.practice_public_test_cases`. It selects the language and starter code columns explicitly. Practice response schemas contain public catalog fields, starter code and public examples. Database failures and validation errors are returned as generic messages. Logs include error classes or the role rejection event, so SQL parameters and credentials stay out of those error messages.

The integration tests use real API, Worker and Migration/Content logins. The API connection is verified as the dedicated read-only login. PostgreSQL denies its direct reads of the testcase table and `reference_source` with SQLSTATE `42501`.

## 6. Files created and modified

| File | Responsibility |
| --- | --- |
| `backend/app/api/routes/practice.py` | Three protected routes, typed responses, normalized errors and cache headers. |
| `backend/app/practice/database.py` | Separate pool lifecycle, read-only transactions and role verification. |
| `backend/app/practice/catalog.py` | Grouped topic counts for current published problems. |
| `backend/app/practice/schemas.py` | Topic summary and OpenAPI descriptions for query fields. |
| `backend/app/core/config.py`, `backend/.env.example` | Optional Practice credential configuration and documentation. |
| `backend/app/main.py` | Production router and lifespan registration. |
| `backend/requirements.txt` | FastAPI minimum 0.115, the first release with native Pydantic query parameter models. [FastAPI query parameter models](https://fastapi.tiangolo.com/tutorial/query-param-models/). |
| `tests/practice/test_practice_api.py` | HTTP, Auth, PostgreSQL permission and OpenAPI verification. |
| `docs/STATE_6_3_4_IMPLEMENTATION_REPORT.md` | Implementation and verification report. |

## 7. Test commands and results

The test runs used Python 3.13.13, FastAPI 0.166.0 and an isolated PostgreSQL 16.16 cluster. In these PowerShell commands, `$python` is `C:/Program Files/Python313/python.exe` and `$scratch` is the temporary test directory. `AUTH_TEST_POSTGRES_URL` points to the test cluster. `PRACTICE_TEST_PSQL`, `PRACTICE_GOLDEN_PRIVATE_BUNDLE` and `PRACTICE_GOLDEN_CXX` supply the PostgreSQL client, the private Golden fixture and the local compiler.

```powershell
& $python -m pytest -q --tb=short -rs tests/practice/test_practice_api.py --basetemp (Join-Path $scratch 'api-final')
& $python -m pytest -q --tb=short -rs tests/auth tests/practice/test_schemas.py tests/integration/test_study_sessions.py --basetemp (Join-Path $scratch 'regression')
& $python -m pytest -q --tb=short -rs tests/auth/test_backend_warmup.py tests/auth/test_study_compatibility.py --basetemp (Join-Path $scratch 'lifespan-final')
```

| Run | Passed | Failed | Skipped | Duration |
| --- | ---: | ---: | ---: | ---: |
| Practice HTTP API, database permissions and Swagger | 5 | 0 | 0 | 33.21 s |
| Auth, Practice schemas, Golden seed and Study Sessions regression | 72 | 0 | 0 | 186.03 s |
| Final lifespan, Auth and Study Session compatibility repeat | 4 | 0 | 0 | 11.11 s |

The focused API run retrieved all eight seeded details and exercised search, pagination, topic counts, private data boundaries, Auth roles and fail-closed configuration. It also verified that a privileged login using a switched effective role is rejected. The broad regression started before that final login-identity check was added. The focused API suite and four application lifecycle tests ran again with the final check in place. In total, 77 distinct tests passed. The broad regression emitted 15 existing dependency and Windows path deprecation warnings.

## 8. Swagger verification

`/docs` serves the Swagger UI entry page and points to `/openapi.json`. The OpenAPI contract lists the three operations under **Coding Practice**, with account bearer security, query constraints, the response schemas and the applicable error statuses.

## 9. Known limitations

The deployment environment requires the dedicated Practice login and the Golden data import described in [State 6.3.3](STATE_6_3_3_IMPLEMENTATION_REPORT.md). This verification uses isolated PostgreSQL databases. The Problem Bank UI belongs to State 6.3.5. Code execution and submissions belong to later states.

## 10. Conclusion

**PASS. State 6.3.4 is ready for review before State 6.3.5.** The HTTP contracts, Auth integration, read-only Practice role, testcase privacy and application compatibility passed on PostgreSQL 16.16.
