"""Prueba de arquitectura de BD (ADR-0004 §7a): ninguna tabla de negocio puede quedar sin RLS."""

import pytest
from sqlalchemy import create_engine, text

from tests.dbtools import TestDatabase

pytestmark = pytest.mark.db

# Tablas globales (sin organization_id). Toda tabla nueva debe ser de tenant o figurar aquí a propósito.
GLOBAL_TABLES_WITH_RLS = {"organizations", "users", "user_sessions", "password_reset_tokens"}
GLOBAL_TABLES_WITHOUT_RLS = {"login_attempts"}  # solo HMAC del identificador + IP; ver ADR-0006
ALEMBIC_TABLES = {"alembic_version"}


def _tables(database: TestDatabase) -> list[tuple[str, bool, bool, bool]]:
    engine = create_engine(database.admin_sqlalchemy_url)
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                       EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid
                               AND a.attname = 'organization_id' AND NOT a.attisdropped)
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                """
            )
        ).all()
    engine.dispose()
    return [tuple(r) for r in rows]


def test_every_table_is_classified_and_protected(database: TestDatabase) -> None:
    unknown: list[str] = []
    for name, rls, forced, has_org in _tables(database):
        if name in ALEMBIC_TABLES or name in GLOBAL_TABLES_WITHOUT_RLS:
            continue
        if has_org or name in GLOBAL_TABLES_WITH_RLS:
            assert rls and forced, f"{name}: falta ENABLE/FORCE ROW LEVEL SECURITY"
        else:
            unknown.append(name)
    assert not unknown, f"Tablas sin clasificar (¿tenant o global?): {unknown}"


def test_tenant_tables_have_policy_and_composite_unique(database: TestDatabase) -> None:
    engine = create_engine(database.admin_sqlalchemy_url)
    problems: list[str] = []
    with engine.connect() as conn:
        for name, _rls, _forced, has_org in _tables(database):
            if not has_org:
                continue
            policies = conn.execute(
                text(
                    "SELECT count(*) FROM pg_policies WHERE schemaname = 'public' AND tablename = :t"
                ),
                {"t": name},
            ).scalar_one()
            if policies == 0:
                problems.append(f"{name}: sin políticas")
            unique = conn.execute(
                text(
                    """
                    SELECT count(*) FROM pg_constraint k
                    WHERE k.conrelid = format('public.%I', CAST(:t AS text))::regclass AND k.contype IN ('u', 'p')
                      AND (SELECT array_agg(a.attname::text ORDER BY a.attname)
                           FROM pg_attribute a WHERE a.attrelid = k.conrelid AND a.attnum = ANY (k.conkey))
                          = ARRAY['id', 'organization_id']
                    """
                ),
                {"t": name},
            ).scalar_one()
            if unique == 0:
                problems.append(f"{name}: falta UNIQUE (organization_id, id)")
    engine.dispose()
    assert not problems, problems


def test_tenant_foreign_keys_between_business_tables_are_composite(database: TestDatabase) -> None:
    """FK entre tablas de tenant: deben incluir organization_id (salvo hacia organizations)."""
    engine = create_engine(database.admin_sqlalchemy_url)
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT k.conname, k.conrelid::regclass::text, k.confrelid::regclass::text, k.conkey
                FROM pg_constraint k
                WHERE k.contype = 'f' AND k.connamespace = 'public'::regnamespace
                  AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = k.conrelid
                              AND a.attname = 'organization_id' AND NOT a.attisdropped)
                  AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = k.confrelid
                              AND a.attname = 'organization_id' AND NOT a.attisdropped)
                  -- Compuesta = la FK incluye organization_id en ambos lados.
                  AND NOT (
                      (SELECT a.attnum FROM pg_attribute a
                       WHERE a.attrelid = k.conrelid AND a.attname = 'organization_id') = ANY (k.conkey)
                      AND (SELECT a.attnum FROM pg_attribute a
                           WHERE a.attrelid = k.confrelid AND a.attname = 'organization_id') = ANY (k.confkey))
                """
            )
        ).all()
    engine.dispose()
    assert rows == [], f"FKs entre tablas de tenant que no son compuestas: {rows}"


def test_runtime_roles_hold_no_dangerous_table_privileges(database: TestDatabase) -> None:
    engine = create_engine(database.admin_sqlalchemy_url)
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT grantee, table_name, privilege_type FROM information_schema.role_table_grants "
                "WHERE table_schema = 'public' AND grantee IN ('ipuc_app', 'ipuc_worker') "
                "AND privilege_type IN ('TRUNCATE', 'REFERENCES', 'TRIGGER')"
            )
        ).all()
    engine.dispose()
    assert rows == []
