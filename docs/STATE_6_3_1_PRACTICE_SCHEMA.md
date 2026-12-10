# State 6.3.1 · Coding Practice catalog schema

Alembic revision `6a03` extends `6a02`. It adds six catalog tables in the dedicated PostgreSQL `practice` schema. Auth continues to use its existing schema and startup revision check.

- A problem has a stable slug and a nullable pointer to one of its own published versions. Versions carry the statement, difficulty, checker, and limits. A version links to topics, language sources, and ordered testcases. Public and hidden positions are numbered independently.
- Create and edit a draft first. After validating its content, set `published_at` and update the current-version pointer in the same transaction. PostgreSQL prevents subsequent changes to the version or its case, language, and topic links. To revise content, create a new version. To withdraw it, clear the current pointer or archive the problem.
- Language keys are `python3`, `cpp17`, `cpp20`, and `cpp23`. Starter and reference source are separate columns. Runtime qualification and default C++17 selection belong to the execution and editor work.

## Database roles

Run migrations with the trusted Migration/Content role via `AUTH_MIGRATION_DATABASE_URL`. This role owns the new schema and can manage drafts and publication. Create separate runtime logins or use existing scoped logins. Keep them out of the owner role, superuser roles, and any group with broad access to the practice schema. Retain the API role’s existing Auth grants. The bundled local Compose PostgreSQL initialization user has administrative privileges and is unsuitable as the restricted Practice API credential.

After applying `6a03`, apply the grant script using the migration role and actual runtime role names. Supply the database connection through the deployment’s existing secure client configuration.

```sh
psql --single-transaction --set=ON_ERROR_STOP=1 \
  --set=practice_api_role=dsa_api --set=practice_worker_role=dsa_practice_worker \
  --file=backend/alembic/practice_grants.sql
```

The API role reads catalog metadata, starter code, and the `practice.practice_public_test_cases` view. It has no access to the testcase table or the reference source column. The worker role can read testcase inputs and expected outputs for both visibilities and the version’s checker and limits. The grant script rejects prohibited access, including catalog writes by either role, API reads of the testcase table, access to reference source, and worker reads of Auth tables. It checks both inherited grants and privileges reachable through `SET ROLE`. Verify permissions using the actual runtime credentials before enabling Practice. [PostgreSQL view privilege rules](https://www.postgresql.org/docs/16/rules-privileges.html) · [PostgreSQL role privilege checks](https://www.postgresql.org/docs/16/functions-info.html).

For PostgreSQL integration tests, point `AUTH_TEST_POSTGRES_URL` at an isolated test cluster using a login that can create databases and roles. Set `PRACTICE_TEST_PSQL` to the client binary path to exercise the documented `psql` command with the test logins.

## Deployment and recovery

Back up the application database and deploy `6a03` with an application image that recognizes that Alembic head. Keep Practice disabled until the grant checks pass. For application rollback, use the prior application behavior packaged with the deployed revision files and disable the feature. Auth startup rejects an image that knows only `6a02` against a database already at `6a03`. Preserve the expanded schema and its data during routine rollback.
