CREATE FUNCTION practice_execution.begin_dispatch(execution_id uuid, fence bigint, scope text, pos int)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE j execution_jobs%ROWTYPE; intent uuid;
BEGIN
    j := guard_lease(execution_id,fence);
    IF (j.kind='run' AND scope <> 'public') OR NOT EXISTS (
        SELECT FROM practice.practice_test_cases WHERE version_id=j.version_id AND visibility=scope AND position=pos
    ) THEN RAISE EXCEPTION 'invalid_case'; END IF;
    PERFORM 1 FROM slots WHERE job_id=j.id AND dispatch_id IS NULL FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'dispatch_outstanding'; END IF;
    INSERT INTO dispatches(job_id,generation) VALUES (j.id,fence) RETURNING id INTO intent;
    INSERT INTO case_progress(job_id,visibility,position,dispatch_id) VALUES (j.id,scope,pos,intent);
    UPDATE slots SET dispatch_id=intent WHERE job_id=j.id;
    RETURN intent;
END $$;

-- False means cleanup only. The caller MUST commit even on false.
CREATE FUNCTION practice_execution.record_token(execution_id uuid, fence bigint, intent uuid, provider_token text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE j execution_jobs%ROWTYPE; d dispatches%ROWTYPE; active boolean;
BEGIN
    SELECT * INTO j FROM execution_jobs WHERE id=execution_id FOR UPDATE;
    PERFORM 1 FROM slots WHERE dispatch_id=intent FOR UPDATE;
    SELECT * INTO d FROM dispatches WHERE id=intent FOR UPDATE;
    IF NOT FOUND OR d.generation IS DISTINCT FROM fence OR coalesce(octet_length(provider_token),0) NOT BETWEEN 1 AND 512
       OR (d.job_id IS NOT NULL AND d.job_id IS DISTINCT FROM execution_id)
       OR (d.token IS NOT NULL AND d.token<>provider_token) THEN RAISE EXCEPTION 'invalid_intent'; END IF;
    active := coalesce(j.state='running' AND j.generation=fence AND j.lease_until>clock_timestamp()
                       AND d.cleanup_at IS NULL AND d.job_id=j.id,false);
    IF d.token IS NOT NULL THEN RETURN active; END IF;
    IF NOT active AND j.state='running' AND j.generation=fence THEN
        PERFORM expire_jobs();
    END IF;
    UPDATE dispatches SET token=provider_token,
        cleanup_at=CASE WHEN active THEN NULL ELSE clock_timestamp() END WHERE id=intent;
    RETURN active;
EXCEPTION WHEN unique_violation THEN
    RAISE EXCEPTION 'token_conflict';
END $$;

CREATE FUNCTION practice_execution.complete_case(execution_id uuid, fence bigint, intent uuid,
    outcome text, public_output text DEFAULT NULL, elapsed_ms int DEFAULT NULL, peak_kib int DEFAULT NULL)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE j execution_jobs%ROWTYPE; item case_progress%ROWTYPE;
BEGIN
    j := guard_lease(execution_id,fence);
    IF outcome NOT IN ('AC','WA','CE','RE','TLE','MLE','OLE','RESOURCE_LIMIT','INTERNAL_ERROR')
       OR octet_length(public_output)>65536 OR elapsed_ms<0 OR peak_kib<0 THEN
        RAISE EXCEPTION 'invalid_case_result';
    END IF;
    UPDATE slots SET dispatch_id=NULL WHERE job_id=j.id AND dispatch_id=intent;
    IF NOT FOUND OR outcome IS NULL THEN RAISE EXCEPTION 'invalid_intent'; END IF;
    UPDATE dispatches SET cleanup_at=clock_timestamp() WHERE id=intent AND token IS NOT NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'token_required'; END IF;
    UPDATE case_progress SET verdict=outcome WHERE job_id=j.id AND dispatch_id=intent RETURNING * INTO item;
    IF NOT FOUND THEN RAISE EXCEPTION 'invalid_intent'; END IF;
    IF item.visibility='public' THEN
        INSERT INTO public_testcase_results(job_id,version_id,position,verdict,output_summary,runtime_ms,memory_kib)
            VALUES (j.id,j.version_id,item.position,outcome,public_output,elapsed_ms,peak_kib);
    ELSIF public_output IS NOT NULL OR elapsed_ms IS NOT NULL OR peak_kib IS NOT NULL THEN
        RAISE EXCEPTION 'private_case_payload';
    END IF;
END $$;

-- Lease deletion attempts separately. Failure, timeout or a crashed cleaner leaves a retry.
CREATE FUNCTION practice_execution.take_cleanup()
RETURNS TABLE(intent_id uuid,provider_token text,attempt int) LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
    UPDATE dispatches SET attempts=attempts+1,cleanup_at=clock_timestamp()+interval '30 seconds'
    WHERE id=(SELECT id FROM dispatches WHERE cleanup_at<=clock_timestamp() AND token IS NOT NULL
              ORDER BY cleanup_at,id LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id,token,attempts
$$;

CREATE FUNCTION practice_execution.release_intent(intent uuid, expected_attempt int)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE target uuid; released boolean;
BEGIN
    SELECT job_id INTO target FROM dispatches WHERE id=intent;
    PERFORM 1 FROM execution_jobs WHERE id=target FOR UPDATE;
    UPDATE slots SET dispatch_id=NULL,job_id=NULL,account_id=NULL WHERE dispatch_id=intent;
    released := FOUND;
    DELETE FROM dispatches WHERE id=intent AND cleanup_at IS NOT NULL
        AND ((expected_attempt IS NULL AND token IS NULL)
          OR (token IS NOT NULL AND expected_attempt=attempts AND attempts>0));
    IF NOT FOUND THEN RAISE EXCEPTION 'cleanup_lost'; END IF;
    UPDATE execution_jobs SET quarantined=false WHERE released AND id=target AND quarantined;
END $$;

-- Call only after confirmed provider deletion or 404.
CREATE FUNCTION practice_execution.confirm_deleted(intent uuid, attempt int)
RETURNS void LANGUAGE plpgsql STRICT SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
BEGIN
    PERFORM release_intent(intent,attempt);
END $$;

-- Unknown POSTs need operator reconciliation. Neither API nor worker has this privilege.
CREATE FUNCTION practice_execution.confirm_drained(intent uuid)
RETURNS void LANGUAGE plpgsql STRICT SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
BEGIN
    PERFORM release_intent(intent,NULL);
END $$;
