"""Saldos derivados de los pagos no anulados: una sola fuente para obligaciones y facturas (ADR-0011).

Nunca se guarda un saldo: ``saldo = total - suma de pagos no anulados``. Estas funciones construyen las expresiones SQL (para
filtrar y ordenar en la base) y las consultas agrupadas (para mostrar), de modo que ambos módulos calculen igual.
"""

import datetime as dt
import uuid
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Numeric, and_, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.expression import ScalarSelect

from app.models import BillOccurrence, Obligation, Payment

ZERO = Decimal("0.00")


def paid_of_obligation() -> ScalarSelect[Decimal]:
    return (
        select(func.coalesce(func.sum(Payment.amount), 0).cast(Numeric(14, 2)))
        .where(
            Payment.organization_id == Obligation.organization_id,
            Payment.obligation_id == Obligation.id,
            Payment.voided_at.is_(None),
        )
        .correlate(Obligation)
        .scalar_subquery()
    )


def paid_of_occurrence() -> ScalarSelect[Decimal]:
    return (
        select(func.coalesce(func.sum(Payment.amount), 0).cast(Numeric(14, 2)))
        .where(
            Payment.organization_id == BillOccurrence.organization_id,
            Payment.bill_occurrence_id == BillOccurrence.id,
            Payment.voided_at.is_(None),
        )
        .correlate(BillOccurrence)
        .scalar_subquery()
    )


def is_settled(total: Any, paid: Any) -> ColumnElement[bool]:
    """Pagado por completo. Con total nulo («valor por confirmar») nunca lo está."""
    return and_(total.is_not(None), paid >= total)


def unpaid_active(
    *,
    total: Any,
    lifecycle: Any,
    paid: Any,
) -> ColumnElement[bool]:
    return and_(lifecycle == "active", ~is_settled(total, paid))


def status_clause(
    status: str,
    *,
    total: Any,
    due: Any,
    lifecycle: Any,
    paid: Any,
    today: dt.date,
) -> ColumnElement[bool]:
    """Condición SQL del estado de pago derivado (misma regla que ``derive_payment_status``)."""
    if status == "cancelled":
        return and_(lifecycle == "cancelled")
    active = and_(lifecycle == "active")
    if status == "paid":
        return and_(active, is_settled(total, paid))
    open_ = unpaid_active(total=total, lifecycle=lifecycle, paid=paid)
    if status == "overdue":
        return and_(open_, due < today)
    if status == "partial":
        return and_(open_, due >= today, paid > 0)
    return and_(open_, due >= today, paid == 0)  # pending


def any_status_clause(
    statuses: Iterable[str],
    *,
    total: Any,
    due: Any,
    lifecycle: Any,
    paid: Any,
    today: dt.date,
) -> ColumnElement[bool]:
    return or_(
        *(
            status_clause(s, total=total, due=due, lifecycle=lifecycle, paid=paid, today=today)
            for s in statuses
        )
    )


class BalanceRepository:
    """Sumas de pagos no anulados para una lista de obligaciones o de facturas."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def _sums(
        self, column: InstrumentedAttribute[uuid.UUID | None], ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, Decimal]:
        if not ids:
            return {}
        stmt = (
            select(column, func.sum(Payment.amount))
            .where(column.in_(ids), Payment.voided_at.is_(None))
            .group_by(column)
        )
        return {key: total for key, total in self._s.execute(stmt).all() if key is not None}

    def paid_by_obligation(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
        return self._sums(Payment.obligation_id, ids)

    def paid_by_occurrence(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
        return self._sums(Payment.bill_occurrence_id, ids)
