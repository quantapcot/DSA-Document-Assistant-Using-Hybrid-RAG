"""State V12-B1: Comprehensive 18-point task-based Groq API key routing & isolation tests."""
from __future__ import annotations

import json
import logging
import time
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import llm_client, quiz_generator, rag_engine, revision_generator
from app.generation.llm_client import LLMError, generate_answer, groq_credential_status, request_deadline
from app.generation.provider_budget import BudgetError, ProviderBudget
from app.generation.study_planner import Topic
from app.orchestration.query_rewriter import resolve_conversational_query
from app.tutor.llm_gateway import GroqTutorGateway

CHAT_SECRET = "gsk_DUMMY_CHAT_SECRET_DO_NOT_LEAK_111"
QUIZ_SECRET = "gsk_DUMMY_QUIZ_SECRET_DO_NOT_LEAK_222"
ROADMAP_SECRET = "gsk_DUMMY_ROADMAP_SECRET_DO_NOT_LEAK_333"
TUTOR_SECRET = "gsk_DUMMY_TUTOR_SECRET_DO_NOT_LEAK_444"
LEGACY_SECRET = "gsk_DUMMY_LEGACY_SECRET_DO_NOT_LEAK_999"


class FakeHTTPError(Exception):
    def __init__(self, status_code: int, body: str = "", headers: dict[str, str] | None = None):
        super().__init__(body)
        self.status_code = status_code
        self.body = body
        self.response = SimpleNamespace(headers=headers or {})


class APIConnectionError(Exception):
    pass


