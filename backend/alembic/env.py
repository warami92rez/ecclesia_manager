"""Entorno de Alembic. Las migraciones se ejecutan con el rol propietario (DATABASE_URL_OWNER)."""

from alembic import context
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.models import Base
from sqlalchemy import create_engine, pool

target_metadata = Base.metadata


def _owner_url() -> str:
    settings = get_settings()
    if not settings.database_url_owner:
        raise RuntimeError(
            "Falta DATABASE_URL_OWNER: las migraciones deben ejecutarse con el rol ipuc_owner."
        )
    return settings.database_url_owner


def run_migrations_offline() -> None:
    context.configure(
        url=_owner_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_owner_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


configure_logging()
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
