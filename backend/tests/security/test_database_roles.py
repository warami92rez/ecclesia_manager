"""Los roles de la aplicación no pueden ignorar RLS ni alterar el esquema (ADR-0004)."""

import psycopg
import pytest
from app.core.db import fetch_database_role
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from tests.dbtools import TestDatabase

pytestmark = pytest.mark.db


@pytest.mark.parametrize("which", ["app_url", "worker_url"])
def test_runtime_roles_are_unprivileged(database: TestDatabase, which: str) -> None:
    engine = create_engine(getattr(database, which))
    with engine.connect() as conn:
        role = fetch_database_role(conn)
    engine.dispose()
    assert role.is_safe
    assert not role.is_superuser
    assert not role.bypasses_rls


def test_admin_role_is_detected_as_unsafe(database: TestDatabase) -> None:
    engine = create_engine(database.admin_sqlalchemy_url)
    with engine.connect() as conn:
        role = fetch_database_role(conn)
    engine.dispose()
    assert not role.is_safe


@pytest.mark.parametrize("which", ["app_url", "worker_url"])
def test_runtime_roles_cannot_create_objects(database: TestDatabase, which: str) -> None:
    engine = create_engine(getattr(database, which))
    with engine.connect() as conn, pytest.raises(ProgrammingError):
        conn.execute(text("CREATE TABLE intruso (id int)"))
    engine.dispose()


def test_runtime_role_cannot_create_extensions_or_roles(database: TestDatabase) -> None:
    engine = create_engine(database.app_url)
    with engine.connect() as conn:
        with pytest.raises(ProgrammingError):
            conn.execute(text("CREATE ROLE intruso LOGIN"))
        conn.rollback()
        with pytest.raises(ProgrammingError):
            conn.execute(text("SET ROLE ipuc_owner"))
    engine.dispose()


def test_owner_is_not_superuser(database: TestDatabase) -> None:
    engine = create_engine(database.owner_url)
    with engine.connect() as conn:
        role = fetch_database_role(conn)
    engine.dispose()
    assert not role.is_superuser
    assert not role.bypasses_rls


def test_public_has_no_access_to_database(database: TestDatabase) -> None:
    """Un rol arbitrario sin permisos explícitos no puede ni conectarse a la BD."""
    with psycopg.connect(database.admin_url, autocommit=True) as admin:
        admin.execute("DROP ROLE IF EXISTS forastero")
        admin.execute("CREATE ROLE forastero LOGIN PASSWORD 'forastero-pw'")
    try:
        url = make_url(database.app_url).set(username="forastero", password="forastero-pw")
        engine = create_engine(url)
        with pytest.raises(Exception, match=r"permission denied|no tiene permiso"):
            engine.connect()
        engine.dispose()
    finally:
        with psycopg.connect(database.admin_url, autocommit=True) as admin:
            admin.execute("DROP ROLE IF EXISTS forastero")
