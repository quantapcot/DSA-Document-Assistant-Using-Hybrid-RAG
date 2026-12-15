from collections import Counter
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
import os
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.auth.database import auth_engine
from app.auth.models import AccountStatus, Role, User
from app.auth.security import hash_password
from app.orchestration.study_sessions import SessionRegistry
from app.practice.models import Problem, ProblemVersion, TestCase as PracticeCase, Topic, VersionLanguage, VersionTopic
from app.practice.seed import seed_catalog
from app.practice.seed_manifest import load_golden_bank
from tests.auth.conftest import auth_settings, migrate, postgres_database
from tests.auth.test_practice_migrations import add_draft, practice_role_connections, practice_roles


PREFIX = "/api/practice"
PASSWORD = "catalog fixture account password"
USER_EMAIL = "practice-user@example.com"
ADMIN_EMAIL = "practice-admin@example.com"


@pytest.fixture
def practice_database(practice_roles, postgres_database, migrate):
    with practice_role_connections(practice_roles, postgres_database, migrate) as (admin, engines):
        with Session(admin) as db, db.begin():
            hashed = hash_password(PASSWORD)
            db.add_all([
                User(email=email, password_hash=hashed, role=role, status=AccountStatus.ACTIVE,
                     verified_at=datetime.now(UTC))
                for email, role in ((USER_EMAIL, Role.USER), (ADMIN_EMAIL, Role.ADMIN))
            ])
        yield admin, engines


@pytest.fixture
def app_client(practice_database, auth_settings, monkeypatch, tmp_path):
    admin, _ = practice_database

    @asynccontextmanager
    async def no_retrieval_warmup(app):
        yield

    monkeypatch.setattr(main, "study_lifespan", no_retrieval_warmup)
    monkeypatch.setitem(main.app.state._state, "auth_settings", auth_settings.model_copy(update={
        "AUTH_DATABASE_URL": SecretStr(admin.url.render_as_string(hide_password=False)),
    }))
    monkeypatch.setitem(main.app.state._state, "study_sessions", SessionRegistry(tmp_path, 300))

    @contextmanager
    def open_client(practice_url):
        monkeypatch.setattr(main.settings, "PRACTICE_API_DATABASE_URL", practice_url)
        with TestClient(main.app, base_url="https://api.example.com") as client:
            yield client
        assert main.app.state.practice_engine is None

    return open_client


def _login(client, email=USER_EMAIL):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD}, headers={
        "Origin": "http://127.0.0.1:5173", "X-CSRF-Protection": "1",
    })
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _url(engine):
    return SecretStr(engine.url.render_as_string(hide_password=False))


def _practice_result(response, status, code=None):
    assert response.status_code == status, response.text
    assert response.headers["Cache-Control"] == "private, no-store"
    data = response.json()
    if code is not None:
        assert set(data) == {"detail"}
        assert set(data["detail"]) == {"code", "message"}
        assert data["detail"]["code"] == code
    return data


def test_practice_requires_account_bearer_for_every_endpoint(app_client, practice_database):
    _, engines = practice_database
    with app_client(_url(engines["api"])) as client:
        study = client.post("/api/sessions")
        assert study.status_code == 201
        invalid_headers = (
            {},
            {"Authorization": "Bearer invalid.jwt.token"},
            {"Authorization": f"Bearer {study.json()['token']}"},
        )
        for suffix in ("/problems", "/problems/example", "/topics"):
            for headers in invalid_headers:
                response = client.get(PREFIX + suffix, headers=headers)
                _practice_result(response, 401, "invalid_access_token")
                assert response.headers["WWW-Authenticate"] == "Bearer"
        for email in (USER_EMAIL, ADMIN_EMAIL):
            headers = _login(client, email)
            assert _practice_result(client.get(PREFIX + "/topics", headers=headers), 200) == []


