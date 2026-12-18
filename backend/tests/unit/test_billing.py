"""Reglas puras de facturación: periodos mensuales, estado de pago derivado y dinero como texto."""

import datetime as dt
from decimal import Decimal

import pytest
from app.core.billing import (
    BillingError,
    balance,
    derive_payment_status,
    monthly_periods,
    monthly_rule,
    parse_monthly_rule,
)
from app.schemas.finance import PaymentBody
from pydantic import ValidationError

D = dt.date


def test_rule_roundtrip_and_rejection() -> None:
    assert parse_monthly_rule(monthly_rule(5)) == 5
    for bad in ("FREQ=WEEKLY;BYMONTHDAY=5", "FREQ=MONTHLY;BYMONTHDAY=0", "FREQ=MONTHLY;BYMONTHDAY=32",
                "FREQ=MONTHLY", "FREQ=MONTHLY;BYMONTHDAY=5;COUNT=3", ""):  # fmt: skip
        with pytest.raises(BillingError):
            parse_monthly_rule(bad)
    with pytest.raises(BillingError):
        monthly_rule(0)


def test_periods_are_calendar_months_due_on_the_fixed_day() -> None:
    periods = monthly_periods(
        day=5,
        series_start=D(2027, 1, 1),
        series_end=None,
        window_start=D(2027, 3, 10),
        window_end=D(2027, 5, 31),
    )
    assert [(p.period_start, p.period_end, p.due_date) for p in periods] == [
        (D(2027, 3, 1), D(2027, 3, 31), D(2027, 3, 5)),  # el periodo en curso aún cuenta
        (D(2027, 4, 1), D(2027, 4, 30), D(2027, 4, 5)),
        (D(2027, 5, 1), D(2027, 5, 31), D(2027, 5, 5)),
    ]


def test_day_31_falls_on_the_last_day_of_shorter_months() -> None:
    periods = monthly_periods(
        day=31,
        series_start=D(2028, 1, 1),
        series_end=None,
        window_start=D(2028, 1, 1),
        window_end=D(2028, 4, 30),
    )
    assert [p.due_date for p in periods] == [
        D(2028, 1, 31),
        D(2028, 2, 29),  # 2028 es bisiesto
        D(2028, 3, 31),
        D(2028, 4, 30),
    ]


def test_series_bounds_are_respected() -> None:
    periods = monthly_periods(
        day=15,
        series_start=D(2027, 2, 20),
        series_end=D(2027, 4, 14),
        window_start=D(2027, 1, 1),
        window_end=D(2027, 12, 31),
    )
    # febrero vence el 15 (antes del inicio de la serie): no cuenta; abril vence el 15 (después del fin): tampoco.
    assert [p.due_date for p in periods] == [D(2027, 3, 15)]


def test_generation_is_bounded() -> None:
    periods = monthly_periods(
        day=1,
        series_start=D(2000, 1, 1),
        series_end=None,
        window_start=D(2000, 1, 1),
        window_end=D(2100, 1, 1),
    )
    assert len(periods) == 60


@pytest.mark.parametrize(
    ("total", "paid", "due", "active", "expected"),
    [
        ("100.00", "0.00", D(2027, 1, 10), True, "pending"),
        ("100.00", "30.00", D(2027, 1, 10), True, "partial"),
        ("100.00", "100.00", D(2027, 1, 10), True, "paid"),
        ("100.00", "100.00", D(2026, 1, 10), True, "paid"),  # pagada gana a vencida
        ("100.00", "30.00", D(2026, 1, 10), True, "overdue"),
        ("100.00", "0.00", D(2026, 1, 10), True, "overdue"),
        ("100.00", "0.00", D(2027, 1, 10), False, "cancelled"),
        (None, "0.00", D(2027, 1, 10), True, "pending"),  # valor por confirmar
        (None, "0.00", D(2026, 1, 10), True, "overdue"),
    ],
)
def test_payment_status_is_derived(
    total: str | None, paid: str, due: dt.date, active: bool, expected: str
) -> None:
    status = derive_payment_status(
        total=Decimal(total) if total else None,
        paid=Decimal(paid),
        due_date=due,
        today=D(2026, 12, 18) if due.year == 2026 else D(2027, 1, 1),
        active=active,
    )
    assert status == expected


def test_balance_is_derived_and_unknown_total_has_no_balance() -> None:
    assert balance(Decimal("100.00"), Decimal("30.00")) == Decimal("70.00")
    assert balance(Decimal("100.00"), Decimal("100.00")) == Decimal("0.00")
    assert balance(None, Decimal("0.00")) is None


@pytest.mark.parametrize("amount", [100, 12.5, 1e3, True, None, ["1"]])
def test_money_must_be_sent_as_text(amount: object) -> None:
    with pytest.raises(ValidationError):
        PaymentBody.model_validate({"amount": amount, "paid_on": "2026-12-01"})


@pytest.mark.parametrize("amount", ["0", "-5.00", "1.234", "abc", "NaN", "Infinity", "", "1e3x"])
def test_invalid_money_text_is_rejected(amount: str) -> None:
    with pytest.raises(ValidationError):
        PaymentBody.model_validate({"amount": amount, "paid_on": "2026-12-01"})


def test_money_is_serialized_as_two_decimal_text() -> None:
    body = PaymentBody.model_validate({"amount": "1250000", "paid_on": "2026-12-01"})
    assert body.model_dump(mode="json")["amount"] == "1250000.00"
