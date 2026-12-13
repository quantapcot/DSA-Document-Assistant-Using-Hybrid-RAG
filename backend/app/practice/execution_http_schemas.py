"""Public execution API models. Only allowlisted fields cross the HTTP boundary."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from .schemas import SupportedLanguage

MAX_SOURCE_BYTES = 64 * 1024
MAX_REQUEST_BYTES = 512 * 1024

ExecutionStatus = Literal["queued", "running", "completed", "failed"]
ExecutionKind = Literal["run", "submit"]
Verdict = Literal[
    "accepted", "wrong_answer", "compilation_error", "runtime_error", "time_limit_exceeded",
    "memory_limit_exceeded", "output_limit_exceeded", "resource_limit_exceeded", "internal_error",
]


class ExecutionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    problemId: UUID
    problemVersionId: UUID
    language: SupportedLanguage
    sourceCode: SecretStr = Field(description="UTF-8 source, between 1 and 65536 bytes")

    @field_validator("sourceCode")
    @classmethod
    def validate_source(cls, value: SecretStr) -> SecretStr:
        code = value.get_secret_value()
        if not code or "\x00" in code or len(code.encode("utf-8")) > MAX_SOURCE_BYTES:
            raise ValueError("Invalid source")
        return value


class ExecutionCapabilities(BaseModel):
    ready: bool
    languages: tuple[SupportedLanguage, ...]


class ExecutionAccepted(BaseModel):
    id: UUID
    status: ExecutionStatus


class ExecutionSummary(ExecutionAccepted):
    language: SupportedLanguage
    acceptedAt: datetime
    verdict: Verdict | None = None
    runtimeMs: int | None = None
    memoryKiB: int | None = None


class PublicCaseResult(BaseModel):
    position: int
    verdict: Verdict
    stdout: str | None = None
    runtimeMs: int | None = None
    memoryKiB: int | None = None


class ExecutionResult(ExecutionSummary):
    kind: ExecutionKind
    problemId: UUID
    problemVersionId: UUID
    publicTestcases: list[PublicCaseResult]


class HistoryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    problemId: UUID
    cursor: str | None = Field(default=None, min_length=32, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    pageSize: int = Field(default=20, ge=1, le=50)


class SubmissionHistory(BaseModel):
    items: list[ExecutionSummary]
    nextCursor: str | None = None

