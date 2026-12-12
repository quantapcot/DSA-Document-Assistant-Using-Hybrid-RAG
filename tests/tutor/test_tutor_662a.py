"""Automated tests for State 6.6.2A Static Code Analysis (debug_assistance & code_review),
C16 token budget measurements, and C17 deadline/timeout handling.
"""
from __future__ import annotations

import json
import subprocess
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.generation.llm_client import LLMError, request_deadline
from app.practice.schemas import SupportedLanguage
from app.tutor.context_builder import TutorContextBuilder
from app.tutor.prompt_builder import TutorPromptBuilder
from app.tutor.quota import estimate_tutor_admission_tokens
from app.tutor.schemas import MAX_ADMISSION_TOKENS, TutorAssistRequest, TutorMode

from .conftest import FakeCatalogService, valid_llm_json
from .test_tutor_api import StubLLMProvider, _base_payload, build_test_app


PYTHON_BUGGY_CODE = """def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(i, len(nums)):  # off-by-one: j should start at i + 1
            if nums[i] + nums[j] == target:
                return [i, j]
    return []
"""

CPP_BUGGY_CODE = """#include <iostream>
#include <vector>
using namespace std;
int main() {
    int n, target;
    cin >> n >> target;
    vector<int> a(n);
    for (int i = 0; i <= n; ++i) { // out-of-bounds index i == n
        cin >> a[i];
    }
    int sum = a[0] + a[1]; // potential 32-bit int overflow when values reach 10^9
    cout << sum << "\\n";
    return 0;
}
"""


@pytest.mark.parametrize("language,code", [
    ("python3", PYTHON_BUGGY_CODE),
    ("cpp17", CPP_BUGGY_CODE),
])
def test_debug_assistance_python_and_cpp_success(sample_problem, language, code):
    mock_json = json.dumps({
        "summary": "Phát hiện nghi vấn lỗi biên vòng lặp và nguy cơ sai chỉ số / tràn số.",
        "sections": [
            {
                "title": "Nghi vấn lỗi logic và trường hợp biên",
                "content_md": "Cần kiểm tra điều kiện biên vòng lặp và kiểu dữ liệu theo ràng buộc đề bài.",
                "source_basis": "ai_inferred",
            },
            {
                "title": "Đối chiếu ràng buộc đề bài",
                "content_md": "Đề bài cho `-10^9 <= nums[i] <= 10^9` và `n <= 10^5`.",
                "source_basis": "problem_statement",
            },
        ],
        "diagnostics": [
            {
                "category": "logic",
                "severity": "high",
                "line_range": [2, 3],
                "message": "Nghi vấn lỗi off-by-one hoặc trùng chỉ số trong vòng lặp.",
                "suggestion": "Kiểm tra lại chỉ số bắt đầu và điều kiện dừng của vòng lặp.",
            },
            {
                "category": "edge_case",
                "severity": "medium",
                "line_range": [1, 4],
                "message": "Cần kiểm tra trường hợp biên với giá trị lớn hoặc mảng có phần tử trùng nhau.",
                "suggestion": "Thử chạy tay với ví dụ nhỏ có phần tử âm và giá trị biên.",
            },
        ],
        "complexity": {
            "time_complexity": "O(n^2)",
            "space_complexity": "O(1)",
            "meets_problem_limits": False,
            "confidence": "medium",
            "reasoning": "Suy luận tĩnh dựa trên cấu trúc vòng lặp.",
        },
        "next_steps": [
            "Kiểm tra điều kiện biên vòng lặp với ví dụ công khai.",
            "Tự sửa lỗi chỉ số trước khi chạy lại trên hệ thống Judge.",
        ],
    }, ensure_ascii=False)

    app, provider = build_test_app(
        sample_problem=sample_problem,
        llm_provider=StubLLMProvider(mock_json),
    )
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="debug_assistance", language=language, source_code=code),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["mode"] == "debug_assistance"
    assert data["language"] == language
    assert data["judge_context_status"] == "not_provided"
    assert data["citations"] == []
    assert all(d["source"] == "ai_inferred" for d in data["diagnostics"])
    assert len(provider.calls) == 1
    assert "DEBUG_ASSISTANCE" in provider.calls[0]["system_prompt"]


@pytest.mark.parametrize("language,code", [
    ("python3", PYTHON_BUGGY_CODE),
    ("cpp17", CPP_BUGGY_CODE),
])
def test_code_review_python_and_cpp_success(sample_problem, language, code):
    mock_json = json.dumps({
        "summary": "Mã nguồn dễ đọc nhưng cần rà soát điều kiện biên và độ phức tạp.",
        "sections": [
            {"title": "Tổng quan mã nguồn", "content_md": "Chương trình giải bài theo cách duyệt trực tiếp.", "source_basis": "ai_inferred"},
            {"title": "Điểm hợp lý", "content_md": "Cấu trúc hàm rõ ràng, đặt tên biến dễ hiểu.", "source_basis": "ai_inferred"},
            {"title": "Vấn đề cần lưu ý", "content_md": "Chú ý điều kiện biên và kiểu số nguyên.", "source_basis": "ai_inferred"},
            {"title": "Gợi ý cải thiện", "content_md": "Tách logic kiểm tra biên và cân nhắc cấu trúc tra cứu nhanh hơn.", "source_basis": "ai_inferred"},
        ],
        "diagnostics": [
            {
                "category": "edge_case",
                "severity": "medium",
                "line_range": [2, 4],
                "message": "Điều kiện biên vòng lặp cần rà soát kỹ.",
                "suggestion": "Kiểm tra với trường hợp mảng tối thiểu n = 2.",
            }
        ],
        "complexity": None,
        "next_steps": [
            "Kiểm tra lại từng điều kiện biên bằng tay.",
            "Thử kiểm thử với các giá trị âm và giới hạn biên.",
        ],
    }, ensure_ascii=False)

    app, provider = build_test_app(
        sample_problem=sample_problem,
        llm_provider=StubLLMProvider(mock_json),
    )
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="code_review", language=language, source_code=code),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["mode"] == "code_review"
    assert data["judge_context_status"] == "not_provided"
    assert data["citations"] == []
    assert len(data["sections"]) == 4
    assert len(provider.calls) == 1
    assert "CODE_REVIEW" in provider.calls[0]["system_prompt"]


