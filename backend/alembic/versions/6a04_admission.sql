-- One short READ COMMITTED transaction per admission. Count only committed new requests.
CREATE FUNCTION practice_execution.enqueue(
    owner_id uuid, problem uuid, version uuid, profile text, action text, source text, idem text
) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
DECLARE
    prior execution_jobs%ROWTYPE;
    accepted timestamptz;
    result_id uuid;
    digest bytea;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'admission_requires_read_committed';
    END IF;
    IF owner_id IS NULL OR problem IS NULL OR version IS NULL
       OR coalesce(profile,'') NOT IN ('python3','cpp17') OR coalesce(action,'') NOT IN ('run','submit')
       OR octet_length(coalesce(source,'')) NOT BETWEEN 1 AND 65536
       OR octet_length(coalesce(idem,'')) NOT BETWEEN 1 AND 256 THEN
        RAISE EXCEPTION 'invalid_request';
    END IF;
    digest := sha256(convert_to(jsonb_build_array(problem,version,profile,action,source)::text,'UTF8'));
    PERFORM pg_advisory_xact_lock(6502, 1);
    PERFORM expire_jobs();
    accepted := clock_timestamp();
    SELECT * INTO prior FROM execution_jobs WHERE account_id=owner_id AND request_key=idem FOR UPDATE;
    IF FOUND THEN
        IF prior.kind='run' AND prior.accepted_at <= accepted - interval '24 hours' THEN
            DELETE FROM execution_jobs WHERE id=prior.id;
        ELSIF prior.fingerprint=digest THEN
            RETURN prior.id;
        ELSE
            RAISE EXCEPTION 'idempotency_conflict';
        END IF;
    END IF;
    PERFORM 1 FROM practice.practice_problems p
        JOIN practice.practice_version_languages l ON l.version_id=p.published_version_id
        WHERE p.id=problem AND p.archived_at IS NULL AND p.published_version_id=version
          AND l.language=profile FOR SHARE OF p;
    IF NOT FOUND THEN RAISE EXCEPTION 'version_unavailable'; END IF;

    IF EXISTS (SELECT FROM execution_jobs WHERE account_id=owner_id
               AND (state IN ('queued','running') OR quarantined))
       OR EXISTS (SELECT FROM slots WHERE account_id=owner_id) THEN
        RAISE EXCEPTION 'account_busy';
    END IF;
    IF (SELECT count(*) FROM execution_jobs WHERE account_id=owner_id
        AND accepted_at > accepted - interval '1 minute') >= 10 THEN
        RAISE EXCEPTION 'rate_limited';
    END IF;
    IF (SELECT count(*) FROM execution_jobs WHERE state='queued') >= 32 THEN
        RAISE EXCEPTION 'queue_full';
    END IF;
    INSERT INTO execution_jobs(account_id,problem_id,version_id,language,kind,source_code,
                               request_key,fingerprint,accepted_at)
        VALUES (owner_id,problem,version,profile,action,source,idem,digest,accepted)
        RETURNING id INTO result_id;
    IF action='submit' THEN
        INSERT INTO submissions(job_id) VALUES (result_id);
    END IF;
    RETURN result_id;
END $$;

-- The trusted API binds owner_id from the verified Account JWT, never from the request body.
CREATE FUNCTION practice_execution.read_execution(owner_id uuid, execution_id uuid)
RETURNS TABLE(id uuid, problem_id uuid, version_id uuid, kind text, language text,
              accepted_at timestamptz, state text, verdict text, runtime_ms int, memory_kib int, examples jsonb)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
    SELECT j.id,j.problem_id,j.version_id,j.kind,j.language::text,j.accepted_at,j.state,
           r.verdict,r.runtime_ms,r.memory_kib,
           coalesce((SELECT jsonb_agg(jsonb_build_object(
               'position',p.position,'verdict',p.verdict,'output',p.output_summary,
               'runtime_ms',p.runtime_ms,'memory_kib',p.memory_kib) ORDER BY p.position)
               FROM public_testcase_results p WHERE p.job_id=j.id AND j.state='completed'), '[]'::jsonb)
    FROM execution_jobs j LEFT JOIN execution_results r ON r.job_id=j.id
    WHERE j.account_id=owner_id AND j.id=execution_id
      AND (j.kind='submit' OR j.accepted_at > statement_timestamp()-interval '24 hours')
$$;

CREATE FUNCTION practice_execution.history(owner_id uuid, problem uuid,
    before_time timestamptz DEFAULT NULL, before_id uuid DEFAULT NULL, page_size int DEFAULT 20)
RETURNS TABLE(id uuid, language text, accepted_at timestamptz, state text, verdict text,
              runtime_ms int, memory_kib int)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, practice_execution, pg_temp AS $$
    SELECT j.id,j.language::text,j.accepted_at,j.state,r.verdict,r.runtime_ms,r.memory_kib
    FROM execution_jobs j JOIN submissions s ON s.job_id=j.id
    LEFT JOIN execution_results r ON r.job_id=j.id
    WHERE j.account_id=owner_id AND j.problem_id=problem AND j.kind='submit'
      AND ((before_time IS NULL AND before_id IS NULL) OR (j.accepted_at,j.id)<(before_time,before_id))
    ORDER BY j.accepted_at DESC,j.id DESC LIMIT least(100,greatest(1,coalesce(page_size,20)))
$$;
