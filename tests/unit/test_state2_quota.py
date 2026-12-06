"""Quota admission uses a shared ledger and deterministic monotonic windows."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from unittest.mock import Mock

import pytest

from app.core.config import Settings
from app.generation import llm_client, rag_engine
from app.generation.provider_budget import BudgetError, ProviderBudget, estimate_tokens
from app.generation.quiz_generator import Candidate
from app.orchestration.study_evidence import quiz_topic_filter


@pytest.fixture
def budget():
    now = [0.]
    waits = []
    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds
    return ProviderBudget(clock=lambda: now[0], sleep=sleep), now, waits


def test_tpm_reserves_reasoning_and_reconciles_actual_usage(budget):
    limiter, now, waits = budget
    a = limiter.acquire("shared", 5000, tpm=8000, deadline=120)
    limiter.finish(a, 4500)
    b = limiter.acquire("shared", 4000, tpm=8000, deadline=120)
    assert now[0] == 60 and sum(waits) == 60
    assert b.tokens == 4000
    assert all(delay <= 1 for delay in waits)


def test_inflight_calls_stay_reserved_past_the_minute(budget):
    limiter, now, _ = budget
    a = limiter.acquire("shared", 6000, tpm=8000)
    now[0] = 61
    with pytest.raises(BudgetError) as error:
        limiter.acquire("shared", 3000, tpm=8000, deadline=61.5)
    assert error.value.code == "rate_limit" and not a.finished


def test_rpm_rpd_and_distinct_model_buckets(budget):
    limiter, now, _ = budget
    a = limiter.acquire("key/model-a", 100, rpm=1, rpd=2)
    limiter.finish(a)
    b = limiter.acquire("key/model-b", 100, rpm=1, rpd=2)
    assert b.timestamp == 0
    c = limiter.acquire("key/model-a", 100, rpm=1, rpd=2, deadline=100)
    limiter.finish(c)
    assert now[0] == 60
    with pytest.raises(BudgetError) as error:
        limiter.acquire("key/model-a", 100, rpd=2)
    assert error.value.code == "quota_exceeded"
    now[0] = 86460
    assert limiter.acquire("key/model-a", 100, rpd=2)


def test_oversized_call_is_rejected_without_waiting(budget):
    limiter, _, waits = budget
    with pytest.raises(BudgetError) as error:
        limiter.acquire("shared", 8001, tpm=8000)
    assert error.value.code == "rate_limit" and not waits


def test_concurrent_tasks_cannot_overbook_a_key():
    limiter = ProviderBudget(clock=lambda: 100, sleep=lambda _: pytest.fail("deadline should prevent wait"))
    start = Barrier(3)
    def reserve(task):
        start.wait(timeout=5)
        try:
            return limiter.acquire("same key and model", 5000, tpm=8000, deadline=100.5)
        except BudgetError as error:
            return error.code
    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(reserve, ("chat", "quiz", "roadmap")))
    assert sum(result == "rate_limit" for result in results) == 2


def test_llm_calls_share_admission_across_tasks(budget, monkeypatch):
    limiter, now, waits = budget
    monkeypatch.setattr(llm_client, "provider_budget", limiter)
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY="fake", GROQ_REQUESTS_PER_MINUTE=1, GROQ_TOKENS_PER_MINUTE=8000,
    ))
    call = Mock(return_value="ok")
    monkeypatch.setattr(llm_client, "_call_groq", call)
    for task in ("chat", "quiz_generation", "revision"):
        assert llm_client.generate_answer("s", "p", task=task) == "ok"
    assert call.call_count == 3 and sum(waits) == 120 and now[0] == 120


def test_schema_prompt_and_completion_fit_configured_tpm(monkeypatch):
    monkeypatch.setattr(rag_engine.settings, "GROQ_TOKENS_PER_MINUTE", 8000)
    calls = []
    def answer(system, user, **kwargs):
        calls.append((system, user, kwargs))
        reserved = estimate_tokens([{"content": system}, {"content": user}], kwargs["response_format"]) + kwargs["max_tokens"]
        assert reserved <= 8000
        assert "[1]" in user and "[7]" in user
        return json.dumps({"questions": []})
    monkeypatch.setattr(rag_engine, "generate_answer", answer)
    evidence = {label: {"filename": "lesson.pdf", "page": 1, "text": "Mảng động lưu các phần tử liên tiếp. " * 200} for label in (1, 7)}
    assert rag_engine.generate_study_json("BFS", evidence, "Keep strict validation.", max_tokens=2000,
                                          row_model=Candidate, array_key="questions") == {"questions": []}
    assert len(calls) == 1


def test_known_term_does_not_discard_an_unknown_quiz_constraint():
    _, matches = quiz_topic_filter("BFS and cooking")
    assert not matches({"text": "BFS uses a queue to visit vertices."})
