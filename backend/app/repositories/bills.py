"""Facturas recurrentes y puntuales de Secretaría (aisladas por RLS)."""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.billing import BillPeriod
from app.models import BillOccurrence, Payment, RecurringBill, User
from app.repositories.balances import any_status_clause, paid_of_occurrence
from app.repositories.finance import like_pattern


@dataclass(frozen=True)
class BillFilters:
    payment_statuses: tuple[str, ...] = ()
    category_id: uuid.UUID | None = None
    recurring_bill_id: uuid.UUID | None = None
    query: str | None = None
    due_from: dt.date | None = None
    due_to: dt.date | None = None


class BillRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ series recurrentes
    def get_series(self, series_id: uuid.UUID) -> RecurringBill | None:
        return self._s.scalar(select(RecurringBill).where(RecurringBill.id == series_id))

    def add_series(self, series: RecurringBill) -> RecurringBill:
        self._s.add(series)
        self._s.flush()
        return series

    def list_series(self) -> list[RecurringBill]:
        stmt = select(RecurringBill).order_by(
            (RecurringBill.status == "active").desc(), RecurringBill.title, RecurringBill.id
        )
        return list(self._s.scalars(stmt))

    def active_series(self) -> list[RecurringBill]:
        return list(self._s.scalars(select(RecurringBill).where(RecurringBill.status == "active")))

    def series_map(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, RecurringBill]:
        if not ids:
            return {}
        return {
            s.id: s for s in self._s.scalars(select(RecurringBill).where(RecurringBill.id.in_(ids)))
        }

    # ------------------------------------------------------------------ facturas
    def get(self, bill_id: uuid.UUID, *, lock: bool = False) -> BillOccurrence | None:
        """``lock=True`` toma ``SELECT … FOR UPDATE``: serializa los pagos concurrentes sobre la misma factura."""
        stmt = select(BillOccurrence).where(BillOccurrence.id == bill_id)
        if lock:
            stmt = stmt.with_for_update()
        return self._s.scalar(stmt)

    def add(self, bill: BillOccurrence) -> BillOccurrence:
        self._s.add(bill)
        self._s.flush()
        return bill

    def insert_period_once(
        self, *, organization_id: uuid.UUID, series: RecurringBill, period: BillPeriod, title: str
    ) -> bool:
        """Crea la factura del periodo salvo que ya exista (idempotente: índice único parcial). True si se creó."""
        stmt = (
            insert(BillOccurrence)
            .values(
                organization_id=organization_id,
                recurring_bill_id=series.id,
                title=title,
                provider=series.provider,
                category_id=series.category_id,
                period_start=period.period_start,
                period_end=period.period_end,
                due_date=period.due_date,
                amount=None,
                currency=series.currency,
                created_by=None,
            )
            .on_conflict_do_nothing(
                index_elements=["organization_id", "recurring_bill_id", "period_start"],
                index_where=BillOccurrence.recurring_bill_id.is_not(None),
            )
            .returning(BillOccurrence.id)
        )
        return self._s.execute(stmt).first() is not None

    def page(
        self, filters: BillFilters, today: dt.date, *, page: int, page_size: int
    ) -> tuple[list[BillOccurrence], int]:
        paid = paid_of_occurrence()
        conditions: list[ColumnElement[bool]] = []
        if filters.payment_statuses:
            conditions.append(
                any_status_clause(
                    filters.payment_statuses,
                    total=BillOccurrence.amount,
                    due=BillOccurrence.due_date,
                    lifecycle=BillOccurrence.status,
                    paid=paid,
                    today=today,
                )
            )
        if filters.category_id is not None:
            conditions.append(BillOccurrence.category_id == filters.category_id)
        if filters.recurring_bill_id is not None:
            conditions.append(BillOccurrence.recurring_bill_id == filters.recurring_bill_id)
        if filters.due_from is not None:
            conditions.append(BillOccurrence.due_date >= filters.due_from)
        if filters.due_to is not None:
            conditions.append(BillOccurrence.due_date <= filters.due_to)
        if filters.query:
            pattern = like_pattern(filters.query)
            conditions.append(
                BillOccurrence.title.ilike(pattern, escape="\\")
                | BillOccurrence.provider.ilike(pattern, escape="\\")
                | BillOccurrence.invoice_number.ilike(pattern, escape="\\")
            )
        total = (
            self._s.scalar(select(func.count()).select_from(BillOccurrence).where(*conditions)) or 0
        )
        stmt = (
            select(BillOccurrence)
            .where(*conditions)
            .order_by(
                (BillOccurrence.status == "active").desc(),
                BillOccurrence.due_date.asc(),
                BillOccurrence.created_at.desc(),
                BillOccurrence.id,
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def open_rows(self) -> list[tuple[BillOccurrence, Decimal]]:
        """Facturas activas con lo pagado (insumo del panel de inicio y de los avisos)."""
        paid = paid_of_occurrence()
        stmt = select(BillOccurrence, paid).where(BillOccurrence.status == "active")
        return [(b, p) for b, p in self._s.execute(stmt).all()]

    # ------------------------------------------------------------------ pagos
    def payments_of_bill(self, bill_id: uuid.UUID) -> list[tuple[Payment, str | None]]:
        stmt = (
            select(Payment, User.full_name)
            .outerjoin(User, User.id == Payment.created_by)
            .where(Payment.bill_occurrence_id == bill_id)
            .order_by(Payment.paid_on.desc(), Payment.created_at.desc(), Payment.id)
        )
        return [(p, n) for p, n in self._s.execute(stmt).all()]

    def get_payment(self, payment_id: uuid.UUID) -> Payment | None:
        return self._s.scalar(select(Payment).where(Payment.id == payment_id))

    def has_live_payments(self, *, bill_id: uuid.UUID) -> bool:
        stmt = select(Payment.id).where(
            Payment.bill_occurrence_id == bill_id, Payment.voided_at.is_(None)
        )
        return self._s.scalar(stmt.limit(1)) is not None
