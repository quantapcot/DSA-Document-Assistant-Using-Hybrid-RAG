"""Operator-only Golden catalog commands. Run with python -m app.practice.seed."""

import argparse
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
import sys
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.auth.database import auth_engine, check_schema
from app.core.config import Settings

from .models import Problem, ProblemVersion, TestCase, Topic, VersionLanguage, VersionTopic
from .schemas import SupportedLanguage
from .seed_manifest import GoldenBank, ProblemSeed, SeedError, load_golden_bank
from .seed_validation import ToolchainBlocked, validate_golden_programs


_SEED_LOCK = 633170321


class SeedSettings(BaseSettings):
    model_config = Settings.model_config

    AUTH_MIGRATION_DATABASE_URL: SecretStr | None = None


class ContentConnectionBlocked(SeedError):
    """The database connection is not the Practice schema owner."""


@dataclass(frozen=True)
class SeedItem:
    slug: str
    version: int
    action: Literal["create", "upgrade", "skip", "conflict", "created", "upgraded"]
    languages: int
    public_cases: int
    hidden_cases: int
    reason: str = ""


def _require_content_role(db: Session) -> None:
    is_owner = db.execute(text(
        "SELECT current_user = pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'practice'",
    )).scalar_one_or_none()
    if not is_owner:
        raise ContentConnectionBlocked("Connect as the Migration/Content owner of the practice schema.")


def _version_values(seed: ProblemSeed) -> dict:
    return seed.public.model_dump(mode="json", exclude={"slug", "topics", "starters", "examples"})


def _matches_version(db: Session, version: ProblemVersion, seed: ProblemSeed, bank: GoldenBank) -> bool:
    if any(getattr(version, field) != value for field, value in _version_values(seed).items()):
        return False
    topics = set(db.execute(
        select(Topic.slug, Topic.label)
        .join(VersionTopic, Topic.id == VersionTopic.topic_id)
        .where(VersionTopic.version_id == version.id),
    ).tuples())
    languages = set(db.execute(
        select(VersionLanguage.language, VersionLanguage.starter_source, VersionLanguage.reference_source)
        # Published versions may retain their historical inactive profiles.
        .where(VersionLanguage.version_id == version.id, VersionLanguage.language.in_(tuple(SupportedLanguage))),
    ).tuples())
    cases = set(db.execute(
        select(TestCase.visibility, TestCase.position, TestCase.stdin, TestCase.expected_stdout, TestCase.explanation_md)
        .where(TestCase.version_id == version.id),
    ).tuples())
    return (
        topics == {(slug, bank.topics[slug]) for slug in seed.public.topics}
        and languages == {(item.language.value, item.starter_source, item.reference_source) for item in seed.languages}
        and cases == {
            (case.visibility, case.position, case.stdin, case.expected_stdout, case.explanation_md)
            for case in seed.cases
        }
    )


def _plan(db: Session, bank: GoldenBank) -> list[SeedItem]:
    existing_topics = dict(db.execute(select(Topic.slug, Topic.label).where(Topic.slug.in_(bank.topics))).tuples().all())
    items = []
    for seed in bank.problems:
        problem = db.scalar(select(Problem).where(Problem.slug == seed.public.slug))
        version = db.get(ProblemVersion, problem.published_version_id) if problem and problem.published_version_id else None
        conflicting_topics = [
            slug for slug in seed.public.topics if slug in existing_topics and existing_topics[slug] != bank.topics[slug]
        ]
        action: Literal["create", "upgrade", "skip", "conflict"] = "create"
        reason = ""
        if conflicting_topics:
            action, reason = "conflict", f"existing topic labels differ for {', '.join(conflicting_topics)}"
        elif problem is not None:
            if problem.archived_at is not None or version is None or version.published_at is None:
                action, reason = "conflict", "slug already exists without an active published version"
            elif seed.public.version > version.version:
                action = "upgrade"
            elif version.version != seed.public.version:
                action, reason = "conflict", f"active version is {version.version}"
            elif not _matches_version(db, version, seed, bank):
                action, reason = "conflict", "published content differs from the trusted seed"
            else:
                action = "skip"
        items.append(SeedItem(
            slug=seed.public.slug, version=seed.public.version, action=action, languages=len(seed.languages),
            public_cases=len(seed.public.examples), hidden_cases=len(seed.cases) - len(seed.public.examples),
            reason=reason,
        ))
    return items


