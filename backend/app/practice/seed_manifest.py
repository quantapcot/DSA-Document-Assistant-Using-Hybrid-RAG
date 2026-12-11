from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError

from .schemas import Difficulty, StarterCode, SupportedLanguage


_GOLDEN_MANIFEST = Path(__file__).with_name("seed_data") / "golden.json"
Slug = Annotated[str, StringConstraints(max_length=100, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
TopicSlug = Annotated[str, StringConstraints(max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
RequiredText = Annotated[str, StringConstraints(min_length=1)]


class SeedError(ValueError):
    """A seed input or validation error safe to display without private payloads."""


class _SeedInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, frozen=True)


class _Case(_SeedInput):
    stdin: str
    expected_stdout: str


class _Example(_Case):
    explanation_md: RequiredText


class _Sources(_SeedInput):
    python3: RequiredText
    cpp: RequiredText


class _PublicProblem(_SeedInput):
    slug: Slug
    version: Annotated[int, Field(gt=0)]
    title: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    difficulty: Difficulty
    topics: Annotated[tuple[TopicSlug, ...], Field(min_length=1)]
    description_md: RequiredText
    input_md: RequiredText
    output_md: RequiredText
    constraints_md: RequiredText
    checker: Annotated[str, StringConstraints(pattern=r"^tokens$")]
    cpu_limit_ms: Annotated[int, Field(ge=1, le=3000)]
    memory_limit_kib: Annotated[int, Field(ge=1, le=262144)]
    starters: _Sources
    examples: Annotated[tuple[_Example, ...], Field(min_length=3)]


class _PublicBank(_SeedInput):
    private_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    topics: dict[TopicSlug, Annotated[str, StringConstraints(min_length=1, max_length=100)]]
    problems: Annotated[tuple[_PublicProblem, ...], Field(min_length=1)]


class _PrivateProblem(_SeedInput):
    references: _Sources
    hidden: Annotated[tuple[_Case, ...], Field(min_length=8)]


@dataclass(frozen=True)
class LanguageSeed:
    language: SupportedLanguage
    starter_source: str
    reference_source: str = field(repr=False)


@dataclass(frozen=True)
class CaseSeed:
    visibility: str
    position: int
    stdin: str = field(repr=False)
    expected_stdout: str = field(repr=False)
    explanation_md: str | None = None


@dataclass(frozen=True)
class ProblemSeed:
    public: _PublicProblem
    languages: tuple[LanguageSeed, ...]
    cases: tuple[CaseSeed, ...]


@dataclass(frozen=True)
class GoldenBank:
    topics: dict[str, str]
    problems: tuple[ProblemSeed, ...]


def load_golden_bank(private_bundle: Path) -> GoldenBank:
    try:
        public = _PublicBank.model_validate_json(_GOLDEN_MANIFEST.read_bytes())
        private_bytes = private_bundle.read_bytes()
        if sha256(private_bytes).hexdigest() != public.private_sha256:
            raise SeedError("Private bundle SHA-256 does not match the trusted Golden manifest.")
        private = TypeAdapter(dict[Slug, _PrivateProblem]).validate_json(private_bytes)
        slugs = {problem.slug for problem in public.problems}
        if len(slugs) != len(public.problems) or slugs != private.keys():
            raise SeedError("Golden problem slugs must be unique and match the private bundle.")

        problems = []
        for problem in public.problems:
            if len(set(problem.topics)) != len(problem.topics) or not set(problem.topics) <= public.topics.keys():
                raise SeedError(f"{problem.slug}: duplicate or unknown topics.")
            private_problem = private[problem.slug]
            languages = []
            for language in SupportedLanguage:
                family = "python3" if language == SupportedLanguage.PYTHON3 else "cpp"
                starter = StarterCode(language=language, source_code=getattr(problem.starters, family))
                reference = getattr(private_problem.references, family)
                if not reference.strip() or reference == starter.source_code:
                    raise SeedError(f"{problem.slug}: invalid {language.value} reference source.")
                languages.append(LanguageSeed(language, starter.source_code, reference))
            cases = tuple(
                CaseSeed("public", position, case.stdin, case.expected_stdout, case.explanation_md)
                for position, case in enumerate(problem.examples, start=1)
            ) + tuple(
                CaseSeed("hidden", position, case.stdin, case.expected_stdout)
                for position, case in enumerate(private_problem.hidden, start=1)
            )
            problems.append(ProblemSeed(problem, tuple(languages), cases))
        return GoldenBank(public.topics, tuple(problems))
    except ValidationError:
        raise SeedError("Invalid Golden manifest or private bundle fields.") from None
    except OSError:
        raise SeedError("Cannot read the Golden manifest or private bundle.") from None