def _make_settings(**overrides) -> Settings:
    defaults = dict(
        _env_file=None,
        GROQ_API_KEY=SecretStr(LEGACY_SECRET),
        GROQ_API_KEY_CHAT=SecretStr(CHAT_SECRET),
        GROQ_API_KEY_QUIZ=SecretStr(QUIZ_SECRET),
        GROQ_API_KEY_ROADMAP=SecretStr(ROADMAP_SECRET),
        GROQ_API_KEY_TUTOR=SecretStr(TUTOR_SECRET),
        GROQ_MODEL="openai/gpt-oss-120b",
        GROQ_REQUESTS_PER_MINUTE=60,
        GROQ_TOKENS_PER_MINUTE=8000,
        GROQ_REQUESTS_PER_DAY=1000,
        GROQ_TOKENS_PER_DAY=200000,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def test_v12_b1_production_call_paths_route_to_exact_task_credentials(monkeypatch, caplog) -> None:
    cfg = _make_settings(GROQ_TOKENS_PER_MINUTE=100000)
    monkeypatch.setattr(llm_client, "settings", cfg)
    sim_clock = [100.0]
    monkeypatch.setattr(
        llm_client,
        "provider_budget",
        ProviderBudget(clock=lambda: sim_clock[0], sleep=lambda d: sim_clock.__setitem__(0, sim_clock[0] + d)),
    )

    captured: list[dict] = []

    def fake_call_groq(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
        captured.append({
            "api_key": api_key,
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": messages,
            "response_format": response_format,
            "stage": llm_client.provider_stage.get(),
        })
        stage = llm_client.provider_stage.get()
        if stage == "chat.rewrite":
            return "Binary Search Tree search complexity"
        if stage == "quiz.candidate":
            return json.dumps({
                "items": [{
                    "slot": 1,
                    "question": "Độ phức tạp tìm kiếm trung bình của BST cân bằng là gì?",
                    "options": ["O(log n)", "O(n^2)", "O(1)", "O(n log n)"],
                    "correct_index": 0,
                    "explanation": "Chiều cao cân bằng O(log n) [1].",
                    "sources": [1],
                }]
            })
        if stage == "quiz.checker":
            return json.dumps({
                "checks": [{
                    "slot": 1,
                    "correct_index": 0,
                    "unique_answer": True,
                    "on_topic": True,
                    "self_contained": True,
                    "vietnamese": True,
                    "source": 1,
                    "quote": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
                }]
            })
        if stage == "quiz.explanation":
            return json.dumps({"checks": [{"slot": 1, "supported": True, "distinct": True}]})
        if stage == "roadmap.draft":
            return json.dumps({
                "items": [{
                    "topic_id": "T1",
                    "objective": "Hiểu cấu trúc BST cơ bản.",
                    "key_knowledge": ["Tìm kiếm trung bình O(log n)."],
                    "sources": [1],
                    "support_quote": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
                }]
            })
        if stage == "roadmap.review":
            return json.dumps({"items": [{"topic_id": "T1", "on_topic": True, "supported": True}]})
        if stage == "tutor":
            return json.dumps({"summary": "Hint", "sections": [], "diagnostics": [], "next_steps": []})
        return "Cây BST có độ phức tạp tìm kiếm trung bình O(log n) [1]."

    monkeypatch.setattr(llm_client, "_call_groq", fake_call_groq)
    metrics = StudyMetrics(audit_enabled=True)
    tok_m = study_metrics.set(metrics)
    tok_d = request_deadline.set(time.monotonic() + 60.0)
    evidence = [{
        "filename": "bst.pdf",
        "page": 1,
        "section": "BST",
        "text": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
    }]
    try:
        with caplog.at_level(logging.INFO):
            # 1. Chat (rag_engine) -> CHAT
            rag_engine.build_chat_response("Độ phức tạp BST là gì?", evidence)
            # 2. Query Rewriter -> CHAT (no explicit concept in history triggers LLM fallback)
            resolve_conversational_query(
                "Còn độ phức tạp của nó thì sao?",
                history=[{"role": "user", "content": "Hãy giải thích thuật toán vừa học."}],
                allow_llm_fallback=True,
            )
            # 3-5. Quiz generation, verification, explanation/refill -> QUIZ
            quiz_generator.generate_quiz("Binary Search Tree", evidence, num_questions=1)
            # 6-7. Roadmap draft & review -> ROADMAP
            batch = [Topic("T1", "Binary Search Tree", (1,))]
            raw_rm, _ = revision_generator._draft_batch("Tree", batch, evidence)
            drafts = revision_generator._valid_drafts(raw_rm, batch, evidence)
            revision_generator._review_drafts("Tree", drafts, batch, evidence)
            # 8. Tutor gateway -> TUTOR
            GroqTutorGateway().generate("sys", "user", response_format={"type": "json_object"})
    finally:
        study_metrics.reset(tok_m)
        request_deadline.reset(tok_d)

    by_stage = {c["stage"]: c for c in captured}
    assert by_stage["chat"]["api_key"] == CHAT_SECRET
    assert by_stage["chat.rewrite"]["api_key"] == CHAT_SECRET
    assert by_stage["quiz.candidate"]["api_key"] == QUIZ_SECRET
    assert by_stage["quiz.checker"]["api_key"] == QUIZ_SECRET
    assert by_stage["quiz.explanation"]["api_key"] == QUIZ_SECRET
    assert by_stage["roadmap.draft"]["api_key"] == ROADMAP_SECRET
    assert by_stage["roadmap.review"]["api_key"] == ROADMAP_SECRET
    assert by_stage["tutor"]["api_key"] == TUTOR_SECRET

    # 16. Same model preserved on every single call
    assert all(c["model"] == "openai/gpt-oss-120b" for c in captured)

    # 15. Zero credential leakage in logs or audit records
    for secret in (CHAT_SECRET, QUIZ_SECRET, ROADMAP_SECRET, TUTOR_SECRET, LEGACY_SECRET):
        assert secret not in caplog.text
        assert secret not in json.dumps(metrics.provider_call_records)

    groups_recorded = {r["stage"]: r["credential_group"] for r in metrics.provider_call_records}
    assert groups_recorded["chat"] == "CHAT"
    assert groups_recorded["chat.rewrite"] == "CHAT"
    assert groups_recorded["quiz.candidate"] == "QUIZ"
    assert groups_recorded["roadmap.draft"] == "ROADMAP"
    assert groups_recorded["tutor"] == "TUTOR"


def test_v12_b1_legacy_fallback_missing_optional_and_missing_all(monkeypatch) -> None:
    # 9-10. Only legacy GROQ_API_KEY set -> all 4 groups use LEGACY backward-compatibly
    legacy_cfg = _make_settings(
        GROQ_TOKENS_PER_MINUTE=100000,
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_QUIZ=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", legacy_cfg)
    sim_clock = [100.0]
    monkeypatch.setattr(
        llm_client,
        "provider_budget",
        ProviderBudget(clock=lambda: sim_clock[0], sleep=lambda d: sim_clock.__setitem__(0, sim_clock[0] + d)),
    )
    seen_keys: list[str] = []
    seen_payloads: list[list[dict]] = []

    def fake_call(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
        seen_keys.append(api_key)
        seen_payloads.append(messages)
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", fake_call)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        for task in ("chat", "quiz_generation", "quiz_verification", "revision", "tutor"):
            assert generate_answer("SYS_PROMPT", "USER_PROMPT", task=task, raise_errors=True) == "ok"
    finally:
        request_deadline.reset(tok_d)

    assert seen_keys == [LEGACY_SECRET] * 5
    # 17. Messages completely unchanged by credential selection
    assert all(
        p == [{"role": "system", "content": "SYS_PROMPT"}, {"role": "user", "content": "USER_PROMPT"}]
        for p in seen_payloads
    )
    st = groq_credential_status()
    assert all(v["configured"] is True and v["source"] == "legacy" for v in st.values())

    # Partial dedicated (only QUIZ dedicated, others fall back to LEGACY)
    partial_cfg = _make_settings(
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", partial_cfg)
    st_partial = groq_credential_status()
    assert st_partial["QUIZ"]["source"] == "dedicated"
    assert st_partial["CHAT"]["source"] == "legacy"

    # 11. Missing all credentials returns existing not_configured error
    empty_cfg = _make_settings(
        GROQ_API_KEY=None,
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_QUIZ=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", empty_cfg)
    with pytest.raises(LLMError) as exc:
        generate_answer("sys", "user", task="chat", raise_errors=True)
    assert exc.value.code == "not_configured"


def test_v12_b1_retry_preserves_credential_and_401_429_never_switch_keys(monkeypatch) -> None:
    cfg = _make_settings(GROQ_TOKENS_PER_MINUTE=100000)
    monkeypatch.setattr(llm_client, "settings", cfg)
    sim_clock = [100.0]
    monkeypatch.setattr(
        llm_client,
        "provider_budget",
        ProviderBudget(clock=lambda: sim_clock[0], sleep=lambda d: sim_clock.__setitem__(0, sim_clock[0] + d)),
    )
    monkeypatch.setattr(llm_client, "_RETRY_DELAYS", (0.01, 0.02))
    monkeypatch.setattr(llm_client.time, "sleep", lambda _: None)

    # 12. Retry on transient APIConnectionError keeps EXACT same credential (QUIZ_SECRET)
    retry_keys: list[str] = []

    def fail_then_ok(*args, api_key, **kwargs):
        retry_keys.append(api_key)
        if len(retry_keys) == 1:
            raise APIConnectionError("reset")
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", fail_then_ok)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        assert generate_answer("s", "u", task="quiz_generation", raise_errors=True) == "ok"
    finally:
        request_deadline.reset(tok_d)
    assert retry_keys == [QUIZ_SECRET, QUIZ_SECRET]

    # 13. HTTP 429 daily quota NEVER switches to LEGACY or another key
    keys_429: list[str] = []
    monkeypatch.setattr(
        llm_client,
        "_call_groq",
        lambda *a, api_key, **kw: (keys_429.append(api_key), (_ for _ in ()).throw(FakeHTTPError(429, "daily_limit")))[1],
    )
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="chat", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code == "quota_exceeded"
    assert keys_429 == [CHAT_SECRET]

    # 14. HTTP 401 NEVER switches to LEGACY or another key
    keys_401: list[str] = []
    monkeypatch.setattr(
        llm_client,
        "_call_groq",
        lambda *a, api_key, **kw: (keys_401.append(api_key), (_ for _ in ()).throw(FakeHTTPError(401, "invalid key")))[1],
    )
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="tutor", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code == "authentication"
    assert keys_401 == [TUTOR_SECRET]


def test_v12_b1_shared_provider_quota_is_not_multiplied_across_four_keys(monkeypatch) -> None:
    # 18. With RPM=1 shared across the same Groq base URL + model, a 2nd call using a DIFFERENT task key
    # MUST hit the same shared ProviderBudget bucket instead of getting 4x quota!
    cfg = _make_settings(GROQ_REQUESTS_PER_MINUTE=1, GROQ_TOKENS_PER_MINUTE=8000)
    monkeypatch.setattr(llm_client, "settings", cfg)
    sim_clock = [100.0]
    monkeypatch.setattr(llm_client.time, "monotonic", lambda: sim_clock[0])
    shared_budget = ProviderBudget(
        clock=lambda: sim_clock[0],
        sleep=lambda d: sim_clock.__setitem__(0, sim_clock[0] + d),
    )
    monkeypatch.setattr(llm_client, "provider_budget", shared_budget)
    monkeypatch.setattr(llm_client, "_call_groq", lambda *a, **kw: "ok")

    # Tight deadline aligned to simulated clock so acquire() raises BudgetError("rate_limit") immediately on 2nd call
    tok_d = request_deadline.set(sim_clock[0] + 0.5)
    try:
        assert generate_answer("s", "u", task="chat", max_tokens=32, raise_errors=True) == "ok"
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="quiz_generation", max_tokens=32, raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code in {"rate_limit", "timeout"}
    # Only ONE shared bucket exists (not 2 separate buckets per API key)
    assert len(shared_budget.buckets) == 1
"""State V12-B1: Comprehensive 18-point task-based Groq API key routing & isolation tests."""
from __future__ import annotations

import json
import logging
import time
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import llm_client, quiz_generator, rag_engine, revision_generator
from app.generation.llm_client import LLMError, generate_answer, groq_credential_status, request_deadline
from app.generation.provider_budget import BudgetError, ProviderBudget
from app.generation.study_planner import Topic
from app.orchestration.query_rewriter import resolve_conversational_query
from app.tutor.llm_gateway import GroqTutorGateway

CHAT_SECRET = "gsk_DUMMY_CHAT_SECRET_DO_NOT_LEAK_111"
QUIZ_SECRET = "gsk_DUMMY_QUIZ_SECRET_DO_NOT_LEAK_222"
ROADMAP_SECRET = "gsk_DUMMY_ROADMAP_SECRET_DO_NOT_LEAK_333"
TUTOR_SECRET = "gsk_DUMMY_TUTOR_SECRET_DO_NOT_LEAK_444"
LEGACY_SECRET = "gsk_DUMMY_LEGACY_SECRET_DO_NOT_LEAK_999"


class FakeHTTPError(Exception):
    def __init__(self, status_code: int, body: str = "", headers: dict[str, str] | None = None):
        super().__init__(body)
        self.status_code = status_code
        self.body = body
        self.response = SimpleNamespace(headers=headers or {})


class APIConnectionError(Exception):
    pass


def _make_settings(**overrides) -> Settings:
    defaults = dict(
        _env_file=None,
        GROQ_API_KEY=SecretStr(LEGACY_SECRET),
        GROQ_API_KEY_CHAT=SecretStr(CHAT_SECRET),
        GROQ_API_KEY_QUIZ=SecretStr(QUIZ_SECRET),
        GROQ_API_KEY_ROADMAP=SecretStr(ROADMAP_SECRET),
        GROQ_API_KEY_TUTOR=SecretStr(TUTOR_SECRET),
        GROQ_MODEL="openai/gpt-oss-120b",
        GROQ_REQUESTS_PER_MINUTE=60,
        GROQ_TOKENS_PER_MINUTE=8000,
        GROQ_REQUESTS_PER_DAY=1000,
        GROQ_TOKENS_PER_DAY=200000,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def test_v12_b1_production_call_paths_route_to_exact_task_credentials(monkeypatch, caplog) -> None:
    cfg = _make_settings()
    monkeypatch.setattr(llm_client, "settings", cfg)
    monkeypatch.setattr(llm_client, "provider_budget", ProviderBudget(clock=lambda: 100.0, sleep=lambda _: None))

    captured: list[dict] = []

    def fake_call_groq(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
        captured.append({
            "api_key": api_key,
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": messages,
            "response_format": response_format,
            "stage": llm_client.provider_stage.get(),
        })
        stage = llm_client.provider_stage.get()
        if stage == "chat.rewrite":
            return "Binary Search Tree search complexity"
        if stage == "quiz.candidate":
            return json.dumps({
                "items": [{
                    "slot": 1,
                    "question": "Độ phức tạp tìm kiếm trung bình của BST cân bằng là gì?",
                    "options": ["O(log n)", "O(n^2)", "O(1)", "O(n log n)"],
                    "correct_index": 0,
                    "explanation": "Chiều cao cân bằng O(log n) [1].",
                    "sources": [1],
                }]
            })
        if stage == "quiz.checker":
            return json.dumps({
                "checks": [{
                    "slot": 1,
                    "correct_index": 0,
                    "unique_answer": True,
                    "on_topic": True,
                    "self_contained": True,
                    "vietnamese": True,
                    "source": 1,
                    "quote": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
                }]
            })
        if stage == "quiz.explanation":
            return json.dumps({"checks": [{"slot": 1, "supported": True, "distinct": True}]})
        if stage == "roadmap.draft":
            return json.dumps({
                "items": [{
                    "topic_id": "T1",
                    "objective": "Hiểu cấu trúc BST cơ bản.",
                    "key_knowledge": ["Tìm kiếm trung bình O(log n)."],
                    "sources": [1],
                    "support_quote": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
                }]
            })
        if stage == "roadmap.review":
            return json.dumps({"items": [{"topic_id": "T1", "on_topic": True, "supported": True}]})
        if stage == "tutor":
            return json.dumps({"summary": "Hint", "sections": [], "diagnostics": [], "next_steps": []})
        return "Cây BST có độ phức tạp tìm kiếm trung bình O(log n) [1]."

    monkeypatch.setattr(llm_client, "_call_groq", fake_call_groq)
    metrics = StudyMetrics(audit_enabled=True)
    tok_m = study_metrics.set(metrics)
    tok_d = request_deadline.set(time.monotonic() + 60.0)
    evidence = [{
        "filename": "bst.pdf",
        "page": 1,
        "section": "BST",
        "text": "Binary Search Tree (BST) search takes O(log n) average time on balanced trees.",
    }]
    try:
        with caplog.at_level(logging.INFO):
            # 1. Chat (rag_engine) -> CHAT
            rag_engine.build_chat_response("Độ phức tạp BST là gì?", evidence)
            # 2. Query Rewriter -> CHAT (no explicit concept in history triggers LLM fallback)
            resolve_conversational_query(
                "Còn độ phức tạp của nó thì sao?",
                history=[{"role": "user", "content": "Hãy giải thích thuật toán vừa học."}],
                allow_llm_fallback=True,
            )
            # 3-5. Quiz generation, verification, explanation/refill -> QUIZ
            quiz_generator.generate_quiz("Binary Search Tree", evidence, num_questions=1)
            # 6-7. Roadmap draft & review -> ROADMAP
            batch = [Topic("T1", "Binary Search Tree", (1,))]
            raw_rm, _ = revision_generator._draft_batch("Tree", batch, evidence)
            drafts = revision_generator._valid_drafts(raw_rm, batch, evidence)
            revision_generator._review_drafts("Tree", drafts, batch, evidence)
            # 8. Tutor gateway -> TUTOR
            GroqTutorGateway().generate("sys", "user", response_format={"type": "json_object"})
    finally:
        study_metrics.reset(tok_m)
        request_deadline.reset(tok_d)

    by_stage = {c["stage"]: c for c in captured}
    assert by_stage["chat"]["api_key"] == CHAT_SECRET
    assert by_stage["chat.rewrite"]["api_key"] == CHAT_SECRET
    assert by_stage["quiz.candidate"]["api_key"] == QUIZ_SECRET
    assert by_stage["quiz.checker"]["api_key"] == QUIZ_SECRET
    assert by_stage["quiz.explanation"]["api_key"] == QUIZ_SECRET
    assert by_stage["roadmap.draft"]["api_key"] == ROADMAP_SECRET
    assert by_stage["roadmap.review"]["api_key"] == ROADMAP_SECRET
    assert by_stage["tutor"]["api_key"] == TUTOR_SECRET

    # 16. Same model preserved on every single call
    assert all(c["model"] == "openai/gpt-oss-120b" for c in captured)

    # 15. Zero credential leakage in logs or audit records
    for secret in (CHAT_SECRET, QUIZ_SECRET, ROADMAP_SECRET, TUTOR_SECRET, LEGACY_SECRET):
        assert secret not in caplog.text
        assert secret not in json.dumps(metrics.provider_call_records)

    groups_recorded = {r["stage"]: r["credential_group"] for r in metrics.provider_call_records}
    assert groups_recorded["chat"] == "CHAT"
    assert groups_recorded["chat.rewrite"] == "CHAT"
    assert groups_recorded["quiz.candidate"] == "QUIZ"
    assert groups_recorded["roadmap.draft"] == "ROADMAP"
    assert groups_recorded["tutor"] == "TUTOR"


def test_v12_b1_legacy_fallback_missing_optional_and_missing_all(monkeypatch) -> None:
    # 9-10. Only legacy GROQ_API_KEY set -> all 4 groups use LEGACY backward-compatibly
    legacy_cfg = _make_settings(
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_QUIZ=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", legacy_cfg)
    monkeypatch.setattr(llm_client, "provider_budget", ProviderBudget(clock=lambda: 100.0, sleep=lambda _: None))
    seen_keys: list[str] = []
    seen_payloads: list[list[dict]] = []

    def fake_call(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
        seen_keys.append(api_key)
        seen_payloads.append(messages)
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", fake_call)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        for task in ("chat", "quiz_generation", "quiz_verification", "revision", "tutor"):
            assert generate_answer("SYS_PROMPT", "USER_PROMPT", task=task, raise_errors=True) == "ok"
    finally:
        request_deadline.reset(tok_d)

    assert seen_keys == [LEGACY_SECRET] * 5
    # 17. Messages completely unchanged by credential selection
    assert all(
        p == [{"role": "system", "content": "SYS_PROMPT"}, {"role": "user", "content": "USER_PROMPT"}]
        for p in seen_payloads
    )
    st = groq_credential_status()
    assert all(v["configured"] is True and v["source"] == "legacy" for v in st.values())

    # Partial dedicated (only QUIZ dedicated, others fall back to LEGACY)
    partial_cfg = _make_settings(
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", partial_cfg)
    st_partial = groq_credential_status()
    assert st_partial["QUIZ"]["source"] == "dedicated"
    assert st_partial["CHAT"]["source"] == "legacy"

    # 11. Missing all credentials returns existing not_configured error
    empty_cfg = _make_settings(
        GROQ_API_KEY=None,
        GROQ_API_KEY_CHAT=None,
        GROQ_API_KEY_QUIZ=None,
        GROQ_API_KEY_ROADMAP=None,
        GROQ_API_KEY_TUTOR=None,
    )
    monkeypatch.setattr(llm_client, "settings", empty_cfg)
    with pytest.raises(LLMError) as exc:
        generate_answer("sys", "user", task="chat", raise_errors=True)
    assert exc.value.code == "not_configured"


def test_v12_b1_retry_preserves_credential_and_401_429_never_switch_keys(monkeypatch) -> None:
    cfg = _make_settings()
    monkeypatch.setattr(llm_client, "settings", cfg)
    monkeypatch.setattr(llm_client, "provider_budget", ProviderBudget(clock=lambda: 100.0, sleep=lambda _: None))
    monkeypatch.setattr(llm_client, "_RETRY_DELAYS", (0.01, 0.02))
    monkeypatch.setattr(llm_client.time, "sleep", lambda _: None)

    # 12. Retry on transient APIConnectionError keeps EXACT same credential (QUIZ_SECRET)
    retry_keys: list[str] = []

    def fail_then_ok(*args, api_key, **kwargs):
        retry_keys.append(api_key)
        if len(retry_keys) == 1:
            raise APIConnectionError("reset")
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", fail_then_ok)
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        assert generate_answer("s", "u", task="quiz_generation", raise_errors=True) == "ok"
    finally:
        request_deadline.reset(tok_d)
    assert retry_keys == [QUIZ_SECRET, QUIZ_SECRET]

    # 13. HTTP 429 daily quota NEVER switches to LEGACY or another key
    keys_429: list[str] = []
    monkeypatch.setattr(
        llm_client,
        "_call_groq",
        lambda *a, api_key, **kw: (keys_429.append(api_key), (_ for _ in ()).throw(FakeHTTPError(429, "daily_limit")))[1],
    )
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="chat", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code == "quota_exceeded"
    assert keys_429 == [CHAT_SECRET]

    # 14. HTTP 401 NEVER switches to LEGACY or another key
    keys_401: list[str] = []
    monkeypatch.setattr(
        llm_client,
        "_call_groq",
        lambda *a, api_key, **kw: (keys_401.append(api_key), (_ for _ in ()).throw(FakeHTTPError(401, "invalid key")))[1],
    )
    tok_d = request_deadline.set(time.monotonic() + 30.0)
    try:
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="tutor", raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code == "authentication"
    assert keys_401 == [TUTOR_SECRET]


def test_v12_b1_shared_provider_quota_is_not_multiplied_across_four_keys(monkeypatch) -> None:
    # 18. With RPM=1 shared across the same Groq base URL + model, a 2nd call using a DIFFERENT task key
    # MUST hit the same shared ProviderBudget bucket instead of getting 4x quota!
    cfg = _make_settings(GROQ_REQUESTS_PER_MINUTE=1, GROQ_TOKENS_PER_MINUTE=8000)
    monkeypatch.setattr(llm_client, "settings", cfg)
    shared_budget = ProviderBudget(clock=lambda: 100.0, sleep=lambda _: None)
    monkeypatch.setattr(llm_client, "provider_budget", shared_budget)
    monkeypatch.setattr(llm_client, "_call_groq", lambda *a, **kw: "ok")

    # Tight deadline so acquire() fails fast instead of waiting 60s when RPM=1 is already consumed
    tok_d = request_deadline.set(time.monotonic() + 0.05)
    try:
        assert generate_answer("s", "u", task="chat", max_tokens=32, raise_errors=True) == "ok"
        with pytest.raises(LLMError) as exc:
            generate_answer("s", "u", task="quiz_generation", max_tokens=32, raise_errors=True)
    finally:
        request_deadline.reset(tok_d)
    assert exc.value.code in {"rate_limit", "timeout"}
    # Only ONE shared bucket exists (not 2 separate buckets per API key)
    assert len(shared_budget._buckets) == 1
