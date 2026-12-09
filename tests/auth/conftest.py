import os
from queue import Queue
import secrets
import socket
from threading import Event, Thread
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

from app.auth.database import ALEMBIC_INI, auth_engine


@pytest.fixture
def postgres_database():
    """Allocate a fresh database within the explicitly configured test cluster."""
    test_url = os.getenv("AUTH_TEST_POSTGRES_URL")
    if not test_url:
        pytest.skip("AUTH_TEST_POSTGRES_URL is required for real PostgreSQL tests")
    database_name = f"state6_test_{uuid4().hex}"
    admin = auth_engine(test_url)
    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{database_name}"')
        url = make_url(test_url).set(database=database_name).render_as_string(hide_password=False)
        yield url
    finally:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
        admin.dispose()


@pytest.fixture
def migrate():
    def run(engine, operation="upgrade", revision="head"):
        config = Config(str(ALEMBIC_INI))
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            args = () if revision is None else (revision,)
            getattr(command, operation)(config, *args)

    return run


@pytest.fixture
def auth_settings():
    from cryptography.fernet import Fernet
    from app.auth.config import AuthSettings

    return AuthSettings(
        _env_file=None,
        ENV="test",
        AUTH_SECRET_KEY=secrets.token_hex(32),
        AUTH_EMAIL_OUTBOX_KEY=Fernet.generate_key().decode(),
        AUTH_SMTP_HOST="127.0.0.1",
        AUTH_SMTP_FROM="dsa@example.com",
        AUTH_SMTP_MODE="plain",
    )


@pytest.fixture
def auth_service(auth_settings, postgres_database, migrate):
    from app.auth.service import AuthService

    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        yield AuthService(auth_settings, engine)
    finally:
        engine.dispose()


@pytest.fixture
def smtp_capture():
    from aiosmtpd.controller import Controller

    messages = Queue()

    class Capture:
        async def handle_DATA(self, server, session, envelope):
            messages.put((envelope.rcpt_tos, envelope.content))
            return "250 Captured"

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    # Keep the loopback SMTP fixture independent of the host's DNS resolver.
    controller = Controller(Capture(), hostname="127.0.0.1", port=port, server_hostname="localhost")
    try:
        controller.start()
        yield port, messages
    finally:
        controller.stop(no_assert=True)


@pytest.fixture
def api_settings(postgres_database, migrate, auth_settings, smtp_capture):
    from pydantic import SecretStr
    from sqlalchemy.orm import sessionmaker

    from app.auth.mail import SMTPMailer
    from app.auth.outbox import EmailOutboxWorker

    settings = auth_settings.model_copy(update={
        "AUTH_DATABASE_URL": SecretStr(postgres_database),
        "AUTH_SMTP_PORT": smtp_capture[0],
    })
    engine = auth_engine(postgres_database)
    stop = Event()

    def process_outbox():
        worker = EmailOutboxWorker(sessionmaker(engine), settings.outbox_cipher(), SMTPMailer(settings))
        while not stop.is_set():
            if not worker.run_one():
                stop.wait(0.05)

    try:
        migrate(engine)
        thread = Thread(target=process_outbox, daemon=True)
        thread.start()
        try:
            yield settings
        finally:
            stop.set()
            thread.join(timeout=15)
            assert not thread.is_alive()
    finally:
        engine.dispose()
