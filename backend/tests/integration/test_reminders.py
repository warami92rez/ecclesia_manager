"""Generación de avisos (C-06, P-03, K-06): idempotente, con reloj inyectable, sin disparos anteriores a la regla."""

import datetime as dt
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from app.workers.jobs import generate_reminders_at
from sqlalchemy import Engine, create_engine

from tests.dbtools import TestDatabase
from tests.support import SeededOrg, Seeder

pytestmark = pytest.mark.db

UTC = dt.UTC


EPOCH = dt.datetime(2026, 1, 1, 12, tzinfo=UTC)


def at(day: str, hour: int = 12, minute: int = 0) -> dt.datetime:
    """Instante UTC. 12:00 UTC = 07:00 en Bogotá, la hora de recordatorio por defecto."""
    year, month, date = (int(p) for p in day.split("-"))
    return dt.datetime(year, month, date, hour, minute, tzinfo=UTC)


@pytest.fixture
def worker_engine(database: TestDatabase) -> Iterator[Engine]:
    engine = create_engine(database.worker_url)
    yield engine
    engine.dispose()


class Church:
    def __init__(self, seed: Seeder) -> None:
        self.seed = seed
        self.org: SeededOrg = seed.org()
        self.members: dict[str, uuid.UUID] = {}
        self.owner = seed.user()
        self.category = seed.category(self.org, "event")
        self.task_category = seed.category(self.org, "task")
        seed.membership(self.org, self.owner, "church_admin")
        self.members["admin"] = self.membership_of(self.owner.id)

    def membership_of(self, user_id: uuid.UUID) -> uuid.UUID:
        return uuid.UUID(
            str(
                self.seed.scalar(
                    "SELECT id FROM memberships WHERE user_id = :u AND organization_id = :o",
                    u=user_id,
                    o=self.org.id,
                )
            )
        )

    def member(self, name: str, role: str, status: str = "active") -> uuid.UUID:
        user = self.seed.user()
        self.members[name] = self.seed.membership(self.org, user, role, status)
        return self.members[name]

    def event(
        self,
        *,
        starts_at: dt.datetime,
        offsets: tuple[int, ...] = (1,),
        rule_created: dt.datetime = EPOCH,
        responsible: str | None = None,
        recurrence: str | None = None,
        status: str = "scheduled",
        all_day: bool = False,
        title: str = "Culto de jóvenes",
    ) -> uuid.UUID:
        event_id = uuid.uuid4()
        self.seed.execute(
            "INSERT INTO events (id, organization_id, title, category_id, starts_at, all_day, timezone, recurrence_rule, "
            "responsible_membership_id, status, created_by) VALUES (:i, :o, :t, :c, :s, :a, 'America/Bogota', :r, :m, :st, :u)",
            i=event_id, o=self.org.id, t=title, c=self.category, s=starts_at, a=all_day, r=recurrence,
            m=self.members.get(responsible) if responsible else None, st=status, u=self.owner.id,
        )  # fmt: skip
        for offset in offsets:
            self.seed.execute(
                "INSERT INTO reminder_rules (organization_id, event_id, offset_days, created_at) VALUES (:o, :e, :d, :c)",
                o=self.org.id, e=event_id, d=offset, c=rule_created,
            )  # fmt: skip
        return event_id

    def special_date(
        self, *, month: int, day: int, offsets: tuple[int, ...] = (1,), year: int | None = 1990
    ) -> uuid.UUID:
        special_id = uuid.uuid4()
        self.seed.execute(
            "INSERT INTO special_dates (id, organization_id, kind, title, month, day, year, created_by) "
            "VALUES (:i, :o, 'birthday', 'Fecha reservada', :m, :d, :y, :u)",
            i=special_id, o=self.org.id, m=month, d=day, y=year, u=self.owner.id,
        )  # fmt: skip
        for offset in offsets:
            self.seed.execute(
                "INSERT INTO reminder_rules (organization_id, special_date_id, offset_days, created_at) VALUES (:o, :s, :d, :c)",
                o=self.org.id, s=special_id, d=offset, c=at("2026-01-01"),
            )  # fmt: skip
        return special_id

    def task(
        self,
        *,
        due_at: dt.datetime,
        assignee: str | None,
        created: dt.datetime = EPOCH,
        status: str = "pending",
    ) -> uuid.UUID:
        task_id = uuid.uuid4()
        self.seed.execute(
            "INSERT INTO tasks (id, organization_id, title, category_id, assignee_membership_id, due_at, status, created_by, created_at, completed_at) "
            "VALUES (:i, :o, 'Preparar el templo', :c, :a, :d, :s, :u, :cr, CASE WHEN :s = 'completed' THEN now() END)",
            i=task_id, o=self.org.id, c=self.task_category, a=self.members.get(assignee) if assignee else None,
            d=due_at, s=status, u=self.owner.id, cr=created,
        )  # fmt: skip
        return task_id

    def notifications(self, type_: str | None = None) -> list[tuple[Any, ...]]:
        sql = "SELECT recipient_membership_id, type, title, body, entity_id FROM notifications WHERE organization_id = :o"
        if type_:
            sql += " AND type = :t"
        return self.seed.rows(sql + " ORDER BY created_at, title", o=self.org.id, t=type_)

    def recipients(self, type_: str | None = None) -> set[uuid.UUID]:
        return {row[0] for row in self.notifications(type_)}


