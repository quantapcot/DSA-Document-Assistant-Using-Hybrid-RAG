from datetime import UTC, datetime, timedelta
import hmac
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import sessionmaker

from .audit import audit
from .errors import auth_error
from .models import RateLimitBucket

_WINDOW_SECONDS = 900
# Each policy is (per peer, per normalized email). An email limit applies even to unknown accounts.
_POLICIES = {
    "register": (30, 5),
    "login": (60, 10),
    "resend": (30, 3),
    "forgot": (30, 3),
    "verify": (30, None),
    "reset": (30, None),
    "change": (30, None),
    "refresh": (240, None),
}


class RateLimiter:
    def __init__(self, sessions: sessionmaker, secret: bytes):
        self.sessions = sessions
        self.key = hmac.digest(secret, b"state6 rate-limit v1", "sha256")

    def check(self, action: str, peer: str, email: str | None = None) -> None:
        ip_limit, email_limit = _POLICIES[action]
        targets = [("peer", peer, ip_limit)]
        if email_limit is not None and email is not None:
            targets.append(("email", email, email_limit))
        with self.sessions.begin() as db:
            now = db.scalar(select(func.clock_timestamp()))
            window = datetime.fromtimestamp(int(now.timestamp()) // _WINDOW_SECONDS * _WINDOW_SECONDS, UTC)
            allowed = True
            for kind, value, limit in targets:
                digest = hmac.digest(self.key, f"{action}:{kind}:{value}".encode(), "sha256").hex()
                statement = insert(RateLimitBucket).values(bucket_key=digest, window_start=window, attempts=1)
                consumed = db.scalar(statement.on_conflict_do_update(
                    index_elements=[RateLimitBucket.bucket_key, RateLimitBucket.window_start],
                    set_={"attempts": RateLimitBucket.attempts + 1},
                    where=RateLimitBucket.attempts < limit,
                ).returning(RateLimitBucket.attempts))
                if consumed is None:
                    allowed = False
                    break
        if not allowed:
            retry = ceil((window + timedelta(seconds=_WINDOW_SECONDS) - now).total_seconds())
            audit(f"{action}_rate_limited")
            raise auth_error(
                429, "rate_limited", "Too many requests. Try again later.",
                headers={"Retry-After": str(retry)},
            )
