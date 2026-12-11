from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt, StringConstraints


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SupportedLanguage(StrEnum):
    PYTHON3 = "python3"
    CPP17 = "cpp17"
    CPP20 = "cpp20"
    CPP23 = "cpp23"


PageSize = Annotated[int, Field(ge=1, le=50)]


class ProblemListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00]*$")] | None = Field(
        default=None, description="Case-insensitive literal search in the title or slug.",
    )
    difficulty: Difficulty | None = Field(default=None, description="Published problem difficulty.")
    topic: Annotated[str, StringConstraints(max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")] | None = Field(
        default=None, description="Topic slug, as returned by the topics endpoint.",
    )
    page: PositiveInt = Field(default=1, description="One-based page number.")
    page_size: PageSize = Field(default=20, description="Maximum number of problems per page.")


class CatalogResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class ProblemTopic(CatalogResponse):
    slug: str
    label: str


class TopicSummary(ProblemTopic):
    problem_count: PositiveInt


class ProblemListItem(CatalogResponse):
    id: UUID
    slug: str
    title: str
    difficulty: Difficulty
    topics: list[ProblemTopic]


def require_starter_source(value: str) -> str:
    if not value.strip():
        raise ValueError("Starter source must contain non-whitespace text")
    return value


class StarterCode(CatalogResponse):
    language: SupportedLanguage
    source_code: Annotated[str, AfterValidator(require_starter_source)]


class PublicTestcase(CatalogResponse):
    position: PositiveInt
    stdin: str
    expected_stdout: str
    explanation_md: str | None = None


def validate_example_order(examples: list[PublicTestcase]) -> list[PublicTestcase]:
    positions = [example.position for example in examples]
    if any(previous >= current for previous, current in zip(positions, positions[1:])):
        raise ValueError("Public example positions must be strictly increasing")
    return examples


class ProblemDetail(ProblemListItem):
    version_id: UUID
    version: PositiveInt
    description_md: str
    input_md: str
    output_md: str
    constraints_md: str
    cpu_limit_ms: PositiveInt
    memory_limit_kib: PositiveInt
    languages: list[StarterCode]
    examples: Annotated[list[PublicTestcase], AfterValidator(validate_example_order)]


class ProblemPage(CatalogResponse):
    items: list[ProblemListItem]
    total: NonNegativeInt
    page: PositiveInt
    page_size: PageSize
