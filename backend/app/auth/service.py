from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Engine, delete, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from .audit import audit
from .config import AuthSettings
from .errors import auth_error, invalid_access, invalid_email_token
from .mail import AuthEmail
from .models import AccountSession, AccountStatus, EmailToken, Purpose, RefreshToken, Role, User
from .outbox import enqueue
from .rate_limit import RateLimiter
from .schemas import TokenResponse, UserResponse
from .security import (
    SESSION_TTL, TOKEN_PATTERN, AccessIdentity, AccessTokens, hash_password, opaque_token,
    token_hash, verify_password,
)

_EMAIL_LIFETIME = {Purpose.VERIFY: timedelta(hours=24), Purpose.RESET: timedelta(minutes=30)}
_EMAIL_ELIGIBLE = {
    Purpose.VERIFY: {AccountStatus.PENDING},
    Purpose.RESET: {AccountStatus.PENDING, AccountStatus.ACTIVE},
}


@dataclass(frozen=True)
class IssuedTokens:
    response: TokenResponse = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: datetime


@dataclass(frozen=True)
class Principal:
    identity: AccessIdentity
    user: UserResponse


def lock_user(db: Session, user_id: UUID) -> User | None:
    # Account writes always acquire this lock before changing sessions or email tokens.
    return db.get(User, user_id, with_for_update=True)


