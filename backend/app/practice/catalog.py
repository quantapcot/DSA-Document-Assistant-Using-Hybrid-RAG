from collections import defaultdict
from uuid import UUID

from sqlalchemy import Integer, Text, Uuid, column, func, or_, select, table
from sqlalchemy.orm import Session

from .models import Problem, ProblemVersion, Topic, VersionLanguage, VersionTopic
from .schemas import (
    ProblemDetail, ProblemListItem, ProblemListQuery, ProblemPage, ProblemTopic, PublicTestcase, StarterCode,
    SupportedLanguage, TopicSummary,
)


_PUBLIC_CASES = table(
    "practice_public_test_cases",
    column("version_id", Uuid()),
    column("position", Integer()),
    column("stdin", Text()),
    column("expected_stdout", Text()),
    column("explanation_md", Text()),
    schema="practice",
)

_CURRENT_PROBLEMS = (
    select(
        Problem.id,
        Problem.slug,
        ProblemVersion.id.label("version_id"),
        ProblemVersion.title,
        ProblemVersion.difficulty,
    )
    .select_from(Problem)
    .join(Problem.published_version)
    .where(Problem.archived_at.is_(None))
)


class CatalogService:
    """Read the public catalog through a caller-owned database session."""

    def __init__(self, session: Session):
        self.session = session

    def list_problems(self, query: ProblemListQuery) -> ProblemPage:
        problems = _CURRENT_PROBLEMS
        if query.difficulty is not None:
            problems = problems.where(ProblemVersion.difficulty == query.difficulty.value)
        if query.topic is not None:
            has_topic = (
                select(VersionTopic.version_id)
                .join(Topic, Topic.id == VersionTopic.topic_id)
                .where(VersionTopic.version_id == ProblemVersion.id, Topic.slug == query.topic)
                .exists()
            )
            problems = problems.where(has_topic)
        if query.q:
            problems = problems.where(or_(
                ProblemVersion.title.icontains(query.q, autoescape=True),
                Problem.slug.icontains(query.q, autoescape=True),
            ))

        total = self.session.execute(
            select(func.count()).select_from(problems.subquery()).execution_options(autoflush=False),
        ).scalar_one()
        offset = (query.page - 1) * query.page_size
        if offset >= total:
            return ProblemPage(items=[], total=total, page=query.page, page_size=query.page_size)
        rows = self.session.execute(
            problems.order_by(ProblemVersion.title, Problem.slug)
            .offset(offset)
            .limit(query.page_size)
            .execution_options(autoflush=False),
        ).mappings().all()
        topics = self._topics_for([row["version_id"] for row in rows])
        items = [
            ProblemListItem(
                id=row["id"], slug=row["slug"], title=row["title"], difficulty=row["difficulty"],
                topics=topics.get(row["version_id"], []),
            )
            for row in rows
        ]
        return ProblemPage(items=items, total=total, page=query.page, page_size=query.page_size)

    def get_problem_by_slug(self, slug: str) -> ProblemDetail | None:
        if "\x00" in slug:
            return None
        row = self.session.execute(
            _CURRENT_PROBLEMS.add_columns(
                ProblemVersion.version,
                ProblemVersion.description_md,
                ProblemVersion.input_md,
                ProblemVersion.output_md,
                ProblemVersion.constraints_md,
                ProblemVersion.cpu_limit_ms,
                ProblemVersion.memory_limit_kib,
            ).where(Problem.slug == slug).execution_options(autoflush=False),
        ).mappings().one_or_none()
        if row is None:
            return None

        version_id = row["version_id"]
        languages = self.session.execute(
            select(VersionLanguage.language, VersionLanguage.starter_source.label("source_code"))
            .where(VersionLanguage.version_id == version_id, VersionLanguage.language.in_(tuple(SupportedLanguage)))
            .order_by(VersionLanguage.language)
            .execution_options(autoflush=False),
        ).mappings().all()
        examples = self.session.execute(
            select(
                _PUBLIC_CASES.c.position, _PUBLIC_CASES.c.stdin,
                _PUBLIC_CASES.c.expected_stdout, _PUBLIC_CASES.c.explanation_md,
            ).where(_PUBLIC_CASES.c.version_id == version_id).order_by(_PUBLIC_CASES.c.position),
        ).mappings().all()
        return ProblemDetail(
            **row,
            topics=self._topics_for([version_id]).get(version_id, []),
            languages=[StarterCode.model_validate(language) for language in languages],
            examples=[PublicTestcase.model_validate(example) for example in examples],
        )

    def get_problem_by_id_and_version(self, problem_id: UUID, version_id: UUID) -> ProblemDetail | None:
        """Read a published problem version by exact (problem_id, version_id) pair."""
        row = self.session.execute(
            _CURRENT_PROBLEMS.add_columns(
                ProblemVersion.version,
                ProblemVersion.description_md,
                ProblemVersion.input_md,
                ProblemVersion.output_md,
                ProblemVersion.constraints_md,
                ProblemVersion.cpu_limit_ms,
                ProblemVersion.memory_limit_kib,
            ).where(
                Problem.id == problem_id,
                ProblemVersion.id == version_id,
            ).execution_options(autoflush=False),
        ).mappings().one_or_none()
        if row is None:
            return None

        languages = self.session.execute(
            select(VersionLanguage.language, VersionLanguage.starter_source.label("source_code"))
            .where(VersionLanguage.version_id == version_id, VersionLanguage.language.in_(tuple(SupportedLanguage)))
            .order_by(VersionLanguage.language)
            .execution_options(autoflush=False),
        ).mappings().all()
        examples = self.session.execute(
            select(
                _PUBLIC_CASES.c.position, _PUBLIC_CASES.c.stdin,
                _PUBLIC_CASES.c.expected_stdout, _PUBLIC_CASES.c.explanation_md,
            ).where(_PUBLIC_CASES.c.version_id == version_id).order_by(_PUBLIC_CASES.c.position),
        ).mappings().all()
        return ProblemDetail(
            **row,
            topics=self._topics_for([version_id]).get(version_id, []),
            languages=[StarterCode.model_validate(language) for language in languages],
            examples=[PublicTestcase.model_validate(example) for example in examples],
        )

    def list_topics(self) -> list[TopicSummary]:
        current_versions = _CURRENT_PROBLEMS.with_only_columns(ProblemVersion.id).subquery()
        rows = self.session.execute(
            select(Topic.slug, Topic.label, func.count().label("problem_count"))
            .select_from(current_versions)
            .join(VersionTopic, VersionTopic.version_id == current_versions.c.id)
            .join(Topic, Topic.id == VersionTopic.topic_id)
            .group_by(Topic.slug, Topic.label)
            .order_by(Topic.slug)
            .execution_options(autoflush=False),
        ).mappings()
        return [TopicSummary.model_validate(row) for row in rows]

    def _topics_for(self, version_ids: list[UUID]) -> dict[UUID, list[ProblemTopic]]:
        topics: dict[UUID, list[ProblemTopic]] = defaultdict(list)
        if version_ids:
            rows = self.session.execute(
                select(VersionTopic.version_id, Topic.slug, Topic.label)
                .join(Topic, Topic.id == VersionTopic.topic_id)
                .where(VersionTopic.version_id.in_(version_ids))
                .order_by(VersionTopic.version_id, Topic.slug)
                .execution_options(autoflush=False),
            )
            for version_id, slug, label in rows:
                topics[version_id].append(ProblemTopic(slug=slug, label=label))
        return topics
