from alembic import context
from pydantic import SecretStr
from pydantic_settings import BaseSettings

from app.auth.database import auth_engine
from app.auth.models import Base
from app.core.config import Settings


class MigrationSettings(BaseSettings):
    model_config = Settings.model_config

    AUTH_DATABASE_URL: SecretStr | None = None
    AUTH_MIGRATION_DATABASE_URL: SecretStr | None = None


def run_migrations() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    if context.is_offline_mode():
        context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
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
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