@pytest.fixture
def church(seed: Seeder) -> Church:
    c = Church(seed)
    c.member("secretary", "secretary")
    c.member("secretary2", "secretary")
    c.member("deacon", "deacon")
    c.member("pastor", "pastor")
    c.member("viewer", "viewer")
    return c


def run(engine: Engine, church: Church, now: dt.datetime) -> int:
    results = generate_reminders_at(engine, now, only=church.org.id)
    return results[church.org.id].total


# ---------------------------------------------------------------------------------------------- eventos
def test_running_the_same_scenario_many_times_creates_one_notice_per_recipient(
    worker_engine: Engine, church: Church
) -> None:
    church.event(starts_at=at("2026-03-15", 15), responsible="deacon")  # 10:00 Bogotá
    now = at("2026-03-14", 12)  # 07:00 Bogotá del día anterior
    assert [run(worker_engine, church, now) for _ in range(5)] == [3, 0, 0, 0, 0]
    # Responsable + las dos secretarias; ni el pastor, ni el visor, ni el administrador.
    assert church.recipients() == {
        church.members["deacon"],
        church.members["secretary"],
        church.members["secretary2"],
    }
    assert len(church.notifications()) == 3


def test_nothing_is_sent_before_the_reminder_time(worker_engine: Engine, church: Church) -> None:
    church.event(starts_at=at("2026-03-15", 15))
    assert run(worker_engine, church, at("2026-03-14", 11, 59)) == 0
    assert run(worker_engine, church, at("2026-03-14", 12, 0)) == 2


def test_a_rule_never_fires_for_a_moment_before_it_was_created(
    worker_engine: Engine, church: Church
) -> None:
    # La regla se creó el 14-mar a las 14:00 UTC, DESPUÉS de la hora de aviso (12:00): ese aviso ya no corresponde.
    church.event(starts_at=at("2026-03-15", 15), rule_created=at("2026-03-14", 14))
    assert run(worker_engine, church, at("2026-03-14", 15)) == 0
    assert run(worker_engine, church, at("2026-03-15", 15)) == 0


def test_no_reminder_for_an_occurrence_that_already_started(
    worker_engine: Engine, church: Church
) -> None:
    church.event(starts_at=at("2026-03-15", 15), offsets=(0,))  # aviso a las 07:00 del propio día
    assert (
        run(worker_engine, church, at("2026-03-15", 16)) == 0
    )  # 11:00 Bogotá: el culto de las 10:00 ya empezó
    assert run(worker_engine, church, at("2026-03-15", 13)) == 2  # 08:00 Bogotá: aún falta


def test_each_offset_fires_on_its_own_day(worker_engine: Engine, church: Church) -> None:
    church.event(starts_at=at("2026-03-15", 15), offsets=(7, 1, 0))
    assert run(worker_engine, church, at("2026-03-07", 12)) == 0
    assert run(worker_engine, church, at("2026-03-08", 12)) == 2  # 7 días antes
    assert run(worker_engine, church, at("2026-03-14", 12)) == 2  # 1 día antes
    assert run(worker_engine, church, at("2026-03-15", 12)) == 2  # el mismo día
    titles = [row[2] for row in church.notifications()]
    assert sum("en 7 días" in t for t in titles) == 2
    assert sum("mañana" in t for t in titles) == 2
    assert sum("hoy" in t for t in titles) == 2


