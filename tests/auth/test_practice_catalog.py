from datetime import UTC, datetime

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.practice.catalog import CatalogService
from app.practice.models import Problem, ProblemVersion, TestCase as CatalogCase, Topic, VersionLanguage, VersionTopic
from app.practice.schemas import ProblemListQuery
from test_practice_migrations import add_draft, practice_role_connections, practice_roles


@pytest.fixture
def api_catalog(practice_roles, postgres_database, migrate):
    with practice_role_connections(practice_roles, postgres_database, migrate) as (_, engines):
        now = datetime.now(UTC)
        with Session(engines["content"]) as db, db.begin():
            array_topic = Topic(slug="arrays", label="Arrays")
            graph_topic = Topic(slug="graphs", label="Graphs")
            extra_topic = Topic(slug="extra", label="Extra")
            db.add_all([array_topic, graph_topic, extra_topic])
            db.flush()

            first, previous = add_draft(db, "array-alpha")
            previous.title = "Historical title"
            db.add(VersionTopic(version_id=previous.id, topic_id=graph_topic.id))
            db.flush()
            previous.published_at = now

            current = ProblemVersion(
                problem_id=first.id, version=2, title="Alpha", difficulty="easy",
                description_md="Current statement", input_md="Input", output_md="Output", constraints_md="Constraints",
            )
            db.add(current)
            db.flush()
            db.add_all([
                VersionTopic(version_id=current.id, topic_id=extra_topic.id),
                VersionTopic(version_id=current.id, topic_id=array_topic.id),
                VersionLanguage(
                    version_id=current.id, language="python3",
                    starter_source="print(0)\n", reference_source="private-reference-sentinel",
                ),
                VersionLanguage(
                    version_id=current.id, language="cpp17",
                    starter_source="int main() {}\n", reference_source="private-cpp-sentinel",
                ),
                *(
                    VersionLanguage(
                        version_id=current.id, language=language,
                        starter_source="legacy-starter-sentinel", reference_source="legacy-reference-sentinel",
                    )
                    for language in ("cpp20", "cpp23")
                ),
                CatalogCase(
                    version_id=current.id, visibility="public", position=2, stdin="public-two", expected_stdout="2",
                ),
                CatalogCase(
                    version_id=current.id, visibility="public", position=1, stdin="public-one", expected_stdout="1",
                    explanation_md="First example",
                ),
                CatalogCase(
                    version_id=current.id, visibility="hidden", position=1,
                    stdin="private-stdin-sentinel", expected_stdout="private-output-sentinel",
                ),
            ])
            db.flush()
            current.published_at = now
            db.flush()
            first.published_version_id = current.id

            configurations = [
                ("binary-alpha", "Alpha", "medium", graph_topic, True, False),
                ("literal", "Literal _100% / Study", "hard", array_topic, True, False),
                ("archived", "Alpha Archived", "easy", array_topic, True, True),
                ("draft-only", "Alpha Draft", "easy", array_topic, False, False),
                ("withdrawn", "Alpha Withdrawn", "easy", array_topic, True, False),
            ]
            for slug, title, difficulty, topic, released, archived in configurations:
                problem, version = add_draft(db, slug)
                version.title = title
                version.difficulty = difficulty
                db.add(VersionTopic(version_id=version.id, topic_id=topic.id))
                db.flush()
                if released:
                    version.published_at = now
                    db.flush()
                    if slug != "withdrawn":
                        problem.published_version_id = version.id
                if archived:
                    problem.archived_at = now

        with Session(engines["api"]) as db:
            roles, _ = practice_roles
            assert db.execute(text("SELECT current_user")).scalar_one() == roles["api"]
            yield CatalogService(db), db


def test_list_filters_and_search_only_current_problems(api_catalog):
    catalog, _ = api_catalog

    def slugs(**filters):
        return [item.slug for item in catalog.list_problems(ProblemListQuery(**filters)).items]

    assert slugs() == ["array-alpha", "binary-alpha", "literal"]
    assert slugs(difficulty="medium") == ["binary-alpha"]
    assert slugs(topic="arrays") == ["array-alpha", "literal"]
    assert slugs(topic="graphs") == ["binary-alpha"]
    assert slugs(topic="arrays", difficulty="hard", q="sTUDy") == ["literal"]
    assert slugs(q="  ALPHA ") == ["array-alpha", "binary-alpha"]
    assert slugs(q="BINARY") == ["binary-alpha"]
    assert slugs(q="_100% /") == ["literal"]
    assert slugs(q="%") == ["literal"]
    assert slugs(q="historical") == []
    assert slugs(topic="unknown") == []


def test_list_paginates_with_batched_topics(api_catalog):
    catalog, db = api_catalog
    pending = Problem(slug="do-not-flush")
    db.add(pending)
    statements = []
    connection = db.connection()

    def capture_sql(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", capture_sql)
    try:
        first = catalog.list_problems(ProblemListQuery(page_size=2))
        assert len(statements) == 3
    finally:
        event.remove(connection, "before_cursor_execute", capture_sql)

    second = catalog.list_problems(ProblemListQuery(page=2, page_size=2))
    out_of_range = catalog.list_problems(ProblemListQuery(page=3, page_size=2))
    assert (first.total, first.page, first.page_size) == (3, 1, 2)
    assert [item.slug for item in first.items] == ["array-alpha", "binary-alpha"]
    assert [[topic.slug for topic in item.topics] for item in first.items] == [["arrays", "extra"], ["graphs"]]
    assert (second.total, second.page, [item.slug for item in second.items]) == (3, 2, ["literal"])
    assert (out_of_range.total, out_of_range.items) == (3, [])
    assert pending in db.new


def test_detail_reads_public_view_and_permitted_starter_columns(api_catalog):
    catalog, db = api_catalog
    pending = Problem(slug="do-not-flush")
    db.add(pending)
    statements = []
    connection = db.connection()

    def capture_sql(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", capture_sql)
    try:
        detail = catalog.get_problem_by_slug("array-alpha")
    finally:
        event.remove(connection, "before_cursor_execute", capture_sql)

    assert detail is not None
    assert (detail.version, detail.description_md, detail.cpu_limit_ms, detail.memory_limit_kib) == (
        2, "Current statement", 2000, 262144,
    )
    assert detail.model_dump(mode="json")["languages"] == [
        {"language": "cpp17", "source_code": "int main() {}\n"},
        {"language": "python3", "source_code": "print(0)\n"},
    ]
    assert [(case.position, case.stdin, case.expected_stdout) for case in detail.examples] == [
        (1, "public-one", "1"), (2, "public-two", "2"),
    ]
    assert "private-" not in detail.model_dump_json()
    assert len(statements) == 4
    assert any("practice.practice_public_test_cases" in statement for statement in statements)
    assert all("practice.practice_test_cases" not in statement and "reference_source" not in statement
               for statement in statements)
    for slug in ("archived", "draft-only", "withdrawn", "missing", "array-alpha\x00"):
        assert catalog.get_problem_by_slug(slug) is None

    assert pending in db.new
    db.expunge(pending)
    for statement in (
        select(CatalogCase.stdin),
        select(VersionLanguage.reference_source),
    ):
        with pytest.raises(DBAPIError) as error, db.begin_nested():
            db.execute(statement)
        assert error.value.orig.sqlstate == "42501"
