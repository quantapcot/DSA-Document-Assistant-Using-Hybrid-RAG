"""Run the Auth email outbox worker as a standalone process."""
import logging
import signal
from threading import Event

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from .config import AuthSettings
from .database import auth_engine, check_schema
from .mail import SMTPMailer
from .outbox import EmailOutboxWorker

logger = logging.getLogger("app.auth.email_worker")


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    settings = AuthSettings()
    settings.validate_runtime()
    if not settings.AUTH_DATABASE_URL:
        raise RuntimeError("AUTH_DATABASE_URL is required by the email worker")
    stopping = Event()
    signal.signal(signal.SIGTERM, lambda *_: stopping.set())
    signal.signal(signal.SIGINT, lambda *_: stopping.set())
    engine = auth_engine(settings.AUTH_DATABASE_URL.get_secret_value())
    try:
        check_schema(engine)
        worker = EmailOutboxWorker(sessionmaker(engine), settings.outbox_cipher(), SMTPMailer(settings))
        logger.info("auth_email_worker_started")
        while not stopping.is_set():
            try:
                if not worker.run_one():
                    stopping.wait(1)
            except SQLAlchemyError as error:
                logger.error("auth_email_worker_db_error type=%s", type(error).__name__)
                stopping.wait(5)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
