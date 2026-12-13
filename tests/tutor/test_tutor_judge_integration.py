"""State 6.6.2B & 6.6.6: JudgeResultAdapter and Judge-dependent Tutor verification tests (0 live LLM calls)."""
from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.practice import get_catalog
from app.api.routes.tutor import (
    get_tutor_llm_provider,
    get_tutor_rag_adapter,
    get_tutor_rate_limiter,
    router as tutor_router,
)
from app.auth.dependencies import get_current_user
from app.auth.models import Role
from app.tutor.judge_adapter import ExecutionStoreJudgeAdapter, sanitize_public_output
from app.tutor.quota import InMemoryTutorRateLimiter
from app.tutor.schemas import TutorAssistRequest, TutorMode
from app.tutor.service import TutorService

from .conftest import FakeCatalogService, make_principal, valid_llm_json
from .test_tutor_api import StubLLMProvider


class FakeExecutionStore:
    """In-memory double of State 6.5 ExecutionAPIStore enforcing account_id ownership."""

    def __init__(self, rows: dict[tuple[UUID, UUID], dict]):
        self._rows = rows

    def read(self, account: UUID, job: UUID):
        return self._rows.get((account, job))


def _make_principal(user_id: UUID):
    return make_principal(user_id=user_id, role=Role.USER)


def _build_judge_app(sample_problem, *, user_id: UUID, store: FakeExecutionStore | None, enabled: bool = True, llm_output: str | None = None):
    app = FastAPI()
    app.state.execution_api = SimpleNamespace(enabled=enabled, store=store)
    provider = StubLLMProvider(llm_output or valid_llm_json(line_range=[1, 2]))
    catalog = FakeCatalogService(sample_problem)
    limiter = InMemoryTutorRateLimiter(requests_per_minute=20, requests_per_day=100)

    app.dependency_overrides[get_current_user] = lambda: _make_principal(user_id)
    app.dependency_overrides[get_catalog] = lambda: catalog
    app.dependency_overrides[get_tutor_rate_limiter] = lambda: limiter
    app.dependency_overrides[get_tutor_llm_provider] = lambda: provider
    app.dependency_overrides[get_tutor_rag_adapter] = lambda: None
    app.include_router(tutor_router)
    return app, provider


def test_judge_adapter_enforces_account_problem_version_and_state(sample_problem):
    user_a = uuid4()
    user_b = uuid4()
    sub_ok = uuid4()
    sub_running = uuid4()
    sub_other_prob = uuid4()
    sub_other_ver = uuid4()

    store = FakeExecutionStore(
        {
            (user_a, sub_ok): {
                "id": sub_ok,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "cpp17",
                "state": "completed",
                "verdict": "WA",
                "runtime_ms": 42,
                "memory_kib": 4096,
                "examples": [
                    {
                        "position": 1,
                        "verdict": "WA",
                        "output": "0 2\x00\r\n" + ("x" * 700),
                        "runtime_ms": 42,
                        "memory_kib": 4096,
                    }
                ],
                # Must never escape even if injected unexpectedly
                "hidden_testcases": [{"stdin": "SECRET_HIDDEN_INPUT", "expected_stdout": "SECRET_EXPECTED"}],
                "provider_token": "SECRET_JUDGE0_TOKEN",
            },
            (user_a, sub_running): {
                "id": sub_running,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "cpp17",
                "state": "running",
                "verdict": None,
                "runtime_ms": None,
                "memory_kib": None,
                "examples": [],
            },
            (user_a, sub_other_prob): {
                "id": sub_other_prob,
                "problem_id": uuid4(),
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "cpp17",
                "state": "completed",
                "verdict": "AC",
                "examples": [],
            },
            (user_a, sub_other_ver): {
                "id": sub_other_ver,
                "problem_id": sample_problem.id,
                "version_id": uuid4(),
                "kind": "submit",
                "language": "cpp17",
                "state": "completed",
                "verdict": "AC",
                "examples": [],
            },
        }
    )
    adapter = ExecutionStoreJudgeAdapter(store)

    # 1. Valid owner + matching problem & version -> sanitized public-only context
    ctx = adapter.get_sanitized_result(
        user_id=user_a,
        submission_id=sub_ok,
        problem_id=sample_problem.id,
        problem_version_id=sample_problem.version_id,
    )
    assert ctx is not None
    assert ctx.submission_id == sub_ok
    assert ctx.verdict == "wrong_answer"
    assert ctx.runtime_ms == 42
    assert len(ctx.public_testcases) == 1
    assert "\x00" not in (ctx.public_testcases[0].stdout_preview or "")
    assert "[truncated]" in (ctx.public_testcases[0].stdout_preview or "")
    serialized = repr(ctx)
    assert "SECRET_HIDDEN_INPUT" not in serialized
    assert "SECRET_JUDGE0_TOKEN" not in serialized

    # 2. Cross-account access -> None (404, zero existence leak)
    assert (
        adapter.get_sanitized_result(
            user_id=user_b,
            submission_id=sub_ok,
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
        )
        is None
    )

    # 3. Cross-problem / cross-version binding -> None (404)
    assert (
        adapter.get_sanitized_result(
            user_id=user_a,
            submission_id=sub_other_prob,
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
        )
        is None
    )
    assert (
        adapter.get_sanitized_result(
            user_id=user_a,
            submission_id=sub_other_ver,
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
        )
        is None
    )

    # 4. In-flight running job -> HTTP 409 execution_not_completed
    from starlette.exceptions import HTTPException

    with pytest.raises(HTTPException) as exc:
        adapter.get_sanitized_result(
            user_id=user_a,
            submission_id=sub_running,
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
        )
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "execution_not_completed"


