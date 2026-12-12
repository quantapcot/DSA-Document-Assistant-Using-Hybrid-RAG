"""Automated tests for State 6.6.3 (Progressive Hints, Algorithm Explanation, Complexity Analysis,
Optimization Suggestions) and Technical Corrections C18–C25.

Note: Mock provider tests verify pipeline, schema, anti-spoiler, provenance, budget, and contract
behavior ONLY — they do NOT claim live LLM pedagogical quality is verified.
"""
from __future__ import annotations

import json

from fastapi.testclient import TestClient
import pytest

from app.practice.schemas import SupportedLanguage
from app.tutor.context_builder import TutorContextBuilder
from app.tutor.schemas import TutorAssistRequest, TutorMode, resolve_completion_budget
from app.tutor.service import TutorService
from app.tutor.quota import InMemoryTutorRateLimiter

from .conftest import FakeCatalogService, valid_llm_json
from .test_tutor_api import StubLLMProvider, _base_payload, build_test_app


# ---------------------------------------------------------------------------
# 1. Progressive Hints (L1, L2, L3, anti-spoiler, single-call, empty source)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("hint_level,expected_budget", [(1, 512), (2, 768), (3, 1024)])
def test_progressive_hints_levels_1_2_3_with_empty_source_and_single_call(sample_problem, hint_level, expected_budget):
    hint_payload = json.dumps({
        "summary": f"Gợi ý cấp độ {hint_level} giúp bạn định hướng cách tiếp cận bài toán.",
        "sections": [
            {
                "title": f"Gợi ý cấp độ {hint_level}",
                "content_md": "Hãy nghĩ xem cấu trúc dữ liệu nào hỗ trợ tra cứu phần bù nhanh hơn duyệt tuyến tính.",
                "source_basis": "ai_inferred",
            }
        ],
        "diagnostics": [],
        "complexity": None,
        "next_steps": ["Thử kiểm tra với ví dụ công khai [2, 7, 11, 15], target = 9."],
    }, ensure_ascii=False)

    app, provider = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(hint_payload))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(
            sample_problem,
            mode="progressive_hints",
            hint_level=hint_level,
            source_code="",
        ),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["mode"] == "progressive_hints"
    assert data["hint_level"] == hint_level
    assert data["citations"] == []
    # Single LLM call per request & exact mode-specific completion budget passed
    assert len(provider.calls) == 1
    assert provider.calls[0]["max_tokens"] == expected_budget
    assert f"Level {hint_level}" in provider.calls[0]["system_prompt"]


@pytest.mark.parametrize("bad_level", [0, 4, -1, "1", True])
def test_progressive_hints_rejects_invalid_hint_level(sample_problem, bad_level):
    app, provider = build_test_app(sample_problem=sample_problem)
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="progressive_hints", hint_level=bad_level),
    )
    assert resp.status_code == 422
    assert len(provider.calls) == 0


@pytest.mark.parametrize("hint_level,field,spoiler_text", [
    (1, "sections", "```python\ndef solve(nums, target):\n    return [0, 1]\n```"),
    (1, "next_steps", "Hãy viết def solve(nums, target): return [0, 1]"),
    (1, "diagnostics", "Thay bằng #include <iostream>\nint main() { return 0; }"),
    (2, "sections", "#include <bits/stdc++.h>\nusing namespace std;\nint main() { cout << 0; return 0; }"),
    (3, "sections", "#include <iostream>\nint main() { int a,b; return 0; }"),
])
def test_c20_anti_spoiler_blocks_spoilers_across_all_textual_fields(sample_problem, hint_level, field, spoiler_text):
    payload = json.loads(valid_llm_json(line_range=None))
    if field == "sections":
        payload["sections"][0]["content_md"] = spoiler_text
    elif field == "next_steps":
        payload["next_steps"][0] = spoiler_text
    elif field == "diagnostics":
        payload["diagnostics"][0]["suggestion"] = spoiler_text

    app, _ = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(json.dumps(payload)))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="progressive_hints", hint_level=hint_level, source_code=""),
    )
    assert resp.status_code == 503
    assert resp.json()["detail"]["code"] == "tutor_invalid_output"


