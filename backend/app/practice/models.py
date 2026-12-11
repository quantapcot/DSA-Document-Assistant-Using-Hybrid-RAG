from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, and_, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import Base


class Problem(Base):
    __tablename__ = "practice_problems"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_practice_problem_slug"),
        ForeignKeyConstraint(
            ["id", "published_version_id"],
            ["practice.practice_problem_versions.problem_id", "practice.practice_problem_versions.id"],
            name="fk_practice_problem_published_version",
            use_alter=True,
        ),
        {"schema": "practice"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    published_version_id: Mapped[UUID | None]
    archived_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    published_version: Mapped["ProblemVersion | None"] = relationship(
        "ProblemVersion",
        primaryjoin=lambda: and_(
            Problem.id == ProblemVersion.problem_id,
            Problem.published_version_id == ProblemVersion.id,
            ProblemVersion.published_at.is_not(None),
        ),
        foreign_keys=lambda: (Problem.id, Problem.published_version_id),
        viewonly=True,
        lazy="raise",
    )


class ProblemVersion(Base):
    __tablename__ = "practice_problem_versions"
    __table_args__ = (
        UniqueConstraint("problem_id", "version", name="uq_practice_problem_version"),
        UniqueConstraint("problem_id", "id", name="uq_practice_problem_version_owner"),
        CheckConstraint("version > 0", name="ck_practice_version_positive"),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_practice_version_difficulty"),
        CheckConstraint("checker IN ('tokens', 'exact')", name="ck_practice_version_checker"),
        CheckConstraint("cpu_limit_ms BETWEEN 1 AND 3000", name="ck_practice_version_cpu_limit"),
        CheckConstraint("memory_limit_kib BETWEEN 1 AND 262144", name="ck_practice_version_memory_limit"),
        Index("ix_practice_version_difficulty_title", "difficulty", "title", "id"),
        {"schema": "practice"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    problem_id: Mapped[UUID] = mapped_column(ForeignKey("practice.practice_problems.id", ondelete="CASCADE"))
    version: Mapped[int]
    title: Mapped[str] = mapped_column(String(160))
    difficulty: Mapped[str] = mapped_column(String(8))
    description_md: Mapped[str] = mapped_column(Text)
    input_md: Mapped[str] = mapped_column(Text)
    output_md: Mapped[str] = mapped_column(Text)
    constraints_md: Mapped[str] = mapped_column(Text)
    checker: Mapped[str] = mapped_column(String(16), server_default="tokens")
    cpu_limit_ms: Mapped[int] = mapped_column(server_default="2000")
    memory_limit_kib: Mapped[int] = mapped_column(server_default="262144")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    published_at: Mapped[datetime | None]


class Topic(Base):
    __tablename__ = "practice_topics"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="ck_practice_topic_slug"),
        {"schema": "practice"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[str] = mapped_column(String(100))


class VersionTopic(Base):
    __tablename__ = "practice_version_topics"
    __table_args__ = (
        Index("ix_practice_version_topic_reverse", "topic_id", "version_id"),
        {"schema": "practice"},
    )

    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("practice.practice_problem_versions.id", ondelete="CASCADE"), primary_key=True,
    )
    topic_id: Mapped[UUID] = mapped_column(ForeignKey("practice.practice_topics.id"), primary_key=True)


class VersionLanguage(Base):
    __tablename__ = "practice_version_languages"
    __table_args__ = (
        CheckConstraint("language IN ('python3', 'cpp17', 'cpp20', 'cpp23')", name="ck_practice_language"),
        {"schema": "practice"},
    )

    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("practice.practice_problem_versions.id", ondelete="CASCADE"), primary_key=True,
    )
    language: Mapped[str] = mapped_column(String(16), primary_key=True)
    starter_source: Mapped[str] = mapped_column(Text)
    reference_source: Mapped[str] = mapped_column(Text)


class TestCase(Base):
    __tablename__ = "practice_test_cases"
    __table_args__ = (
        CheckConstraint("visibility IN ('public', 'hidden')", name="ck_practice_case_visibility"),
        CheckConstraint("position > 0", name="ck_practice_case_position"),
        CheckConstraint("visibility = 'public' OR explanation_md IS NULL", name="ck_practice_case_explanation"),
        {"schema": "practice"},
    )

    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("practice.practice_problem_versions.id", ondelete="CASCADE"), primary_key=True,
    )
    visibility: Mapped[str] = mapped_column(String(6), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    stdin: Mapped[str] = mapped_column(Text)
    expected_stdout: Mapped[str] = mapped_column(Text)
    explanation_md: Mapped[str | None] = mapped_column(Text)
