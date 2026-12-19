"""Finanzas: obligaciones, pagos parciales y totales, anulación, saldo derivado, concurrencia y permisos."""

import concurrent.futures
import datetime as dt
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.actors import Actor
from tests.support import Seeder, local_today

pytestmark = pytest.mark.db

OBLIGATIONS = "/api/v1/finance/obligations"


def _day(offset: int) -> str:
    return (local_today() + dt.timedelta(days=offset)).isoformat()


def obligation_body(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "title": "Cuota del equipo de sonido",
        "counterparty": "Sonido Andino",
        "amount_total": "1000000.00",
        "due_date": _day(10),
    }
    base.update(overrides)
    return base


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.treasurer = Actor(client, seed, self.org, "treasurer")
        self.secretary = Actor(client, seed, self.org, "secretary")
        self.viewer = Actor(client, seed, self.org, "viewer")
        self.pastor = Actor(client, seed, self.org, "pastor")
        self.treasurer.activate()

    @staticmethod
    def body(**overrides: Any) -> dict[str, Any]:
        return obligation_body(**overrides)

    def create(self, **overrides: Any) -> dict[str, Any]:
        response = self.treasurer.post(OBLIGATIONS, self.body(**overrides))
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created

    def pay(self, obligation_id: str, amount: str, **overrides: Any) -> Any:
        body = {"amount": amount, "paid_on": _day(0)} | overrides
        return self.treasurer.post(f"{OBLIGATIONS}/{obligation_id}/payments", body)


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


def test_create_returns_decimal_strings_and_derived_fields(c: Ctx) -> None:
    created = c.create()
    assert created["amount_total"] == "1000000.00"
    assert (created["paid"], created["balance"]) == ("0.00", "1000000.00")
    assert (created["status"], created["payment_status"]) == ("active", "pending")
    assert created["payments"] == []


def test_partial_then_full_payment_changes_the_derived_status(c: Ctx) -> None:
    obligation = c.create()
    first = c.pay(obligation["id"], "400000.00")
    assert first.status_code == 201, first.text
    body = first.json()
    assert (body["paid"], body["balance"], body["payment_status"]) == (
        "400000.00",
        "600000.00",
        "partial",
    )
    second = c.pay(obligation["id"], "600000.00").json()
    assert (second["balance"], second["payment_status"]) == ("0.00", "paid")
    assert len(second["payments"]) == 2


def test_a_payment_cannot_exceed_the_balance(c: Ctx) -> None:
    obligation = c.create()
    c.pay(obligation["id"], "900000.00")
    response = c.pay(obligation["id"], "100000.01")
    assert response.status_code == 422
    assert response.json()["code"] == "payment_exceeds_balance"
    detail = c.treasurer.get(f"{OBLIGATIONS}/{obligation['id']}").json()
    assert detail["paid"] == "900000.00"


def test_payment_validation(c: Ctx) -> None:
    obligation = c.create()
    for body, code in (
        ({"amount": "100.00", "paid_on": _day(1)}, "payment_in_future"),
        ({"amount": "0", "paid_on": _day(0)}, None),
        ({"amount": 100, "paid_on": _day(0)}, None),  # número JSON: solo texto
        ({"amount": "-1.00", "paid_on": _day(0)}, None),
        ({"amount": "1.005", "paid_on": _day(0)}, None),
    ):
        response = c.treasurer.post(f"{OBLIGATIONS}/{obligation['id']}/payments", body)
        assert response.status_code == 422, body
        if code:
            assert response.json()["code"] == code


