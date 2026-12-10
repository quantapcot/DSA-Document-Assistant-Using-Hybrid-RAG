from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.practice.schemas import (
    Difficulty, ProblemDetail, ProblemListQuery, ProblemPage, PublicTestcase, StarterCode, SupportedLanguage,
)


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_problem_query_validates_supported_difficulty(difficulty):
    query = ProblemListQuery(difficulty=difficulty.value, q="  Tree  ", page="2", page_size="50")
    assert (query.difficulty, query.q, query.page, query.page_size) == (difficulty, "Tree", 2, 50)


@pytest.mark.parametrize("values", [
    {"difficulty": "expert"},
    {"page": 0},
    {"page_size": 0},
    {"page_size": 51},
    {"q": "x" * 101},
    {"q": "x\x00"},
    {"topic": "Graph Search"},
    {"visibility": "hidden"},
])
def test_problem_query_rejects_invalid_and_unexpected_fields(values):
    with pytest.raises(ValidationError):
        ProblemListQuery.model_validate(values)


@pytest.mark.parametrize("language", list(SupportedLanguage))
def test_starter_schema_preserves_source(language):
    source = "  starter\r\n"
    starter = StarterCode(language=language.value, source_code=source)
    assert starter.model_dump(mode="json") == {"language": language.value, "source_code": source}


@pytest.mark.parametrize("values", [
    {"language": "cpp26", "source_code": "starter"},
    {"language": "cpp17", "source_code": " \n\t"},
    {"language": "cpp17", "source_code": "starter", "reference_source": "private-reference"},
])
def test_starter_schema_rejects_invalid_and_private_fields(values):
    with pytest.raises(ValidationError):
        StarterCode.model_validate(values)


def detail_data():
    return {
        "id": uuid4(), "slug": "pair-sum", "title": "Pair Sum", "difficulty": "easy", "topics": [],
        "version_id": uuid4(), "version": 1, "description_md": "Add the pair", "input_md": "Two integers",
        "output_md": "Their sum", "constraints_md": "Signed integers", "cpu_limit_ms": 2000,
        "memory_limit_kib": 262144, "languages": [{"language": "python3", "source_code": "print(0)"}],
        "examples": [{"position": 1, "stdin": "1 2", "expected_stdout": "3"}],
    }


def test_public_response_uses_only_declared_output_fields():
    data = detail_data()
    response = ProblemDetail.model_validate(data)
    serialized = response.model_dump(mode="json")
    assert serialized["id"] == str(data["id"])
    assert serialized["examples"] == [{"position": 1, "stdin": "1 2", "expected_stdout": "3", "explanation_md": None}]
    assert serialized["languages"] == [{"language": "python3", "source_code": "print(0)"}]

    for key in ("hidden_testcases", "reference_source", "hidden_testcase_id"):
        with pytest.raises(ValidationError):
            ProblemDetail.model_validate({**data, key: "private-sentinel"})
        with pytest.raises(ValidationError):
            PublicTestcase.model_validate({**data["examples"][0], key: "private-sentinel"})
    with pytest.raises(ValidationError):
        PublicTestcase.model_validate({**data["examples"][0], "visibility": "hidden"})
    with pytest.raises(ValidationError):
        ProblemPage(items=[], total=0, page=1, page_size=51)


@pytest.mark.parametrize("positions", [(2, 1), (1, 1)])
def test_problem_detail_rejects_unordered_examples(positions):
    data = detail_data()
    data["examples"] = [{"position": position, "stdin": "", "expected_stdout": ""} for position in positions]
    with pytest.raises(ValidationError, match="strictly increasing"):
        ProblemDetail.model_validate(data)