def test_practice_combined_catalog_filters_and_golden_details(app_client, practice_database):
    bundle_path = os.getenv("PRACTICE_GOLDEN_PRIVATE_BUNDLE")
    if not bundle_path:
        pytest.skip("BLOCKED: set PRACTICE_GOLDEN_PRIVATE_BUNDLE for the Golden API integration test")
    bank = load_golden_bank(Path(bundle_path))
    _, engines = practice_database
    assert {item.action for item in seed_catalog(
        sessionmaker(engines["content"]), bank, apply=True, cxx=os.getenv("PRACTICE_GOLDEN_CXX", "g++"),
    )} == {"created"}
    with Session(engines["content"]) as db, db.begin():
        archived, archived_version = add_draft(db, "archived-catalog-test")
        _, draft = add_draft(db, "draft-catalog-test")
        extra = Topic(slug="unused-topic", label="Unused")
        db.add(extra)
        db.flush()
        db.add_all([VersionTopic(version_id=version.id, topic_id=extra.id) for version in (archived_version, draft)])
        db.flush()
        archived_version.published_at = datetime.now(UTC)
        db.flush()
        archived.published_version_id = archived_version.id
        archived.archived_at = datetime.now(UTC)

    with app_client(_url(engines["api"])) as client:
        headers = _login(client)

        def browse(**filters):
            return _practice_result(client.get(PREFIX + "/problems", headers=headers, params=filters), 200)

        expected = sorted(bank.problems, key=lambda seed: (seed.public.title, seed.public.slug))
        slugs = [seed.public.slug for seed in expected]
        all_problems = browse()
        assert (all_problems["total"], all_problems["page"], all_problems["page_size"]) == (len(bank.problems), 1, 20)
        assert [item["slug"] for item in all_problems["items"]] == slugs
        assert [item["slug"] for item in browse(q=" BiNaRy ")["items"]] == [
            "binary-search", "binary-tree-inorder-traversal",
        ]
        assert browse(difficulty="easy")["total"] == sum(1 for seed in bank.problems if seed.public.difficulty == "easy")
        assert browse(topic="array")["total"] == sum(1 for seed in bank.problems if "array" in seed.public.topics)
        assert [item["slug"] for item in browse(q="inter", difficulty="medium", topic="array")["items"]] == [
            "merge-intervals",
        ]
        assert [item["slug"] for item in browse(page=2, page_size=3)["items"]] == slugs[3:6]
        assert browse(page=99)["items"] == []
        assert browse(q="unmatched-keyword") == {"items": [], "total": 0, "page": 1, "page_size": 20}

        for parameters in ({"page": 0}, {"page_size": 51}, {"difficulty": "expert"}, {"topic": "BFS DFS"},
                           {"q": "x" * 101}, {"unknown": "private-query-sentinel"}):
            response = client.get(PREFIX + "/problems", headers=headers, params=parameters)
            _practice_result(response, 422, "invalid_input")
            assert "private-query-sentinel" not in response.text

        for seed in bank.problems:
            public = seed.public
            response = client.get(f"{PREFIX}/problems/{public.slug}", headers=headers)
            detail = _practice_result(response, 200)
            for field in ("title", "slug", "description_md", "constraints_md", "input_md", "output_md",
                          "cpu_limit_ms", "memory_limit_kib", "difficulty"):
                assert detail[field] == getattr(public, field)
            assert {topic["slug"] for topic in detail["topics"]} == set(public.topics)
            assert {entry["language"]: entry["source_code"] for entry in detail["languages"]} == {
                source.language.value: source.starter_source for source in seed.languages
            }
            assert detail["examples"] == [
                {"position": position, **example.model_dump()}
                for position, example in enumerate(public.examples, 1)
            ]
            assert "reference_source" not in response.text and "visibility" not in str(detail["examples"])
            assert all(source.reference_source != entry["source_code"]
                       for source in seed.languages for entry in detail["languages"])
        for slug in ("missing-problem", "archived-catalog-test", "draft-catalog-test"):
            _practice_result(client.get(f"{PREFIX}/problems/{slug}", headers=headers), 404, "problem_not_found")

        engine = main.app.state.practice_engine
        statements = []

        def capture_sql(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", capture_sql)
        try:
            topics = _practice_result(client.get(PREFIX + "/topics", headers=headers), 200)
        finally:
            event.remove(engine, "before_cursor_execute", capture_sql)
        counts = Counter(topic for seed in bank.problems for topic in seed.public.topics)
        assert topics == [
            {"slug": slug, "label": bank.topics[slug], "problem_count": count} for slug, count in sorted(counts.items())
        ]
        assert len(statements) == 2  # role check and one grouped catalog query

        with Session(engine) as db:
            assert db.scalar(text("SELECT current_user")) == engines["api"].url.username
            assert db.scalar(text("SHOW transaction_read_only")) == "on"
            for private_query in (select(PracticeCase.stdin), select(VersionLanguage.reference_source)):
                with pytest.raises(DBAPIError) as denied, db.begin_nested():
                    db.execute(private_query)
                assert denied.value.orig.sqlstate == "42501"


def test_practice_unavailable_for_missing_invalid_and_privileged_connections(app_client, practice_database, caplog):
    admin, engines = practice_database
    invalid_url = SecretStr("sqlite:///unsafe-config-sentinel")
    unreachable_url = SecretStr(engines["api"].url.set(port=1, password="test-password-sentinel")
                                .render_as_string(hide_password=False))
    api_name = engines["api"].url.username
    switched_url = admin.url.update_query_dict({"options": f"-c role={api_name}"})
    switched_engine = auth_engine(switched_url.render_as_string(hide_password=False))
    try:
        with switched_engine.connect() as db:
            assert db.execute(text("SELECT current_user, session_user")).one() == (api_name, admin.url.username)
        masked_admin_url = _url(switched_engine)
    finally:
        switched_engine.dispose()
    for url in (None, invalid_url, unreachable_url, _url(admin), _url(engines["content"]), _url(engines["worker"]),
                masked_admin_url):
        with app_client(url) as client:
            headers = _login(client)
            _practice_result(client.get(PREFIX + "/problems", headers=headers), 503, "practice_unavailable")
            assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert "unsafe-config-sentinel" not in caplog.text
    assert "test-password-sentinel" not in caplog.text


def test_practice_rechecks_role_before_catalog_reads(app_client, practice_database):
    admin, engines = practice_database
    with app_client(_url(engines["api"])) as client:
        headers = _login(client)
        _practice_result(client.get(PREFIX + "/topics", headers=headers), 200)
        api_role = admin.dialect.identifier_preparer.quote(engines["api"].url.username)
        worker_role = admin.dialect.identifier_preparer.quote(engines["worker"].url.username)
        with admin.begin() as db:
            db.exec_driver_sql(f"GRANT {worker_role} TO {api_role} WITH INHERIT FALSE, SET TRUE")
        try:
            _practice_result(client.get(PREFIX + "/topics", headers=headers), 503, "practice_unavailable")
        finally:
            with admin.begin() as db:
                db.exec_driver_sql(f"REVOKE {worker_role} FROM {api_role}")


def test_practice_openapi_describes_account_security_query_and_errors():
    client = TestClient(main.app)
    try:
        docs = client.get("/docs")
        assert docs.status_code == 200 and "/openapi.json" in docs.text
        contract = client.get("/openapi.json").json()
    finally:
        client.close()
    paths = contract["paths"]
    operations = [paths[PREFIX + suffix]["get"] for suffix in ("/problems", "/problems/{slug}", "/topics")]
    for operation in operations:
        assert operation["tags"] == ["Coding Practice"]
        assert {"AccountBearer": []} in operation["security"]
        assert {"200", "401", "403", "503"} <= operation["responses"].keys()
    listing, detail, topics = operations
    assert {parameter["name"] for parameter in listing["parameters"]} == {"q", "difficulty", "topic", "page", "page_size"}
    page_size = next(parameter["schema"] for parameter in listing["parameters"] if parameter["name"] == "page_size")
    assert (page_size["default"], page_size["maximum"]) == (20, 50)
    assert "422" in listing["responses"] and "404" in detail["responses"]
    topic_schema = topics["responses"]["200"]["content"]["application/json"]["schema"]
    assert topic_schema["items"]["$ref"].endswith("/TopicSummary")
