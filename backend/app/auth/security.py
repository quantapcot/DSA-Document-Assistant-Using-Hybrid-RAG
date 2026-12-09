from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import re
import secrets
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from .config import AuthSettings

ACCESS_TTL = timedelta(minutes=15)
SESSION_TTL = timedelta(days=7)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
_ACCESS_TYPE = "at+jwt"
_PASSWORD_HASH = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _PASSWORD_HASH.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    return _PASSWORD_HASH.verify_and_update(password, stored_hash)


def opaque_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class AccessIdentity:
    user_id: UUID
    session_id: UUID


class AccessTokens:
    def __init__(self, settings: AuthSettings):
        self.key = settings.signing_key
        self.issuer = settings.AUTH_JWT_ISSUER
        self.audience = settings.AUTH_JWT_AUDIENCE

    def issue(self, identity: AccessIdentity, expires_at: datetime) -> tuple[str, int]:
        issued_at = int(datetime.now(UTC).timestamp())
        expires = min(int(expires_at.timestamp()), issued_at + int(ACCESS_TTL.total_seconds()))
        token = jwt.encode(
            {
                "sub": str(identity.user_id),
                "sid": str(identity.session_id),
                "iss": self.issuer,
                "aud": self.audience,
                "iat": issued_at,
                "nbf": issued_at,
                "exp": expires,
                "jti": str(uuid4()),
            },
            self.key,
            algorithm="HS256",
            headers={"typ": _ACCESS_TYPE},
        )
        return token, max(0, expires - issued_at)

    def decode(self, raw: str) -> AccessIdentity:
        if len(raw) > 2048:
            raise jwt.InvalidTokenError("Invalid access token")
        decoded = jwt.decode_complete(
            raw,
            self.key,
            algorithms=["HS256"],
            audience=self.audience,
            issuer=self.issuer,
            options={
                "require": ["sub", "sid", "iss", "aud", "iat", "nbf", "exp", "jti"],
                "strict_aud": True,
            },
        )
        claims = decoded["payload"]
        if (
            decoded["header"].get("typ") != _ACCESS_TYPE
            or claims["iss"] != self.issuer
            or any(type(claims[claim]) is not int for claim in ("iat", "nbf", "exp"))
            or claims["iat"] != claims["nbf"]
            or not 0 < claims["exp"] - claims["iat"] <= ACCESS_TTL.total_seconds()
        ):
            raise jwt.InvalidTokenError("Invalid access token")
        try:
            UUID(claims["jti"])
            return AccessIdentity(UUID(claims["sub"]), UUID(claims["sid"]))
        except (AttributeError, TypeError, ValueError) as error:
            raise jwt.InvalidTokenError("Invalid access token") from error
