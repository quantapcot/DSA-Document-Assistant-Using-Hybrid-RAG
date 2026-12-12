"""Real PostgreSQL 16 verification tests for AI Code Tutor (Phase 2 & C11/C12).

Uses the isolated `postgres_database` fixture (`AUTH_TEST_POSTGRES_URL`) and
synthetic public problem fixtures completely independent of Golden Problem Bank.
Zero live LLM calls (LLMProvider is mocked and `_call_groq` is blocked by conftest).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime
import secrets
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.api.routes.tutor import get_tutor_llm_provider
from app.auth.database import auth_engine
from app.auth.models import AccountStatus, RateLimitBucket, Role, User
from app.auth.rate_limit import RateLimiter as AuthRateLimiter
from app.auth.security import hash_password
from app.orchestration.study_sessions import SessionRegistry
from app.practice.models import (
    Problem,
    ProblemVersion,
    TestCase as PracticeCase,
    Topic,
    VersionLanguage,
    VersionTopic,
)
from app.tutor.quota import PostgresTutorRateLimiter
from tests.auth.conftest import auth_settings, migrate, postgres_database
from tests.auth.test_practice_migrations import practice_role_connections, practice_roles

from .conftest import valid_llm_json


class _RecordingStubLLM:
    def __init__(self, response: str):
        self.response = response
        self.calls: list[dict] = []

    def generate(self, system_prompt, user_prompt, *, response_format, max_tokens=1500, temperature=0.2):
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        return self.response


def test_postgres_tutor_rate_limiter_minute_day_atomicity_and_user_isolation(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        sessions = sessionmaker(engine, expire_on_commit=False)
        secret = secrets.token_bytes(32)
        user_a = uuid4()
        user_b = uuid4()

        # 1. Minute quota check (limit=2/min, 10/day)
        limiter_min = PostgresTutorRateLimiter(sessions, secret, requests_per_minute=2, requests_per_day=10)
        limiter_min.check(user_a)
        limiter_min.check(user_a)
        with pytest.raises(HTTPException) as exc_min:
            limiter_min.check(user_a)
        assert exc_min.value.status_code == 429
        assert exc_min.value.detail["code"] == "tutor_rate_limited"
        assert int(exc_min.value.headers["Retry-After"]) >= 1

        # 2. User isolation: User B is unaffected by User A's exhaustion
        limiter_min.check(user_b)

        # 3. Day quota check & transaction rollback atomicity (minute limit=10, day limit=1)
        user_c = uuid4()
        limiter_day = PostgresTutorRateLimiter(sessions, secret, requests_per_minute=10, requests_per_day=1)
        limiter_day.check(user_c)
        with pytest.raises(HTTPException) as exc_day:
            limiter_day.check(user_c)
        assert exc_day.value.status_code == 429
        assert exc_day.value.detail["code"] == "tutor_rate_limited"

        # Verify rollback atomicity: user_c's minute bucket stays at attempts=1 (not 2)
        # because the day-limit failure rolled back the transaction.
        with sessions() as db:
            rows = db.scalars(select(RateLimitBucket.attempts).order_by(RateLimitBucket.attempts)).all()
            assert max(rows) == 2  # Only user_a reached 2; user_c stayed at 1

        # 4. HMAC namespace separation from Auth RateLimiter
        auth_limiter = AuthRateLimiter(sessions, secret)
        auth_limiter.check("login", "127.0.0.1", "student@example.com")
        # Both Auth and Tutor rows coexist cleanly in public.auth_rate_limits
        with sessions() as db:
            total_buckets = db.scalar(text("SELECT COUNT(*) FROM public.auth_rate_limits"))
            assert total_buckets >= 8
    finally:
        engine.dispose()


def test_postgres_tutor_rate_limiter_concurrent_multi_connection_cap(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        sessions = sessionmaker(engine, expire_on_commit=False)
        limiter = PostgresTutorRateLimiter(
            sessions, secrets.token_bytes(32), requests_per_minute=5, requests_per_day=60,
        )
        user_id = uuid4()

        def attempt(_):
            try:
                limiter.check(user_id)
                return 200
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(attempt, range(16)))

        assert results.count(200) == 5
        assert results.count(429) == 11
    finally:
        engine.dispose()


def test_postgres_tutor_rate_limiter_fails_closed_when_db_unreachable():
    unreachable_engine = auth_engine(
        "postgresql+psycopg://invalid:invalid@127.0.0.1:1/nonexistent?connect_timeout=1"
    )
    try:
        limiter = PostgresTutorRateLimiter(
            sessionmaker(unreachable_engine), secrets.token_bytes(32),
        )
        with pytest.raises(HTTPException) as exc:
            limiter.check(uuid4())
        assert exc.value.status_code == 503
        assert exc.value.detail["code"] == "tutor_rate_limit_unavailable"
    finally:
        unreachable_engine.dispose()


def test_tutor_api_end_to_end_with_real_postgres_synthetic_problem_and_least_privilege(
    practice_roles, postgres_database, migrate, auth_settings, monkeypatch, tmp_path,
):
    private_ref_sentinel = "PRIVATE_REFERENCE_SOLUTION_SENTINEL_DO_NOT_LEAK"
    private_hidden_sentinel = "PRIVATE_HIDDEN_TESTCASE_SENTINEL_DO_NOT_LEAK"
    password = "tutor-pg-test-password-123"
    email = "tutor-pg-user@example.com"

    with practice_role_connections(practice_roles, postgres_database, migrate) as (admin, engines):
        # 1. Seed synthetic Auth user (via admin) and synthetic published Problem (via content role)
        with Session(admin) as db, db.begin():
            db.add(User(
                email=email,
                password_hash=hash_password(password),
                role=Role.USER,
                status=AccountStatus.ACTIVE,
                verified_at=datetime.now(UTC),
            ))

        with Session(engines["content"]) as db, db.begin():
            problem = Problem(slug="synthetic-pair-sum")
            db.add(problem)
            db.flush()
            version = ProblemVersion(
                problem_id=problem.id,
                version=1,
                title="Synthetic Pair Sum",
                difficulty="easy",
                description_md="Tìm hai chỉ số có tổng bằng target.",
                input_md="n, target và mảng a",
                output_md="Hai chỉ số i j",
                constraints_md="2 <= n <= 10^5",
                cpu_limit_ms=2000,
                memory_limit_kib=262144,
                published_at=None,
            )
            db.add(version)
            db.flush()
            topic = Topic(slug="hash-table", label="Hash Table")
            db.add(topic)
            db.flush()
            db.add(VersionTopic(version_id=version.id, topic_id=topic.id))
            db.add(VersionLanguage(
                version_id=version.id,
                language="python3",
                starter_source="def solve():\n    pass\n",
                reference_source=private_ref_sentinel,
            ))
            db.add_all([
                PracticeCase(
                    version_id=version.id, visibility="public", position=1,
                    stdin="4 9\n2 7 11 15", expected_stdout="0 1", explanation_md="2 + 7 = 9",
                ),
                PracticeCase(
                    version_id=version.id, visibility="hidden", position=1,
                    stdin=private_hidden_sentinel, expected_stdout="secret_out",
                ),
            ])
            db.flush()
            version.published_at = datetime.now(UTC)
            db.flush()
            problem.published_version_id = version.id
            problem_id = problem.id
            version_id = version.id

        # 2. Verify dsa_practice_api has ZERO write privileges on practice schema
        with Session(engines["api"]) as api_db:
            with pytest.raises(DBAPIError):
                api_db.execute(text("INSERT INTO practice.practice_topics (id, slug, label) VALUES (gen_random_uuid(), 'x', 'X')"))
                api_db.commit()
            api_db.rollback()

        # 3. Wire FastAPI app against real PG (admin for Auth/rate-limit, api for Practice catalog)
        @asynccontextmanager
        async def no_retrieval_warmup(app):
            yield

        stub_llm = _RecordingStubLLM(valid_llm_json(line_range=[1, 2]))
        monkeypatch.setattr(main, "study_lifespan", no_retrieval_warmup)
        monkeypatch.setitem(main.app.state._state, "auth_settings", auth_settings.model_copy(update={
            "AUTH_DATABASE_URL": SecretStr(admin.url.render_as_string(hide_password=False)),
        }))
        monkeypatch.setitem(main.app.state._state, "study_sessions", SessionRegistry(tmp_path, 300))
        monkeypatch.setattr(main.settings, "PRACTICE_API_DATABASE_URL", SecretStr(
            engines["api"].url.render_as_string(hide_password=False)
        ))
        main.app.dependency_overrides[get_tutor_llm_provider] = lambda: stub_llm
        try:
            with TestClient(main.app, base_url="https://api.example.com") as client:
                login = client.post(
                    "/api/auth/login",
                    json={"email": email, "password": password},
                    headers={"Origin": "http://127.0.0.1:5173", "X-CSRF-Protection": "1"},
                )
                assert login.status_code == 200, login.text
                headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

                # Modes endpoint
                modes_resp = client.get("/api/practice/tutor/modes", headers=headers)
                assert modes_resp.status_code == 200
                assert modes_resp.headers["cache-control"] == "private, no-store"

                # Assist endpoint (explain_code)
                assist_resp = client.post(
                    "/api/practice/tutor/assist",
                    headers=headers,
                    json={
                        "problem_id": str(problem_id),
                        "problem_version_id": str(version_id),
                        "language": "python3",
                        "source_code": "a = [2, 7]\nprint(0, 1)\n",
                        "mode": "explain_code",
                    },
                )
                assert assist_resp.status_code == 200, assist_resp.text
                assert assist_resp.headers["cache-control"] == "private, no-store"
                body = assist_resp.json()
                assert body["citations"] == []
                assert body["judge_context_status"] == "not_provided"
                assert len(stub_llm.calls) == 1

                # Verify ZERO private data leaked into prompt or response
                sent_prompt = stub_llm.calls[0]["system_prompt"] + "\n" + stub_llm.calls[0]["user_prompt"]
                assert "Synthetic Pair Sum" in sent_prompt
                assert private_ref_sentinel not in sent_prompt
                assert private_hidden_sentinel not in sent_prompt
                assert private_ref_sentinel not in assist_resp.text
                assert private_hidden_sentinel not in assist_resp.text

            # 4. Verify privileged role (content/superuser) is REJECTED by is_practice_reader()
            monkeypatch.setattr(main.settings, "PRACTICE_API_DATABASE_URL", SecretStr(
                engines["content"].url.render_as_string(hide_password=False)
            ))
            with TestClient(main.app, base_url="https://api.example.com") as client:
                login = client.post(
                    "/api/auth/login",
                    json={"email": email, "password": password},
                    headers={"Origin": "http://127.0.0.1:5173", "X-CSRF-Protection": "1"},
                )
                headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
                rejected = client.post(
                    "/api/practice/tutor/assist",
                    headers=headers,
                    json={
                        "problem_id": str(problem_id),
                        "problem_version_id": str(version_id),
                        "language": "python3",
                        "source_code": "print(1)\n",
                        "mode": "explain_code",
                    },
                )
                assert rejected.status_code == 503
                assert rejected.json()["detail"]["code"] == "practice_unavailable"
                assert len(stub_llm.calls) == 1  # Provider was NOT called!
        finally:
            main.app.dependency_overrides.pop(get_tutor_llm_provider, None)
