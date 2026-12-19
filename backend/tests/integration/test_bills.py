"""Secretaría: facturas recurrentes, generación idempotente, «valor por confirmar», pagos y alertas de vencimiento."""

import datetime as dt
from typing import Any

import pytest
from app.core.config import Settings
from app.workers.jobs import generate_bills_at, generate_reminders_at
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from tests.actors import Actor
from tests.dbtools import TestDatabase
from tests.support import Seeder, local_today

pytestmark = pytest.mark.db

SERIES = "/api/v1/secretaria/recurring-bills"
BILLS = "/api/v1/secretaria/bills"


def _day(offset: int) -> str:
    return (local_today() + dt.timedelta(days=offset)).isoformat()


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.category = seed.category(self.org, "bill", "Agua")
        self.secretary = Actor(client, seed, self.org, "secretary")

    def series_body(self, **overrides: Any) -> dict[str, Any]:
        base: dict[str, Any] = {
            "title": "Acueducto",
            "provider": "Empresa de Acueducto",
            "category_id": str(self.category),
            "day_of_month": 10,
            "start_date": local_today().replace(day=1).isoformat(),
            "expected_amount": "85000.00",
        }
        base.update(overrides)
        return base

    def bill_body(self, **overrides: Any) -> dict[str, Any]:
        base: dict[str, Any] = {
            "title": "Reparación del portón",
            "category_id": str(self.category),
            "due_date": _day(12),
        }
        base.update(overrides)
        return base

    def bills(self, **params: Any) -> list[dict[str, Any]]:
        response = self.secretary.get(BILLS, page_size=100, **params)
        assert response.status_code == 200, response.text
        items: list[dict[str, Any]] = response.json()["items"]
        return items


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


def test_creating_a_series_generates_the_upcoming_periods_without_values(c: Ctx) -> None:
    response = c.secretary.post(SERIES, c.series_body())
    assert response.status_code == 201, response.text
    series = response.json()
    assert (series["day_of_month"], series["status"]) == (10, "active")
    bills = c.bills(recurring_bill_id=series["id"])
    assert 2 <= len(bills) <= 4  # periodo en curso + horizonte de 60 días
    for bill in bills:
        assert bill["amount"] is None and bill["amount_pending"] is True
        assert (
            bill["expected_amount"] == "85000.00"
        )  # sugerencia de la serie; no es el valor facturado
        assert bill["balance"] is None
        assert bill["period_start"].endswith("-01")
        assert bill["title"].startswith("Acueducto — ")


def test_generation_is_idempotent_and_skips_paused_series(
    c: Ctx, database: TestDatabase, settings: Settings
) -> None:
    series = c.secretary.post(SERIES, c.series_body()).json()
    before = len(c.bills())
    engine = create_engine(database.worker_url)
    now = dt.datetime.now(dt.UTC)
    for _ in range(3):
        result = generate_bills_at(engine, now, horizon_days=60, only=c.org.id)
        assert result == {c.org.id: 0}
    assert len(c.bills()) == before
    # Un horizonte mayor completa los periodos que faltan, una sola vez.
    first = generate_bills_at(engine, now, horizon_days=200, only=c.org.id)[c.org.id]
    again = generate_bills_at(engine, now, horizon_days=200, only=c.org.id)[c.org.id]
    assert first > 0 and again == 0
    after = len(c.bills())
    c.secretary.post(f"{SERIES}/{series['id']}/status", {"status": "paused"})
    assert generate_bills_at(engine, now, horizon_days=400, only=c.org.id)[c.org.id] == 0
    assert len(c.bills()) == after
    c.secretary.post(f"{SERIES}/{series['id']}/status", {"status": "active"})
    assert len(c.bills()) >= after  # al reanudar se completan los periodos que faltan
    engine.dispose()
    del settings


def test_series_end_date_stops_generation(c: Ctx) -> None:
    end = local_today() + dt.timedelta(days=1)
    series = c.secretary.post(SERIES, c.series_body(end_date=end.isoformat())).json()
    assert all(b["due_date"] <= end.isoformat() for b in c.bills(recurring_bill_id=series["id"]))


def test_validation_of_series_and_categories(c: Ctx) -> None:
    other_org = c.seed.org()
    foreign = c.seed.category(other_org, "bill")
    wrong_scope = c.seed.category(c.org, "task")
    for overrides, status, code in (
        ({"day_of_month": 0}, 422, None),
        ({"day_of_month": 32}, 422, None),
        ({"title": " "}, 422, None),
        ({"end_date": "2000-01-01"}, 422, None),
        ({"expected_amount": 85000}, 422, None),
        ({"category_id": str(foreign)}, 422, "invalid_category"),
        ({"category_id": str(wrong_scope)}, 422, "invalid_category"),
    ):
        response = c.secretary.post(SERIES, c.series_body(**overrides))
        assert response.status_code == status, overrides
        if code:
            assert response.json()["code"] == code