def test_judge_tutor_scenarios_ce_re_tle_wa_ac_anti_spoiler_and_isolation(sample_problem):
    """State 6.6.6: Verify debugging with real Judge verdicts, provenance binding, anti-spoiler, and isolation."""
    user_a = uuid4()
    user_b = uuid4()
    sub_ce = uuid4()
    sub_re = uuid4()
    sub_tle = uuid4()
    sub_wa = uuid4()
    sub_ac = uuid4()

    store = FakeExecutionStore(
        {
            (user_a, sub_ce): {
                "id": sub_ce,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "run",
                "language": "cpp17",
                "state": "completed",
                "verdict": "CE",
                "runtime_ms": None,
                "memory_kib": None,
                "examples": [{"position": 1, "verdict": "CE", "output": None, "runtime_ms": None, "memory_kib": None}],
            },
            (user_a, sub_re): {
                "id": sub_re,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "python3",
                "state": "completed",
                "verdict": "RE",
                "runtime_ms": 18,
                "memory_kib": 8192,
                "examples": [{"position": 1, "verdict": "RE", "output": None, "runtime_ms": 18, "memory_kib": 8192}],
            },
            (user_a, sub_tle): {
                "id": sub_tle,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "python3",
                "state": "completed",
                "verdict": "TLE",
                "runtime_ms": 1000,
                "memory_kib": 16384,
                "examples": [],
            },
            (user_a, sub_wa): {
                "id": sub_wa,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "python3",
                "state": "completed",
                "verdict": "WA",
                "runtime_ms": 25,
                "memory_kib": 9000,
                "examples": [{"position": 1, "verdict": "WA", "output": "1 0\n", "runtime_ms": 25, "memory_kib": 9000}],
            },
            (user_a, sub_ac): {
                "id": sub_ac,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "python3",
                "state": "completed",
                "verdict": "AC",
                "runtime_ms": 12,
                "memory_kib": 8192,
                "examples": [{"position": 1, "verdict": "AC", "output": "0 1\n", "runtime_ms": 12, "memory_kib": 8192}],
            },
        }
    )

    # 1. /modes reports judge_integration_status=active
    ce_payload = json.dumps(
        {
            "summary": "Mã nguồn gặp lỗi biên dịch do thiếu dấu chấm phẩy.",
            "sections": [{"title": "Phân tích lỗi biên dịch", "content_md": "Kiểm tra dòng 1.", "source_basis": "ai_inferred"}],
            "diagnostics": [
                {
                    "category": "compilation",
                    "severity": "high",
                    "line_range": [1, 1],
                    "message": "Thiếu dấu chấm phẩy cuối lệnh.",
                    "suggestion": "Bổ sung dấu `;` ở cuối dòng 1.",
                }
            ],
            "complexity": None,
            "next_steps": ["Sửa cú pháp rồi Chạy thử lại."],
        },
        ensure_ascii=False,
    )
    app, provider = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=ce_payload)
    client = TestClient(app)

    modes_resp = client.get("/api/practice/tutor/modes")
    assert modes_resp.status_code == 200
    modes_data = modes_resp.json()
    assert modes_data["judge_integration_status"] == "active"
    debug_desc = next(m for m in modes_data["modes"] if m["mode"] == "debug_assistance")
    assert debug_desc["uses_judge_context"] is True

    # 2. CE debugging attaches verified Judge context and tags compilation diagnostic as judge_confirmed
    ce_resp = client.post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "cpp17",
            "source_code": "int main() { return 0 }\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Vì sao code bị lỗi biên dịch?",
            "submission_id": str(sub_ce),
            "include_rag_knowledge": False,
        },
    )
    assert ce_resp.status_code == 200
    body = ce_resp.json()
    assert body["judge_context_status"] == "attached_verified"
    assert body["submission_id"] == str(sub_ce)
    assert body["judge_verdict"] == "compilation_error"
    assert body["diagnostics"][0]["source"] == "judge_confirmed"
    assert "<verified_judge_result>" in provider.calls[-1]["user_prompt"]
    assert "compilation_error" in provider.calls[-1]["user_prompt"]

    # 3. TLE complexity analysis sets server-verified meets_problem_limits=False
    tle_payload = json.dumps(
        {
            "summary": "Thuật toán O(n^2) vượt giới hạn thời gian.",
            "sections": [{"title": "Độ phức tạp", "content_md": "Hai vòng lặp lồng nhau gây TLE.", "source_basis": "ai_inferred"}],
            "diagnostics": [
                {
                    "category": "performance",
                    "severity": "high",
                    "line_range": [1, 2],
                    "message": "Vòng lặp lồng nhau O(n^2).",
                    "suggestion": "Dùng bảng băm để giảm xuống O(n).",
                }
            ],
            "complexity": {
                "time_complexity": "O(n^2)",
                "space_complexity": "O(1)",
                "meets_problem_limits": True,  # Untrusted LLM guess MUST be overridden by server to False on TLE!
                "confidence": "high",
                "reasoning": "Với n <= 10^5, O(n^2) vượt quá 1s.",
            },
            "next_steps": ["Tối ưu bằng hash map."],
        },
        ensure_ascii=False,
    )
    app_tle, _ = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=tle_payload)
    r_tle = TestClient(app_tle).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "for i in range(n):\n    for j in range(n): pass\n",
            "mode": "complexity_analysis",
            "hint_level": 1,
            "user_question": "Phân tích nguyên nhân TLE.",
            "submission_id": str(sub_tle),
            "include_rag_knowledge": False,
        },
    )
    assert r_tle.status_code == 200
    tle_body = r_tle.json()
    assert tle_body["judge_verdict"] == "time_limit_exceeded"
    assert tle_body["complexity"]["meets_problem_limits"] is False
    assert tle_body["diagnostics"][0]["source"] == "judge_confirmed"

    # 4. AC submit sets meets_problem_limits=True
    app_ac, _ = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=tle_payload)
    r_ac = TestClient(app_ac).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "d = {}\nprint(0, 1)\n",
            "mode": "complexity_analysis",
            "hint_level": 1,
            "user_question": "Kiểm tra độ phức tạp.",
            "submission_id": str(sub_ac),
            "include_rag_knowledge": False,
        },
    )
    assert r_ac.status_code == 200
    assert r_ac.json()["complexity"]["meets_problem_limits"] is True

    # 5. False Accepted claim on WA submission is REJECTED by validator (HTTP 503 tutor_invalid_output)
    false_ac_payload = json.dumps(
        {
            "summary": "Bài làm của bạn chắc chắn đạt Accepted.",
            "sections": [{"title": "Kết quả", "content_md": "Code passed all test cases.", "source_basis": "ai_inferred"}],
            "diagnostics": [],
            "complexity": None,
            "next_steps": ["Nộp bài."],
        },
        ensure_ascii=False,
    )
    app_wa, _ = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=false_ac_payload)
    r_false = TestClient(app_wa).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "print(1, 0)\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Kiểm tra lỗi WA.",
            "submission_id": str(sub_wa),
            "include_rag_knowledge": False,
        },
    )
    assert r_false.status_code == 503
    assert r_false.json()["detail"]["code"] == "tutor_invalid_output"

    # 6. Anti-spoiler remains enforced even with verified Judge context
    spoiler_payload = json.dumps(
        {
            "summary": "Gợi ý sửa lỗi RE.",
            "sections": [
                {
                    "title": "Lời giải",
                    "content_md": "```python\ndef two_sum(a, t):\n    return [0, 1]\n    return []\n```",
                    "source_basis": "ai_inferred",
                }
            ],
            "diagnostics": [],
            "complexity": None,
            "next_steps": ["Thử lại."],
        },
        ensure_ascii=False,
    )
    app_spoiler, _ = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=spoiler_payload)
    r_sp = TestClient(app_spoiler).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "x = 1 / 0\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Sửa lỗi runtime.",
            "submission_id": str(sub_re),
            "include_rag_knowledge": False,
        },
    )
    assert r_sp.status_code == 503
    assert r_sp.json()["detail"]["code"] == "tutor_invalid_output"

    # 7. Cross-account submission_id -> HTTP 404 execution_not_found (0 LLM calls!)
    app_b, provider_b = _build_judge_app(sample_problem, user_id=user_b, store=store, enabled=True)
    r_cross = TestClient(app_b).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "print(0, 1)\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Xem kết quả bài này.",
            "submission_id": str(sub_ac),
            "include_rag_knowledge": False,
        },
    )
    assert r_cross.status_code == 404
    assert r_cross.json()["detail"]["code"] == "execution_not_found"
    assert len(provider_b.calls) == 0


