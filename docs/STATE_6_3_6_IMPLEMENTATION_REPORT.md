# State 6.3.6 — Privacy & Integration Testing

## Scope and baseline

This audit used `feat/state-6-coding-practice` at `bc28aea`, the Docker Handoff commit included in GitHub `main` at the time of verification. The clean test resources were separate from the existing development database, Docker volumes, Golden catalog and study-session directories. Only the end-to-end tests and this report changed.

| Prior state | Evidence reused |
| --- | --- |
| 6.3.1 | The versioned Practice schema, PostgreSQL 16 production grant script, separate runtime logins, and rollback guidance. [Schema report](STATE_6_3_1_PRACTICE_SCHEMA.md) |
| 6.3.2 | 66 distinct passing checks covering catalog projections, grant restrictions, migration round trip and Auth/Study Session compatibility. [Model and catalog report](STATE_6_3_2_IMPLEMENTATION_REPORT.md) |
| 6.3.3 | Golden bundle digest and coverage, 352 reference runs, 32 starter smoke runs, and seed conflict, idempotency and rollback coverage. [Seed report](STATE_6_3_3_IMPLEMENTATION_REPORT.md) |
| 6.3.4 | Authenticated HTTP contracts, protected projections, least-privilege role validation, and fail-closed API responses. [API report](STATE_6_3_4_IMPLEMENTATION_REPORT.md) |
| 6.3.5 | 62 Vitest and 18 mock browser tests, including the Practice Bank, detail, cache isolation and responsive layout. [Frontend report](STATE_6_3_5_IMPLEMENTATION_REPORT.md) |

## Privacy and authorization

| Check | Result |
| --- | --- |
| Practice API database role | **PASS.** PostgreSQL denies direct access to the raw testcase table and the reference column. The API reads public examples through the available version's public view and projects starter source separately. |
| Worker and Content roles | **PASS.** Separate-login tests check that the worker can read the assigned testcase and limit columns and cannot read Auth user data or reference source. Runtime catalog writes are denied. Content owns Practice and ran the seed. The tests cover excessive privileges reachable by membership. |
| Account entry point | **PASS.** Anonymous requests get `401 invalid_access_token` and private, non-cacheable responses. Invalid Account JWTs and Study Session tokens are rejected. USER and ADMIN tokens can read Practice. The browser shows the sign-in gate for an anonymous user. |
| Response and UI | **PASS.** All eight seeded details passed backend comparison against the public manifest and restricted projections. The real browser checks the public shape, sample stdin/stdout and exact starter text for all four languages on Binary Search. |
| Missing or unusable Practice connection | **PASS.** Both authenticated list requests receive `503 practice_unavailable` with `Cache-Control: private, no-store` from a second real FastAPI instance without the Practice DSN. The UI displays both errors and the same account can still open its account page. The focused backend suite also covers unreachable and overly privileged connections. |
| Application logs | **PASS.** The scoped log scan covered both FastAPI instances, the email worker, PostgreSQL and Vite. It found no matches for 24 seeded reference/private testcase markers, generated test credentials, JWTs or verification-link tokens. The Auth audit deliberately records event and opaque account/session IDs. The isolated Mailpit inbox stores the generated verification email for the test. |

## Real integration and Quick Start

PostgreSQL **16.16** ran on a fresh loopback cluster. The full FastAPI entry point, the Auth email worker, Mailpit **1.34.1**, Vite and an Edge browser ran as separate local processes. The test used fresh keys and distinct database logins. Qdrant used separate local storage, and model downloads were disabled because the catalog tests cover Auth and Practice. No existing development ports, databases or volumes were used.

