"""Suite de aislamiento v1 (Fase 2): RLS probado con el rol REAL de la API (ipuc_app), por SQL directo.

La BD de pruebas se llena con el superusuario (que ignora RLS); todas las comprobaciones se hacen con
ipuc_app o ipuc_worker, que son los roles que usa la aplicación en producción.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from tests.dbtools import TestDatabase
from tests.support import SeededOrg, SeededUser, Seeder

pytestmark = pytest.mark.db

TENANT_TABLES = ("memberships", "categories", "audit_logs")


@pytest.fixture(scope="module")
def app_engine(database: TestDatabase) -> Iterator[Engine]:
    engine = create_engine(database.app_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def worker_engine(database: TestDatabase) -> Iterator[Engine]:
    engine = create_engine(database.worker_url)
    yield engine
    engine.dispose()


@contextmanager
def context(
    engine: Engine, *, org: uuid.UUID | None = None, user: uuid.UUID | None = None
) -> Iterator[Connection]:
    """Transacción con el contexto de tenant fijado como lo hace la aplicación; siempre hace ROLLBACK."""
    with engine.connect() as conn:
        trans = conn.begin()
        conn.execute(
            text(
                "SELECT set_config('app.current_org', :o, true), set_config('app.current_user', :u, true)"
            ),
            {"o": str(org) if org else "", "u": str(user) if user else ""},
        )
        try:
            yield conn
        finally:
            trans.rollback()


@pytest.fixture
def world(seed: Seeder) -> dict[str, object]:
    """Dos iglesias con usuarios, membresías, categorías y auditoría cada una."""
    a, b = seed.org("Iglesia A"), seed.org("Iglesia B")
    ua, ub = seed.user(), seed.user()
    ma, mb = seed.membership(a, ua, "church_admin"), seed.membership(b, ub, "church_admin")
    ids: dict[str, object] = {"a": a, "b": b, "ua": ua, "ub": ub, "ma": ma, "mb": mb}
    for key, org, user in (("a", a, ua), ("b", b, ub)):
        cat, aud = uuid.uuid4(), uuid.uuid4()
        seed.execute(
            "INSERT INTO categories (id, organization_id, scope, name) VALUES (:i, :o, 'task', :n)",
            i=cat,
            o=org.id,
            n=f"Cat {key}",
        )
        seed.execute(
            "INSERT INTO audit_logs (id, organization_id, actor_user_id, action, entity_type) "
            "VALUES (:i, :o, :u, 'x.y', 'x')",
            i=aud,
            o=org.id,
            u=user.id,
        )
        ids[f"cat_{key}"], ids[f"audit_{key}"] = cat, aud
    return ids


def count(conn: Connection, table: str, where: str = "true", **params: object) -> int:
    return int(
        conn.execute(text(f"SELECT count(*) FROM {table} WHERE {where}"), params).scalar_one()  # noqa: S608
    )


# ------------------------------------------------------------------ sin contexto: falla cerrado
@pytest.mark.parametrize(
    "table", ["organizations", "users", "memberships", "categories", "audit_logs", "user_sessions"]
)
def test_without_context_no_rows_are_visible(
    app_engine: Engine, world: dict[str, object], table: str
) -> None:
    with context(app_engine) as conn:
        assert count(conn, table) == 0


def test_without_context_nothing_can_be_written(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    with context(app_engine) as conn, pytest.raises(DBAPIError):
        conn.execute(
            text("INSERT INTO categories (organization_id, scope, name) VALUES (:o, 'task', 'x')"),
            {"o": a.id},
        )


# ------------------------------------------------------------------ con contexto de la iglesia A
def test_context_only_sees_own_organization_rows(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    b: SeededOrg = world["b"]  # type: ignore[assignment]
    ua: SeededUser = world["ua"]  # type: ignore[assignment]
    with context(app_engine, org=a.id, user=ua.id) as conn:
        for table in TENANT_TABLES:
            assert count(conn, table, "organization_id = :o", o=a.id) >= 1
            assert count(conn, table, "organization_id = :o", o=b.id) == 0, table
        assert count(conn, "organizations", "id = :o", o=b.id) == 0
        assert count(conn, "organizations", "id = :o", o=a.id) == 1


def test_cannot_insert_rows_for_another_organization(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    b: SeededOrg = world["b"]  # type: ignore[assignment]
    with (
        context(app_engine, org=a.id) as conn,
        pytest.raises(DBAPIError, match="row-level security"),
    ):
        conn.execute(
            text(
                "INSERT INTO categories (organization_id, scope, name) VALUES (:o, 'task', 'intruso')"
            ),
            {"o": b.id},
        )
    with (
        context(app_engine, org=a.id) as conn,
        pytest.raises(DBAPIError, match="row-level security"),
    ):
        conn.execute(
            text(
                "INSERT INTO audit_logs (organization_id, action, entity_type) "
                "VALUES (:o, 'forged', 'x')"
            ),
            {"o": b.id},
        )


def test_cannot_update_or_delete_rows_of_another_organization(
    app_engine: Engine, world: dict[str, object], database: TestDatabase
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    cat_b = world["cat_b"]
    with context(app_engine, org=a.id) as conn:
        assert (
            conn.execute(
                text("UPDATE categories SET name = 'hack' WHERE id = :i"), {"i": cat_b}
            ).rowcount
            == 0
        )
        assert (
            conn.execute(text("DELETE FROM categories WHERE id = :i"), {"i": cat_b}).rowcount == 0
        )
    admin = create_engine(database.admin_sqlalchemy_url)
    with admin.connect() as conn:
        assert (
            conn.execute(
                text("SELECT name FROM categories WHERE id = :i"), {"i": cat_b}
            ).scalar_one()
            == "Cat b"
        )
    admin.dispose()


def test_cannot_move_a_row_to_another_organization(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    b: SeededOrg = world["b"]  # type: ignore[assignment]
    with (
        context(app_engine, org=a.id) as conn,
        pytest.raises(DBAPIError, match="row-level security"),
    ):
        conn.execute(
            text("UPDATE categories SET organization_id = :b WHERE id = :i"),
            {"b": b.id, "i": world["cat_a"]},
        )


def test_context_does_not_leak_across_transactions_on_the_same_connection(
    database: TestDatabase, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    engine = create_engine(database.app_url, pool_size=1, max_overflow=0)
    with engine.connect() as conn:
        conn.execute(text("SELECT set_config('app.current_org', :o, true)"), {"o": str(a.id)})
        assert count(conn, "categories") >= 1
        conn.commit()
    with engine.connect() as conn:  # misma conexión física
        assert count(conn, "categories") == 0
        conn.rollback()
    engine.dispose()


# ------------------------------------------------------------------ usuarios y membresías
def test_user_visibility_follows_membership_in_active_organization(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    ua: SeededUser = world["ua"]  # type: ignore[assignment]
    ub: SeededUser = world["ub"]  # type: ignore[assignment]
    with context(app_engine, org=a.id, user=ua.id) as conn:
        assert count(conn, "users", "id = :i", i=ua.id) == 1
        assert count(conn, "users", "id = :i", i=ub.id) == 0
    with context(app_engine, user=ua.id) as conn:  # sin iglesia activa: solo su propia fila
        assert count(conn, "users") == 1


def test_my_memberships_are_visible_across_organizations_only_for_myself(
    app_engine: Engine, seed: Seeder
) -> None:
    org1, org2, org3 = seed.org(), seed.org(), seed.org()
    me, other = seed.user(), seed.user()
    seed.membership(org1, me)
    seed.membership(org2, me, "viewer")
    seed.membership(org3, other)
    with context(app_engine, user=me.id) as conn:
        assert count(conn, "memberships") == 2
        assert count(conn, "organizations") == 2  # el selector de iglesia necesita sus nombres
        assert count(conn, "memberships", "user_id = :o", o=other.id) == 0


def test_runtime_roles_cannot_change_memberships_or_create_organizations_and_users(
    app_engine: Engine, world: dict[str, object]
) -> None:
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    ua: SeededUser = world["ua"]  # type: ignore[assignment]
    statements = [
        "UPDATE memberships SET user_id = organization_id",  # rol y estado sí se editan (Fase 6); nada más
        "UPDATE memberships SET organization_id = gen_random_uuid()",
        "DELETE FROM memberships",
        "INSERT INTO organizations (name, short_name, slug) VALUES ('x', 'x', 'x-org')",
        "UPDATE organizations SET status = 'archived'",
        "DELETE FROM organizations",
        "INSERT INTO users (email, full_name, password_hash) VALUES ('a@b.co', 'x', 'x')",
        "DELETE FROM users",
        "UPDATE users SET is_platform_admin = true",
        "UPDATE users SET email = 'otro@ejemplo.org'",
        "SELECT * FROM password_reset_tokens",
        "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) "
        "VALUES (gen_random_uuid(), '\\x00', now())",
    ]
    for sql in statements:
        with (
            context(app_engine, org=a.id, user=ua.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(sql))


# ------------------------------------------------------------------ auditoría append-only
@pytest.mark.parametrize("engine_name", ["app_engine", "worker_engine"])
def test_audit_logs_are_append_only(
    request: pytest.FixtureRequest, world: dict[str, object], engine_name: str
) -> None:
    engine: Engine = request.getfixturevalue(engine_name)
    a: SeededOrg = world["a"]  # type: ignore[assignment]
    with context(engine, org=a.id) as conn:
        conn.execute(
            text(
                "INSERT INTO audit_logs (organization_id, action, entity_type) VALUES (:o, 'a.b', 'x')"
            ),
            {"o": a.id},
        )
    for sql in (
        "UPDATE audit_logs SET action = 'borrado'",
        "DELETE FROM audit_logs",
        "TRUNCATE audit_logs",
    ):
        with (
            context(engine, org=a.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(sql))


# ------------------------------------------------------------------ claves foráneas compuestas
def test_session_cannot_point_to_another_users_membership(
    app_engine: Engine, world: dict[str, object]
) -> None:
    ua: SeededUser = world["ua"]  # type: ignore[assignment]
    with (
        context(app_engine, user=ua.id) as conn,
        pytest.raises(IntegrityError, match="fk_user_sessions_membership"),
    ):
        conn.execute(
            text(
                "INSERT INTO user_sessions (user_id, token_hash, active_membership_id, expires_at) "
                "VALUES (:u, decode(repeat('ab', 32), 'hex'), :m, now() + interval '1 day')"
            ),
            {"u": ua.id, "m": world["mb"]},
        )


def test_sessions_are_private_to_their_user(app_engine: Engine, seed: Seeder) -> None:
    u1, u2 = seed.user(), seed.user()
    for u in (u1, u2):
        seed.execute(
            "INSERT INTO user_sessions (user_id, token_hash, expires_at) "
            "VALUES (:u, decode(md5(CAST(:u AS text)) || md5(CAST(:u AS text)), 'hex'), now() + interval '1 day')",
            u=u.id,
        )
    with context(app_engine, user=u1.id) as conn:
        assert count(conn, "user_sessions") == 1
        assert count(conn, "user_sessions", "user_id = :o", o=u2.id) == 0
        assert (
            conn.execute(
                text("UPDATE user_sessions SET revoked_at = now() WHERE user_id = :o"), {"o": u2.id}
            ).rowcount
            == 0
        )


# ------------------------------------------------------------------ funciones SECURITY DEFINER
def test_definer_role_is_not_loginable(database: TestDatabase) -> None:
    admin = create_engine(database.admin_sqlalchemy_url)
    with admin.connect() as conn:
        row = conn.execute(
            text(
                "SELECT rolcanlogin, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'ipuc_definer'"
            )
        ).one()
        owners = conn.execute(
            text(
                "SELECT p.proname, r.rolname FROM pg_proc p JOIN pg_roles r ON r.oid = p.proowner "
                "JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'public' AND p.prosecdef"
            )
        ).all()
    admin.dispose()
    assert row.rolcanlogin is False and row.rolsuper is False and row.rolbypassrls is True
    assert {o.rolname for o in owners} == {"ipuc_definer"}
    assert {o.proname for o in owners} == {
        "auth_lookup_user",
        "auth_resolve_session",
        "auth_consume_reset_token",
        "admin_create_reset_token",
        "list_active_organizations",
        "purge_auth_data",
        "platform_find_organization",
        "admin_invite_user",
    }


def test_definer_functions_are_not_executable_by_public_or_the_wrong_role(
    app_engine: Engine, worker_engine: Engine
) -> None:
    with context(app_engine) as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("SELECT * FROM list_active_organizations()"))
    with context(app_engine) as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("SELECT purge_auth_data('0 seconds')"))
    for sql in (
        "SELECT * FROM auth_lookup_user('a@b.co')",
        "SELECT * FROM auth_resolve_session('\\x00', '1 hour')",
        "SELECT auth_consume_reset_token('\\x00')",
    ):
        with (
            context(worker_engine) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(sql))


def test_worker_can_list_active_organizations_only(worker_engine: Engine, seed: Seeder) -> None:
    active, suspended = seed.org(), seed.org(status="suspended")
    with context(worker_engine) as conn:
        ids = {r[0] for r in conn.execute(text("SELECT * FROM list_active_organizations()"))}
        assert active.id in ids and suspended.id not in ids
        assert count(conn, "organizations") == 0  # y sin contexto sigue sin ver filas


def test_lookup_user_function_returns_only_the_matching_email(
    app_engine: Engine, seed: Seeder
) -> None:
    user = seed.user()
    seed.user()
    with context(app_engine) as conn:
        rows = conn.execute(
            text("SELECT * FROM auth_lookup_user(CAST(:e AS citext))"), {"e": user.email.upper()}
        ).all()
    assert [r.id for r in rows] == [user.id]
    with context(app_engine) as conn:
        assert conn.execute(text("SELECT * FROM auth_lookup_user('nadie@ejemplo.org')")).all() == []


def test_purge_removes_only_expired_auth_data(worker_engine: Engine, seed: Seeder) -> None:
    user = seed.user()
    seed.execute(
        "INSERT INTO user_sessions (user_id, token_hash, expires_at) VALUES "
        "(:u, decode(repeat('01', 32), 'hex'), now() - interval '30 days'), "
        "(:u, decode(repeat('02', 32), 'hex'), now() + interval '30 days')",
        u=user.id,
    )
    seed.execute(
        "INSERT INTO login_attempts (identifier_hash, succeeded, attempted_at) VALUES "
        "('\\x01', false, now() - interval '30 days'), ('\\x02', false, now())"
    )
    with worker_engine.begin() as conn:
        removed = conn.execute(text("SELECT purge_auth_data(interval '7 days')")).scalar_one()
    assert removed >= 2
    assert seed.scalar("SELECT count(*) FROM user_sessions WHERE user_id = :u", u=user.id) == 1
    assert seed.scalar("SELECT count(*) FROM login_attempts WHERE identifier_hash = '\\x02'") == 1
    assert seed.scalar("SELECT count(*) FROM login_attempts WHERE identifier_hash = '\\x01'") == 0