# ---------------------------------------------------------------------------
# 2. Algorithm Explanation (Python/C++, empty source, no RAG/citations)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("language,source_code", [
    ("python3", ""),
    ("cpp17", "#include <vector>\nint main() { return 0; }\n"),
])
def test_algorithm_explanation_python_and_cpp_without_rag(sample_problem, language, source_code):
    algo_payload = json.dumps({
        "summary": "Thuật toán dùng Hash Table lưu chỉ số các phần tử đã duyệt để tìm phần bù trong O(1) trung bình.",
        "sections": [
            {
                "title": "Nguyên lý & Cấu trúc dữ liệu",
                "content_md": "Duyệt mảng một lần, lưu giá trị -> chỉ số vào bảng băm (suy luận AI, chưa đối chiếu RAG).",
                "source_basis": "ai_inferred",
            }
        ],
        "diagnostics": [],
        "complexity": {
            "time_complexity": "O(n) trung bình",
            "space_complexity": "O(n)",
            "meets_problem_limits": True,  # Server MUST override to None (C21)
            "confidence": "medium",
            "reasoning": "Mỗi phần tử được tra cứu và chèn vào bảng băm một lần.",
        },
        "next_steps": ["Tự kiểm tra trường hợp hai phần tử trùng giá trị (vd: target = 6, nums = [3, 3])."],
    }, ensure_ascii=False)

    app, provider = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(algo_payload))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="algorithm_explanation", language=language, source_code=source_code),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["mode"] == "algorithm_explanation"
    assert data["citations"] == []
    assert data["complexity"]["meets_problem_limits"] is None  # C21 server override
    assert provider.calls[0]["max_tokens"] == 1024


def test_algorithm_explanation_rejects_forged_rag_grounded_provenance(sample_problem):
    payload = json.loads(valid_llm_json(line_range=None))
    payload["sections"][0]["source_basis"] = "rag_grounded"
    app, _ = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(json.dumps(payload)))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="algorithm_explanation", source_code=""),
    )
    assert resp.status_code == 503
    assert resp.json()["detail"]["code"] == "tutor_invalid_output"


# ---------------------------------------------------------------------------
# 3. Complexity Analysis (independent fixtures, multi-var, uncertain, C21)
# ---------------------------------------------------------------------------

COMPLEXITY_FIXTURES = [
    ("linear_loop", "for x in nums:\n    total += x\n", "O(n)", "O(1)"),
    ("nested_loops", "for i in range(n):\n    for j in range(n):\n        c += 1\n", "O(n^2)", "O(1)"),
    ("binary_search", "l, r = 0, n - 1\nwhile l <= r:\n    m = (l + r) // 2\n    r = m - 1\n", "O(log n)", "O(1)"),
    ("recursion", "def fib(n):\n    return n if n <= 1 else fib(n-1) + fib(n-2)\n", "O(2^n)", "O(n) recursion stack"),
    ("multi_var_graph", "for u in range(V):\n    for v in adj[u]:\n        pass\n", "O(V + E)", "O(1) auxiliary"),
    ("uncertain_helper", "result = external_helper(nums)\n", "Không đủ dữ kiện (phụ thuộc external_helper)", "Không đủ dữ kiện"),
]


@pytest.mark.parametrize("name,code,expected_time,expected_space", COMPLEXITY_FIXTURES)
def test_complexity_analysis_fixtures_and_c21_null_limits(sample_problem, name, code, expected_time, expected_space):
    comp_payload = json.dumps({
        "summary": f"Phân tích độ phức tạp tiệm cận cho {name}.",
        "sections": [
            {"title": "Độ phức tạp thời gian & không gian", "content_md": f"Time: {expected_time}, Space: {expected_space}.", "source_basis": "ai_inferred"}
        ],
        "diagnostics": [],
        "complexity": {
            "time_complexity": expected_time,
            "space_complexity": expected_space,
            "meets_problem_limits": True,  # C21: Server MUST force None without Judge
            "confidence": "low" if "Không đủ" in expected_time else "medium",
            "reasoning": "Suy luận tĩnh dựa trên cấu trúc vòng lặp/đệ quy.",
        },
        "next_steps": ["Kiểm tra lại các giả định về biến đầu vào và cấu trúc dữ liệu."],
    }, ensure_ascii=False)

    app, provider = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(comp_payload))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="complexity_analysis", source_code=code),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["complexity"]["time_complexity"] == expected_time
    assert data["complexity"]["space_complexity"] == expected_space
    assert data["complexity"]["meets_problem_limits"] is None
    assert provider.calls[0]["max_tokens"] == 1024


def test_complexity_and_optimization_reject_empty_source_code(sample_problem):
    app, provider = build_test_app(sample_problem=sample_problem)
    client = TestClient(app)
    for mode in ("complexity_analysis", "optimization_suggestions"):
        resp = client.post(
            "/api/practice/tutor/assist",
            json=_base_payload(sample_problem, mode=mode, source_code="   \n"),
        )
        assert resp.status_code == 400
        assert resp.json()["detail"]["code"] == "invalid_tutor_mode_input"
    assert len(provider.calls) == 0


# ---------------------------------------------------------------------------
# 4. Optimization Suggestions (trade-offs, no guaranteed Accepted)
# ---------------------------------------------------------------------------