def revoke_sessions(db: Session, user_id: UUID, now: datetime) -> None:
    db.execute(
        update(AccountSession)
        .where(AccountSession.user_id == user_id, AccountSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )


class AuthService:
    def __init__(self, settings: AuthSettings, engine: Engine):
        self.settings = settings
        self.sessions = sessionmaker(engine, expire_on_commit=False)
        self.access = AccessTokens(settings)
        self.limiter = RateLimiter(self.sessions, self.access.key)
        self.outbox_cipher = settings.outbox_cipher()
        self._dummy_hash = hash_password(opaque_token())

    def check_connection(self) -> None:
        with self.sessions() as db:
            db.execute(text("SELECT 1"))

    def register(self, email: str, password: str) -> bool:
        created = self._create_account(email, password, Role.USER)
        audit("registration_requested")
        return created

    def bootstrap_admin(self, email: str, password: str) -> bool:
        created = self._create_account(email, password, Role.ADMIN)
        if created:
            audit("admin_bootstrap_created")
        return created

    def _create_account(self, email: str, password: str, role: Role) -> bool:
        # Duplicate and new submissions both pay the password hashing cost.
        password_hash = hash_password(password)
        with self.sessions.begin() as db:
            user_id = db.scalar(
                insert(User)
                .values(email=email, password_hash=password_hash, role=role)
                .on_conflict_do_nothing(index_elements=[User.email])
                .returning(User.id)
            )
            if user_id is not None:
                self._issue_email(db, user_id, email, Purpose.VERIFY)
        return user_id is not None

    def request_email(self, email: str, purpose: Purpose) -> None:
        with self.sessions.begin() as db:
            user = db.scalar(select(User).where(User.email == email).with_for_update())
            if user is not None and user.status in _EMAIL_ELIGIBLE[purpose]:
                self._issue_email(db, user.id, user.email, purpose)
        audit("verification_requested" if purpose == Purpose.VERIFY else "password_recovery_requested")

    def _issue_email(self, db: Session, user_id: UUID, email: str, purpose: Purpose) -> None:
        token = opaque_token()
        challenge = EmailToken(
            token_hash=token_hash(token), user_id=user_id, purpose=purpose,
            expires_at=datetime.now(UTC) + _EMAIL_LIFETIME[purpose],
        )
        db.add(challenge)
        enqueue(db, self.outbox_cipher, challenge, AuthEmail(purpose, email, token))

    @staticmethod
    def _email_user(db: Session, token: str, purpose: Purpose) -> User:
        digest = token_hash(token)
        user_id = db.scalar(select(EmailToken.user_id).where(
            EmailToken.token_hash == digest, EmailToken.purpose == purpose,
        ))
        user = lock_user(db, user_id) if user_id is not None else None
        challenge = db.get(EmailToken, digest) if user is not None else None
        if (
            challenge is None
            or challenge.expires_at <= datetime.now(UTC)
            or user.status not in _EMAIL_ELIGIBLE[purpose]
        ):
            raise invalid_email_token()
        return user

    @staticmethod
    def _consume_email(db: Session, user_id: UUID, purpose: Purpose) -> None:
        db.execute(delete(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose))

    def verify_email(self, token: str, password: str) -> None:
        with self.sessions.begin() as db:
            user = self._email_user(db, token, Purpose.VERIFY)
            valid, _ = verify_password(password, user.password_hash)
            if not valid:
                raise invalid_email_token()
            user.status = AccountStatus.ACTIVE
            user.verified_at = datetime.now(UTC)
            self._consume_email(db, user.id, Purpose.VERIFY)
        audit("email_verified", user_id=user.id)

    def reset_password(self, token: str, password: str) -> None:
        with self.sessions.begin() as db:
            user = self._email_user(db, token, Purpose.RESET)
            user.password_hash = hash_password(password)
            self._consume_email(db, user.id, Purpose.RESET)
            revoke_sessions(db, user.id, datetime.now(UTC))
        audit("password_reset", user_id=user.id)

    def login(self, email: str, password: str) -> IssuedTokens:
        with self.sessions.begin() as db:
            user = db.scalar(select(User).where(User.email == email).with_for_update())
            valid, updated_hash = verify_password(password, user.password_hash if user else self._dummy_hash)
            if not valid or user is None or user.status != AccountStatus.ACTIVE:
                audit("login_denied")
                raise auth_error(401, "invalid_credentials", "Email or password is invalid, or the account is unavailable.")
            if updated_hash:
                user.password_hash = updated_hash
            now = datetime.now(UTC)
            session = AccountSession(user_id=user.id, expires_at=now + SESSION_TTL)
            db.add(session)
            db.flush()
            issued = self._issue_tokens(db, user, session)
        audit("login_succeeded", user_id=user.id, session_id=session.id)
        return issued

    def _issue_tokens(self, db: Session, user: User, session: AccountSession) -> IssuedTokens:
        token = opaque_token()
        db.add(RefreshToken(token_hash=token_hash(token), session_id=session.id))
        access_token, expires_in = self.access.issue(AccessIdentity(user.id, session.id), session.expires_at)
        return IssuedTokens(
            TokenResponse(access_token=access_token, expires_in=expires_in, user=UserResponse.model_validate(user)),
            token,
            session.expires_at,
        )

    @staticmethod
    def _refresh_context(db: Session, token: str | None) -> tuple[User, AccountSession, RefreshToken] | None:
        if token is None or not TOKEN_PATTERN.fullmatch(token):
            return None
        digest = token_hash(token)
        refs = db.execute(
            select(AccountSession.user_id, AccountSession.id)
            .join(RefreshToken, RefreshToken.session_id == AccountSession.id)
            .where(RefreshToken.token_hash == digest)
        ).one_or_none()
        if refs is None:
            return None
        user = lock_user(db, refs.user_id)
        session = db.get(AccountSession, refs.id)
        refresh = db.get(RefreshToken, digest)
        if user is None or session is None or refresh is None:
            return None
        return user, session, refresh

    def refresh(self, token: str | None) -> IssuedTokens | None:
        with self.sessions.begin() as db:
            context = self._refresh_context(db, token)
            if context is None:
                return None
            user, session, refresh = context
            now = datetime.now(UTC)
            if session.revoked_at is not None or session.expires_at <= now or user.status != AccountStatus.ACTIVE:
                return None
            replay = refresh.used_at is not None
            if replay:
                session.revoked_at = now
                issued = None
            else:
                refresh.used_at = now
                issued = self._issue_tokens(db, user, session)
        audit("refresh_reuse_detected" if replay else "refresh_rotated", user_id=user.id, session_id=session.id)
        return issued

    def logout(self, token: str | None) -> None:
        with self.sessions.begin() as db:
            context = self._refresh_context(db, token)
            if context is None:
                return
            user, session, _ = context
            if session.revoked_at is not None:
                return
            session.revoked_at = datetime.now(UTC)
        audit("logout", user_id=user.id, session_id=session.id)

    def principal(self, identity: AccessIdentity) -> Principal:
        with self.sessions() as db:
            user = db.scalar(
                select(User).join(AccountSession, AccountSession.user_id == User.id)
                .where(
                    User.id == identity.user_id, User.status == AccountStatus.ACTIVE,
                    AccountSession.id == identity.session_id, AccountSession.revoked_at.is_(None),
                    AccountSession.expires_at > datetime.now(UTC),
                )
            )
            if user is None:
                raise invalid_access()
            return Principal(identity, UserResponse.model_validate(user))

    @staticmethod
    def _active_user(db: Session, identity: AccessIdentity) -> User:
        user = lock_user(db, identity.user_id)
        session = db.get(AccountSession, identity.session_id)
        if (
            user is None or user.status != AccountStatus.ACTIVE or session is None
            or session.user_id != user.id or session.revoked_at is not None
            or session.expires_at <= datetime.now(UTC)
        ):
            raise invalid_access()
        return user

    def logout_all(self, identity: AccessIdentity) -> None:
        with self.sessions.begin() as db:
            user = self._active_user(db, identity)
            revoke_sessions(db, user.id, datetime.now(UTC))
        audit("logout_all", user_id=user.id, session_id=identity.session_id)

    def change_password(self, identity: AccessIdentity, current: str, replacement: str) -> None:
        with self.sessions.begin() as db:
            user = self._active_user(db, identity)
            valid, _ = verify_password(current, user.password_hash)
            if not valid:
                audit("password_change_denied", user_id=user.id, session_id=identity.session_id)
                raise auth_error(400, "invalid_current_password", "Current password is invalid.")
            user.password_hash = hash_password(replacement)
            self._consume_email(db, user.id, Purpose.RESET)
            revoke_sessions(db, user.id, datetime.now(UTC))
        audit("password_changed", user_id=user.id, session_id=identity.session_id)
