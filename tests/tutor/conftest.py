"""Shared fixtures and outbound-network guard for State 6.6.1 Tutor tests."""
from __future__ import annotations

from datetime import UTC, datetime
import json
from uuid import UUID, uuid4

import pytest

from app.auth.models import AccountStatus, Role
from app.auth.schemas import UserResponse
from app.auth.security import AccessIdentity
from app.auth.service import Principal
from app.practice.schemas import (
    Difficulty,
    ProblemDetail,
    ProblemTopic,
    PublicTestcase,
    StarterCode,
    SupportedLanguage,
)


@pytest.fixture(autouse=True)
def block_outbound_llm_requests(monkeypatch):
    """Ensure ZERO outbound Groq/OpenAI HTTP calls can ever happen in Tutor tests."""
    import app.generation.llm_client as llm_client

    def _forbid_network(*args, **kwargs):
        raise AssertionError("Unexpected outbound LLM network call attempted during offline test!")

    monkeypatch.setattr(llm_client, "_call_groq", _forbid_network)


@pytest.fixture
def sample_ids() -> tuple[UUID, UUID, UUID]:
    return (
        UUID("11111111-1111-4111-8111-111111111111"),
        UUID("22222222-2222-4222-8222-222222222222"),
        UUID("33333333-3333-4333-8333-333333333333"),
    )


@pytest.fixture
def sample_problem(sample_ids) -> ProblemDetail:
    problem_id, version_id, _ = sample_ids
    return ProblemDetail(
        id=problem_id,
        slug="two-sum",
        title="Tổng hai số",
        difficulty=Difficulty.EASY,
        topics=[ProblemTopic(slug="hash-table", label="Bảng băm")],
        version_id=version_id,
        version=1,
        description_md="Cho mảng số nguyên `nums` và số nguyên `target`. Tìm hai chỉ số có tổng bằng `target`.",
        input_md="Dòng 1: n, target. Dòng 2: n số nguyên.",
        output_md="Hai chỉ số i, j (0-based).",
        constraints_md="2 <= n <= 10^5, -10^9 <= nums[i] <= 10^9",
        cpu_limit_ms=2000,
        memory_limit_kib=262144,
        languages=[
            StarterCode(language=SupportedLanguage.PYTHON3, source_code="def solve():\n    pass\n"),
            StarterCode(language=SupportedLanguage.CPP17, source_code="#include <iostream>\nint main() { return 0; }\n"),
        ],
        examples=[
            PublicTestcase(
                position=1,
                stdin="4 9\n2 7 11 15",
                expected_stdout="0 1",
                explanation_md="nums[0] + nums[1] = 2 + 7 = 9.",
            ),
        ],
    )


class FakeCatalogService:
    """In-memory fake CatalogService exposing only public ProblemDetail."""

    def __init__(self, problem: ProblemDetail | None):
        self.problem = problem
        self.calls: list[tuple[UUID, UUID]] = []

    def get_problem_by_id_and_version(self, problem_id: UUID, version_id: UUID) -> ProblemDetail | None:
        self.calls.append((problem_id, version_id))
        if self.problem is None:
            return None
        if self.problem.id == problem_id and self.problem.version_id == version_id:
            return self.problem
        return None


def make_principal(user_id: UUID | None = None, role: Role = Role.USER) -> Principal:
    uid = user_id or uuid4()
    sid = uuid4()
    now = datetime.now(UTC)
    return Principal(
        identity=AccessIdentity(user_id=uid, session_id=sid),
        user=UserResponse(
            id=uid,
            email="student@example.com",
            full_name="Test Student",
            role=role,
            status=AccountStatus.ACTIVE,
            verified_at=now,
            created_at=now,
            updated_at=now,
        ),
    )


def valid_llm_json(
    *,
    summary: str = "Hàm duyệt từng cặp phần tử để tìm tổng bằng target.",
    line_range: list[int] | None = None,
) -> str:
    payload = {
        "summary": summary,
        "sections": [
            {
                "title": "Giải thích luồng chạy",
                "content_md": "Vòng lặp ngoài chọn phần tử `i`, vòng lặp trong kiểm tra các phần tử phía sau.",
                "source_basis": "ai_inferred",
            },
            {
                "title": "Liên hệ đề bài",
                "content_md": "Đề bài giới hạn `n <= 10^5` và thời gian 2000ms.",
                "source_basis": "problem_statement",
            },
        ],
        "diagnostics": [
            {
                "category": "performance",
                "severity": "medium",
                "line_range": line_range,
                "message": "Hai vòng lặp lồng nhau có độ phức tạp O(n^2) khi n lớn.",
                "suggestion": "Cân nhắc dùng Hash Table để tra cứu phần bù trong O(1) trung bình.",
            }
        ],
        "complexity": {
            "time_complexity": "O(n^2)",
            "space_complexity": "O(1)",
            "meets_problem_limits": False,
            "confidence": "medium",
            "reasoning": "Với n = 10^5, thuật toán O(n^2) có thể vượt giới hạn 2000ms.",
        },
        "next_steps": [
            "Kiểm tra lại cách lưu chỉ số đã duyệt bằng dict/unordered_map.",
            "Thử chạy tay với ví dụ công khai [2, 7, 11, 15], target = 9.",
        ],
    }
    return json.dumps(payload, ensure_ascii=False)