def test_optimization_suggestions_success_and_rejects_guaranteed_accepted(sample_problem):
    opt_ok = json.dumps({
        "summary": "Có thể giảm độ phức tạp từ O(n^2) xuống O(n) trung bình bằng Hash Table.",
        "sections": [
            {"title": "Nút thắt & Đánh đổi Time/Space", "content_md": "Dùng bảng băm đánh đổi O(n) bộ nhớ phụ để giảm thời gian tra cứu.", "source_basis": "ai_inferred"}
        ],
        "diagnostics": [],
        "complexity": {
            "time_complexity": "O(n^2) -> O(n) trung bình",
            "space_complexity": "O(1) -> O(n)",
            "meets_problem_limits": None,
            "confidence": "medium",
            "reasoning": "Dựa trên tra cứu phần bù trên bảng băm; trường hợp xấu nhất do va chạm băm là O(n^2).",
        },
        "next_steps": ["Thử thay vòng lặp trong bằng tra cứu dict và kiểm tra lại điều kiện hai chỉ số phân biệt."],
    }, ensure_ascii=False)

    app, provider = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(opt_ok))
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="optimization_suggestions"),
    )
    assert resp.status_code == 200, resp.text
    assert provider.calls[0]["max_tokens"] == 1280

    # Fabricated guaranteed Accepted claim -> rejected (C21/C22)
    forged_opt = valid_llm_json(summary="Đổi sang Hash Table sẽ chắc chắn đạt Accepted trên mọi testcase!")
    app2, _ = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(forged_opt))
    client2 = TestClient(app2)
    resp2 = client2.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="optimization_suggestions"),
    )
    assert resp2.status_code == 503
    assert resp2.json()["detail"]["code"] == "tutor_invalid_output"


# ---------------------------------------------------------------------------
# 5. Cross-cutting Technical Corrections (C19, C22, C24, C25)
# ---------------------------------------------------------------------------

def test_c19_python_static_parser_guards_deep_nesting(sample_problem):
    deep_nested = "(" * 80 + "1" + ")" * 80
    ctx = TutorContextBuilder().build(
        FakeCatalogService(sample_problem),
        TutorAssistRequest(
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
            language=SupportedLanguage.PYTHON3,
            source_code=deep_nested,
            mode=TutorMode.DEBUG_ASSISTANCE,
        ),
    )
    assert ctx.static_syntax_note is not None
    assert "vượt giới hạn" in ctx.static_syntax_note


@pytest.mark.parametrize("malformed_json", [
    json.dumps({"summary": "ok", "sections": "not-a-list", "diagnostics": [], "complexity": None, "next_steps": ["a"]}),
    json.dumps({"summary": "ok", "sections": [{"title": "t", "content_md": "c"}], "diagnostics": 123, "complexity": None, "next_steps": ["a"]}),
    json.dumps({"summary": "ok", "sections": ["not-a-dict"], "diagnostics": [], "complexity": None, "next_steps": ["a"]}),
    json.dumps({"summary": "ok", "sections": [{"title": "t", "content_md": "c"}], "diagnostics": [], "complexity": None, "next_steps": {}}),
])
def test_c22_malformed_json_field_types_return_controlled_503(sample_problem, malformed_json):
    app, _ = build_test_app(sample_problem=sample_problem, llm_provider=StubLLMProvider(malformed_json))
    client = TestClient(app)
    resp = client.post("/api/practice/tutor/assist", json=_base_payload(sample_problem))
    assert resp.status_code == 503
    assert resp.json()["detail"]["code"] == "tutor_invalid_output"


def test_c25_full_pipeline_deadline_expires_before_provider_call(sample_problem):
    provider = StubLLMProvider(valid_llm_json(line_range=[1, 2]))
    service = TutorService(
        catalog=FakeCatalogService(sample_problem),
        rate_limiter=InMemoryTutorRateLimiter(),
        llm_provider=provider,
        request_timeout_seconds=0.0,  # Already expired before DB/LLM
    )
    with pytest.raises(Exception) as exc:
        service.assist(
            user_id=sample_problem.id,
            request=TutorAssistRequest(
                problem_id=sample_problem.id,
                problem_version_id=sample_problem.version_id,
                language=SupportedLanguage.PYTHON3,
                source_code="x = 1\n",
                mode=TutorMode.EXPLAIN_CODE,
            ),
        )
    assert exc.value.status_code == 504
    assert exc.value.detail["code"] == "tutor_timeout"
    assert len(provider.calls) == 0


def test_c24_mode_registry_reflects_configured_limits_and_budgets(sample_problem, monkeypatch):
    from app.core import config as config_mod

    monkeypatch.setattr(config_mod.settings, "TUTOR_MAX_ADMISSION_TOKENS", 3600)
    monkeypatch.setattr(config_mod.settings, "TUTOR_MAX_COMPLETION_TOKENS", 900)
    app, _ = build_test_app(sample_problem=sample_problem)
    client = TestClient(app)
    resp = client.get("/api/practice/tutor/modes")
    assert resp.status_code == 200
    body = resp.json()
    assert body["limits"]["max_admission_tokens"] == 3600
    assert body["limits"]["max_completion_tokens"] == 900
    assert all(m["completion_budget"] <= 900 for m in body["modes"])
    assert resolve_completion_budget(TutorMode.PROGRESSIVE_HINTS, hint_level=1, max_completion_cap=900) == 512
