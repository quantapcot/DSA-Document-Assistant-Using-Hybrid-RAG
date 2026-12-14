"""State V11-A1 & A2: Comprehensive mock-provider retry behavior & Quiz partial-result preservation tests."""
from __future__ import annotations

import inspect
import time
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import llm_client, quiz_generator
from app.generation.llm_client import LLMError, generate_answer, request_deadline


class APIConnectionError(Exception):
    pass


class FakeHTTPError(Exception):
    def __init__(self, status_code: int, body: str = "", headers: dict[str, str] | None = None):
        super().__init__(body)
        self.status_code = status_code
        self.body = body
        self.response = SimpleNamespace(headers=headers or {})


def _setup_mock_llm_env(monkeypatch):
    monkeypatch.setattr(llm_client.settings, "GROQ_API_KEY", SecretStr("fake-test-key"))
    monkeypatch.setattr(llm_client.settings, "GROQ_TOKENS_PER_MINUTE", 8000)
    monkeypatch.setattr(llm_client.settings, "GROQ_REQUESTS_PER_MINUTE", 30)
    monkeypatch.setattr(llm_client.settings, "GROQ_REQUESTS_PER_DAY", 1000)
    monkeypatch.setattr(llm_client.settings, "GROQ_TOKENS_PER_DAY", 200000)
    monkeypatch.setattr(llm_client.settings, "LLM_CHAT_TIMEOUT", 10.0)
    monkeypatch.setattr(llm_client, "_RETRY_DELAYS", (0.01, 0.02))
    # Mock provider_budget so tests are fast and deterministic
    monkeypatch.setattr(llm_client.provider_budget, "acquire", lambda *a, **kw: object())
    monkeypatch.setattr(llm_client.provider_budget, "finish", lambda *a, **kw: None)


