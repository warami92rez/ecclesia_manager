"""Aislamiento y reglas de la BD de la Fase 5 (proyectos, obligaciones, pagos, facturas) con los roles reales."""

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

PHASE5_TABLES = (
    "projects",
    "project_updates",
    "obligations",
    "payments",
    "recurring_bills",
    "bill_occurrences",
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
        self.bill_category = seed.category(self.org, "bill")
        self.task_category = seed.category(self.org, "task")
        (
            self.project,
            self.obligation,
            self.bill,
            self.series,
            self.payment,
            self.bill_payment,
            self.task,
        ) = (uuid.uuid4() for _ in range(7))
        o, u = self.org.id, self.user.id
        seed.execute(
            "INSERT INTO projects (id, organization_id, name, created_by) VALUES (:p, :o, 'p', :u)",
            p=self.project, o=o, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO project_updates (organization_id, project_id, body, status_snapshot, created_by) "
            "VALUES (:o, :p, 'n', 'planned', :u)",
            o=o, p=self.project, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO obligations (id, organization_id, title, amount_total, due_date, created_by) "
            "VALUES (:ob, :o, 'o', 100, current_date, :u)",
            ob=self.obligation, o=o, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO recurring_bills (id, organization_id, title, category_id, recurrence_rule, start_date, created_by) "
            "VALUES (:s, :o, 's', :c, 'FREQ=MONTHLY;BYMONTHDAY=5', current_date, :u)",
            s=self.series, o=o, c=self.bill_category, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO bill_occurrences (id, organization_id, title, category_id, period_start, period_end, due_date, amount) "
            "VALUES (:b, :o, 'b', :c, current_date, current_date, current_date, 50)",
            b=self.bill, o=o, c=self.bill_category,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO payments (id, organization_id, obligation_id, amount, paid_on, created_by) "
            "VALUES (:p, :o, :ob, 10, current_date, :u)",
            p=self.payment, o=o, ob=self.obligation, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO payments (id, organization_id, bill_occurrence_id, amount, paid_on, created_by) "
            "VALUES (:p, :o, :b, 10, current_date, :u)",
            p=self.bill_payment, o=o, b=self.bill, u=u,
        )  # fmt: skip
        seed.execute(
            "INSERT INTO tasks (id, organization_id, title, category_id, created_by) VALUES (:t, :o, 't', :c, :u)",
            t=self.task, o=o, c=self.task_category, u=u,
        )  # fmt: skip


@pytest.fixture
def sides(seed: Seeder) -> tuple[Side, Side]:
    return Side(seed, "A"), Side(seed, "B")


def count(conn: Connection, table: str, where: str = "true", **params: object) -> int:
    query = text(f"SELECT count(*) FROM {table} WHERE {where}")  # noqa: S608
    return int(conn.execute(query, params).scalar_one())


@pytest.mark.parametrize("table", PHASE5_TABLES)
def test_no_rows_without_context_and_only_own_rows_with_it(
    app_engine: Engine, sides: tuple[Side, Side], table: str
) -> None:
    a, b = sides
    with context(app_engine) as conn:
        assert count(conn, table) == 0
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        assert count(conn, table, "organization_id = :o", o=a.org.id) >= 1
        assert count(conn, table, "organization_id = :o", o=b.org.id) == 0


@pytest.mark.parametrize(
    "table", ["projects", "obligations", "recurring_bills", "bill_occurrences"]
)
def test_rows_cannot_be_moved_to_another_church(
    app_engine: Engine, sides: tuple[Side, Side], table: str
) -> None:
    a, b = sides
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
        "project owned by a member of another church": (
            "INSERT INTO projects (organization_id, name, created_by, owner_membership_id) "
            "VALUES (:o, 'x', :u, :other)",
            {"other": b.membership},
        ),
        "update on a project of another church": (
            "INSERT INTO project_updates (organization_id, project_id, body, status_snapshot, created_by) "
            "VALUES (:o, :other, 'x', 'planned', :u)",
            {"other": b.project},
        ),
        "task for a project of another church": (
            "INSERT INTO tasks (organization_id, title, category_id, created_by, project_id) "
            "VALUES (:o, 'x', :mine, :u, :other)",
            {"mine": a.task_category, "other": b.project},
        ),
        "obligation for a project of another church": (
            "INSERT INTO obligations (organization_id, title, amount_total, due_date, created_by, project_id) "
            "VALUES (:o, 'x', 1, current_date, :u, :other)",
            {"other": b.project},
        ),
        "payment on an obligation of another church": (
            "INSERT INTO payments (organization_id, obligation_id, amount, paid_on, created_by) "
            "VALUES (:o, :other, 1, current_date, :u)",
            {"other": b.obligation},
        ),
        "payment on a bill of another church": (
            "INSERT INTO payments (organization_id, bill_occurrence_id, amount, paid_on, created_by) "
            "VALUES (:o, :other, 1, current_date, :u)",
            {"other": b.bill},
        ),
        "bill with a category of another church": (
            "INSERT INTO bill_occurrences (organization_id, title, category_id, period_start, period_end, due_date) "
            "VALUES (:o, 'x', :other, current_date, current_date, current_date)",
            {"other": b.bill_category},
        ),
        "bill of a series of another church": (
            "INSERT INTO bill_occurrences (organization_id, recurring_bill_id, title, category_id, period_start, period_end, due_date) "
            "VALUES (:o, :other, 'x', :mine, current_date, current_date, current_date)",
            {"other": b.series, "mine": a.bill_category},
        ),
    }
    for label, (sql, params) in attempts.items():
        with (
            context(app_engine, org=a.org.id) as conn,
            pytest.raises((IntegrityError, DBAPIError)),
        ):
            conn.execute(text(sql), {"o": a.org.id, "u": a.user.id, **params})
        assert label


