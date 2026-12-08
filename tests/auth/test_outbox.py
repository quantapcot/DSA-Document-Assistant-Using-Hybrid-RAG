from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import logging
import smtplib
from unittest.mock import Mock

import pytest
from sqlalchemy import func, select, update

from app.auth.mail import SMTPMailer
from app.auth.models import EmailOutboxMessage, EmailToken, User
from app.auth.outbox import ClaimedEmail, EmailOutboxWorker, MAX_ATTEMPTS, decrypt_email


def _count(service, model):
    with service.sessions() as db:
        return db.scalar(select(func.count()).select_from(model))


def _message(service):
    with service.sessions() as db:
        return db.scalar(select(EmailOutboxMessage))


def _register(service):
    assert service.register("outbox@example.com", "a sufficiently long password")
    return _message(service)


def test_encrypted_transactional_outbox_and_rollback(auth_service, monkeypatch):
    from app.auth import service

    enqueue = service.enqueue

    def fail_after_enqueue(*args):
        enqueue(*args)
        raise RuntimeError("commit interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(service, "enqueue", fail_after_enqueue)
        with pytest.raises(RuntimeError, match="commit interrupted"):
            _register(auth_service)
    assert all(_count(auth_service, table) == 0 for table in (User, EmailToken, EmailOutboxMessage))

    job = _register(auth_service)
    email = decrypt_email(auth_service.outbox_cipher, job.payload)
    assert email.recipient.encode() not in job.payload
    assert email.token.encode() not in job.payload
    assert not auth_service.register(email.recipient, "a sufficiently long password")
    assert _count(auth_service, EmailToken) == _count(auth_service, EmailOutboxMessage) == 1


def test_worker_restart_recovers_lease_and_fences_stale_worker(auth_service):
    _register(auth_service)
    deliver = Mock(return_value=True)
    mailer = Mock(deliver=deliver)
    original = EmailOutboxWorker(auth_service.sessions, auth_service.outbox_cipher, mailer)
    replacement = EmailOutboxWorker(auth_service.sessions, auth_service.outbox_cipher, mailer)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda worker: worker.claim(), (original, replacement)))
    [claim] = [result for result in results if isinstance(result, ClaimedEmail)]
    assert not replacement.run_one()
    past = datetime.now(UTC) - timedelta(seconds=1)
    with auth_service.sessions.begin() as db:
        db.execute(update(EmailOutboxMessage).values(lease_until=past))

    new_claim = replacement.claim()
    assert new_claim.lease_id != claim.lease_id and new_claim.attempts == 2
    original.finish(claim, sent=True)
    assert _message(auth_service).state == "processing"
    with auth_service.sessions.begin() as db:
        db.execute(update(EmailOutboxMessage).values(lease_until=past))
    assert replacement.run_one()
    deliver.assert_called_once()
    job = _message(auth_service)
    assert (job.state, job.attempts, job.payload) == ("sent", 3, None)


def test_smtp_failure_retries_and_redacts_secrets(auth_service, monkeypatch, caplog):
    job = _register(auth_service)
    email = decrypt_email(auth_service.outbox_cipher, job.payload)
    mailer = SMTPMailer(auth_service.settings)
    monkeypatch.setattr(mailer, "_send", Mock(side_effect=smtplib.SMTPRecipientsRefused({email.recipient: email.token})))
    worker = EmailOutboxWorker(auth_service.sessions, auth_service.outbox_cipher, mailer)
    with caplog.at_level(logging.INFO):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            before = datetime.now(UTC)
            assert worker.run_one()
            row = _message(auth_service)
            assert row.attempts == attempt
            if attempt < MAX_ATTEMPTS:
                assert row.state == "pending"
                assert row.next_attempt_at >= before + timedelta(seconds=30 * 2 ** (attempt - 1))
                assert not worker.run_one()
                with auth_service.sessions.begin() as db:
                    db.execute(update(EmailOutboxMessage).values(next_attempt_at=before))
    assert _message(auth_service).state == "dead"
    assert _message(auth_service).payload is None
    assert email.recipient not in caplog.text and email.token not in caplog.text


@pytest.mark.parametrize("column", ["token_expires_at", "expires_at"])
def test_worker_discards_expired_job_or_challenge(auth_service, column):
    _register(auth_service)
    table = EmailOutboxMessage if column == "token_expires_at" else EmailToken
    with auth_service.sessions.begin() as db:
        db.execute(update(table).values(**{column: datetime.now(UTC) - timedelta(seconds=1)}))
    mailer = Mock()
    assert EmailOutboxWorker(auth_service.sessions, auth_service.outbox_cipher, mailer).run_one()
    mailer.deliver.assert_not_called()
    assert _message(auth_service).state == "dead"