def test_catching_up_after_downtime_still_notifies_once(
    worker_engine: Engine, church: Church
) -> None:
    church.event(starts_at=at("2026-03-15", 15))
    # El worker estuvo caído toda la mañana del aviso: al volver, el evento sigue en el futuro → se avisa, una vez.
    assert run(worker_engine, church, at("2026-03-14", 22)) == 2
    assert run(worker_engine, church, at("2026-03-14", 23)) == 0


def test_cancelled_events_and_cancelled_occurrences_are_not_announced(
    worker_engine: Engine, church: Church
) -> None:
    church.event(starts_at=at("2026-03-15", 15), status="cancelled")
    completed = church.event(starts_at=at("2026-03-15", 15), status="completed")
    series = church.event(starts_at=at("2026-03-08", 15), recurrence="FREQ=WEEKLY;INTERVAL=1")
    church.seed.execute(
        "INSERT INTO event_exceptions (organization_id, event_id, original_start, created_by) VALUES (:o, :e, :s, :u)",
        o=church.org.id, e=series, s=at("2026-03-15", 15), u=church.owner.id,
    )  # fmt: skip
    assert completed
    assert run(worker_engine, church, at("2026-03-14", 12)) == 0
    assert run(worker_engine, church, at("2026-03-21", 12)) == 2  # la siguiente semana sí


def test_a_weekly_series_notifies_each_occurrence_separately(
    worker_engine: Engine, church: Church
) -> None:
    church.event(starts_at=at("2026-03-01", 15), recurrence="FREQ=WEEKLY;INTERVAL=1")  # domingos
    totals = [
        run(worker_engine, church, at(day, 12))
        for day in ("2026-03-07", "2026-03-14", "2026-03-21")
    ]
    assert totals == [2, 2, 2]
    assert len(church.notifications()) == 6
    assert run(worker_engine, church, at("2026-03-21", 13)) == 0


def test_all_day_events_use_the_local_date(worker_engine: Engine, church: Church) -> None:
    # Medianoche en Bogotá del 15-mar = 05:00 UTC.
    church.event(starts_at=at("2026-03-15", 5), all_day=True, offsets=(0,))
    assert run(worker_engine, church, at("2026-03-15", 12)) == 2
    church.event(starts_at=at("2026-03-16", 5), all_day=True, offsets=(0,), title="Otro")
    assert run(worker_engine, church, at("2026-03-16", 12)) == 2


def test_revoked_members_and_missing_responsible_are_skipped(
    worker_engine: Engine, church: Church
) -> None:
    church.member("ex", "secretary", status="revoked")
    church.event(starts_at=at("2026-03-15", 15))
    run(worker_engine, church, at("2026-03-14", 12))
    assert church.members["ex"] not in church.recipients()


def test_notices_carry_the_event_link_and_local_time(worker_engine: Engine, church: Church) -> None:
    event_id = church.event(starts_at=at("2026-03-15", 15))
    run(worker_engine, church, at("2026-03-14", 12))
    row = church.notifications("event_reminder")[0]
    assert row[2] == "Recordatorio mañana: Culto de jóvenes"
    assert row[3] == "15 de marzo, 10:00"
    assert row[4] == event_id


# ---------------------------------------------------------------------------------------------- fechas especiales
def test_special_date_reminders_go_only_to_people_with_the_pastoral_permission(
    worker_engine: Engine, church: Church
) -> None:
    special_id = church.special_date(month=3, day=15)
    church.member("treasurer", "treasurer")
    assert (
        run(worker_engine, church, at("2026-03-14", 12)) == 4
    )  # administrador, 2 secretarias y pastor
    assert church.recipients("special_date_reminder") == {
        church.members["admin"],
        church.members["secretary"],
        church.members["secretary2"],
        church.members["pastor"],
    }
    row = church.notifications("special_date_reminder")[0]
    assert row[2] == "Fecha especial mañana"
    assert row[3] is None  # contenido mínimo: sin nombres ni años (ADR-0018)
    assert row[4] == special_id
    assert "Fecha reservada" not in " ".join(str(c) for r in church.notifications() for c in r[2:4])


def test_special_date_reminders_are_idempotent_and_yearly(
    worker_engine: Engine, church: Church
) -> None:
    church.special_date(month=3, day=15)
    assert [run(worker_engine, church, at("2026-03-14", 12)) for _ in range(3)] == [4, 0, 0]
    assert run(worker_engine, church, at("2027-03-14", 12)) == 4  # el año siguiente vuelve a avisar


