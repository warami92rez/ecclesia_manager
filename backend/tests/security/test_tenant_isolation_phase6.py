"""Aislamiento y reglas de la BD de la Fase 6 (actas, acuerdos, avisos silenciados, invitaciones) con roles reales."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from tests.dbtools import TestDatabase
from tests.security.test_tenant_isolation import context
from tests.support import SeededOrg, SeededUser, Seeder

pytestmark = pytest.mark.db

PHASE6_TABLES = (
    "meetings",
    "meeting_participants",
    "agreements",
    "agreement_updates",
    "notification_mutes",
)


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


class Side:
    def __init__(self, seed: Seeder, label: str, role: str = "church_admin") -> None:
        self.org: SeededOrg = seed.org(f"Iglesia {label}")
        self.user: SeededUser = seed.user()
        self.membership = seed.membership(self.org, self.user, role)
        self.meeting, self.agreement = uuid.uuid4(), uuid.uuid4()
        o, u = self.org.id, self.user.id
        seed.execute(
            "INSERT INTO meetings (id, organization_id, title, held_at, created_by) "
            "VALUES (:m, :o, 'Junta', now(), :u)",
            m=self.meeting, o=o, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO meeting_participants (organization_id, meeting_id, membership_id, display_name) "
            "VALUES (:o, :m, :mb, 'Participante')",
            o=o, m=self.meeting, mb=self.membership,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO agreements (id, organization_id, meeting_id, title, created_by) "
            "VALUES (:a, :o, :m, 'Acuerdo', :u)",
            a=self.agreement, o=o, m=self.meeting, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO agreement_updates (organization_id, agreement_id, body, status_snapshot, created_by) "
            "VALUES (:o, :a, 'n', 'open', :u)",
            o=o, a=self.agreement, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO notification_mutes (organization_id, membership_id, type) VALUES (:o, :mb, 'task_due')",
            o=o, mb=self.membership,
        )  # fmt: skip


@pytest.fixture
def sides(seed: Seeder) -> tuple[Side, Side]:
    return Side(seed, "A"), Side(seed, "B")


def count(conn: Connection, table: str, where: str = "true", **params: object) -> int:
    query = text(f"SELECT count(*) FROM {table} WHERE {where}")  # noqa: S608
    return int(conn.execute(query, params).scalar_one())


@pytest.mark.parametrize("table", PHASE6_TABLES)
def test_no_rows_without_context_and_only_own_rows_with_it(
    app_engine: Engine, sides: tuple[Side, Side], table: str
) -> None:
    a, b = sides
    with context(app_engine) as conn:
        assert count(conn, table) == 0
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        assert count(conn, table, "organization_id = :o", o=a.org.id) >= 1
        assert count(conn, table, "organization_id = :o", o=b.org.id) == 0


def test_cannot_write_rows_for_another_church(app_engine: Engine, sides: tuple[Side, Side]) -> None:
    a, b = sides
    with context(app_engine, org=a.org.id, user=a.user.id) as conn, pytest.raises(DBAPIError):
        conn.execute(
            text(
                "INSERT INTO meetings (organization_id, title, held_at, created_by) "
                "VALUES (:b, 'x', now(), :u)"
            ),
            {"b": b.org.id, "u": a.user.id},
        )
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        changed = conn.execute(
            text("UPDATE meetings SET title = 'hackeado' WHERE id = :m"), {"m": b.meeting}
        ).rowcount
        assert changed == 0


def test_cross_church_references_are_rejected_by_composite_foreign_keys(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, b = sides
    attempts = {
        "agreement on a meeting of another church": (
            "INSERT INTO agreements (organization_id, meeting_id, title, created_by) "
            "VALUES (:o, :other, 'x', :u)",
            {"other": b.meeting},
        ),
        "agreement owned by a member of another church": (
            "INSERT INTO agreements (organization_id, meeting_id, title, created_by, owner_membership_id) "
            "VALUES (:o, :mine, 'x', :u, :other)",
            {"mine": a.meeting, "other": b.membership},
        ),
        "update on an agreement of another church": (
            "INSERT INTO agreement_updates (organization_id, agreement_id, body, status_snapshot, created_by) "
            "VALUES (:o, :other, 'x', 'open', :u)",
            {"other": b.agreement},
        ),
        "participant on a meeting of another church": (
            "INSERT INTO meeting_participants (organization_id, meeting_id, display_name) "
            "VALUES (:o, :other, 'x')",
            {"other": b.meeting},
        ),
        "participant that is a member of another church": (
            "INSERT INTO meeting_participants (organization_id, meeting_id, membership_id, display_name) "
            "VALUES (:o, :mine, :other, 'x')",
            {"mine": a.meeting, "other": b.membership},
        ),
        "mute for a member of another church": (
            "INSERT INTO notification_mutes (organization_id, membership_id, type) VALUES (:o, :other, 'bill_due')",
            {"other": b.membership},
        ),
    }
    for label, (sql, params) in attempts.items():
        with (
            context(app_engine, org=a.org.id, user=a.user.id) as conn,
            pytest.raises((IntegrityError, DBAPIError)),
        ):
            conn.execute(text(sql), {"o": a.org.id, "u": a.user.id, **params})
        assert label


def test_the_database_enforces_minute_and_agreement_rules(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    bad = {
        "blank meeting title": ("UPDATE meetings SET title = '  ' WHERE id = :m", {"m": a.meeting}),
        "unknown meeting status": (
            "UPDATE meetings SET status = 'archived' WHERE id = :m",
            {"m": a.meeting},
        ),
        "approved without approver": (
            "UPDATE meetings SET status = 'approved' WHERE id = :m",
            {"m": a.meeting},
        ),
        "unknown agreement status": (
            "UPDATE agreements SET status = 'perdido' WHERE id = :a",
            {"a": a.agreement},
        ),
        "blank agreement title": (
            "UPDATE agreements SET title = '' WHERE id = :a",
            {"a": a.agreement},
        ),
        "duplicate participant name": (
            "INSERT INTO meeting_participants (organization_id, meeting_id, display_name) "
            "VALUES (:o, :m, 'PARTICIPANTE')",
            {"m": a.meeting},
        ),
        "unknown notification type": (
            "INSERT INTO notification_mutes (organization_id, membership_id, type) VALUES (:o, :mb, 'inventado')",
            {"mb": a.membership},
        ),
        "duplicate mute": (
            "INSERT INTO notification_mutes (organization_id, membership_id, type) VALUES (:o, :mb, 'task_due')",
            {"mb": a.membership},
        ),
        "agreement update with an unknown status": (
            "INSERT INTO agreement_updates (organization_id, agreement_id, body, status_snapshot, created_by) "
            "VALUES (:o, :a, 'x', 'inventado', :u)",
            {"a": a.agreement},
        ),
    }
    for label, (sql, params) in bad.items():
        with (
            context(app_engine, org=a.org.id, user=a.user.id) as conn,
            pytest.raises(IntegrityError),
        ):
            conn.execute(text(sql), {"o": a.org.id, "u": a.user.id, **params})
        assert label


def test_an_approved_minute_cannot_be_edited(app_engine: Engine, seed: Seeder) -> None:
    a = Side(seed, "A")
    seed.execute(
        "UPDATE meetings SET status = 'approved', approved_at = now(), approved_by = :u WHERE id = :m",
        u=a.user.id,
        m=a.meeting,
    )
    with (
        context(app_engine, org=a.org.id, user=a.user.id) as conn,
        pytest.raises(IntegrityError, match="acta aprobada"),
    ):
        conn.execute(
            text("UPDATE meetings SET development = 'cambio' WHERE id = :m"), {"m": a.meeting}
        )


def test_minutes_and_agreements_are_never_deleted_and_updates_are_append_only(
    app_engine: Engine, worker_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    for table, key, value in (
        ("meetings", "id", a.meeting),
        ("agreements", "id", a.agreement),
        ("agreement_updates", "agreement_id", a.agreement),
    ):
        with (
            context(app_engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(f"DELETE FROM {table} WHERE {key} = :v"), {"v": value})  # noqa: S608
    with (
        context(app_engine, org=a.org.id) as conn,
        pytest.raises(ProgrammingError, match="permission denied"),
    ):
        conn.execute(
            text("UPDATE agreement_updates SET body = 'x' WHERE agreement_id = :a"),
            {"a": a.agreement},
        )
    # El worker no tiene nada que hacer con actas ni acuerdos.
    for table in ("meetings", "agreements", "agreement_updates", "meeting_participants"):
        with (
            context(worker_engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(f"SELECT count(*) FROM {table}"))  # noqa: S608


def test_a_task_comes_from_at_most_one_agreement(app_engine: Engine, seed: Seeder) -> None:
    a = Side(seed, "A")
    category = seed.category(a.org, "task")
    sql = (
        "INSERT INTO tasks (organization_id, title, category_id, created_by, source_agreement_id) "
        "VALUES (:o, 't', :c, :u, :a)"
    )
    params = {"o": a.org.id, "c": category, "u": a.user.id, "a": a.agreement}
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        conn.execute(text(sql), params)
        with pytest.raises(IntegrityError):
            conn.execute(text(sql), params)


# ------------------------------------------------------------------ configuración de la iglesia
def test_app_role_may_edit_only_the_church_settings_columns(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, b = sides
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        assert (
            conn.execute(
                text(
                    "UPDATE organizations SET name = 'Nuevo', due_alert_offsets = '{7,1}' WHERE id = :o"
                ),
                {"o": a.org.id},
            ).rowcount
            == 1
        )
        # Otra iglesia no se ve ni se edita.
        assert (
            conn.execute(
                text("UPDATE organizations SET name = 'X' WHERE id = :o"), {"o": b.org.id}
            ).rowcount
            == 0
        )
    for column, value in (("slug", "'tomada'"), ("timezone", "'UTC'"), ("status", "'suspended'")):
        with (
            context(app_engine, org=a.org.id, user=a.user.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(
                text(f"UPDATE organizations SET {column} = {value} WHERE id = :o"),  # noqa: S608
                {"o": a.org.id},
            )
    for bad in ("'{}'", "'{1,2,3,4,5,6,7}'"):
        with (
            context(app_engine, org=a.org.id, user=a.user.id) as conn,
            pytest.raises(IntegrityError),
        ):
            conn.execute(
                text(f"UPDATE organizations SET due_alert_offsets = {bad} WHERE id = :o"),  # noqa: S608
                {"o": a.org.id},
            )


def test_membership_privileges_are_limited_to_role_and_status(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    with (
        context(app_engine, org=a.org.id, user=a.user.id) as conn,
        pytest.raises(ProgrammingError, match="permission denied"),
    ):
        conn.execute(
            text("UPDATE memberships SET user_id = :u WHERE id = :m"),
            {"u": a.user.id, "m": a.membership},
        )
    with (
        context(app_engine, org=a.org.id, user=a.user.id) as conn,
        pytest.raises(ProgrammingError, match="permission denied"),
    ):
        conn.execute(text("DELETE FROM memberships WHERE id = :m"), {"m": a.membership})


def test_the_database_keeps_one_active_church_admin(app_engine: Engine, seed: Seeder) -> None:
    a = Side(seed, "A")
    for sql in (
        "UPDATE memberships SET role = 'viewer' WHERE id = :m",
        "UPDATE memberships SET status = 'revoked' WHERE id = :m",
    ):
        with (
            context(app_engine, org=a.org.id, user=a.user.id) as conn,
            pytest.raises(IntegrityError, match=r"administra"),
        ):
            conn.execute(text(sql), {"m": a.membership})
    # Con otra administración activa el cambio es válido.
    other = seed.user()
    seed.membership(a.org, other, "church_admin")
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        assert (
            conn.execute(
                text("UPDATE memberships SET role = 'viewer' WHERE id = :m"), {"m": a.membership}
            ).rowcount
            == 1
        )


# ------------------------------------------------------------------ admin_invite_user
INVITE = (
    "SELECT admin_invite_user(CAST(:e AS citext), 'Nueva', :r, 'hash', decode(repeat('0a', 32), 'hex'), "
    "now() + interval '1 hour')"
)


def test_invite_function_requires_an_active_church_admin_of_the_active_church(
    app_engine: Engine, worker_engine: Engine, seed: Seeder
) -> None:
    admin_side = Side(seed, "A", "church_admin")
    secretary_side = Side(seed, "B", "secretary")
    email = f"inv{uuid.uuid4().hex[:8]}@ejemplo.org"
    with (
        context(app_engine, org=secretary_side.org.id, user=secretary_side.user.id) as conn,
        pytest.raises(ProgrammingError, match="church_admin"),
    ):
        conn.execute(text(INVITE), {"e": email, "r": "viewer"})
    with context(app_engine) as conn, pytest.raises(ProgrammingError, match="contexto"):
        conn.execute(text(INVITE), {"e": email, "r": "viewer"})
    # Un administrador de otra iglesia no puede invitar a esta: el usuario no es admin de la iglesia activa.
    with (
        context(app_engine, org=secretary_side.org.id, user=admin_side.user.id) as conn,
        pytest.raises(ProgrammingError, match="church_admin"),
    ):
        conn.execute(text(INVITE), {"e": email, "r": "viewer"})
    # El worker no puede ejecutarla.
    with (
        context(worker_engine, org=admin_side.org.id, user=admin_side.user.id) as conn,
        pytest.raises(ProgrammingError, match="permission denied"),
    ):
        conn.execute(text(INVITE), {"e": email, "r": "viewer"})
    assert seed.scalar("SELECT count(*) FROM users WHERE email = :e", e=email) == 0


def test_invite_function_creates_user_membership_and_token_atomically(
    app_engine: Engine, seed: Seeder
) -> None:
    a = Side(seed, "A", "church_admin")
    email = f"inv{uuid.uuid4().hex[:8]}@ejemplo.org"
    with app_engine.begin() as conn:
        conn.execute(
            text(
                "SELECT set_config('app.current_org', :o, true), set_config('app.current_user', :u, true)"
            ),
            {"o": str(a.org.id), "u": str(a.user.id)},
        )
        user_id = conn.execute(text(INVITE), {"e": email, "r": "treasurer"}).scalar_one()
    assert (
        seed.scalar(
            "SELECT role FROM memberships WHERE user_id = :u AND organization_id = :o",
            u=user_id,
            o=a.org.id,
        )
        == "treasurer"
    )
    assert (
        seed.scalar("SELECT count(*) FROM password_reset_tokens WHERE user_id = :u", u=user_id) == 1
    )
    # Un rol inexistente deshace todo (la cuenta no queda a medias).
    other = f"inv{uuid.uuid4().hex[:8]}@ejemplo.org"
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "SELECT set_config('app.current_org', :o, true), set_config('app.current_user', :u, true)"
            ),
            {"o": str(a.org.id), "u": str(a.user.id)},
        )
        conn.execute(text(INVITE), {"e": other, "r": "emperador"})
    assert seed.scalar("SELECT count(*) FROM users WHERE email = :e", e=other) == 0
