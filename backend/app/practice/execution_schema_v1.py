"""Frozen Core definitions for revision 6a04. Future revisions must keep this snapshot intact."""

import sqlalchemy as sa

SCHEMA = "practice_execution"
TIME = sa.DateTime(timezone=True)
VERDICTS = "('AC','WA','CE','RE','TLE','MLE','OLE','RESOURCE_LIMIT','INTERNAL_ERROR')"


def define_tables(metadata):
    def table(name, *args):
        return sa.Table(name, metadata, *args, schema=SCHEMA)

    def job_key():
        return sa.Column("job_id", sa.Uuid, sa.ForeignKey(
            "practice_execution.execution_jobs.id", ondelete="CASCADE"), primary_key=True)

    def metrics():
        return (
            sa.Column("runtime_ms", sa.Integer),
            sa.Column("memory_kib", sa.Integer),
            sa.CheckConstraint("runtime_ms >= 0 AND memory_kib >= 0"),
        )

    jobs = table(
        "execution_jobs",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("account_id", sa.Uuid, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("problem_id", sa.Uuid, nullable=False),
        sa.Column("version_id", sa.Uuid, nullable=False),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("source_code", sa.Text, nullable=False),
        sa.Column("request_key", sa.Text, nullable=False),
        sa.Column("fingerprint", sa.LargeBinary, nullable=False),
        sa.Column("state", sa.Text, nullable=False, server_default="queued"),
        sa.Column("accepted_at", TIME, nullable=False),
        sa.Column("started_at", TIME),
        sa.Column("deadline", TIME),
        sa.Column("finished_at", TIME),
        sa.Column("generation", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("heartbeat_at", TIME),
        sa.Column("lease_until", TIME),
        sa.Column("quarantined", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["problem_id", "version_id"],
                                ["practice.practice_problem_versions.problem_id",
                                 "practice.practice_problem_versions.id"]),
        sa.ForeignKeyConstraint(["version_id", "language"],
                                ["practice.practice_version_languages.version_id",
                                 "practice.practice_version_languages.language"]),
        sa.UniqueConstraint("account_id", "request_key"),
        sa.UniqueConstraint("id", "version_id"),
        sa.CheckConstraint("language IN ('python3','cpp17') AND kind IN ('run','submit')"),
        sa.CheckConstraint("octet_length(source_code) BETWEEN 1 AND 65536 AND octet_length(request_key) BETWEEN 1 AND 256"),
        sa.CheckConstraint("state IN ('queued','running','completed','failed')"),
        sa.CheckConstraint("(state IN ('completed','failed')) = (finished_at IS NOT NULL)"),
        sa.CheckConstraint("(state = 'running') = (lease_until IS NOT NULL)"),
        sa.CheckConstraint("state <> 'running' OR (deadline IS NOT NULL AND lease_until <= deadline AND generation > 0)"),
        sa.CheckConstraint("NOT quarantined OR state = 'failed'"),
        sa.Index("uq_execution_active", "account_id", unique=True,
                 postgresql_where=sa.text("state IN ('queued','running') OR quarantined")),
        sa.Index("ix_execution_fifo", "accepted_at", "id", postgresql_where=sa.text("state = 'queued'")),
        sa.Index("ix_execution_history", "account_id", "problem_id", "accepted_at", "id",
                 postgresql_where=sa.text("kind = 'submit'")),
        sa.Index("ix_execution_recent", "account_id", "accepted_at"),
        sa.Index("ix_execution_expiry", "accepted_at", postgresql_where=sa.text("kind = 'run'")),
    )
    submissions = table("submissions", job_key())
    results = table(
        "execution_results", job_key(),
        sa.Column("verdict", sa.Text, nullable=False),
        sa.CheckConstraint(f"verdict IN {VERDICTS}"), *metrics(),
    )
    public = table(
        "public_testcase_results",
        sa.Column("job_id", sa.Uuid, primary_key=True),
        sa.Column("version_id", sa.Uuid, nullable=False),
        sa.Column("visibility", sa.String(6), nullable=False, server_default="public"),
        sa.Column("position", sa.Integer, primary_key=True),
        sa.Column("verdict", sa.Text, nullable=False),
        sa.Column("output_summary", sa.Text),
        sa.CheckConstraint(f"verdict IN {VERDICTS}"),
        sa.CheckConstraint("visibility = 'public' AND octet_length(output_summary) <= 65536"),
        sa.ForeignKeyConstraint(["job_id", "version_id"],
                                ["practice_execution.execution_jobs.id", "practice_execution.execution_jobs.version_id"],
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id", "visibility", "position"],
                                ["practice.practice_test_cases.version_id", "practice.practice_test_cases.visibility",
                                 "practice.practice_test_cases.position"]),
        *metrics(),
    )
    # A detached intent has no source, account, testcase or result. It can outlive the job.
    ledger = table(
        "dispatches",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", sa.Uuid, sa.ForeignKey("practice_execution.execution_jobs.id", ondelete="SET NULL")),
        sa.Column("generation", sa.BigInteger, nullable=False),
        sa.Column("token", sa.Text, unique=True),
        sa.Column("created_at", TIME, nullable=False, server_default=sa.text("clock_timestamp()")),
        sa.Column("cleanup_at", TIME),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.CheckConstraint("octet_length(token) BETWEEN 1 AND 512"),
        sa.Index("ix_dispatch_cleanup", "cleanup_at"),
        sa.Index("ix_dispatch_job", "job_id"),
    )
    slots = table(
        "slots",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("job_id", sa.Uuid, sa.ForeignKey("practice_execution.execution_jobs.id", ondelete="SET NULL"), unique=True),
        sa.Column("account_id", sa.Uuid, sa.ForeignKey("auth_users.id", ondelete="SET NULL"), unique=True),
        sa.Column("dispatch_id", sa.Uuid, sa.ForeignKey("practice_execution.dispatches.id"), unique=True),
        sa.CheckConstraint("id IN (1,2)"),
    )
    progress = table(
        "case_progress", job_key(),
        sa.Column("visibility", sa.Text, primary_key=True),
        sa.Column("position", sa.Integer, primary_key=True),
        sa.Column("dispatch_id", sa.Uuid, sa.ForeignKey("practice_execution.dispatches.id", ondelete="SET NULL"),
                  unique=True),
        sa.Column("verdict", sa.Text),
        sa.CheckConstraint("visibility IN ('public','hidden') AND position > 0"),
        sa.CheckConstraint(f"verdict IN {VERDICTS}"),
    )
    return jobs, submissions, results, public, ledger, slots, progress
