from alembic import context
from pydantic import SecretStr
from pydantic_settings import BaseSettings

from app.auth.database import auth_engine
from app.auth.models import Base
from app.core.config import Settings
from app.practice.execution_schema_v1 import define_tables
from app.practice import models as practice_models  # noqa: F401 — register catalog metadata


class MigrationSettings(BaseSettings):
    model_config = Settings.model_config

    AUTH_DATABASE_URL: SecretStr | None = None
    AUTH_MIGRATION_DATABASE_URL: SecretStr | None = None


if "practice_execution.execution_jobs" not in Base.metadata.tables:
    define_tables(Base.metadata)


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name in (None, "practice", "practice_execution")
    if type_ == "table" and parent_names.get("schema_name") is None and name and name.startswith("learning_"):
        return False
    return True


def run_migrations() -> None:
    metadata_options = {
        "target_metadata": Base.metadata,
        "include_schemas": True,
        "include_name": include_name,
    }
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, **metadata_options)
        with context.begin_transaction():
            context.run_migrations()
        return

    if context.is_offline_mode():
        context.configure(dialect_name="postgresql", **metadata_options)
        with context.begin_transaction():
            context.run_migrations()
        return

    settings = MigrationSettings()
    url = settings.AUTH_MIGRATION_DATABASE_URL or settings.AUTH_DATABASE_URL
    if url is None:
        raise RuntimeError("Set AUTH_DATABASE_URL or AUTH_MIGRATION_DATABASE_URL")
    engine = auth_engine(url.get_secret_value())
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, **metadata_options)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