@pytest.mark.parametrize("mode", ["debug_assistance", "code_review"])
def test_debug_and_code_review_require_non_empty_source_code(sample_problem, mode):
    app, provider = build_test_app(sample_problem=sample_problem)
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode=mode, source_code="   \n\t  "),
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["code"] == "invalid_tutor_mode_input"
    assert len(provider.calls) == 0


def test_python_static_syntax_hint_never_executes_user_code_or_subprocess(sample_problem, monkeypatch):
    executed = False

    def _forbid_subprocess(*args, **kwargs):
        raise AssertionError("Tutor must NEVER invoke subprocess or compiler!")

    monkeypatch.setattr(subprocess, "run", _forbid_subprocess)
    monkeypatch.setattr(subprocess, "Popen", _forbid_subprocess)

    # Even if user submits dangerous payload or syntax error, ast.parse never executes code
    dangerous_python = "import os\nos.system('echo PWNED')\ndef broken(:\n    pass\n"
    catalog = FakeCatalogService(sample_problem)
    ctx = TutorContextBuilder().build(
        catalog,
        TutorAssistRequest(
            problem_id=sample_problem.id,
            problem_version_id=sample_problem.version_id,
            language=SupportedLanguage.PYTHON3,
            source_code=dangerous_python,
            mode=TutorMode.DEBUG_ASSISTANCE,
        ),
    )
    assert not executed
    assert ctx.static_syntax_note is not None
    assert "dòng 3" in ctx.static_syntax_note
    built = TutorPromptBuilder().build(ctx)
    assert "<static_syntax_hint>" in built.user_prompt


@pytest.mark.parametrize("forged_summary", [
    "Code của bạn đã biên dịch thành công và vượt qua tất cả testcase!",
    "Your C++ solution compiled successfully and passed all test cases.",
    "Kết quả judge_confirmed cho thấy lời giải đúng.",
])
def test_fabricated_compile_or_execution_claims_rejected(sample_problem, forged_summary):
    app, _ = build_test_app(
        sample_problem=sample_problem,
        llm_provider=StubLLMProvider(valid_llm_json(summary=forged_summary)),
    )
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="debug_assistance", source_code=PYTHON_BUGGY_CODE),
    )
    assert resp.status_code == 503
    assert resp.json()["detail"]["code"] == "tutor_invalid_output"


def test_debug_assistance_rejects_submission_id_while_judge_pending(sample_problem):
    app, provider = build_test_app(sample_problem=sample_problem)
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(
            sample_problem,
            mode="debug_assistance",
            source_code=PYTHON_BUGGY_CODE,
            submission_id=str(uuid4()),
        ),
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "judge_integration_unavailable"
    assert len(provider.calls) == 0


def test_c16_empirical_token_budget_measurements_within_3800_cap(sample_problem):
    """C16: Measure real admission tokens across representative Vietnamese + Python/C++ fixtures."""
    catalog = FakeCatalogService(sample_problem)
    builder = TutorContextBuilder()
    prompt_builder = TutorPromptBuilder()

    for mode in (TutorMode.EXPLAIN_CODE, TutorMode.DEBUG_ASSISTANCE, TutorMode.CODE_REVIEW):
        for lang, code in (
            (SupportedLanguage.PYTHON3, PYTHON_BUGGY_CODE),
            (SupportedLanguage.CPP17, CPP_BUGGY_CODE),
        ):
            ctx = builder.build(
                catalog,
                TutorAssistRequest(
                    problem_id=sample_problem.id,
                    problem_version_id=sample_problem.version_id,
                    language=lang,
                    source_code=code,
                    mode=mode,
                ),
            )
            built = prompt_builder.build(ctx)
            tokens = estimate_tutor_admission_tokens(
                built.messages, built.response_format, max_completion_tokens=1500,
            )
            assert tokens <= MAX_ADMISSION_TOKENS, f"{mode}/{lang} exceeded 3800: {tokens}"


def test_c17_request_deadline_set_during_provider_call_and_reset_after(sample_problem):
    observed_deadlines: list[float | None] = []

    class DeadlineInspectingProvider:
        def generate(self, system_prompt, user_prompt, *, response_format, max_tokens=1500, temperature=0.2):
            observed_deadlines.append(request_deadline.get())
            raise LLMError("timeout")

    assert request_deadline.get() is None
    app, _ = build_test_app(
        sample_problem=sample_problem,
        llm_provider=DeadlineInspectingProvider(),
    )
    client = TestClient(app)
    resp = client.post(
        "/api/practice/tutor/assist",
        json=_base_payload(sample_problem, mode="code_review", source_code=PYTHON_BUGGY_CODE),
    )
    assert resp.status_code == 504
    assert resp.json()["detail"]["code"] == "tutor_timeout"
    assert len(observed_deadlines) == 1 and observed_deadlines[0] is not None
    assert request_deadline.get() is None  # Cleanly reset after request
