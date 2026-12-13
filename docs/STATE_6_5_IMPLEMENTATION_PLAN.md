# State 6.5 — Code Execution & Judging

## Baseline and approved scope

The worktree remains on `feat/state-6-coding-workspace`. State 6.4 is at `bf84a34`. Monaco, account-scoped drafts, the public Practice API and revision `6a03` are the starting point. Use a separate Ubuntu 22.04 amd64 VM and self-hosted Judge0 CE for local qualification. A dedicated VPS may be used later for Final. Keep the current PostgreSQL and Mailpit containers, data, volumes, and Golden catalog in place.

The MVP includes an account's paginated Submit history per problem, with language, verdict, timestamp and approved metrics. Dashboard, ranking and the Tutor product belong outside this work. State 6.5.1 is the only phase authorized now. Begin 6.5.2 after the owner reviews qualification. Keep the current branch and worktree, and wait for review before committing or pushing.

The approved MVP offers Python 3 (`python3`, Judge0 runtime 71, Python 3.8.1) and C++17 (`cpp17`, Judge0 runtime 54, GCC 9.2.0 with `-std=c++17`). Judge0 CE 1.13.1 and the qualified image digests stay pinned. The catalog and Workspace offer only these two profiles. Published C++20/C++23 rows and browser drafts retain their original keys and content. New seeds generate two language rows per problem, and repeated seeding checks the active profiles of existing versions.

## Delivery sequence

| Phase | Deliverable and exit criterion |
| --- | --- |
| 6.5.1 | Prepare the separate VM, record upstream release/advisories and image digests, and verify all required runtime, sandbox and deletion checks using synthetic fixtures. Report **BLOCKED** if the VM or a required check is unavailable. [Setup and qualification checklist](STATE_6_5_JUDGE0_SETUP.md) |
| 6.5.2 | Apply additive migration `6a04` on isolated PostgreSQL, verify least-privilege grants, queue constraints, idempotency, leases, fencing and retention. |
| 6.5.3 | Add the Judge0 HTTP adapter and standalone Execution Worker, with qualified runtime mapping, bounded polling, recovery and cleanup. |
| 6.5.4 | Validate Run and Submit ordering, checker behavior, fail-fast, and verdict evidence against the qualified Judge0 instance. |
| 6.5.5 | Implement asynchronous execution APIs and paginated Submit history with account ownership, input bounds and concurrency limits. |
| 6.5.6 | Wire the existing Workspace to capability/status endpoints and show filtered results. Provide a filtered execution result to the existing Tutor integration point. |
| 6.5.7 | Run backend, frontend, privacy, retention and real-stack regression. Record mock, qualification and live test results separately. |

## Architecture and qualification gate

**Workspace → FastAPI with Account JWT → PostgreSQL queue → Execution Worker → private Judge0 CE → filtered result → Workspace.** The existing catalog API remains read-only. Only the worker receives Judge0 credentials and sends user source or test input to the qualified judge. Connections use private transport with peer authentication. The VM has no app database connectivity, host mounts, application credentials or user documents. Public Judge0 endpoints are outside this architecture.

