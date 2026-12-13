"""Per-user rate limiting (reusing PostgreSQL auth_rate_limits) and token budget guard."""
from __future__ import annotations

from collections import deque
from datetime import UTC, datetime, timedelta
import hmac
from math import ceil
from threading import Lock
import time
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.auth.audit import audit
from app.auth.errors import auth_error
from app.auth.models import RateLimitBucket
from app.generation.provider_budget import estimate_tokens

from .schemas import MAX_ADMISSION_TOKENS, MAX_COMPLETION_TOKENS

_MINUTE_WINDOW_SECONDS = 60
_DAY_WINDOW_SECONDS = 86400


class TutorRateLimiterProtocol(Protocol):
    def check(self, user_id: UUID) -> None: ...


class PostgresTutorRateLimiter:
    """Atomic per-user Tutor rate limiter backed by PostgreSQL public.auth_rate_limits.

    Uses a dedicated HMAC namespace separate from Auth actions and requires zero
    write privileges on the `practice` schema and zero new migrations.
    """

    def __init__(
        self,
        sessions: sessionmaker,
        secret: bytes,
        *,
        requests_per_minute: int = 10,
        requests_per_day: int = 60,
    ):
        self.sessions = sessions
        self.key = hmac.digest(secret, b"state6 tutor-rate-limit v1", "sha256")
        self.requests_per_minute = requests_per_minute
        self.requests_per_day = requests_per_day

    def check(self, user_id: UUID) -> None:
        policies = (
            ("minute", _MINUTE_WINDOW_SECONDS, self.requests_per_minute),
            ("day", _DAY_WINDOW_SECONDS, self.requests_per_day),
        )
        try:
            with self.sessions.begin() as db:
                now = db.scalar(select(func.clock_timestamp()))
                now_ts = int(now.timestamp())
                for scope, window_seconds, limit in policies:
                    if limit <= 0:
                        continue
                    window = datetime.fromtimestamp(now_ts // window_seconds * window_seconds, UTC)
                    digest = hmac.digest(
                        self.key, f"tutor:{scope}:{user_id}".encode("utf-8"), "sha256",
                    ).hex()
                    statement = insert(RateLimitBucket).values(
                        bucket_key=digest, window_start=window, attempts=1,
                    )
                    consumed = db.scalar(
                        statement.on_conflict_do_update(
                            index_elements=[RateLimitBucket.bucket_key, RateLimitBucket.window_start],
                            set_={"attempts": RateLimitBucket.attempts + 1},
                            where=RateLimitBucket.attempts < limit,
                        ).returning(RateLimitBucket.attempts)
                    )
                    if consumed is None:
                        retry = max(1, ceil((window + timedelta(seconds=window_seconds) - now).total_seconds()))
                        audit(f"tutor_{scope}_rate_limited", user_id=user_id)
                        raise auth_error(
                            429,
                            "tutor_rate_limited",
                            "Bạn đã vượt quá giới hạn số lượt gọi AI Code Tutor. Vui lòng thử lại sau.",
                            headers={"Retry-After": str(retry)},
                        )
        except SQLAlchemyError:
            raise auth_error(
                503,
                "tutor_rate_limit_unavailable",
                "Tutor rate limiting service is temporarily unavailable.",
            ) from None


class InMemoryTutorRateLimiter:
    """Thread-safe in-memory limiter strictly for isolated unit tests (never default in production)."""

    def __init__(
        self,
        *,
        requests_per_minute: int = 10,
        requests_per_day: int = 60,
        clock=time.monotonic,
    ):
        self.requests_per_minute = requests_per_minute
        self.requests_per_day = requests_per_day
        self.clock = clock
        self._lock = Lock()
        self._minute: dict[UUID, deque[float]] = {}
        self._day: dict[UUID, deque[float]] = {}

    def check(self, user_id: UUID) -> None:
        with self._lock:
            now = self.clock()
            minute_q = self._minute.setdefault(user_id, deque())
            day_q = self._day.setdefault(user_id, deque())

            while minute_q and now - minute_q[0] >= _MINUTE_WINDOW_SECONDS:
                minute_q.popleft()
            while day_q and now - day_q[0] >= _DAY_WINDOW_SECONDS:
                day_q.popleft()

            if self.requests_per_minute > 0 and len(minute_q) >= self.requests_per_minute:
                retry = max(1, ceil(_MINUTE_WINDOW_SECONDS - (now - minute_q[0])))
                raise auth_error(
                    429,
                    "tutor_rate_limited",
                    "Bạn đã vượt quá giới hạn số lượt gọi AI Code Tutor trong phút. Vui lòng thử lại sau.",
                    headers={"Retry-After": str(retry)},
                )
            if self.requests_per_day > 0 and len(day_q) >= self.requests_per_day:
                retry = max(1, ceil(_DAY_WINDOW_SECONDS - (now - day_q[0])))
                raise auth_error(
                    429,
                    "tutor_rate_limited",
                    "Bạn đã vượt quá giới hạn số lượt gọi AI Code Tutor trong ngày. Vui lòng thử lại sau.",
                    headers={"Retry-After": str(retry)},
                )

            minute_q.append(now)
            day_q.append(now)


def estimate_tutor_admission_tokens(
    messages: list[dict[str, str]],
    response_format: dict | None,
    *,
    max_completion_tokens: int = MAX_COMPLETION_TOKENS,
) -> int:
    """Compute total admission tokens ONCE without double-applying safety margin.

    `estimate_tokens(messages, response_format)` already accounts for system prompt,
    user prompt, problem context, source code, user question, structured output schema,
    and a single 1.15x safety margin.
    """
    prompt_reservation = estimate_tokens(messages, response_format)
    return prompt_reservation + max_completion_tokens


def enforce_token_budget(
    messages: list[dict[str, str]],
    response_format: dict | None,
    *,
    max_completion_tokens: int = MAX_COMPLETION_TOKENS,
    max_admission_tokens: int = MAX_ADMISSION_TOKENS,
) -> int:
    """Fail closed before provider invocation if admission exceeds the configured token budget."""
    total_tokens = estimate_tutor_admission_tokens(
        messages, response_format, max_completion_tokens=max_completion_tokens,
    )
    if total_tokens > max_admission_tokens:
        raise auth_error(
            413,
            "token_budget_exceeded",
            "Ngữ cảnh yêu cầu vượt quá ngân sách token cho phép. Vui lòng rút gọn mã nguồn hoặc câu hỏi.",
        )
    return total_tokens
