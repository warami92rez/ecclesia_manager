"""Reglas puras de facturación: periodos de series mensuales y estado de pago derivado (ADR-0011).

Sin base de datos ni reloj propios. El estado de pago **no se guarda**: se deriva del total, lo pagado y la fecha de
vencimiento; el mismo cálculo sirve para obligaciones y para facturas de Secretaría.
"""

import datetime as dt
import re
from calendar import monthrange
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

PaymentStatus = Literal["pending", "partial", "paid", "overdue", "cancelled"]

_RULE = re.compile(r"^FREQ=MONTHLY;BYMONTHDAY=(\d{1,2})$")
MAX_PERIODS = 60  # tope duro al expandir una serie (defensa contra rangos degenerados)
ZERO = Decimal("0.00")
MONTHS_ES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def period_label(period: "BillPeriod") -> str:
    """«junio 2027»: nombre del periodo (mes calendario) para titular las facturas generadas."""
    return f"{MONTHS_ES[period.period_start.month - 1]} {period.period_start.year}"


class BillingError(ValueError):
    """La regla de una factura recurrente no es válida."""


def monthly_rule(day: int) -> str:
    if not 1 <= day <= 31:
        raise BillingError("El día del mes debe estar entre 1 y 31.")
    return f"FREQ=MONTHLY;BYMONTHDAY={day}"


def parse_monthly_rule(text: str) -> int:
    """Día del mes de una regla ``FREQ=MONTHLY;BYMONTHDAY=N``. Rechaza cualquier otra forma."""
    match = _RULE.match(text)
    if match is None or not 1 <= int(match.group(1)) <= 31:
        raise BillingError("Regla de recurrencia no soportada (solo mensual, día fijo del mes).")
    return int(match.group(1))


@dataclass(frozen=True)
class BillPeriod:
    period_start: dt.date
    period_end: dt.date
    due_date: dt.date


def _period(year: int, month: int, day: int) -> BillPeriod:
    last = monthrange(year, month)[1]
    # Un día 31 en un mes de 30 días (o 29/30 en febrero) vence el último día del mes.
    return BillPeriod(
        period_start=dt.date(year, month, 1),
        period_end=dt.date(year, month, last),
        due_date=dt.date(year, month, min(day, last)),
    )


def monthly_periods(
    *,
    day: int,
    series_start: dt.date,
    series_end: dt.date | None,
    window_start: dt.date,
    window_end: dt.date,
) -> list[BillPeriod]:
    """Periodos (mes calendario) de la serie cuyo periodo no termina antes de ``window_start`` y cuyo vencimiento
    cae hasta ``window_end``, dentro de la vigencia de la serie. Un periodo es un mes calendario completo."""
    periods: list[BillPeriod] = []
    year, month = series_start.year, series_start.month
    for _ in range(MAX_PERIODS * 20):
        period = _period(year, month, day)
        if period.due_date > window_end or (
            series_end is not None and period.due_date > series_end
        ):
            break
        if period.period_end >= window_start and period.due_date >= series_start:
            periods.append(period)
            if len(periods) >= MAX_PERIODS:
                break
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return periods


def derive_payment_status(
    *, total: Decimal | None, paid: Decimal, due_date: dt.date, today: dt.date, active: bool
) -> PaymentStatus:
    """Estado de pago derivado. ``total`` nulo («valor por confirmar») nunca está pagado: queda pendiente o vencido."""
    if not active:
        return "cancelled"
    if total is not None and paid >= total:
        return "paid"
    if due_date < today:
        return "overdue"
    return "partial" if paid > ZERO else "pending"


def balance(total: Decimal | None, paid: Decimal) -> Decimal | None:
    """Saldo = total - pagos no anulados; ``None`` mientras el total no se conoce."""
    return None if total is None else max(total - paid, ZERO)
