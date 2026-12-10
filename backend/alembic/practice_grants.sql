-- Run as the practice schema owner in a single transaction. See docs/STATE_6_3_1_PRACTICE_SCHEMA.md.

SELECT set_config('practice.api_role', :'practice_api_role', true);
SELECT set_config('practice.worker_role', :'practice_worker_role', true);

DO $$
DECLARE
    api_role text := current_setting('practice.api_role');
    worker_role text := current_setting('practice.worker_role');
BEGIN
    IF coalesce(api_role, '') = '' OR coalesce(worker_role, '') = '' THEN
        RAISE EXCEPTION 'Apply practice grants in a single transaction';
    END IF;
    IF api_role = worker_role
        OR pg_has_role(api_role, current_user, 'MEMBER')
        OR pg_has_role(worker_role, current_user, 'MEMBER')
        OR pg_has_role(api_role, worker_role, 'MEMBER')
        OR pg_has_role(worker_role, api_role, 'MEMBER')
        OR has_schema_privilege(api_role, 'practice', 'CREATE')
        OR has_schema_privilege(worker_role, 'practice', 'CREATE')
        OR has_any_column_privilege(api_role, 'practice.practice_test_cases', 'SELECT')
        OR has_column_privilege(api_role, 'practice.practice_version_languages', 'reference_source', 'SELECT')
        OR has_column_privilege(worker_role, 'practice.practice_version_languages', 'reference_source', 'SELECT')
        OR EXISTS (
            SELECT 1 FROM pg_roles
            WHERE pg_has_role(api_role, oid, 'MEMBER')
              AND (
                  has_any_column_privilege(oid, 'practice.practice_test_cases', 'SELECT')
                  OR has_column_privilege(oid, 'practice.practice_version_languages', 'reference_source', 'SELECT')
              )
        )
    THEN
        RAISE EXCEPTION 'Practice roles must be separate and have no inherited access to private content';
    END IF;
END
$$;

GRANT USAGE ON SCHEMA practice TO :"practice_api_role", :"practice_worker_role";

GRANT SELECT ON
    practice.practice_problems,
    practice.practice_problem_versions,
    practice.practice_topics,
    practice.practice_version_topics,
    practice.practice_public_test_cases
TO :"practice_api_role";

GRANT SELECT (version_id, language, starter_source)
ON practice.practice_version_languages TO :"practice_api_role";

GRANT SELECT (version_id, visibility, position, stdin, expected_stdout)
ON practice.practice_test_cases TO :"practice_worker_role";

GRANT SELECT (id, checker, cpu_limit_ms, memory_limit_kib)
ON practice.practice_problem_versions TO :"practice_worker_role";
