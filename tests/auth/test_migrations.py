from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.auth.database import auth_engine, check_schema
from app.auth.models import AccountStatus, Role, User


def test_upgrade_clean_database_and_check_metadata(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        migrate(engine)
        check_schema(engine)
        migrate(engine, "check", revision=None)
    finally:
        engine.dispose()


def test_upgrade_existing_data_and_downgrade_only_auth(postgres_database, migrate):
    engine = auth_engine(postgres_database)
    try:
        with engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE existing_data (value int)")
            db.exec_driver_sql("INSERT INTO existing_data VALUES (42)")
        migrate(engine)
        with Session(engine) as db, db.begin():
            db.add(User(email="migration@example.com", password_hash="fixture"))
        migrate(engine)
        with Session(engine) as db:
            user = db.scalar(select(User))
            assert (user.email, user.role, user.status) == (
                "migration@example.com", Role.USER, AccountStatus.PENDING,
            )
        migrate(engine, "downgrade", "base")
        assert not any(name.startswith("auth_") for name in inspect(engine).get_table_names())
        with engine.connect() as db:
            assert db.exec_driver_sql("SELECT value FROM existing_data").scalar_one() == 42
        migrate(engine)
        check_schema(engine)
    finally:
        engine.dispose()
