from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.practice.models import Problem, ProblemVersion, TestCase as SeededCase, Topic, VersionLanguage, VersionTopic
from app.practice.seed import ContentConnectionBlocked, seed_catalog
from app.practice.seed_manifest import SeedError, load_golden_bank
from app.practice.seed_validation import validate_golden_programs
from test_practice_migrations import practice_role_connections, practice_roles


@pytest.fixture(scope="session")
def golden_bundle():
    path = os.getenv("PRACTICE_GOLDEN_PRIVATE_BUNDLE")
    if not path:
        pytest.skip("BLOCKED: set PRACTICE_GOLDEN_PRIVATE_BUNDLE to the trusted private Golden artifact")
    return Path(path)


@pytest.fixture(scope="session")
def golden_bank(golden_bundle):
    return load_golden_bank(golden_bundle)


@pytest.fixture(scope="session")
def cxx():
    return os.getenv("PRACTICE_GOLDEN_CXX", "g++")


@pytest.fixture
def seed_engines(practice_roles, postgres_database, migrate):
    with practice_role_connections(practice_roles, postgres_database, migrate) as (_, engines):
        yield engines


def test_golden_loader_rejects_untrusted_bundle(tmp_path):
    bundle = tmp_path / "not-golden.json"
    bundle.write_bytes(b"{}")
    with pytest.raises(SeedError, match="SHA-256 does not match"):
        load_golden_bank(bundle)


def test_references_match_all_public_and_hidden_cases(golden_bank, cxx):
    expected_runs = sum(len(problem.cases) * len(problem.languages) for problem in golden_bank.problems)
    assert len(golden_bank.problems) == 18
    assert expected_runs == 436
    assert validate_golden_programs(golden_bank, cxx=cxx) == expected_runs


