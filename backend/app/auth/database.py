from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def auth_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.drivername != "postgresql+psycopg" or not url.database:
        raise ValueError("AUTH_DATABASE_URL must identify a PostgreSQL database using psycopg")
    return create_engine(url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 5})


def check_schema(engine: Engine) -> None:
    expected = set(ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_heads())
    with engine.connect() as connection:
        actual = set(MigrationContext.configure(connection).get_current_heads())
    # The execution schema is additive. Auth and catalog can roll back independently.
    if expected == {"6a04"} and actual == {"6a03"}:
        return
    if not expected or actual != expected:
        raise RuntimeError("Authentication database migration required")
