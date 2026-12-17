"""Motor SQLAlchemy, fábrica de sesiones e inspección del rol de conexión.

El contexto de tenant por transacción (``set_config``) vive en core/tenancy.py.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


def create_db_engine(settings: Settings) -> Engine:
    """Crea el motor (no abre conexiones hasta el primer uso)."""
    return create_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_pre_ping=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def get_session(request: Request) -> Iterator[Session]:
    """Dependencia FastAPI: una transacción por petición (commit al final, rollback ante error).

    Un servicio puede llamar a ``session.commit()`` a mitad de la petición cuando necesita conservar un
    efecto aunque después responda con error (p. ej. registrar un intento de login fallido). El contexto de
    tenant es local a la transacción: tras un commit hay que volver a fijarlo (core/tenancy.py).
    """
    factory: sessionmaker[Session] = request.app.state.session_factory
    session = factory()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


@dataclass(frozen=True)
class DatabaseRole:
    """Atributos del rol con el que se conecta la aplicación."""

    name: str
    is_superuser: bool
    bypasses_rls: bool

    @property
    def is_safe(self) -> bool:
        """RLS solo protege si el rol no es superusuario ni tiene BYPASSRLS (ADR-0004)."""
        return not (self.is_superuser or self.bypasses_rls)


class UnsafeDatabaseRoleError(RuntimeError):
    """El rol de conexión ignoraría Row-Level Security."""


def fetch_database_role(connection: Connection) -> DatabaseRole:
    row = connection.execute(
        text("SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
    ).one()
    return DatabaseRole(name=row.rolname, is_superuser=row.rolsuper, bypasses_rls=row.rolbypassrls)
