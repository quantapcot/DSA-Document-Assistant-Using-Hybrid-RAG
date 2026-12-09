"""Claim email jobs in short PostgreSQL transactions and deliver outside them."""
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import json
import logging
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from .mail import AuthEmail, SMTPMailer
from .models import EmailOutboxMessage, EmailToken, Purpose

logger = logging.getLogger("app.auth.outbox")
MAX_ATTEMPTS = 5
LEASE_DURATION = timedelta(minutes=5)


def enqueue(db: Session, cipher: Fernet, challenge: EmailToken, email: AuthEmail) -> None:
    payload = json.dumps([email.purpose, email.recipient, email.token]).encode()
    db.add(EmailOutboxMessage(
        token_hash=challenge.token_hash, token_expires_at=challenge.expires_at,
        payload=cipher.encrypt(payload),
    ))


def decrypt_email(cipher: Fernet, payload: bytes) -> AuthEmail:
    purpose, recipient, token = json.loads(cipher.decrypt(payload))
    return AuthEmail(Purpose(purpose), recipient, token)


@dataclass(frozen=True)
class ClaimedEmail:
    id: UUID
    lease_id: UUID
    token_hash: str
    payload: bytes = field(repr=False)
    attempts: int
    expires_at: datetime


class EmailOutboxWorker:
    def __init__(self, sessions: sessionmaker, cipher: Fernet, mailer: SMTPMailer):
        self.sessions = sessions
        self.cipher = cipher
        self.mailer = mailer

    def claim(self) -> ClaimedEmail | bool | None:
        """Return a job, True if a terminal job was handled, or None if idle."""
        with self.sessions.begin() as db:
            now = db.scalar(select(func.clock_timestamp()))
            message = db.scalar(
                select(EmailOutboxMessage)
                .where(or_(
                    and_(EmailOutboxMessage.state == "pending", or_(
                        EmailOutboxMessage.next_attempt_at <= now, EmailOutboxMessage.token_expires_at <= now,
                    )),
                    and_(EmailOutboxMessage.state == "processing", EmailOutboxMessage.lease_until <= now),
                ))
                .order_by(EmailOutboxMessage.next_attempt_at, EmailOutboxMessage.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if message is None:
                return None
            message.updated_at = now
            if message.token_expires_at <= now or message.attempts >= MAX_ATTEMPTS:
                message.state = "dead"
                message.last_error = "expired" if message.token_expires_at <= now else "attempts_exhausted"
                message.lease_id = None
                message.lease_until = None
                message.payload = None
                logger.warning("auth_outbox_dead id=%s reason=%s", message.id, message.last_error)
                return True
            message.state = "processing"
            message.attempts += 1
            message.lease_id = uuid4()
            message.lease_until = now + LEASE_DURATION
            return ClaimedEmail(
                message.id, message.lease_id, message.token_hash,
                message.payload, message.attempts, message.token_expires_at,
            )

    def _is_deliverable(self, job: ClaimedEmail) -> bool:
        with self.sessions() as db:
            return db.scalar(
                select(EmailOutboxMessage.id)
                .join(EmailToken, EmailToken.token_hash == EmailOutboxMessage.token_hash)
                .where(
                    EmailOutboxMessage.id == job.id,
                    EmailOutboxMessage.lease_id == job.lease_id,
                    EmailOutboxMessage.lease_until > func.clock_timestamp(),
                    EmailToken.expires_at > func.clock_timestamp(),
                )
            ) is not None

    def finish(self, job: ClaimedEmail, *, sent: bool = False, error: str | None = None) -> None:
        now = datetime.now(UTC)
        retry_at = now + timedelta(seconds=30 * 2 ** (job.attempts - 1))
        retry = error == "smtp_failed" and job.attempts < MAX_ATTEMPTS and retry_at < job.expires_at
        state = "sent" if sent else "pending" if retry else "dead"
        values = {"state": state, "updated_at": now, "lease_id": None, "lease_until": None, "last_error": error}
        if retry:
            values["next_attempt_at"] = retry_at
        else:
            values["payload"] = None
        with self.sessions.begin() as db:
            changed = db.scalar(
                update(EmailOutboxMessage)
                .where(EmailOutboxMessage.id == job.id, EmailOutboxMessage.lease_id == job.lease_id)
                .values(**values)
                .returning(EmailOutboxMessage.id)
            )
        if changed:
            logger.log(logging.WARNING if state == "dead" else logging.INFO,
                       "auth_outbox_%s id=%s attempt=%d reason=%s", state, job.id, job.attempts, error)

    def run_one(self) -> bool:
        job = self.claim()
        if not isinstance(job, ClaimedEmail):
            return bool(job)
        try:
            email = decrypt_email(self.cipher, job.payload)
        except (InvalidToken, ValueError, TypeError):
            self.finish(job, error="invalid_payload")
            return True
        if not self._is_deliverable(job):
            self.finish(job, error="challenge_unavailable")
            return True
        if self.mailer.deliver(email):
            self.finish(job, sent=True)
        else:
            self.finish(job, error="smtp_failed")
        return True
