-- psql -X -1 -v ON_ERROR_STOP=1 as schema owner, after practice_grants.sql.
SELECT set_config('practice.execution_api', :'execution_api_role', true);
SELECT set_config('practice.catalog_api', :'practice_api_role', true);
SELECT set_config('practice.worker', :'practice_worker_role', true);

DO $$
DECLARE
    api text := current_setting('practice.execution_api');
    catalog text := current_setting('practice.catalog_api');
    worker text := current_setting('practice.worker');
    runtime record;
    routine record;
    target text;
BEGIN
    IF api=catalog OR api=worker OR catalog=worker OR '' IN (api,catalog,worker)
       OR (SELECT count(*) FROM pg_roles WHERE rolname IN (api,catalog,worker)) <> 3
       OR current_user <> (SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname='practice_execution')
    THEN RAISE EXCEPTION 'Expected schema owner and three separate logins'; END IF;

    FOR runtime IN SELECT * FROM pg_roles WHERE rolname IN (api,catalog,worker) LOOP
        -- Dedicated logins only. Fail closed on membership including NOINHERIT / SET ROLE.
        IF NOT runtime.rolcanlogin OR runtime.rolsuper OR runtime.rolcreaterole OR runtime.rolcreatedb
           OR runtime.rolreplication OR runtime.rolbypassrls
           OR EXISTS (SELECT FROM pg_auth_members WHERE member=runtime.oid)
           OR has_schema_privilege(runtime.oid,'practice_execution','CREATE')
           OR has_schema_privilege(runtime.oid,'practice','CREATE')
           OR has_column_privilege(runtime.oid,'practice.practice_version_languages','reference_source','SELECT')
           OR (runtime.rolname<>worker AND has_any_column_privilege(
                runtime.oid,'practice.practice_test_cases','SELECT'))
           OR EXISTS (
                SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE c.relkind IN ('r','v','p','m') AND
                (n.nspname IN ('practice_execution','practice')
                 OR (n.nspname='public' AND starts_with(c.relname,'auth_')))
                AND (has_any_column_privilege(runtime.oid,c.oid,'INSERT,UPDATE,REFERENCES')
                     OR has_table_privilege(runtime.oid,c.oid,'DELETE,TRUNCATE,TRIGGER')
                     OR ((n.nspname<>'practice' OR runtime.rolname=api)
                         AND has_any_column_privilege(runtime.oid,c.oid,'SELECT')))
           )
        THEN RAISE EXCEPTION 'Unsafe execution role privileges'; END IF;
    END LOOP;

    FOR routine IN SELECT p.oid,p.proname FROM pg_proc p
        WHERE p.pronamespace='practice_execution'::regnamespace
    LOOP
        target := CASE
            WHEN routine.proname IN ('enqueue','read_execution','history') THEN api
            WHEN routine.proname IN ('claim','heartbeat','begin_dispatch','record_token','complete_case',
                 'finish','maintain','take_cleanup','confirm_deleted','queue_health') THEN worker
        END;
        IF EXISTS (SELECT FROM pg_roles r WHERE r.rolname IN (api,catalog,worker)
                   AND r.rolname IS DISTINCT FROM target AND has_function_privilege(r.oid,routine.oid,'EXECUTE'))
        THEN RAISE EXCEPTION 'Unexpected execution function grant'; END IF;
        IF target IS NOT NULL THEN
            EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO %I',routine.oid::regprocedure,target);
        END IF;
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA practice_execution TO :"execution_api_role", :"practice_worker_role";

-- The engine verifies the admitted profile on the pinned version. Only identifiers are needed.
GRANT SELECT (version_id, language)
ON practice.practice_version_languages TO :"practice_worker_role";
