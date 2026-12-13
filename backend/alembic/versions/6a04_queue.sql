-- Always lock job, slot, then dispatch. No transaction spans provider I/O.
CREATE FUNCTION practice_execution.guard_lease(execution_id uuid, fence bigint)
RETURNS practice_execution.execution_jobs LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE j execution_jobs%ROWTYPE;
BEGIN
    SELECT * INTO j FROM execution_jobs WHERE id=execution_id FOR UPDATE;
    IF NOT FOUND OR j.state <> 'running' OR j.generation IS DISTINCT FROM fence
       OR j.lease_until <= clock_timestamp() THEN RAISE EXCEPTION 'lease_lost'; END IF;
    RETURN j;
END $$;

CREATE FUNCTION practice_execution.abandon(execution_id uuid)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE intent uuid;
BEGIN
    SELECT dispatch_id INTO intent FROM slots WHERE job_id=execution_id FOR UPDATE;
    IF intent IS NULL THEN
        UPDATE slots SET job_id=NULL,account_id=NULL WHERE job_id=execution_id;
        RETURN false;
    END IF;
    -- The provider might still be running. Keep the slot until reconciliation.
    UPDATE dispatches SET cleanup_at=coalesce(cleanup_at,clock_timestamp()) WHERE id=intent;
    RETURN true;
END $$;

CREATE FUNCTION practice_execution.before_purge() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
BEGIN
    PERFORM abandon(OLD.id);
    RETURN OLD;
END $$;
CREATE TRIGGER detach_execution BEFORE DELETE ON practice_execution.execution_jobs
FOR EACH ROW EXECUTE FUNCTION practice_execution.before_purge();

CREATE FUNCTION practice_execution.expire_jobs() RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE expired uuid; hold boolean;
BEGIN
    FOR expired IN
        SELECT j.id FROM execution_jobs j
        LEFT JOIN slots s ON s.job_id=j.id LEFT JOIN dispatches d ON d.id=s.dispatch_id
        WHERE (j.state='queued' AND j.accepted_at <= clock_timestamp()-interval '5 minutes')
           OR (j.state='running' AND (j.deadline <= clock_timestamp()
               OR (j.lease_until <= clock_timestamp() AND d.id IS NOT NULL AND d.token IS NULL)))
        FOR UPDATE OF j SKIP LOCKED
    LOOP
        hold := abandon(expired);
        UPDATE execution_jobs SET state='failed',finished_at=clock_timestamp(),lease_until=NULL,
                                  quarantined=hold WHERE id=expired;
        INSERT INTO execution_results(job_id,verdict) VALUES (expired,'INTERNAL_ERROR');
    END LOOP;
END $$;

CREATE FUNCTION practice_execution.maintain() RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
BEGIN
    PERFORM expire_jobs();
    DELETE FROM execution_jobs WHERE id IN (
        SELECT id FROM execution_jobs WHERE kind='run'
        AND accepted_at <= clock_timestamp()-interval '24 hours'
        ORDER BY accepted_at LIMIT 500 FOR UPDATE SKIP LOCKED
    );
END $$;

CREATE FUNCTION practice_execution.claim()
RETURNS TABLE(execution_id uuid, fence bigint, profile text, version uuid, action text,
              source text, deadline_at timestamptz, lease_end timestamptz,
              intent_id uuid, provider_token text, progress jsonb)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE j execution_jobs%ROWTYPE; slot_number int; tick timestamptz;
