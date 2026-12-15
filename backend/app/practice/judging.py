"""Judge one pinned execution through the worker's fenced case checkpoints."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sqlalchemy import text

from .judge0 import Judge0, JudgeResult, RUNTIMES, ResourceLimit
from .output_checker import matches_output

# Public UI / database display cap (matches practice_execution output_summary <= 65536 constraint).
# Kept strictly separate from judge0.OUTPUT_LIMIT (2 MiB internal grading limit).
PUBLIC_OUTPUT_DISPLAY_LIMIT = 64 * 1024

if TYPE_CHECKING:
    from .execution_worker import Lease


@dataclass(frozen=True)
class Case:
    visibility: str
    position: int
    stdin: str = field(repr=False)
    expected_stdout: str = field(repr=False)


@dataclass(frozen=True)
class GradingPlan:
    checker: str
    cpu_limit_ms: int
    memory_limit_kib: int
    cases: tuple[Case, ...] = field(repr=False)


class JudgingCatalog:
    """The worker login can read only the catalog columns needed for grading."""

    def __init__(self, engine):
        self.engine = engine

    def load(self, version, profile, action) -> GradingPlan | None:
        if profile not in RUNTIMES or action not in ("run", "submit"):
            return None
        with self.engine.connect() as db:
            settings = db.execute(text("""
                SELECT v.checker, v.cpu_limit_ms, v.memory_limit_kib
                FROM practice.practice_problem_versions v
                JOIN practice.practice_version_languages l ON l.version_id=v.id
                WHERE v.id=:version AND l.language=:profile
            """), {"version": version, "profile": profile}).one_or_none()
            if settings is None:
                return None
            # The version and its children are immutable once advertised. Run never reads hidden rows.
            rows = db.execute(text("""
                SELECT visibility, position, stdin, expected_stdout
                FROM practice.practice_test_cases
                WHERE version_id=:version AND (visibility='public' OR :include_hidden)
                ORDER BY CASE WHEN visibility='public' THEN 0 ELSE 1 END, position
            """), {"version": version, "include_hidden": action == "submit"})
            cases = tuple(Case(*row) for row in rows)
        if not cases or not 1 <= settings.cpu_limit_ms <= 3000 or not 1 <= settings.memory_limit_kib <= 262144:
            return None
        return GradingPlan(*settings, cases)


def case_verdict(result: JudgeResult, checker: str, expected: str) -> str:
    if result.status == 5:
        return "TLE"
    if result.status == 6:
        return "CE"
    if result.status not in (3, 4, 7, 8, 9, 10, 11, 12, 14):
        return "INTERNAL_ERROR"

    # This signal is constructed by trusted adapter code, never deserialized from provider
    # diagnostics. The pinned CE adapter only emits OUTPUT from measured stdout bytes.
    if result.resource_limit is ResourceLimit.MEMORY:
        return "MLE"
    if result.resource_limit is ResourceLimit.OUTPUT:
        return "OLE"
    if result.resource_limit is ResourceLimit.UNSPECIFIED:
        return "RESOURCE_LIMIT"

    if result.status == 3:
        return "AC" if matches_output(checker, result.stdout, expected) else "WA"
    return "WA" if result.status == 4 else "RE"


def public_output(stdout: bytes) -> str:
    display = stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    display = "".join(char for char in display if char.isprintable() or char in "\n\t")
    return display.encode("utf-8")[:PUBLIC_OUTPUT_DISPLAY_LIMIT].decode("utf-8", errors="ignore")


class JudgingEngine:
    def __init__(self, judge: Judge0, catalog: JudgingCatalog):
        self.judge = judge
        self.catalog = catalog

    def __call__(self, lease: "Lease"):
        claim = lease.claim
        action = claim["action"]
        plan = self.catalog.load(claim["version"], claim["profile"], action)
        if plan is None:
            lease.queue.finish(lease.job, lease.generation, "INTERNAL_ERROR")
            return

        checkpoint = {(row["visibility"], row["position"]): row["verdict"] for row in claim["progress"]}
        aggregate = "AC"
        for case in plan.cases:
            lease.check()
            verdict = checkpoint.get((case.visibility, case.position))
            if verdict is None:
                verdict = self._judge_case(lease, plan, case)
            if verdict == "INTERNAL_ERROR":
                aggregate = verdict
                break
            if verdict != "AC" and aggregate == "AC":
                aggregate = verdict
            if verdict != "AC" and action == "submit":
                break
        lease.check()
        lease.queue.finish(lease.job, lease.generation, aggregate)

    def _judge_case(self, lease: "Lease", plan: GradingPlan, case: Case) -> str:
        is_public = case.visibility == "public"
        intent, result = lease.run_case(
            self.judge, case.visibility, case.position, case.stdin,
            cpu_ms=plan.cpu_limit_ms, memory_kib=plan.memory_limit_kib,
            public_stdout=is_public, private_stdout=not is_public,
        )
        verdict = case_verdict(result, plan.checker, case.expected_stdout)
        lease.queue.complete_case(
            lease.job, lease.generation, intent, verdict,
            public_output=public_output(result.stdout) if is_public and verdict in ("AC", "WA") else None,
            runtime_ms=result.runtime_ms if is_public else None,
            memory_kib=result.memory_kib if is_public else None,
        )
        return verdict