1. Migration reached `6a03 (head)`, and `alembic check` reported no changes. Ran the role/ownership SQL from Member Quick Start and the repository's grant script.
2. Seed dry-run reported 8 creates. Apply created 8 problems with **32 language records, 24 public examples and 64 private testcases**. The final dry-run returned 8 skips.
3. Real Playwright registered an account, obtained the verification email from Mailpit, verified the account from the browser, and signed in. Practice displayed all eight Golden problems. The test searched for `binary`, narrowed by topic and difficulty, opened Binary Search, and checked three public examples and Python 3, C++17, C++20 and C++23 starters.
4. A separate real browser test retained the existing Auth lifecycle coverage with refresh, logout, and password changes. The existing offline accessibility test also ran.
5. The final Practice case rerun verified the current assertions with the same isolated process setup. The temporary processes were stopped after each run.

| Run | Result |
| --- | --- |
| Focused backend API, role, migration and catalog regression on PostgreSQL | **12 passed** |
| Vitest / Mock Service Worker | **62 passed** |
| Playwright mock (Edge, desktop/tablet/mobile) | **18 passed** on the final single-worker run |
| Playwright real (Edge) | **3 passed**. Final targeted Practice case **1 passed** |
| Frontend TypeScript lint | **PASS** |
| Frontend production build | **PASS**, with the existing Vite large-chunk warning |
| Compose file validation | **PASS** for auth-dev and full stack with the Qdrant override, using a disposable config |

Representative commands, with test-only environment variables supplied to each process:

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m alembic -c backend/alembic.ini current
python -m alembic -c backend/alembic.ini check
python -m pytest -q --tb=short -rs -p no:cacheprovider tests/practice/test_practice_api.py tests/auth/test_practice_migrations.py tests/auth/test_practice_catalog.py
```

The pytest run needs `AUTH_TEST_POSTGRES_URL`, `PRACTICE_TEST_PSQL`, `PRACTICE_GOLDEN_PRIVATE_BUNDLE` and `PRACTICE_GOLDEN_CXX`. Use a dedicated PostgreSQL test cluster and leave the live browser settings out of the pytest environment.

From `frontend/web`:

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run build
$env:PLAYWRIGHT_CHANNEL = 'msedge'
npm.cmd run test:e2e -- --workers=1
```

The first Playwright invocation is mock when the real-stack URL variables are absent. For the isolated real run, set `E2E_WEB_URL` to the started Vite origin, `E2E_BACKEND_URL` to the healthy FastAPI origin used by Vite's proxy, and `E2E_MAIL_URL` to the isolated inbox. Set `E2E_PRACTICE_GOLDEN=1` and `E2E_PRACTICE_UNAVAILABLE_URL` to the second FastAPI instance. The second instance shares the isolated Auth configuration and starts with an empty `PRACTICE_API_DATABASE_URL`. Then run `npm.cmd run test:e2e -- --workers=1`. The new Practice case is opt-in so the Auth-only real suite can still run without a Golden catalog.

## Corrections and exclusions

- Added a repeatable real-stack Practice scenario to `frontend/web/e2e/auth.real.spec.ts`. It reuses the Auth registration and Mailpit helpers, uses the actual API responses, and forwards Practice requests in the error phase to the real unavailable instance. No production code or grants needed changes.
- The first Playwright mock run with two workers reached 17/18. A desktop Chat test timed out while waiting for its document availability badge. The sequential run passed. An initial backend test run inherited the real browser's explicit CORS origins and got four CSRF failures at the fixture's default origin. The focused rerun used the fixture's own environment. Neither diagnostic required a product fix.
- **Full Docker runtime not run.** Docker Desktop's Linux engine pipe was unavailable. The Docker CLI resolved both Compose configurations, but image build, Nginx, Compose health orchestration and the temporary Docker seed-port override were not exercised at runtime in this audit. The native stack exercised the Quick Start sequence for migration, grants, seed, backend, worker, frontend and browser verification.
- No end-to-end retrieval model or Groq call was needed for the catalog audit. Vite dev served the real browser flow, and the production bundle was built separately.

## Conclusion

**PASS — State 6.3 is ready for State 6.4 review.** The Practice privacy boundaries and Golden journey passed with a real account, PostgreSQL, email worker and browser. Full Docker runtime remains unverified in this session. State 6.4 has not started.