def test_feb_29_reminder_fires_on_the_28th_in_a_non_leap_year(
    worker_engine: Engine, church: Church
) -> None:
    church.special_date(month=2, day=29, offsets=(0,), year=2000)
    assert run(worker_engine, church, at("2027-02-28", 12)) == 4
    assert run(worker_engine, church, at("2027-03-01", 12)) == 0


def test_archived_special_dates_are_silent(worker_engine: Engine, church: Church) -> None:
    special_id = church.special_date(month=3, day=15)
    church.seed.execute("UPDATE special_dates SET archived_at = now() WHERE id = :i", i=special_id)
    assert run(worker_engine, church, at("2026-03-14", 12)) == 0


# ---------------------------------------------------------------------------------------------- tareas
def test_task_due_alerts_follow_the_church_offsets_and_are_idempotent(
    worker_engine: Engine, church: Church
) -> None:
    church.task(due_at=at("2026-03-15", 22), assignee="deacon")  # 17:00 Bogotá
    assert run(worker_engine, church, at("2026-03-07", 12)) == 0
    assert run(worker_engine, church, at("2026-03-08", 12)) == 1  # 7 días antes
    assert run(worker_engine, church, at("2026-03-08", 13)) == 0
    assert run(worker_engine, church, at("2026-03-14", 12)) == 1  # 1 día antes
    assert run(worker_engine, church, at("2026-03-15", 12)) == 1  # el mismo día, antes de las 17:00
    assert church.recipients("task_due") == {church.members["deacon"]}
    assert len(church.notifications("task_due")) == 3


def test_task_alerts_skip_closed_overdue_unassigned_and_not_yet_created(
    worker_engine: Engine, church: Church
) -> None:
    church.task(due_at=at("2026-03-15", 22), assignee="deacon", status="completed")
    church.task(due_at=at("2026-03-15", 22), assignee=None)
    church.task(due_at=at("2026-03-10", 22), assignee="deacon")  # ya vencida el 14-mar
    church.task(
        due_at=at("2026-03-15", 22), assignee="deacon", created=at("2026-03-14", 14)
    )  # creada tras el aviso de 1 día
    assert run(worker_engine, church, at("2026-03-14", 13)) == 0
    assert (
        run(worker_engine, church, at("2026-03-15", 12)) == 1
    )  # solo la última, y solo el aviso «mismo día»


def test_the_church_can_configure_its_alert_offsets(worker_engine: Engine, church: Church) -> None:
    church.seed.execute(
        "UPDATE organizations SET due_alert_offsets = '{3}' WHERE id = :o", o=church.org.id
    )
    church.task(due_at=at("2026-03-15", 22), assignee="deacon")
    assert run(worker_engine, church, at("2026-03-08", 12)) == 0
    assert run(worker_engine, church, at("2026-03-12", 12)) == 1


# ---------------------------------------------------------------------------------------------- aislamiento y zona horaria
def test_each_church_only_notifies_its_own_members(worker_engine: Engine, seed: Seeder) -> None:
    a, b = Church(seed), Church(seed)
    for c in (a, b):
        c.member("secretary", "secretary")
        c.event(starts_at=at("2026-03-15", 15))
    results = generate_reminders_at(worker_engine, at("2026-03-14", 12))
    assert results[a.org.id].event_reminders == 1 and results[b.org.id].event_reminders == 1
    assert a.recipients() == {a.members["secretary"]}
    assert b.recipients() == {b.members["secretary"]}


def test_the_churchs_timezone_and_reminder_time_decide_when_to_fire(
    worker_engine: Engine, church: Church
) -> None:
    church.seed.execute(
        "UPDATE organizations SET timezone = 'America/Lima', reminder_time = '18:30' WHERE id = :o",
        o=church.org.id,
    )
    church.event(starts_at=at("2026-03-15", 15))
    # Lima también es UTC-5: 18:30 locales del 14-mar = 23:30 UTC.
    assert run(worker_engine, church, at("2026-03-14", 23, 29)) == 0
    assert run(worker_engine, church, at("2026-03-14", 23, 30)) == 2


def test_a_suspended_church_is_skipped(worker_engine: Engine, church: Church) -> None:
    church.event(starts_at=at("2026-03-15", 15))
    church.seed.execute(
        "UPDATE organizations SET status = 'suspended' WHERE id = :o", o=church.org.id
    )
    assert church.org.id not in generate_reminders_at(worker_engine, at("2026-03-14", 12))
