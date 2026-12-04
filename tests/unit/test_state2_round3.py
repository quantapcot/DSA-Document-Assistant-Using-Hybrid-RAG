"""Regression tests for State 2 Corrective Round 3: D-10, D-11, D-12, and D-03 (A* Search)."""
from __future__ import annotations

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.generation import llm_client, rag_engine
from app.generation.citations import cited_labels, has_invalid_citations
from app.generation.provider_budget import BudgetError, ProviderBudget
from app.orchestration.chat_retrieval import retrieve_chat_evidence
from app.orchestration.intent_router import plan_chat_query


# ── D-10: Substantive, facet-aware complexity evidence coverage ──────────────


def _run_chat_ev(query: str, text: str):
    async def retrieve(_q):
        return [{
            "chunk_id": "p1", "filename": "dsa.pdf", "page": 1,
            "text": text, "score": 0.94, "workspace_id": "w1", "corpus_id": "c1",
        }], "hybrid_rerank"

    plan = plan_chat_query(query)
    return plan, asyncio.run(retrieve_chat_evidence(plan, retrieve, "w1", "c1"))


def test_d10_space_requested_not_satisfied_by_time_only_and_reported_in_answer(monkeypatch):
    text = "Merge Sort has a worst-case time complexity of O(n log n) because it divides the array in half."
    plan, ev = _run_chat_ev("What is the space complexity of Merge Sort?", text)
    assert ev.covered == {"Merge Sort": (1,)}
    assert ev.missing_facets == ("độ phức tạp của Merge Sort (không gian)",)
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: "Merge Sort divides arrays [1].")
    resp = rag_engine.build_chat_response(plan.query, ev.passages, plan.intent, coverage=ev)
    assert "độ phức tạp của Merge Sort (không gian)" in resp.answer


def test_d10_time_requested_not_satisfied_by_space_only():
    text = "Merge Sort requires O(n) auxiliary space complexity to store temporary merged arrays."
    _, ev = _run_chat_ev("What is the time complexity of Merge Sort?", text)
    assert ev.missing_facets == ("độ phức tạp của Merge Sort (thời gian)",)


def test_d10_both_facets_checked_independently():
    time_only = "Merge Sort has time complexity O(n log n) in all cases."
    space_only = "Merge Sort uses O(n) auxiliary space complexity for temporary arrays."
    both_text = f"{time_only} {space_only}"

    q = "Phân tích độ phức tạp thời gian và không gian của Merge Sort"
    assert _run_chat_ev(q, time_only)[1].missing_facets == ("độ phức tạp của Merge Sort (không gian)",)
    assert _run_chat_ev(q, space_only)[1].missing_facets == ("độ phức tạp của Merge Sort (thời gian)",)
    assert _run_chat_ev(q, both_text)[1].missing_facets == ()


@pytest.mark.parametrize("text", [
    # Keyword presence alone without substantive value
    "Merge Sort is a sorting algorithm. We will discuss the space complexity of Merge Sort in chapter 5.",
    # Negation of complexity coverage
    "Merge Sort divides arrays recursively. This chapter does not cover the space complexity O(n) of Merge Sort.",
    # Unrelated algorithm mention + pronoun continuation
    "Merge Sort divides arrays recursively. Quick Sort has space complexity O(log n). Its auxiliary space is O(log n).",
    # Isolated ambiguous Big-O without space context
    "Merge Sort is a divide and conquer algorithm that runs in O(n log n).",
])
def test_d10_non_substantive_negated_unrelated_or_ambiguous_evidence_fails_space_facet(text):
    _, ev = _run_chat_ev("What is the space complexity of Merge Sort?", text)
    assert ev.covered == {"Merge Sort": (1,)}
    assert ev.missing_facets == ("độ phức tạp của Merge Sort (không gian)",)


def test_d10_vietnamese_bilingual_space_evidence_satisfies_facet():
    text = "Merge Sort là thuật toán chia để trị có độ phức tạp không gian O(n) vì cần mảng phụ."
    _, ev = _run_chat_ev("Độ phức tạp không gian của Merge Sort là gì?", text)
    assert ev.covered == {"Merge Sort": (1,)}
    assert ev.missing_facets == ()


# ── D-11: Mandatory TPM > 0 across all 8 RPM/TPM/RPD combinations ───────────


