import os
import subprocess
import sys
import uuid

import pytest
from sqlalchemy import create_engine, text

from tests.dbtools import BACKEND_DIR, TestDatabase, alembic, scratch_database

pytestmark = pytest.mark.db


def test_upgrade_downgrade_upgrade_cycle() -> None:
    """La migración es reversible y repetible sobre una BD vacía (criterio F-04)."""
    with scratch_database() as db:  # ya viene en `head`
        engine = create_engine(db.owner_url)

        def function_names() -> set[str]:
            with engine.connect() as conn:
                rows = conn.execute(
                    text(
                        "SELECT proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                        "WHERE n.nspname = 'public'"
                    )
                )
                return {r[0] for r in rows}

        expected = {"app_current_org", "app_current_user", "set_updated_at"}
        assert expected <= function_names()

        alembic(db, "downgrade", "base")
        assert not (expected & function_names())

        alembic(db, "upgrade", "head")
        assert expected <= function_names()
        engine.dispose()


def test_alembic_requires_owner_url() -> None:
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL_OWNER"}
    env["DATABASE_URL"] = "postgresql://x:y@localhost/z"
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "DATABASE_URL_OWNER" in result.stderr


def test_updated_at_trigger_sets_timestamp(database: TestDatabase) -> None:
    engine = create_engine(database.owner_url)
    with engine.connect() as conn:
        conn.execute(
            text(
                "CREATE TEMP TABLE t (id int PRIMARY KEY, updated_at timestamptz NOT NULL DEFAULT now())"
            )
        )
        conn.execute(
            text(
                "CREATE TRIGGER t_set_updated BEFORE UPDATE ON t FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
            )
        )
        conn.execute(text("INSERT INTO t (id, updated_at) VALUES (1, '2000-01-01T00:00:00Z')"))
        conn.execute(text("UPDATE t SET id = 1 WHERE id = 1"))
        year = conn.execute(text("SELECT extract(year FROM updated_at) FROM t")).scalar_one()
        conn.rollback()
    engine.dispose()
    assert year >= 2025


def test_tenant_context_defaults_to_null_and_is_transaction_local(database: TestDatabase) -> None:
    """Riesgo R-03: el contexto de tenant no puede filtrarse entre peticiones que reutilizan conexión."""
    engine = create_engine(database.app_url, pool_size=1, max_overflow=0)
    org = str(uuid.uuid4())

    with engine.connect() as conn:
        assert conn.execute(text("SELECT app_current_org()")).scalar_one() is None
        conn.execute(text("SELECT set_config('app.current_org', :o, true)"), {"o": org})
        assert str(conn.execute(text("SELECT app_current_org()")).scalar_one()) == org
        conn.commit()

    # Misma conexión física (pool de 1): el valor debe haber desaparecido tras COMMIT.
    with engine.connect() as conn:
        assert conn.execute(text("SELECT app_current_org()")).scalar_one() is None
        conn.execute(text("SELECT set_config('app.current_user', :u, true)"), {"u": org})
        conn.rollback()

    with engine.connect() as conn:
        assert conn.execute(text("SELECT app_current_user()")).scalar_one() is None
    engine.dispose()