The approved engine is Judge0 CE `v1.13.1` for Linux amd64. Recheck releases and advisories during qualification. Record the network policy, image digests, Ubuntu/kernel/Docker versions, cgroup mode, detected language IDs, compiler versions, per-run limits and cleanup evidence. Verify that the runtime accepts and enforces **262144 KiB** for the eight Golden records before enabling real jobs. A failed security or runtime requirement blocks Judge0 adoption. Python 3.8.1 is end-of-life. Isolation, a private endpoint and short retention remain mandatory, and the runtime age remains a residual risk. [Official release](https://github.com/judge0/judge0/releases/tag/v1.13.1) · [Advisories](https://github.com/judge0/judge0/security/advisories) · [API documentation](https://ce.judge0.com/docs) · [Python release status](https://devguide.python.org/versions/)

## Data, queue and permissions

Migration `6a04` extends `6a03` in a separate `practice_execution` schema. Planned entities:

| Entity | Purpose |
| --- | --- |
| `execution_jobs` | UUID, account, problem/version/language, Run/Submit kind, immutable source snapshot, idempotency key/fingerprint, lifecycle, deadline and timestamps. Composite FKs tie the approved catalog version and language to the request. A partial unique index enforces one active execution per account, including quarantined reservations. |
| `submissions`, `execution_results` | Submit creates its official record in the enqueue transaction, sharing the source snapshot. Results contain safe verdict, output summaries and allowed metrics. |
| `public_testcase_results` | Store only the sanitized result keyed by execution and published public position. |
| Slots, dispatch, cleanup and limit records | Two durable slot rows plus lease/fencing, private per-dispatch Judge0 state, deletion retries and admission throttling. Cleanup for a known judge token remains possible after the owning job or account is deleted. |

- Keep the catalog API DSN and its existing guards. Use a separate execution API login for enqueue and the account-filtered execution projection. The worker can claim/update jobs, read approved catalog metadata and hidden tests, and maintain the private cleanup ledger. API logins cannot read raw hidden cases, reference solutions or judge tokens. The worker cannot read Auth user data or reference solutions. Carefully scoped migrations/content privileges manage objects outside application runtime.
- Default admission limits are one active job per account, 32 jobs waiting globally, and 10 new requests per minute per account. Admission is serialized where the global limit is counted. Transactionally claim a free slot and the oldest job with `FOR UPDATE SKIP LOCKED`, then commit before HTTP. One worker uses at most two slots. The starting defaults are 5 minutes queued, 3 minutes grading, a 30-second lease and a 10-second heartbeat.
- Record dispatch intent and generation before posting. Persist a known token before polling. A recovered worker can resume a known token, or claim work known not to have been sent. After an uncertain POST, do not dispatch again. Fail the visible job and keep its slot/account reservation until the original dispatch is reconciled or the isolated judge is confirmed drained. Fencing blocks stale writes. A token arriving from an obsolete worker can be recorded for deletion only.
- Run data expires 24 hours after acceptance. Submit source and account-linked history persist until hard account deletion, then cascade away. Keep Judge0 retention shorter by deleting completed dispatches and retrying cleanup in the worker's private ledger. Track queue depth, active slots, oldest queued job, heartbeat and cleanup lag without logging code, hidden data, credentials, or provider tokens.
- The current Auth startup check expects an exact Alembic head. Before rollout, prepare a compatible rollback image that knows `6a03` and `6a04` for Auth/catalog. Enable execution only on `6a04`, with the feature flag and a qualified worker heartbeat. On trouble, disable execution and roll back to that compatible image while retaining the additive schema and data.

## API and Workspace

| Endpoint | Contract |
| --- | --- |
| `GET /api/practice/execution-capabilities` | Authenticated readiness and qualified languages. |
| `POST /api/practice/run` and `POST /api/practice/submit` | Accept `{problemId, problemVersionId, language, sourceCode}` and `Idempotency-Key`. Return `202` with execution ID and lifecycle. A repeated equivalent request uses the same execution. A key reused with a different payload returns `409`. |
| `GET /api/practice/executions/{id}` | Owner-only filtered lifecycle/result. Missing, expired and other-owner IDs return `404`. |
| `GET /api/practice/submissions?problemId=…&cursor=…` | Owner-only metadata for that problem, newest first with stable cursor pagination, 20 entries by default. Return language, verdict, timestamp and allowed metrics. |

Use Account JWT and `Cache-Control: private, no-store`. Validate the current offered version, language and UTF-8 source, with 64 KiB source and 512 KiB request limits. Reject extra fields, client-supplied limits, flags, network settings and callback URLs. Use `409` for a newer version or a conflicting active job, `422` for invalid input, `429` for throttling/queue capacity and `503` for unavailable execution.

Run all public examples in stored order, with neither custom stdin nor selected-subset input in the MVP. Submit pins the offered version at admission, grades public then hidden cases by position and stops at the first failure. Compare in the worker using the existing whitespace-token checker or exact bytes. The lifecycle (`queued`, `running`, `completed`, `failed`) is distinct from verdict. Handle AC, WA, CE, RE, TLE, MLE, OLE, internal error, and resource-limit exceeded when the resource type is ambiguous. Require reliable runtime evidence for MLE and OLE.

Judge0 status 5 maps to TLE, status 6 maps to CE and NZEC maps to RE unless independent, trusted evidence identifies the execution and confirms a specific resource limit. A reported memory value equal to its cap, blank stdout or an unrelated guest kernel OOM entry is insufficient. Preserve an internal provider error as a failed execution.

Workspace snapshots code only when the user clicks, guards repeat clicks and polls by account/problem/version/execution. Ignore outdated results and keep drafts independent. Tutor may later read an explicitly requested snapshot and a matching filtered execution result. API, frontend and Tutor never receive hidden inputs, outputs, case counts, raw diagnostics or case-specific metrics. Render public output as text.

## Tests and future files

- PostgreSQL fixtures cover additive migration, catalog/Auth preservation, separate logins, owner isolation, concurrent submissions, queue limits, token cleanup, lease and worker recovery, idempotency races, Run expiry and deletion cascade.
- Synthetic qualification covers both MVP runtimes, actual limits and secure deletion. Worker tests cover verdict classification, checker correctness, fail-fast, ambiguity, restart, and Judge0 unavailability. Real E2E must prove Monaco → API → queue → worker → qualified Judge0 → Workspace for Python 3 and C++17 without leaks. Run backend regression, Vitest, Playwright, and production build.
- After 6.5.1 approval, add the migration and grants in `backend/alembic/`, execution modules/worker under `backend/app/practice/`, and extend Practice HTTP APIs, Workspace types and tests. Keep the State 6.5.1 runbook current. At delivery, create `docs/STATE_6_5_IMPLEMENTATION_REPORT.md` and update Member Quick Start for execution enabled and disabled.