BEGIN
    PERFORM expire_jobs();
    -- Resume a known token or a checkpoint with no outstanding POST. Never repeat an uncertain POST.
    SELECT q.* INTO j FROM execution_jobs q JOIN slots s ON s.job_id=q.id
        LEFT JOIN dispatches d ON d.id=s.dispatch_id
        WHERE q.state='running' AND q.lease_until<=clock_timestamp() AND q.deadline>clock_timestamp()
          AND (s.dispatch_id IS NULL OR d.token IS NOT NULL)
        ORDER BY q.accepted_at,q.id LIMIT 1 FOR UPDATE OF q,s SKIP LOCKED;
    IF NOT FOUND THEN
        SELECT q.* INTO j FROM execution_jobs q
            WHERE q.state='queued' AND q.accepted_at>clock_timestamp()-interval '5 minutes'
            ORDER BY q.accepted_at,q.id LIMIT 1 FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN RETURN; END IF;
        SELECT id INTO slot_number FROM slots WHERE job_id IS NULL AND dispatch_id IS NULL
            ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN RETURN; END IF;
        UPDATE slots SET job_id=j.id,account_id=j.account_id WHERE id=slot_number;
    END IF;
    tick := clock_timestamp();
    IF (j.state='queued' AND j.accepted_at<=tick-interval '5 minutes') OR j.deadline<=tick THEN
        RAISE EXCEPTION 'claim_expired';
    END IF;
    UPDATE execution_jobs SET state='running',generation=generation+1,heartbeat_at=tick,
        started_at=coalesce(started_at,tick),deadline=coalesce(deadline,tick+interval '3 minutes'),
        lease_until=least(tick+interval '30 seconds',deadline)
        WHERE id=j.id RETURNING * INTO j;
    RETURN QUERY SELECT j.id,j.generation,j.language::text,j.version_id,j.kind,j.source_code,
        j.deadline,j.lease_until,s.dispatch_id,d.token,
        coalesce((SELECT jsonb_agg(jsonb_build_object('visibility',p.visibility,'position',p.position,
            'verdict',p.verdict) ORDER BY p.visibility DESC,p.position)
            FROM case_progress p WHERE p.job_id=j.id),'[]'::jsonb)
        FROM slots s LEFT JOIN dispatches d ON d.id=s.dispatch_id WHERE s.job_id=j.id;
END $$;

CREATE FUNCTION practice_execution.heartbeat(execution_id uuid, fence bigint)
RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE tick timestamptz; renewed timestamptz;
BEGIN
    PERFORM guard_lease(execution_id,fence);
    tick := clock_timestamp();
    UPDATE execution_jobs SET heartbeat_at=tick,lease_until=least(tick+interval '30 seconds',deadline)
        WHERE id=execution_id AND lease_until>tick RETURNING lease_until INTO renewed;
    IF NOT FOUND THEN RAISE EXCEPTION 'lease_lost'; END IF;
    RETURN renewed;
END $$;

CREATE FUNCTION practice_execution.finish(execution_id uuid, fence bigint, outcome text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE hold boolean;
BEGIN
    PERFORM guard_lease(execution_id,fence);
    hold := abandon(execution_id);
    IF hold AND outcome <> 'INTERNAL_ERROR' THEN RAISE EXCEPTION 'dispatch_outstanding'; END IF;
    UPDATE execution_jobs SET state=CASE WHEN outcome='INTERNAL_ERROR' THEN 'failed' ELSE 'completed' END,
        finished_at=clock_timestamp(),lease_until=NULL,quarantined=hold WHERE id=execution_id;
    -- Only aggregate public measurements. No provider message or hidden metrics.
    INSERT INTO execution_results(job_id,verdict,runtime_ms,memory_kib)
        SELECT execution_id,outcome,max(runtime_ms),max(memory_kib)
        FROM public_testcase_results WHERE job_id=execution_id;
END $$;

CREATE FUNCTION practice_execution.queue_health()
RETURNS TABLE(waiting bigint,occupied bigint,oldest timestamptz,last_heartbeat timestamptz,
              cleanup_due timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
    SELECT count(*) FILTER (WHERE state='queued'),
        (SELECT count(*) FROM slots WHERE job_id IS NOT NULL OR dispatch_id IS NOT NULL),
        min(accepted_at) FILTER (WHERE state='queued'),max(heartbeat_at),
        (SELECT min(created_at) FROM dispatches WHERE cleanup_at IS NOT NULL)
    FROM execution_jobs
$$;
