"""Utilidades para crear bases de datos de prueba reales con los mismos roles que producción."""

import os
import secrets
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pytest
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROVISION_SQL = BACKEND_DIR.parent / "infra" / "docker" / "postgres" / "provision_roles.sql"


@dataclass(frozen=True)
class TestDatabase:
    __test__ = False  # no es una clase de pruebas para pytest

    name: str
    admin_url: (
        str  # libpq (superusuario), solo para preparar/limpiar y para pruebas de rol inseguro
    )
    owner_url: str  # SQLAlchemy, rol ipuc_owner
    app_url: str  # SQLAlchemy, rol ipuc_app
    worker_url: str  # SQLAlchemy, rol ipuc_worker
    admin_sqlalchemy_url: str  # SQLAlchemy, superusuario


def admin_database_url() -> str:
    url = os.environ.get("TEST_ADMIN_DATABASE_URL")
    if not url:
        message = (
            "Define TEST_ADMIN_DATABASE_URL (URL libpq de un superusuario de PostgreSQL de pruebas) "
            "para ejecutar las pruebas con base de datos real."
        )
        if os.environ.get("REQUIRE_DB_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return url


def _sqlalchemy_url(libpq_url: str, *, username: str, password: str, database: str) -> str:
    url = make_url(libpq_url).set(
        drivername="postgresql+psycopg", username=username, password=password, database=database
    )
    return url.render_as_string(hide_password=False)


# Los roles pertenecen al clúster, no a una BD: todas las BD de una misma ejecución comparten las
# contraseñas (aleatorias por ejecución) para que reprovisionar no invalide conexiones de otras BD.
_RUN_PASSWORDS = tuple(secrets.token_hex(16) for _ in range(3))


def _refuse_shared_cluster(admin_url: str) -> None:
    """Las pruebas reprovisionan los roles ipuc_* (globales del clúster): no deben pisar un entorno real."""
    with psycopg.connect(admin_url, autocommit=True) as conn:
        names = [
            r[0]
            for r in conn.execute(
                "SELECT datname FROM pg_database WHERE datname NOT LIKE 'ipuc\\_test\\_%' "
                "AND datname NOT IN ('postgres', 'template0', 'template1')"
            )
        ]
    if names:
        pytest.fail(
            f"El clúster de TEST_ADMIN_DATABASE_URL contiene bases de datos ajenas a las pruebas "
            f"({', '.join(names)}). Las pruebas cambian las contraseñas de los roles ipuc_*: "
            "use un clúster PostgreSQL desechable (ver README)."
        )


def create_test_database(admin_url: str) -> TestDatabase:
    """Crea una BD nueva, provisiona roles con el mismo SQL que producción y aplica las migraciones."""
    _refuse_shared_cluster(admin_url)
    name = f"ipuc_test_{secrets.token_hex(4)}"
    owner_pw, app_pw, worker_pw = _RUN_PASSWORDS

    subprocess.run(
        [
            "psql",
            admin_url,
            "-v", "ON_ERROR_STOP=1",
            "-v", f"dbname={name}",
            "-v", f"owner_pw={owner_pw}",
            "-v", f"app_pw={app_pw}",
            "-v", f"worker_pw={worker_pw}",
            "-q",
            "-f", str(PROVISION_SQL),
        ],
        check=True,
        capture_output=True,
        text=True,
    )  # fmt: skip

    db = TestDatabase(
        name=name,
        admin_url=admin_url,
        owner_url=_sqlalchemy_url(
            admin_url, username="ipuc_owner", password=owner_pw, database=name
        ),
        app_url=_sqlalchemy_url(admin_url, username="ipuc_app", password=app_pw, database=name),
        worker_url=_sqlalchemy_url(
            admin_url, username="ipuc_worker", password=worker_pw, database=name
        ),
        admin_sqlalchemy_url=_sqlalchemy_url(
            admin_url,
            username=make_url(admin_url).username or "postgres",
            password=make_url(admin_url).password or "",
            database=name,
        ),
    )
    alembic(db, "upgrade", "head")
    return db


def alembic(db: TestDatabase, *args: str) -> subprocess.CompletedProcess[str]:
    """Ejecuta Alembic como lo hace producción (subproceso, rol propietario)."""
    env = {
        **os.environ,
        "DATABASE_URL": db.app_url,
        "DATABASE_URL_OWNER": db.owner_url,
        "LOG_FORMAT": "console",
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.fail(f"alembic {' '.join(args)} falló:\n{result.stdout}\n{result.stderr}")
    return result


def drop_test_database(db: TestDatabase) -> None:
    with psycopg.connect(db.admin_url, autocommit=True) as conn:
        conn.execute(
            psycopg.sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                psycopg.sql.Identifier(db.name)
            )
        )


@contextmanager
def scratch_database() -> Iterator[TestDatabase]:
    db = create_test_database(admin_database_url())
    try:
        yield db
    finally:
        drop_test_database(db)
