"""Obligaciones y pagos (aislados por RLS)."""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import Obligation, Payment, User
from app.repositories.balances import any_status_clause, paid_of_obligation


@dataclass(frozen=True)
class ObligationFilters:
    payment_statuses: tuple[str, ...] = ()
    project_id: uuid.UUID | None = None
    query: str | None = None
    due_from: dt.date | None = None
    due_to: dt.date | None = None


def like_pattern(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


class FinanceRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ obligaciones
    def get(self, obligation_id: uuid.UUID, *, lock: bool = False) -> Obligation | None:
        """``lock=True`` toma ``SELECT … FOR UPDATE``: serializa los pagos concurrentes sobre la misma obligación."""
        stmt = select(Obligation).where(Obligation.id == obligation_id)
        if lock:
            stmt = stmt.with_for_update()
        return self._s.scalar(stmt)

    def add(self, obligation: Obligation) -> Obligation:
        self._s.add(obligation)
        self._s.flush()
        return obligation

    def page(
        self, filters: ObligationFilters, today: dt.date, *, page: int, page_size: int
    ) -> tuple[list[Obligation], int]:
        paid = paid_of_obligation()
        conditions: list[ColumnElement[bool]] = []
        if filters.payment_statuses:
            conditions.append(
                any_status_clause(
                    filters.payment_statuses,
                    total=Obligation.amount_total,
                    due=Obligation.due_date,
                    lifecycle=Obligation.status,
                    paid=paid,
                    today=today,
                )
            )
        if filters.project_id is not None:
            conditions.append(Obligation.project_id == filters.project_id)
        if filters.due_from is not None:
            conditions.append(Obligation.due_date >= filters.due_from)
        if filters.due_to is not None:
            conditions.append(Obligation.due_date <= filters.due_to)
        if filters.query:
            pattern = like_pattern(filters.query)
            conditions.append(
                Obligation.title.ilike(pattern, escape="\\")
                | Obligation.counterparty.ilike(pattern, escape="\\")
                | Obligation.reference.ilike(pattern, escape="\\")
            )
        total = self._s.scalar(select(func.count()).select_from(Obligation).where(*conditions)) or 0
        stmt = (
            select(Obligation)
            .where(*conditions)
            .order_by(
                (Obligation.status == "active").desc(),
                Obligation.due_date.asc(),
                Obligation.created_at.desc(),
                Obligation.id,
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def open_rows(self) -> list[tuple[Obligation, Decimal]]:
        """Obligaciones activas con lo pagado (insumo del resumen, del panel de inicio y de los avisos)."""
        paid = paid_of_obligation()
        stmt = select(Obligation, paid).where(Obligation.status == "active")
        return [(o, p) for o, p in self._s.execute(stmt).all()]

    # ------------------------------------------------------------------ pagos
    def add_payment(self, payment: Payment) -> Payment:
        self._s.add(payment)
        self._s.flush()
        return payment

    def get_payment(self, payment_id: uuid.UUID) -> Payment | None:
        return self._s.scalar(select(Payment).where(Payment.id == payment_id))

    def payments_of_obligation(self, obligation_id: uuid.UUID) -> list[tuple[Payment, str | None]]:
        stmt = (
            select(Payment, User.full_name)
            .outerjoin(User, User.id == Payment.created_by)
            .where(Payment.obligation_id == obligation_id)
            .order_by(Payment.paid_on.desc(), Payment.created_at.desc(), Payment.id)
        )
        return [(p, n) for p, n in self._s.execute(stmt).all()]

    def has_live_payments(self, *, obligation_id: uuid.UUID) -> bool:
        stmt = select(Payment.id).where(
            Payment.obligation_id == obligation_id, Payment.voided_at.is_(None)
        )
        return self._s.scalar(stmt.limit(1)) is not None

    def paid_in_period(self, first: dt.date, last: dt.date) -> Decimal:
        stmt = select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.obligation_id.is_not(None),
            Payment.voided_at.is_(None),
            Payment.paid_on >= first,
            Payment.paid_on <= last,
        )
        return Decimal(self._s.scalar(stmt) or 0)