@pytest.mark.parametrize("rpm,tpm,rpd,expected_allowed", [
    (0, 0, 0, False),
    (30, 0, 0, False),
    (0, 0, 1000, False),
    (30, 0, 1000, False),
    (0, 8000, 0, True),
    (30, 8000, 0, True),
    (0, 8000, 1000, True),
    (30, 8000, 1000, True),
])
def test_d11_all_eight_quota_combinations(monkeypatch, rpm, tpm, rpd, expected_allowed):
    sdk = MagicMock()
    sdk.return_value.__enter__.return_value.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="OK"))],
        usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10, total_tokens=30),
    )
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=sdk))
    monkeypatch.setattr(llm_client, "provider_budget", ProviderBudget(clock=lambda: 100.0, sleep=lambda _: None))
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY=SecretStr("test-key"),
        GROQ_REQUESTS_PER_MINUTE=rpm, GROQ_TOKENS_PER_MINUTE=tpm, GROQ_REQUESTS_PER_DAY=rpd,
    ))
    if expected_allowed:
        assert llm_client.generate_answer("sys", "short prompt", max_tokens=200, raise_errors=True) == "OK"
        assert sdk.return_value.__enter__.return_value.chat.completions.create.call_count == 1
        # Oversized prompt must be blocked with rate_limit (distinguishable from not_configured)
        with pytest.raises(llm_client.LLMError) as err:
            llm_client.generate_answer("sys", "x" * 20000, max_tokens=2000, raise_errors=True)
        assert err.value.code == "rate_limit"
    else:
        with pytest.raises(llm_client.LLMError) as err:
            llm_client.generate_answer("sys", "short prompt", max_tokens=200, raise_errors=True)
        assert err.value.code == "not_configured"
        sdk.assert_not_called()


def test_d11_default_quota_bypass_is_disabled_and_concurrent_tpm_is_enforced():
    assert Settings(_env_file=None).GROQ_ALLOW_UNCONFIGURED_QUOTA is False
    limiter = ProviderBudget(clock=lambda: 100.0, sleep=lambda _: pytest.fail("deadline should block wait"))
    barrier = Barrier(3)

    def worker(_):
        barrier.wait(timeout=5)
        try:
            limiter.acquire("shared-key", 5000, rpm=30, tpm=8000, rpd=1000, deadline=100.5)
            return "ok"
        except BudgetError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(worker, range(3)))
    assert outcomes.count("ok") == 1 and outcomes.count("rate_limit") == 2


# ── D-12: Malformed citation rejection while preserving code & Markdown ──────


@pytest.mark.parametrize("bad_answer", [
    "Quick Sort uses [1, 99] and [1].",
    "Quick Sort uses [1, 2] and [1].",
    "Quick Sort uses [-1] and [1].",
    "Quick Sort uses [0] and [1].",
    "Quick Sort uses [99] and [1].",
    "Quick Sort uses [1][99].",
    "Quick Sort uses [1-3] and [1].",
    "Quick Sort uses [1–3] and [1].",
])
def test_d12_malformed_and_out_of_range_citations_trigger_extractive_fallback(monkeypatch, bad_answer):
    passage = "Quick Sort uses divide and conquer by partitioning around a pivot."
    assert has_invalid_citations(bad_answer, 1) is True
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: bad_answer)
    resp = rag_engine.build_chat_response(
        "Explain Quick Sort",
        [{"filename": "sort.pdf", "page": 2, "text": passage, "score": 0.9}],
        "explanation",
    )
    assert resp.generation_mode == "extractive"
    assert resp.generation_error == "invalid_output"
    assert resp.answer == f"**[1]** {passage}"
    assert [c.label for c in resp.citations] == [1]


@pytest.mark.parametrize("good_answer", [
    "Quick Sort partitions around a pivot [1].",
    "Use `arr[0]` and `a[1, 99]` when partitioning [1].",
    "Partitioning [1]:\n```python\nval = arr[0] + arr[99]\nres = [1, 99]\n```",
    "The first element arr[0] and dp[i][99] are compared [1].",
    "See [1](https://example.com) and [docs](https://example.com) for background [1].\n- [ ] practice",
])
def test_d12_valid_citations_code_and_markdown_syntax_preserved(monkeypatch, good_answer):
    passage = "Quick Sort uses divide and conquer by partitioning around a pivot."
    assert has_invalid_citations(good_answer, 1) is False
    assert cited_labels(good_answer, 1) == [1]
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: good_answer)
    resp = rag_engine.build_chat_response(
        "Explain Quick Sort",
        [{"filename": "sort.pdf", "page": 2, "text": passage, "score": 0.9}],
        "explanation",
    )
    assert resp.generation_mode == "llm"
    assert resp.generation_error is None
    assert [c.label for c in resp.citations] == [1]


# ── D-03: A* Search minor boundary case ──────────────────────────────────────


@pytest.mark.parametrize("query,expected_target", [
    ("How does A* search use heuristics?", "A* Search"),
    ("Thuật toán A* hoạt động như thế nào?", "A* Search"),
    ("Explain A* Search for shortest path", "A* Search"),
])
def test_d03_a_star_search_extracted_cleanly(query, expected_target):
    plan = plan_chat_query(query)
    assert expected_target in [t.name for t in plan.targets]


def test_d03_ordinary_a_search_not_confused_with_a_star():
    plan = plan_chat_query("Do a search in a sorted array")
    assert "A* Search" not in [t.name for t in plan.targets]