def test_the_database_enforces_the_financial_rules(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    o, u = a.org.id, a.user.id
    bad = {
        "obligation of zero": (
            "INSERT INTO obligations (organization_id, title, amount_total, due_date, created_by) "
            "VALUES (:o, 'x', 0, current_date, :u)",
            {},
        ),
        "negative payment": (
            "INSERT INTO payments (organization_id, obligation_id, amount, paid_on, created_by) "
            "VALUES (:o, :ob, -1, current_date, :u)",
            {"ob": a.obligation},
        ),
        "payment without a target": (
            "INSERT INTO payments (organization_id, amount, paid_on, created_by) VALUES (:o, 1, current_date, :u)",
            {},
        ),
        "payment with two targets": (
            "INSERT INTO payments (organization_id, obligation_id, bill_occurrence_id, amount, paid_on, created_by) "
            "VALUES (:o, :ob, :b, 1, current_date, :u)",
            {"ob": a.obligation, "b": a.bill},
        ),
        "void without a reason": (
            "UPDATE payments SET voided_at = now(), voided_by = :u WHERE id = :p",
            {"p": a.payment},
        ),
        "reason without a void date": (
            "UPDATE payments SET void_reason = 'x' WHERE id = :p",
            {"p": a.payment},
        ),
        "blank void reason": (
            "UPDATE payments SET voided_at = now(), voided_by = :u, void_reason = '  ' WHERE id = :p",
            {"p": a.payment},
        ),
        "bill with a negative value": (
            "UPDATE bill_occurrences SET amount = -5 WHERE id = :b",
            {"b": a.bill},
        ),
        "bill period ends before it starts": (
            "UPDATE bill_occurrences SET period_end = period_start - 1 WHERE id = :b",
            {"b": a.bill},
        ),
        "series with an unsupported rule": (
            "UPDATE recurring_bills SET recurrence_rule = 'FREQ=DAILY' WHERE id = :s",
            {"s": a.series},
        ),
        "series day 32": (
            "UPDATE recurring_bills SET recurrence_rule = 'FREQ=MONTHLY;BYMONTHDAY=32' WHERE id = :s",
            {"s": a.series},
        ),
        "project due before start": (
            "UPDATE projects SET start_date = current_date, due_date = current_date - 1 WHERE id = :p",
            {"p": a.project},
        ),
        "project target without a kind": (
            "UPDATE projects SET target_amount = 5 WHERE id = :p",
            {"p": a.project},
        ),
        "project with an unknown status": (
            "UPDATE projects SET status = 'archived' WHERE id = :p",
            {"p": a.project},
        ),
        "currency other than COP": (
            "UPDATE obligations SET currency = 'USD' WHERE id = :ob",
            {"ob": a.obligation},
        ),
        "second bill for the same series and period": (
            "INSERT INTO bill_occurrences (organization_id, recurring_bill_id, title, category_id, period_start, period_end, due_date) "
            "VALUES (:o, :s, 'dup', :c, date '2030-01-01', date '2030-01-31', date '2030-01-05'), "
            "(:o, :s, 'dup2', :c, date '2030-01-01', date '2030-01-31', date '2030-01-05')",
            {"s": a.series, "c": a.bill_category},
        ),
        "notification type that does not exist": (
            "INSERT INTO notifications (organization_id, recipient_membership_id, type, title, dedupe_key) "
            "VALUES (:o, :m, 'invented', 'x', 'k-invented')",
            {"m": a.membership},
        ),
    }
    for label, (sql, params) in bad.items():
        with context(app_engine, org=o) as conn, pytest.raises(IntegrityError):
            conn.execute(text(sql), {"o": o, "u": u, **params})
        assert label


def test_financial_records_cannot_be_deleted_while_referenced(
    app_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    # Las obligaciones, series y facturas no se borran desde la aplicación (privilegio revocado).
    for table, key, value in (
        ("obligations", "id", a.obligation),
        ("bill_occurrences", "id", a.bill),
        ("recurring_bills", "id", a.series),
    ):
        with (
            context(app_engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(f"DELETE FROM {table} WHERE {key} = :v"), {"v": value})  # noqa: S608


def test_payments_and_project_updates_are_append_only(
    app_engine: Engine, worker_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    # Un pago solo admite anularse: importe, fecha y referencia no se editan; tampoco se borra.
    with context(app_engine, org=a.org.id, user=a.user.id) as conn:
        voided = conn.execute(
            text(
                "UPDATE payments SET voided_at = now(), voided_by = :u, void_reason = 'error' WHERE id = :p"
            ),
            {"u": a.user.id, "p": a.payment},
        )
        assert voided.rowcount == 1
    for engine in (app_engine, worker_engine):
        for sql in (
            "UPDATE payments SET amount = 99 WHERE id = :p",
            "UPDATE payments SET paid_on = current_date - 5 WHERE id = :p",
            "DELETE FROM payments WHERE id = :p",
        ):
            with (
                context(engine, org=a.org.id) as conn,
                pytest.raises(ProgrammingError, match="permission denied"),
            ):
                conn.execute(text(sql), {"p": a.bill_payment})
    for sql in (
        "UPDATE project_updates SET body = 'reescrita' WHERE project_id = :pr",
        "DELETE FROM project_updates WHERE project_id = :pr",
    ):
        with (
            context(app_engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(sql), {"pr": a.project})


def test_the_worker_can_generate_bills_but_not_touch_money_records(
    worker_engine: Engine, sides: tuple[Side, Side]
) -> None:
    a, _ = sides
    with context(worker_engine, org=a.org.id) as conn:
        conn.execute(
            text(
                "INSERT INTO bill_occurrences (organization_id, recurring_bill_id, title, category_id, "
                "period_start, period_end, due_date) VALUES (:o, :s, 'gen', :c, date '2031-01-01', "
                "date '2031-01-31', date '2031-01-05')"
            ),
            {"o": a.org.id, "s": a.series, "c": a.bill_category},
        )
    for sql in (
        "UPDATE bill_occurrences SET amount = 1",
        "DELETE FROM bill_occurrences",
        "SELECT * FROM projects",
        "INSERT INTO payments (organization_id, obligation_id, amount, paid_on, created_by) "
        "SELECT organization_id, id, 1, current_date, created_by FROM obligations",
        "UPDATE obligations SET title = 'x'",
    ):
        with (
            context(worker_engine, org=a.org.id) as conn,
            pytest.raises(ProgrammingError, match="permission denied"),
        ):
            conn.execute(text(sql))