def test_void_restores_the_balance_and_keeps_the_record(c: Ctx) -> None:
    obligation = c.create()
    paid = c.pay(obligation["id"], "1000000.00").json()
    assert paid["payment_status"] == "paid"
    payment_id = paid["payments"][0]["id"]
    voided = c.treasurer.post(
        f"{OBLIGATIONS}/{obligation['id']}/payments/{payment_id}/void", {"reason": "Pago duplicado"}
    )
    assert voided.status_code == 200, voided.text
    body = voided.json()
    assert (body["paid"], body["balance"], body["payment_status"]) == (
        "0.00",
        "1000000.00",
        "pending",
    )
    [payment] = body["payments"]
    assert payment["voided"] is True and payment["void_reason"] == "Pago duplicado"
    assert payment["amount"] == "1000000.00"  # el pago anulado se conserva
    again = c.treasurer.post(
        f"{OBLIGATIONS}/{obligation['id']}/payments/{payment_id}/void", {"reason": "otra vez"}
    )
    assert again.status_code == 409 and again.json()["code"] == "payment_already_voided"


def test_voiding_needs_a_reason(c: Ctx) -> None:
    obligation = c.create()
    payment_id = c.pay(obligation["id"], "10.00").json()["payments"][0]["id"]
    for reason in ("", "   "):
        response = c.treasurer.post(
            f"{OBLIGATIONS}/{obligation['id']}/payments/{payment_id}/void", {"reason": reason}
        )
        assert response.status_code == 422


def test_payment_of_another_obligation_is_not_found(c: Ctx) -> None:
    first, second = c.create(), c.create(title="Otra")
    payment_id = c.pay(first["id"], "10.00").json()["payments"][0]["id"]
    response = c.treasurer.post(
        f"{OBLIGATIONS}/{second['id']}/payments/{payment_id}/void", {"reason": "x"}
    )
    assert response.status_code == 404


def test_overdue_is_derived_from_the_due_date(c: Ctx) -> None:
    obligation = c.create(due_date=_day(-3))
    assert obligation["payment_status"] == "overdue"
    partly = c.pay(obligation["id"], "1.00").json()
    assert partly["payment_status"] == "overdue"
    settled = c.pay(obligation["id"], "999999.00").json()
    assert settled["payment_status"] == "paid"


def test_cancel_requires_voiding_live_payments_first(c: Ctx) -> None:
    obligation = c.create()
    payment_id = c.pay(obligation["id"], "10.00").json()["payments"][0]["id"]
    blocked = c.treasurer.post(f"{OBLIGATIONS}/{obligation['id']}/cancel")
    assert blocked.status_code == 409 and blocked.json()["code"] == "obligation_has_payments"
    c.treasurer.post(
        f"{OBLIGATIONS}/{obligation['id']}/payments/{payment_id}/void", {"reason": "Error"}
    )
    cancelled = c.treasurer.post(f"{OBLIGATIONS}/{obligation['id']}/cancel").json()
    assert (cancelled["status"], cancelled["payment_status"]) == ("cancelled", "cancelled")
    refused = c.pay(obligation["id"], "10.00")
    assert refused.status_code == 409 and refused.json()["code"] == "payment_target_cancelled"


def test_the_total_cannot_drop_below_what_was_paid(c: Ctx) -> None:
    obligation = c.create()
    c.pay(obligation["id"], "600000.00")
    response = c.treasurer.put(
        OBLIGATIONS + f"/{obligation['id']}", c.body(amount_total="500000.00")
    )
    assert response.status_code == 422 and response.json()["code"] == "amount_below_paid"
    ok = c.treasurer.put(OBLIGATIONS + f"/{obligation['id']}", c.body(amount_total="600000.00"))
    assert ok.status_code == 200 and ok.json()["payment_status"] == "paid"