def test_starters_compile_and_run_for_every_language_record(golden_bank, cxx):
    expected_starters = sum(len(problem.languages) for problem in golden_bank.problems)
    assert expected_starters == 36
    assert validate_golden_programs(golden_bank, cxx=cxx, starters=True) == expected_starters


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_cli_seeds_as_owner_and_repeating_it_preserves_data(seed_engines, golden_bundle, golden_bank, cxx):
    content = seed_engines["content"]
    sessions = sessionmaker(content)
    backend = Path(__file__).resolve().parents[2] / "backend"
    command = [
        sys.executable, "-m", "app.practice.seed", "--private-bundle", str(golden_bundle),
        "--cxx", cxx,
    ]
    env = dict(
        os.environ,
        AUTH_MIGRATION_DATABASE_URL=content.url.render_as_string(hide_password=False),
        PYTHONPATH=os.pathsep.join(filter(None, [str(backend), os.getenv("PYTHONPATH")])),
    )
    total_problems = len(golden_bank.problems)
    total_languages = sum(len(seed.languages) for seed in golden_bank.problems)
    total_public = sum(len(seed.public.examples) for seed in golden_bank.problems)
    total_hidden = sum(len(seed.cases) - len(seed.public.examples) for seed in golden_bank.problems)
    total_cases = total_public + total_hidden
    dry_run = subprocess.run(command, cwd=backend, env=env, capture_output=True, text=True, timeout=20)
    assert dry_run.returncode == 0, dry_run.stderr
    assert dry_run.stdout.count("create ") == total_problems
    assert (
        f"problems={total_problems} languages={total_languages} "
        f"public={total_public} hidden={total_hidden}"
    ) in dry_run.stdout
    with sessions() as db:
        assert _count(db, Problem) == 0

    result = subprocess.run([*command, "--apply"], cwd=backend, env=env, capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("created ") == total_problems
    with sessions() as db:
        problems = db.scalars(select(Problem)).all()
        original = {problem.slug: (problem.id, problem.published_version_id) for problem in problems}
        assert len(original) == total_problems
        assert _count(db, ProblemVersion) == total_problems
        assert _count(db, VersionLanguage) == total_languages
        assert _count(db, Topic) == len(golden_bank.topics) == 18
        assert _count(db, SeededCase) == total_cases
        for seed in golden_bank.problems:
            problem_id, version_id = original[seed.public.slug]
            version = db.get(ProblemVersion, version_id)
            assert version.problem_id == problem_id
            assert version.version == seed.public.version and version.published_at is not None
            assert set(db.scalars(
                select(Topic.slug).join(VersionTopic, VersionTopic.topic_id == Topic.id)
                .where(VersionTopic.version_id == version_id)
            )) == set(seed.public.topics)
            assert set(db.scalars(select(VersionLanguage.language).where(VersionLanguage.version_id == version_id))) == {
                "python3", "cpp17",
            }
            assert dict(db.execute(
                select(SeededCase.visibility, func.count())
                .where(SeededCase.version_id == version_id).group_by(SeededCase.visibility),
            ).all()) == {"public": len(seed.public.examples), "hidden": len(seed.cases) - len(seed.public.examples)}

    skipped = seed_catalog(sessions, golden_bank, apply=True, cxx=cxx)
    assert {item.action for item in skipped} == {"skip"}
    with sessions() as db:
        assert {p.slug: (p.id, p.published_version_id) for p in db.scalars(select(Problem))} == original
        assert _count(db, ProblemVersion) == total_problems
        assert _count(db, VersionLanguage) == total_languages
        assert _count(db, SeededCase) == total_cases
        assert _count(db, VersionTopic) == sum(len(seed.public.topics) for seed in golden_bank.problems)
        assert _count(db, Topic) == 18

    first = golden_bank.problems[0]
    changed = replace(first, public=first.public.model_copy(update={"title": first.public.title + " revised"}))
    different_bank = replace(golden_bank, problems=(changed, *golden_bank.problems[1:]))
    conflict = seed_catalog(sessions, different_bank, apply=True, cxx=cxx)
    assert (conflict[0].action, conflict[0].reason) == ("conflict", "published content differs from the trusted seed")
    with sessions() as db:
        assert db.get(ProblemVersion, original[first.public.slug][1]).title == first.public.title

    upgraded_first = replace(
        first,
        public=first.public.model_copy(update={"version": first.public.version + 1, "description_md": first.public.description_md + "\n\n(Bản cập nhật)"}),
    )
    upgraded_bank = replace(golden_bank, problems=(upgraded_first, *golden_bank.problems[1:]))
    upgraded = seed_catalog(sessions, upgraded_bank, apply=True, cxx=cxx)
    assert upgraded[0].action == "upgraded"
    assert {item.action for item in upgraded[1:]} == {"skip"}
    with sessions() as db:
        refreshed = db.scalar(select(Problem).where(Problem.slug == first.public.slug))
        assert refreshed.id == original[first.public.slug][0]
        assert refreshed.published_version_id != original[first.public.slug][1]
        assert db.get(ProblemVersion, original[first.public.slug][1]) is not None
        assert db.get(ProblemVersion, refreshed.published_version_id).version == first.public.version + 1

    for role in ("api", "worker"):
        with pytest.raises(ContentConnectionBlocked):
            seed_catalog(sessionmaker(seed_engines[role]), golden_bank)
        with Session(seed_engines[role]) as db:
            with pytest.raises(DBAPIError) as denied, db.begin_nested():
                db.execute(select(VersionLanguage.reference_source))
            assert denied.value.orig.sqlstate == "42501"
            if role == "api":
                assert db.scalar(text("SELECT count(*) FROM practice.practice_public_test_cases")) == total_public + len(first.public.examples)
                with pytest.raises(DBAPIError) as denied, db.begin_nested():
                    db.execute(select(SeededCase.stdin).where(SeededCase.visibility == "hidden"))
                assert denied.value.orig.sqlstate == "42501"
            else:
                assert db.scalar(select(func.count(SeededCase.position)).where(SeededCase.visibility == "hidden")) == total_hidden + (len(first.cases) - len(first.public.examples))


def test_seed_reports_conflict_with_existing_draft_without_writing(seed_engines, golden_bank, cxx):
    sessions = sessionmaker(seed_engines["content"])
    with sessions.begin() as db:
        db.add(Problem(slug=golden_bank.problems[1].public.slug))
    preview = seed_catalog(sessions, golden_bank)
    result = seed_catalog(sessions, golden_bank, apply=True, cxx=cxx)
    assert result == preview
    assert result[1].action == "conflict"
    with sessions() as db:
        assert _count(db, Problem) == 1
        assert _count(db, ProblemVersion) == _count(db, Topic) == 0


def test_seed_rolls_back_when_postgresql_rejects_a_later_problem(seed_engines, golden_bank, cxx):
    sessions = sessionmaker(seed_engines["content"])
    with sessions.begin() as db:
        db.execute(text("""
            CREATE FUNCTION practice.reject_seed_fixture() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM practice.practice_problem_versions AS version
                    JOIN practice.practice_problems AS problem ON problem.id = version.problem_id
                    WHERE version.id = NEW.version_id AND problem.slug = 'coin-change'
                ) THEN
                    RAISE EXCEPTION 'test rejection' USING ERRCODE = '23514';
                END IF;
                RETURN NEW;
            END
            $$
        """))
        db.execute(text("""
            CREATE TRIGGER reject_seed_fixture BEFORE INSERT ON practice.practice_test_cases
            FOR EACH ROW EXECUTE FUNCTION practice.reject_seed_fixture()
        """))

    with pytest.raises(DBAPIError) as rejected:
        seed_catalog(sessions, golden_bank, apply=True, cxx=cxx)
    assert rejected.value.orig.sqlstate == "23514"
    with sessions() as db:
        for model in (Problem, ProblemVersion, Topic, VersionTopic, VersionLanguage, SeededCase):
            assert _count(db, model) == 0