def test_v11_a1_api_connection_error_retries_and_succeeds_without_double_counting(monkeypatch) -> None:
    _setup_mock_llm_env(monkeypatch)
    calls = {"n": 0}
    sleeps: list[float] = []
    monkeypatch.setattr(llm_client.time, "sleep", lambda d: sleeps.append(d))

    def fake_call(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise APIConnectionError("connection reset by peer")
        llm_client._last_call_reported_usage.set({"prompt_tokens": 50, "completion_tokens": 20, "total_tokens": 70})
        return "Recovered answer"

    monkeypatch.setattr(llm_client, "_call_groq", fake_call)
    metrics = StudyMetrics(audit_enabled=True)
    tok_m = study_metrics.set(metrics)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        out = generate_answer("sys", "user", task="chat", raise_errors=True)
    finally:
        study_metrics.reset(tok_m)
        request_deadline.reset(tok_d)

    assert out == "Recovered answer"
    assert calls["n"] == 2
    assert len(sleeps) == 1
    assert metrics.provider_calls == 2
    assert metrics.provider_retries == 1
    # Exactly 2 audit records (attempt 1 failed unreported, attempt 2 succeeded reported) — no double counting
    assert len(metrics.provider_call_records) == 2
    assert metrics.provider_call_records[0]["status"] == "provider_unavailable"
    assert metrics.provider_call_records[0]["usage_reported"] is False
    assert metrics.provider_call_records[1]["status"] == "ok"
    assert metrics.provider_call_records[1]["reported_total_tokens"] == 70


def test_v11_a1_bounded_retry_exhaustion_on_repeated_transient_failures(monkeypatch) -> None:
    _setup_mock_llm_env(monkeypatch)
    calls = {"n": 0}
    monkeypatch.setattr(llm_client.time, "sleep", lambda _d: None)

    def always_fail(*args, **kwargs):
        calls["n"] += 1
        raise APIConnectionError("persistent transient failure")

    monkeypatch.setattr(llm_client, "_call_groq", always_fail)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("sys", "user", task="chat", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)

    assert exc.value.code == "provider"
    # 1 initial + 2 retries = 3 bounded attempts total
    assert calls["n"] == 3


def test_v11_a1_http_401_400_and_daily_429_do_not_retry(monkeypatch) -> None:
    _setup_mock_llm_env(monkeypatch)
    monkeypatch.setattr(llm_client.time, "sleep", lambda _d: None)

    for status, body, expected_code in [
        (401, "invalid api key", "authentication"),
        (400, "json_validate_failed", "provider"),
        (429, "daily_limit tokens per day exhausted", "quota_exceeded"),
    ]:
        calls = {"n": 0}

        def fail_once(*args, _s=status, _b=body, **kwargs):
            calls["n"] += 1
            raise FakeHTTPError(_s, _b)

        monkeypatch.setattr(llm_client, "_call_groq", fail_once)
        tok_d = request_deadline.set(time.monotonic() + 30.0)
        try:
            with pytest.raises(LLMError) as exc:
                generate_answer("sys", "user", task="chat", raise_errors=True)
        finally:
            request_deadline.reset(tok_d)
        assert exc.value.code == expected_code
        assert calls["n"] == 1


def test_v11_a1_http_429_rpm_respects_retry_after_and_overall_deadline(monkeypatch) -> None:
    _setup_mock_llm_env(monkeypatch)
    sleeps: list[float] = []
    monkeypatch.setattr(llm_client.time, "sleep", lambda d: sleeps.append(d))
    calls = {"n": 0}

    def rpm_then_ok(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise FakeHTTPError(429, "rate_limit_exceeded per minute", headers={"retry-after": "1.5"})
        return "OK after backoff"

    monkeypatch.setattr(llm_client, "_call_groq", rpm_then_ok)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        assert generate_answer("sys", "user", task="chat", raise_errors=True) == "OK after backoff"
    finally:
        request_deadline.reset(tok_d)
    assert calls["n"] == 2
    assert sleeps == [1.5]

    # Now verify retry stops immediately if remaining deadline <= retry delay
    calls["n"] = 0
    sleeps.clear()
    tok_d = request_deadline.set(time.monotonic() + 0.5)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("sys", "user", task="chat", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code == "timeout"
    assert calls["n"] == 1
    assert sleeps == []


def test_v11_a1_sdk_level_max_retries_is_zero() -> None:
    src = inspect.getsource(llm_client._call_groq)
    assert "max_retries=0" in src


def test_v11_a2_quiz_preserves_accepted_slots_on_mid_run_provider_error_and_protects_list_literals(monkeypatch) -> None:
    evidence = [
        {
            "filename": "queue_notes.pdf",
            "page": 1,
            "section": "Stack and Queue",
            "text": (
                "Ngăn xếp (Stack) hoạt động theo cơ chế LIFO (Last-In First-Out), push và pop mất O(1). "
                "Hàng đợi (Queue) hoạt động theo cơ chế FIFO (First-In First-Out), enqueue thêm vào cuối và dequeue lấy từ đầu."
            ),
        }
    ]
    # Simulate provider failure on any LLM quiz call so only deterministic templates + refill run
    monkeypatch.setattr(
        quiz_generator,
        "_ask",
        lambda *a, **kw: (_ for _ in ()).throw(LLMError("provider")),
    )
    tok_d = request_deadline.set(time.monotonic() + 60.0)
    try:
        resp = quiz_generator.generate_quiz("Stack and Queue", evidence, num_questions=5)
    finally:
        request_deadline.reset(tok_d)

    # Partial results preserved (deterministic slots kept, NOT lost on mid-run provider error!)
    assert resp.requested_count == 5
    assert 1 <= resp.generated_count < 5
    assert len(resp.questions) == resp.generated_count
    assert resp.generation_error == "provider"
    # Queue single-element list literal [7] must NOT be stripped from explanation!
    queue_qs = [q for q in resp.questions if "enqueue(4)" in q.question]
    assert len(queue_qs) == 1
    assert "[7]" in queue_qs[0].explanation
    # Hidden source reference "trong tài liệu [1]" in stem is now rejected
    assert quiz_generator._HIDDEN_REFERENCE.search("theo mô tả trong tài liệu [1] và [3], merge sort")



def test_v13_quiz_solvers_match_unicode_log2_avl_and_ordered_sequence_options() -> None:
    from app.generation.quiz_solvers import build_deterministic_questions

    avl_ev = [{"text": "Cây AVL luôn cân bằng nên tìm kiếm đạt O(log₂n) trong trường hợp xấu nhất.", "filename": "t.pdf", "page": 1}]
    avl_qs = build_deterministic_questions("AVL Tree", avl_ev, [1, 2, 3, 4, 5])
    assert any("O(log n)" in q["options"] for q in avl_qs)

    # Distinct ordered traversal sequences must NOT be rejected as bag-of-words duplicates
    assert not quiz_generator._options_semantically_overlapping(
        ["[A, B, C, D, E, F]", "[A, B, D, E, C, F]", "[A, C, B, F, E, D]", "[A, B, D, C, E, F]"]
    )



def test_v13_phase2_citation_before_parenthetical_and_quiz_synonym_guard() -> None:
    from app.generation.citations import cited_labels

    # Citation followed by space + parenthetical note must be recognized, while Markdown link [1](url) is ignored
    text = "Cân bằng [1] (xem thêm) và global rebalance – [3] (hỗ trợ hiểu) nhưng không bắt [2](https://example.com)."
    assert cited_labels(text, 3) == [1, 3]

    # Exact DSA synonym pairs (LIFO vs FILO, FIFO vs LILO) must be rejected as overlapping distractors
    assert quiz_generator._options_semantically_overlapping(
        ["First In First Out (FIFO)", "Last In First Out (LIFO)", "First In Last Out (FILO)", "Random Access"]
    )
    assert quiz_generator._options_semantically_overlapping(
        ["First In First Out (FIFO)", "Last In Last Out (LILO)", "Last In First Out (LIFO)", "Priority Queue"]
    )
