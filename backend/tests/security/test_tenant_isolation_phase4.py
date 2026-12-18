"""Aislamiento de las tablas de la Fase 4 con los roles reales (ipuc_app, ipuc_worker), por SQL directo."""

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

PHASE4_TABLES = (
    "events",
    "event_exceptions",
    "reminder_rules",
    "people_records",
    "special_dates",
    "tasks",
    "notifications",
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
    def __init__(self, seed: Seeder, label: str) -> None:
        self.org: SeededOrg = seed.org(f"Iglesia {label}")
        self.user: SeededUser = seed.user()
        self.membership = seed.membership(self.org, self.user, "church_admin")
        self.event_category = seed.category(self.org, "event")
        self.task_category = seed.category(self.org, "task")
        self.event, self.person, self.special, self.task, self.notification = (
            uuid.uuid4() for _ in range(5)
        )
        o, u = self.org.id, self.user.id
        seed.execute(
            "INSERT INTO events (id, organization_id, title, category_id, starts_at, timezone, created_by) "
            "VALUES (:e, :o, 'e', :c, now(), 'America/Bogota', :u)",
            e=self.event, o=o, c=self.event_category, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO event_exceptions (organization_id, event_id, original_start, created_by) VALUES (:o, :e, now(), :u)",
            o=o, e=self.event, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO reminder_rules (organization_id, event_id, offset_days) VALUES (:o, :e, 1)",
            o=o,
            e=self.event,
        )
        seed.execute(
            "INSERT INTO people_records (id, organization_id, display_name, relationship, created_by) "
            "VALUES (:p, :o, 'p', 'other', :u)",
            p=self.person, o=o, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO special_dates (id, organization_id, kind, title, month, day, created_by) "
            "VALUES (:s, :o, 'birthday', 's', 3, 1, :u)",
            s=self.special, o=o, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO tasks (id, organization_id, title, category_id, created_by) VALUES (:t, :o, 't', :c, :u)",
            t=self.task, o=o, c=self.task_category, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO notifications (id, organization_id, recipient_membership_id, type, title, dedupe_key) "
            "VALUES (:n, :o, :m, 'task_assigned', 't', :k)",
            n=self.notification, o=o, m=self.membership, k=f"k-{self.notification}",
        )  # fmt: skip


@pytest.fixture
def sides(seed: Seeder) -> tuple[Side, Side]:
    return Side(seed, "A"), Side(seed, "B")


def count(conn: Connection, table: str, where: str = "true", **params: object) -> int:
    query = text(f"SELECT count(*) FROM {table} WHERE {where}")  # noqa: S608
    return int(conn.execute(query, params).scalar_one())


@pytest.mark.parametrize("table", PHASE4_TABLES)
def test_no_rows_without_context_and_only_own_rows_with_it(
    app_engine: Engine, worker_engine: Engine, sides: tuple[Side, Side], table: str
) -> None:
    a, b = sides
    for engine in (app_engine, worker_engine):
        with context(engine) as conn:
            assert count(conn, table) == 0
        with context(engine, org=a.org.id, user=a.user.id) as conn:
            assert count(conn, table, "organization_id = :o", o=a.org.id) >= 1
            assert count(conn, table, "organization_id = :o", o=b.org.id) == 0


@pytest.mark.parametrize("table", PHASE4_TABLES)
def test_rows_cannot_be_moved_to_another_church(
    app_engine: Engine, sides: tuple[Side, Side], table: str
) -> None:
    a, b = sides
    if (
        table == "notifications"
    ):  # solo se permite UPDATE (read_at): el intento falla por privilegios, no por RLS
        return
    with context(app_engine, org=a.org.id) as conn, pytest.raises(DBAPIError):
        conn.execute(
            text(f"UPDATE {table} SET organization_id = :b WHERE organization_id = :a"),  # noqa: S608
            {"a": a.org.id, "b": b.org.id},
        )


def test_cross_church_references_are_rejected_by_composite_foreign_keys(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, b = sides
    attempts = {
        "event with a category of another church": (
            "INSERT INTO events (organization_id, title, category_id, starts_at, timezone, created_by) "
            "VALUES (:o, 'x', :other, now(), 'America/Bogota', :u)",
            {"other": b.event_category},
        ),
        "event with a responsible of another church": (
            "INSERT INTO events (organization_id, title, category_id, starts_at, timezone, created_by, responsible_membership_id) "
            "VALUES (:o, 'x', :mine, now(), 'America/Bogota', :u, :other)",
            {"mine": a.event_category, "other": b.membership},
        ),
        "task with an assignee of another church": (
            "INSERT INTO tasks (organization_id, title, category_id, created_by, assignee_membership_id) "
            "VALUES (:o, 'x', :mine, :u, :other)",
            {"mine": a.task_category, "other": b.membership},
        ),
        "special date for a person of another church": (
            "INSERT INTO special_dates (organization_id, kind, title, month, day, created_by, person_id) "
            "VALUES (:o, 'other', 'x', 1, 1, :u, :other)",
            {"other": b.person},
        ),
        "reminder for an event of another church": (
            "INSERT INTO reminder_rules (organization_id, event_id, offset_days) VALUES (:o, :other, 1)",
            {"other": b.event},
        ),
        "notification to a member of another church": (
            "INSERT INTO notifications (organization_id, recipient_membership_id, type, title, dedupe_key) "
            "VALUES (:o, :other, 'task_assigned', 'x', 'dup-k')",
            {"other": b.membership},
        ),
    }
    for label, (sql, params) in attempts.items():
        with context(app_engine, org=a.org.id) as conn, pytest.raises(IntegrityError):
            conn.execute(text(sql), {"o": a.org.id, "u": a.user.id, **params})
        assert label


def test_the_database_enforces_the_business_rules(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    bad = {
        "task completed without completed_at": (
            "UPDATE tasks SET status = 'completed' WHERE id = :t",
            {"t": a.task},
        ),
        "reminder offset outside the allowed set": (
            "INSERT INTO reminder_rules (organization_id, event_id, offset_days) VALUES (:o, :e, 3)",
            {"o": a.org.id, "e": a.event},
        ),
        "duplicate reminder rule": (
            "INSERT INTO reminder_rules (organization_id, event_id, offset_days) VALUES (:o, :e, 1)",
            {"o": a.org.id, "e": a.event},
        ),
        "event ends before it starts": (
            "UPDATE events SET ends_at = starts_at - interval '1 hour' WHERE id = :e",
            {"e": a.event},
        ),
        "feb 30": ("UPDATE special_dates SET month = 2, day = 30 WHERE id = :s", {"s": a.special}),
        "one-off special date without year": (
            "UPDATE special_dates SET recurs_annually = false, year = NULL WHERE id = :s",
            {"s": a.special},
        ),
        "second exception for the same occurrence": (
            "INSERT INTO event_exceptions (organization_id, event_id, original_start, created_by) "
            "SELECT organization_id, event_id, original_start, created_by FROM event_exceptions WHERE event_id = :e",
            {"e": a.event},
        ),
    }
    for label, (sql, params) in bad.items():
        with context(app_engine, org=a.org.id) as conn, pytest.raises(IntegrityError):
            conn.execute(text(sql), params)
        assert label


def test_notifications_are_append_only_except_for_read_at(
    app_engine: Engine, worker_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    with context(app_engine, org=a.org.id) as conn:
        assert (
            conn.execute(
                text("UPDATE notifications SET read_at = now() WHERE id = :n"),
                {"n": a.notification},
            ).rowcount
            == 1
        )
    for engine in (app_engine, worker_engine):
        with (
            context(engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(
                text("UPDATE notifications SET title = 'reescrito' WHERE id = :n"),
                {"n": a.notification},
            )
        with (
            context(engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text("DELETE FROM notifications WHERE id = :n"), {"n": a.notification})
    with (
        context(worker_engine, org=a.org.id) as conn,
        pytest.raises(ProgrammingError, match="permission denied"),
    ):
        conn.execute(
            text("UPDATE notifications SET read_at = now() WHERE id = :n"), {"n": a.notification}
        )


def test_the_worker_can_create_notifications_for_the_active_church_only(
    worker_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, b = sides
    with context(worker_engine, org=a.org.id) as conn:
        conn.execute(
            text(
                "INSERT INTO notifications (organization_id, recipient_membership_id, type, title, dedupe_key) "
                "VALUES (:o, :m, 'event_reminder', 'ok', 'worker-k')"
            ),
            {"o": a.org.id, "m": a.membership},
        )
    with (
        context(worker_engine, org=a.org.id) as conn,
        pytest.raises(DBAPIError, match="row-level security"),
    ):
        conn.execute(
            text(
                "INSERT INTO notifications (organization_id, recipient_membership_id, type, title, dedupe_key) "
                "VALUES (:o, :m, 'event_reminder', 'x', 'worker-k2')"
            ),
            {"o": b.org.id, "m": b.membership},
        )