def test_a_bill_without_value_cannot_be_paid_until_the_value_is_recorded(c: Ctx) -> None:
    c.secretary.post(SERIES, c.series_body())
    bill = c.bills()[0]
    blocked = c.secretary.post(
        f"{BILLS}/{bill['id']}/payments", {"amount": "10.00", "paid_on": _day(0)}
    )
    assert blocked.status_code == 422 and blocked.json()["code"] == "amount_unknown"
    update = {
        "title": bill["title"],
        "category_id": bill["category"]["id"],
        "due_date": bill["due_date"],
        "invoice_number": "FAC-2027-01",
        "amount": "92000.00",
    }
    updated = c.secretary.put(f"{BILLS}/{bill['id']}", update)
    assert updated.status_code == 200, updated.text
    assert updated.json()["amount_pending"] is False
    assert updated.json()["balance"] == "92000.00"
    paid = c.secretary.post(
        f"{BILLS}/{bill['id']}/payments", {"amount": "92000.00", "paid_on": _day(0)}
    )
    assert paid.status_code == 201 and paid.json()["payment_status"] == "paid"
    # Con pagos, el valor ya no puede quitarse ni bajar de lo pagado.
    for amount, code in ((None, "amount_required"), ("1000.00", "amount_below_paid")):
        response = c.secretary.put(f"{BILLS}/{bill['id']}", update | {"amount": amount})
        assert response.status_code == 422 and response.json()["code"] == code


def test_one_off_bills_payments_void_and_cancel(c: Ctx) -> None:
    created = c.secretary.post(BILLS, c.bill_body(amount="300000.00", invoice_number="A-1"))
    assert created.status_code == 201, created.text
    bill = created.json()
    assert bill["recurring_bill_id"] is None and bill["payment_status"] == "pending"
    assert bill["period_start"] == dt.date.fromisoformat(_day(12)).replace(day=1).isoformat()
    paid = c.secretary.post(
        f"{BILLS}/{bill['id']}/payments", {"amount": "100000.00", "paid_on": _day(0)}
    ).json()
    assert (paid["paid"], paid["balance"], paid["payment_status"]) == (
        "100000.00",
        "200000.00",
        "partial",
    )
    over = c.secretary.post(
        f"{BILLS}/{bill['id']}/payments", {"amount": "200000.01", "paid_on": _day(0)}
    )
    assert over.status_code == 422 and over.json()["code"] == "payment_exceeds_balance"
    blocked = c.secretary.post(f"{BILLS}/{bill['id']}/cancel")
    assert blocked.status_code == 409 and blocked.json()["code"] == "bill_has_payments"
    payment_id = paid["payments"][0]["id"]
    voided = c.secretary.post(
        f"{BILLS}/{bill['id']}/payments/{payment_id}/void", {"reason": "Se pagó dos veces"}
    ).json()
    assert (voided["paid"], voided["payment_status"]) == ("0.00", "pending")
    cancelled = c.secretary.post(f"{BILLS}/{bill['id']}/cancel").json()
    assert cancelled["payment_status"] == "cancelled"
    assert c.bills(payment_status="cancelled")[0]["id"] == bill["id"]


def test_overdue_bills_and_filters(c: Ctx) -> None:
    c.secretary.post(BILLS, c.bill_body(title="Vencida", due_date=_day(-5), amount="10.00"))
    c.secretary.post(BILLS, c.bill_body(title="Futura", due_date=_day(20)))
    assert [b["title"] for b in c.bills(payment_status="overdue")] == ["Vencida"]
    assert [b["title"] for b in c.bills(q="futu")] == ["Futura"]
    assert [b["title"] for b in c.bills(due_from=_day(10))] == ["Futura"]


def test_the_bill_category_lookup_is_scoped(c: Ctx) -> None:
    other = c.seed.org()
    c.seed.category(other, "bill", "Ajena")
    names = [x["name"] for x in c.secretary.get("/api/v1/categories", scope="bill").json()]
    assert names == ["Agua"]


def test_due_alerts_are_created_once_for_people_who_manage_the_module(
    c: Ctx, database: TestDatabase
) -> None:
    treasurer = Actor(c.client, c.seed, c.org, "treasurer")
    pastor = Actor(c.client, c.seed, c.org, "pastor")
    c.secretary.activate()
    c.seed.execute(
        "UPDATE organizations SET reminder_time = '00:00', due_alert_offsets = '{1,0}' WHERE id = :o",
        o=c.org.id,
    )
    bill = c.secretary.post(BILLS, c.bill_body(title="Luz", due_date=_day(1))).json()
    c.seed.execute(
        "INSERT INTO obligations (organization_id, title, amount_total, due_date, created_by) "
        "VALUES (:o, 'Cuota', 100, :d, :u)",
        o=c.org.id,
        d=local_today() + dt.timedelta(days=1),
        u=c.secretary.user.id,
    )
    # El aviso no se dispara antes de la creación del registro: se retrocede su fecha de alta.
    c.seed.execute(
        "UPDATE bill_occurrences SET created_at = now() - interval '10 days'; "
        "UPDATE obligations SET created_at = now() - interval '10 days'"
    )
    engine = create_engine(database.worker_url)
    now = dt.datetime.now(dt.UTC)
    first = generate_reminders_at(engine, now, only=c.org.id)[c.org.id]
    again = generate_reminders_at(engine, now, only=c.org.id)[c.org.id]
    engine.dispose()
    assert first.bill_due_alerts >= 1 and first.obligation_due_alerts >= 1
    assert again.total == 0  # idempotente

    managers = ("obligation_due", "bill_due")  # tesorería y Secretaría gestionan ambos módulos
    treasurer.activate()
    assert {n["type"] for n in treasurer.get("/api/v1/notifications").json()["items"]} == set(
        managers
    )
    c.secretary.activate()
    assert {n["type"] for n in c.secretary.get("/api/v1/notifications").json()["items"]} == set(
        managers
    )
    pastor.activate()  # solo consulta: no recibe avisos de gestión
    assert pastor.get("/api/v1/notifications").json()["items"] == []
    assert bill["amount_pending"] is True
