"""Operator commands. Run with python -m app.auth.cli."""
import argparse
from datetime import UTC, datetime, timedelta
from getpass import getpass
import logging
import sys

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from .audit import audit
from .config import AuthSettings
from .database import auth_engine, check_schema
from .models import AccountSession, AccountStatus, EmailOutboxMessage, EmailToken, RateLimitBucket, User
from .schemas import RegisterInput, normalize_email
from .service import AuthService, revoke_sessions


def set_account_lock(sessions: sessionmaker, email: str, *, locked: bool) -> bool:
    with sessions.begin() as db:
        user = db.scalar(select(User).where(User.email == email).with_for_update())
        if user is None:
            return False
        if locked:
            user.status = AccountStatus.LOCKED
            revoke_sessions(db, user.id, datetime.now(UTC))
            db.execute(delete(EmailToken).where(EmailToken.user_id == user.id))
        elif user.status == AccountStatus.LOCKED:
            user.status = AccountStatus.ACTIVE if user.verified_at else AccountStatus.PENDING
    audit("account_locked" if locked else "account_unlocked", user_id=user.id)
    return True


def _prune(sessions: sessionmaker) -> None:
    now = datetime.now(UTC)
    with sessions.begin() as db:
        db.execute(delete(RateLimitBucket).where(RateLimitBucket.window_start < now - timedelta(days=1)))
        db.execute(delete(EmailToken).where(EmailToken.expires_at <= now))
        db.execute(delete(AccountSession).where(AccountSession.expires_at <= now))
        db.execute(delete(EmailOutboxMessage).where(
            EmailOutboxMessage.state.in_(["sent", "dead"]),
            EmailOutboxMessage.updated_at < now - timedelta(days=7),
        ))
    audit("auth_data_pruned")


def _bootstrap(settings: AuthSettings, engine) -> int:
    settings.validate_runtime()
    if not sys.stdin.isatty():
        raise ValueError("An interactive terminal is required")
    email = input("Admin email: ")
    password = getpass("Admin password: ")
    if password != getpass("Confirm admin password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 1
    body = RegisterInput(email=email, password=password)
    service = AuthService(settings, engine)
    if not service.bootstrap_admin(body.email, body.password.get_secret_value()):
        print("Account already exists. Admin bootstrap never changes existing accounts.", file=sys.stderr)
        return 1
    print("Pending admin created and verification queued. Complete email verification before signing in.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage DSA authentication")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("bootstrap-admin", help="Create a pending admin with interactive credentials")
    for command in ("lock-account", "unlock-account"):
        commands.add_parser(command).add_argument("email")
    commands.add_parser("prune", help="Purge expired challenges, sessions and old rate-limit buckets")
    commands.add_parser("outbox-status", help="Show aggregate email delivery status and oldest pending job")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    try:
        settings = AuthSettings()
        if not settings.AUTH_DATABASE_URL:
            print("Set AUTH_DATABASE_URL.", file=sys.stderr)
            return 1
        engine = auth_engine(settings.AUTH_DATABASE_URL.get_secret_value())
        try:
            check_schema(engine)
            if args.command == "bootstrap-admin":
                return _bootstrap(settings, engine)
            sessions = sessionmaker(engine, expire_on_commit=False)
            if args.command == "prune":
                _prune(sessions)
            elif args.command == "outbox-status":
                with sessions() as db:
                    counts = dict(db.execute(select(EmailOutboxMessage.state, func.count())
                                             .group_by(EmailOutboxMessage.state)).tuples().all())
                    oldest = db.scalar(select(func.min(EmailOutboxMessage.created_at))
                                       .where(EmailOutboxMessage.state.in_(["pending", "processing"])))
                for state in ("pending", "processing", "sent", "dead"):
                    print(f"{state}={counts.get(state, 0)}")
                print(f"oldest_queued_at={oldest.isoformat() if oldest else '-'}")
            elif not set_account_lock(
                sessions, normalize_email(args.email), locked=args.command == "lock-account",
            ):
                print("Account not found.", file=sys.stderr)
                return 1
        finally:
            engine.dispose()
    except (ValueError, RuntimeError, SQLAlchemyError, EOFError) as error:
        print(f"Authentication command failed ({type(error).__name__}). Check settings and database.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
