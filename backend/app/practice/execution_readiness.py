"""Share worker readiness through a private, connection-scoped PostgreSQL heartbeat."""

from sqlalchemy import Engine, text

WORKER_PULSE_SECONDS = 10
WORKER_STALE_SECONDS = 25
_PREFIX = "dsa-judge-worker-v1:"
_STAMP = text("""
    SELECT pg_catalog.set_config('application_name',
        :prefix || floor(extract(epoch FROM clock_timestamp()))::bigint::text, false)
""")
_READ = text("""
    SELECT EXISTS (
        SELECT 1 FROM pg_catalog.pg_stat_activity AS session
        WHERE session.datname=current_database()
          AND session.usename=:worker
          AND CASE WHEN session.application_name ~ :pattern THEN
              substring(session.application_name FROM :start_at)::bigint
                  BETWEEN floor(extract(epoch FROM clock_timestamp()))-:stale
                      AND floor(extract(epoch FROM clock_timestamp()))
              ELSE false END
    )
""")


def worker_is_ready(db, worker: str) -> bool:
    return bool(db.scalar(_READ, {
        "worker": worker, "pattern": f"^{_PREFIX}[0-9]{{10}}$",
        "start_at": len(_PREFIX) + 1, "stale": WORKER_STALE_SECONDS,
    }))


class WorkerHeartbeat:
    """Use a direct PostgreSQL session so its heartbeat disappears when the session closes."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.connection = None

    def publish(self):
        if self.connection is None or self.connection.invalidated:
            self.close()
            self.connection = self.engine.connect()
            # Do not return the session with its published application_name to the pool.
            self.connection.detach()
        with self.connection.begin():
            self.connection.execute(_STAMP, {"prefix": _PREFIX})

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            finally:
                self.connection = None
