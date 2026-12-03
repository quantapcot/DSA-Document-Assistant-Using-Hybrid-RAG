"""Deadline boundaries reproduced without changing the process-wide time module."""
from types import SimpleNamespace
from unittest.mock import Mock
from datetime import datetime, timezone
from email.utils import format_datetime

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.generation import llm_client


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    def sleep(seconds):
        now[0] += seconds
    # Replace the module binding, not time.monotonic on the global module.
    fake = SimpleNamespace(monotonic=lambda: now[0], sleep=sleep, time=lambda: 1700000000.0 + now[0])
    monkeypatch.setattr(llm_client, "time", fake)
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY=SecretStr("fake"), GROQ_ALLOW_UNCONFIGURED_QUOTA=True,
    ))
    return now


@pytest.mark.parametrize("remaining,calls", [(0, 0), (-1, 0), (.0001, 1)])
def test_deadline_boundaries(clock, monkeypatch, remaining, calls):
    call = Mock(return_value="ok")
    monkeypatch.setattr(llm_client, "_call_groq", call)
    token = llm_client.request_deadline.set(clock[0] + remaining)
    try:
        if calls:
            assert llm_client.generate_answer("s", "p", raise_errors=True) == "ok"
            assert call.call_args.kwargs["timeout"] == pytest.approx(remaining)
        else:
            with pytest.raises(llm_client.LLMError) as error:
                llm_client.generate_answer("s", "p", raise_errors=True)
            assert error.value.code == "timeout"
        assert call.call_count == calls
    finally:
        llm_client.request_deadline.reset(token)


def test_provider_returning_after_deadline_is_not_accepted(clock, monkeypatch):
    def call(*args, **kwargs):
        clock[0] += 2
        return "unchecked partial response"
    monkeypatch.setattr(llm_client, "_call_groq", call)
    token = llm_client.request_deadline.set(clock[0] + 1)
    try:
        with pytest.raises(llm_client.LLMError) as error:
            llm_client.generate_answer("s", "p", raise_errors=True)
        assert error.value.code == "timeout"
    finally:
        llm_client.request_deadline.reset(token)


def test_retry_after_accepts_http_date(clock):
    error = Exception()
    retry_time = datetime.fromtimestamp(llm_client.time.time() + 25, timezone.utc)
    error.response = SimpleNamespace(headers={"retry-after": format_datetime(retry_time, usegmt=True)})
    assert llm_client._retry_after(error) == 25
    error.response.headers["retry-after"] = "invalid"
    assert llm_client._retry_after(error) == 0


@pytest.mark.parametrize("status,body,expected", [
    (403, {}, "authentication"), (402, {}, "quota_exceeded"),
    (429, {"error": {"code": "daily_limit"}}, "quota_exceeded"),
    (429, {"error": {"code": "rate_limit_exceeded"}}, "rate_limit"),
    (408, {}, "timeout"), (503, {}, "provider_unavailable"),
])
def test_permanent_and_transient_provider_errors_stay_distinct(status, body, expected):
    error = Exception("redacted")
    error.status_code, error.body = status, body
    assert llm_client.classify_error(error) == expected