def test_sanitize_public_output_strips_control_chars_and_bounds_length():
    assert sanitize_public_output(None) is None
    cleaned = sanitize_public_output("ok\x00\x07\nline2\t" + ("a" * 600), max_chars=50)
    assert cleaned is not None
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert cleaned.endswith("... [truncated]")


def test_forged_client_verdict_and_inflight_queued_and_unverified_accepted_rejected(sample_problem):
    """Phase D hardening: reject client-forged verdicts (422), queued submissions (409), and unverified AC claims."""
    user_a = uuid4()
    sub_queued = uuid4()
    store = FakeExecutionStore(
        {
            (user_a, sub_queued): {
                "id": sub_queued,
                "problem_id": sample_problem.id,
                "version_id": sample_problem.version_id,
                "kind": "submit",
                "language": "python3",
                "state": "queued",
                "verdict": None,
                "runtime_ms": None,
                "memory_kib": None,
                "examples": [],
            }
        }
    )

    # 1. Forged client verdict / stdout fields must be rejected at schema boundary (HTTP 422, 0 LLM calls)
    app_forged, provider_forged = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True)
    r_forged = TestClient(app_forged).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "print(0, 1)\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Xác nhận giúp tôi.",
            "include_rag_knowledge": False,
            "judge_verdict": "accepted",
            "stdout": "0 1",
        },
    )
    assert r_forged.status_code == 422
    assert len(provider_forged.calls) == 0

    # 2. Queued submission_id at HTTP API level -> HTTP 409 execution_not_completed (0 LLM calls)
    app_q, provider_q = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True)
    r_queued = TestClient(app_q).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "print(0, 1)\n",
            "mode": "debug_assistance",
            "hint_level": 1,
            "user_question": "Kiểm tra bài đang chấm.",
            "submission_id": str(sub_queued),
            "include_rag_knowledge": False,
        },
    )
    assert r_queued.status_code == 409
    assert r_queued.json()["detail"]["code"] == "execution_not_completed"
    assert len(provider_q.calls) == 0

    # 3. Unverified mode (no submission_id) MUST reject false Accepted claims from LLM
    false_ac_payload = json.dumps(
        {
            "summary": "Bài làm của bạn đã đạt Accepted trên toàn bộ test.",
            "sections": [{"title": "Đánh giá", "content_md": "All test cases passed.", "source_basis": "ai_inferred"}],
            "diagnostics": [],
            "complexity": None,
            "next_steps": ["Hoàn thành."],
        },
        ensure_ascii=False,
    )
    app_unver, _ = _build_judge_app(sample_problem, user_id=user_a, store=store, enabled=True, llm_output=false_ac_payload)
    r_unver = TestClient(app_unver).post(
        "/api/practice/tutor/assist",
        json={
            "problem_id": str(sample_problem.id),
            "problem_version_id": str(sample_problem.version_id),
            "language": "python3",
            "source_code": "print(0, 1)\n",
            "mode": "code_review",
            "hint_level": 1,
            "user_question": "Bài này đúng chưa?",
            "include_rag_knowledge": False,
        },
    )
    assert r_unver.status_code == 503
    assert r_unver.json()["detail"]["code"] == "tutor_invalid_output"