def _publish_version(db: Session, problem: Problem, seed: ProblemSeed, bank: GoldenBank) -> None:
    version = ProblemVersion(problem_id=problem.id, **_version_values(seed))
    db.add(version)
    db.flush()
    for slug in sorted(seed.public.topics):
        label = bank.topics[slug]
        db.execute(insert(Topic).values(slug=slug, label=label).on_conflict_do_nothing(index_elements=[Topic.slug]))
        topic = db.execute(select(Topic).where(Topic.slug == slug).with_for_update()).scalar_one()
        if topic.label != label:
            raise SeedError(f"{seed.public.slug}: existing topic label differs for {slug}.")
        db.add(VersionTopic(version_id=version.id, topic_id=topic.id))
    db.add_all([
        VersionLanguage(
            version_id=version.id, language=item.language.value,
            starter_source=item.starter_source, reference_source=item.reference_source,
        )
        for item in seed.languages
    ])
    db.add_all([
        TestCase(
            version_id=version.id, visibility=case.visibility, position=case.position,
            stdin=case.stdin, expected_stdout=case.expected_stdout, explanation_md=case.explanation_md,
        )
        for case in seed.cases
    ])
    db.flush()
    version.published_at = datetime.now(UTC)
    db.flush()
    problem.published_version_id = version.id


def _insert_problem(db: Session, seed: ProblemSeed, bank: GoldenBank) -> None:
    problem = Problem(slug=seed.public.slug)
    db.add(problem)
    db.flush()
    _publish_version(db, problem, seed, bank)


def _upgrade_problem(db: Session, seed: ProblemSeed, bank: GoldenBank) -> None:
    problem = db.execute(select(Problem).where(Problem.slug == seed.public.slug).with_for_update()).scalar_one()
    _publish_version(db, problem, seed, bank)


def seed_catalog(
    sessions: sessionmaker, bank: GoldenBank, *, apply: bool = False, cxx: str = "g++",
) -> list[SeedItem]:
    with sessions.begin() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        _require_content_role(db)
        planned = _plan(db, bank)
    if not apply or any(item.action == "conflict" for item in planned):
        return planned
    if all(item.action == "skip" for item in planned):
        return planned

    validate_golden_programs(bank, cxx=cxx)
    with sessions.begin() as db:
        _require_content_role(db)
        db.execute(select(func.pg_advisory_xact_lock(_SEED_LOCK)))
        planned = _plan(db, bank)
        if any(item.action == "conflict" for item in planned):
            return planned
        result = []
        for seed, item in zip(bank.problems, planned):
            if item.action == "create":
                _insert_problem(db, seed, bank)
                result.append(replace(item, action="created"))
            elif item.action == "upgrade":
                _upgrade_problem(db, seed, bank)
                result.append(replace(item, action="upgraded"))
            else:
                result.append(item)
        return result


def _print_plan(items: list[SeedItem]) -> None:
    for item in items:
        reason = f" ({item.reason})" if item.reason else ""
        print(
            f"{item.action} {item.slug} v{item.version} "
            f"languages={item.languages} public={item.public_cases} hidden={item.hidden_cases}{reason}",
        )
    print(
        f"Expected bank totals: problems={len(items)} languages={sum(item.languages for item in items)} "
        f"public={sum(item.public_cases for item in items)} hidden={sum(item.hidden_cases for item in items)}",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and seed the trusted Golden catalog.")
    parser.add_argument("--private-bundle", required=True, type=Path)
    parser.add_argument("--cxx", default="g++", help="Trusted local C++ compiler executable")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate", action="store_true", help="Validate reference solutions without connecting to PostgreSQL")
    mode.add_argument("--dry-run", action="store_true", help="Show changes without writing to PostgreSQL (default)")
    mode.add_argument("--apply", action="store_true", help="Validate and apply Golden content")
    args = parser.parse_args()

    try:
        bank = load_golden_bank(args.private_bundle)
        if args.validate:
            runs = validate_golden_programs(bank, cxx=args.cxx)
            print(f"Validated {runs} reference testcase runs.")
            return 0
        url = SeedSettings().AUTH_MIGRATION_DATABASE_URL
        if not url:
            raise ContentConnectionBlocked("Set AUTH_MIGRATION_DATABASE_URL for the Migration/Content role.")
        engine = auth_engine(url.get_secret_value())
        try:
            check_schema(engine)
            items = seed_catalog(sessionmaker(engine), bank, apply=args.apply, cxx=args.cxx)
        finally:
            engine.dispose()
        _print_plan(items)
        return int(any(item.action == "conflict" for item in items))
    except (ContentConnectionBlocked, ToolchainBlocked) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
    except SeedError as error:
        print(f"Seed failed: {error}", file=sys.stderr)
    except (RuntimeError, SQLAlchemyError, ValueError) as error:
        print(f"Seed database or configuration failed ({type(error).__name__}). Check the owner connection and schema.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