def test_filters_by_derived_status_project_and_text(c: Ctx) -> None:
    c.secretary.activate()  # el tesorero solo lee proyectos
    project = c.secretary.post("/api/v1/projects", {"name": "Techo"}).json()
    c.treasurer.activate()
    pending = c.create(title="Pendiente", project_id=project["id"])
    partial = c.create(title="Parcial")
    c.pay(partial["id"], "5.00")
    overdue = c.create(title="Atrasada", due_date=_day(-1))
    paid = c.create(title="Saldada", amount_total="10.00")
    c.pay(paid["id"], "10.00")

    def titles(**params: Any) -> list[str]:
        response = c.treasurer.get(OBLIGATIONS, **params)
        assert response.status_code == 200, response.text
        return sorted(i["title"] for i in response.json()["items"])

    assert titles(payment_status="pending") == ["Pendiente"]
    assert titles(payment_status="partial") == ["Parcial"]
    assert titles(payment_status="overdue") == ["Atrasada"]
    assert titles(payment_status="paid") == ["Saldada"]
    assert titles(project_id=project["id"]) == ["Pendiente"]
    assert titles(q="atras") == ["Atrasada"]
    assert pending["project"]["name"] == "Techo" and overdue["project"] is None


def test_summary_is_derived_and_ignores_voided_and_cancelled(c: Ctx) -> None:
    a = c.create(amount_total="1000.00", due_date=_day(3))
    b = c.create(amount_total="500.00", due_date=_day(-2))
    c.pay(a["id"], "400.00")
    cancelled = c.create(amount_total="9999.00")
    c.treasurer.post(f"{OBLIGATIONS}/{cancelled['id']}/cancel")
    summary = c.treasurer.get("/api/v1/finance/summary").json()
    assert summary["open_balance"] == "1100.00"  # 600 + 500
    assert (summary["overdue_balance"], summary["overdue_count"]) == ("500.00", 1)
    assert summary["due_soon_count"] == 1
    assert Decimal(summary["paid_this_month"]) >= Decimal("0.00")
    assert b["payment_status"] == "overdue"


def test_concurrent_payments_cannot_overpay(
    client: TestClient, seed: Seeder, settings: Any
) -> None:
    """Dos pagos simultáneos que juntos exceden el saldo: se serializan (FOR UPDATE) y solo uno entra."""
    c = Ctx(client, seed)
    obligation = c.create(amount_total="100.00")
    headers = dict(c.treasurer.h)
    cookies = dict(client.cookies)

    def attempt(_: int) -> int:
        # Sin «with»: no repite el arranque de la aplicación; comparte su pool de conexiones.
        other = TestClient(client.app, cookies=cookies)
        response = other.post(
            f"{OBLIGATIONS}/{obligation['id']}/payments",
            json={"amount": "100.00", "paid_on": _day(0)},
            headers=headers,
        )
        return response.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        statuses = sorted(pool.map(attempt, range(4)))
    assert statuses == [201, 422, 422, 422]
    detail = c.treasurer.get(f"{OBLIGATIONS}/{obligation['id']}").json()
    assert (detail["paid"], detail["balance"], len(detail["payments"])) == (
        "100.00",
        "0.00",
        1,
    )


@pytest.mark.parametrize(
    ("role", "can_read", "can_write"),
    [
        ("treasurer", True, True),
        ("church_admin", True, True),
        ("secretary", True, True),
        ("pastor", True, False),
        ("viewer", False, False),
        ("deacon", False, False),
    ],
)
def test_permissions_by_role(
    client: TestClient, seed: Seeder, role: str, can_read: bool, can_write: bool
) -> None:
    org = seed.org()
    owner = Actor(client, seed, org, "treasurer")
    obligation = owner.post(OBLIGATIONS, obligation_body()).json()
    actor = Actor(client, seed, org, role)
    assert actor.get(OBLIGATIONS).status_code == (200 if can_read else 403)
    assert actor.get(f"{OBLIGATIONS}/{obligation['id']}").status_code == (200 if can_read else 403)
    created = actor.post(OBLIGATIONS, obligation_body())
    assert created.status_code == (201 if can_write else 403)
    paid = actor.post(
        f"{OBLIGATIONS}/{obligation['id']}/payments", {"amount": "1.00", "paid_on": _day(0)}
    )
    assert paid.status_code == (201 if can_write else 403)
