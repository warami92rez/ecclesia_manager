"""Secretaría: facturas recurrentes y puntuales, generación idempotente por periodo y pagos (S-01 a S-05)."""

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.core.billing import (
    ZERO,
    BillingError,
    balance,
    derive_payment_status,
    monthly_periods,
    monthly_rule,
    parse_monthly_rule,
    period_label,
)
from app.core.clock import utcnow
from app.core.context import AuthContext
from app.models import BillOccurrence, RecurringBill
from app.repositories.balances import BalanceRepository
from app.repositories.bills import BillFilters, BillRepository
from app.repositories.lookups import LookupRepository
from app.schemas.finance import PaymentBody, PaymentVoidBody
from app.schemas.lookups import CategoryRef
from app.schemas.secretaria import (
    BillBody,
    BillDetail,
    BillOut,
    BillPage,
    BillUpdateBody,
    RecurringBillBody,
    RecurringBillOut,
    SeriesStatus,
)
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, invalid, not_found, require_org
from app.services.payments import PaymentLedger, local_today, payment_out

MAX_PAGE_SIZE = 100


class BillService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._repo = BillRepository(session)
        self._lookups = LookupRepository(session)
        self._balances = BalanceRepository(session)
        self._ledger = PaymentLedger(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ series recurrentes
    def create_series(
        self, ctx: AuthContext, body: RecurringBillBody, *, horizon_days: int
    ) -> RecurringBillOut:
        organization_id = require_org(ctx)
        self._check_category(body.category_id)
        series = self._repo.add_series(
            RecurringBill(
                organization_id=organization_id,
                created_by=ctx.user_id,
                status="active",
                **self._series_fields(body),
            )
        )
        self._record(ctx, "bill_series.created", "recurring_bill", series.id, organization_id)
        today = local_today(self._s, organization_id, self._now())
        self.generate(organization_id, today, horizon_days, only=series.id)
        return self._series_out(series)

    def update_series(
        self,
        ctx: AuthContext,
        series_id: uuid.UUID,
        body: RecurringBillBody,
        *,
        horizon_days: int,
    ) -> RecurringBillOut:
        series = self._load_series(series_id)
        self._check_category(body.category_id)
        for name, value in self._series_fields(body).items():
            setattr(series, name, value)
        self._s.flush()
        self._record(
            ctx, "bill_series.updated", "recurring_bill", series.id, series.organization_id
        )
        # Lo ya generado no cambia (cada factura es un registro propio); se completan los periodos nuevos.
        today = local_today(self._s, series.organization_id, self._now())
        self.generate(series.organization_id, today, horizon_days, only=series.id)
        return self._series_out(series)

    def set_series_status(
        self,
        ctx: AuthContext,
        series_id: uuid.UUID,
        status: SeriesStatus,
        *,
        horizon_days: int,
    ) -> RecurringBillOut:
        series = self._load_series(series_id)
        if series.status != status:
            previous = series.status
            series.status = status
            self._s.flush()
            self._record(
                ctx,
                "bill_series.status_changed",
                "recurring_bill",
                series.id,
                series.organization_id,
                {"from": previous, "to": status},
            )
            if status == "active":
                today = local_today(self._s, series.organization_id, self._now())
                self.generate(series.organization_id, today, horizon_days, only=series.id)
        return self._series_out(series)

    def list_series(self) -> list[RecurringBillOut]:
        return [self._series_out(s) for s in self._repo.list_series()]

    # ------------------------------------------------------------------ generación idempotente (worker y altas)
    def generate(
        self,
        organization_id: uuid.UUID,
        today: dt.date,
        horizon_days: int,
        *,
        only: uuid.UUID | None = None,
    ) -> int:
        """Crea las facturas de periodos que faltan, hasta ``horizon_days`` hacia adelante. Idempotente.

        Un periodo es un mes calendario completo; vence el día fijado de ese mes (el último, si el mes es más corto).
        No se generan periodos que ya terminaron. El valor queda por confirmar: lo registra Secretaría al llegar
        la factura.
        """
        created = 0
        for series in self._repo.active_series():
            if only is not None and series.id != only:
                continue
            made = 0
            for period in monthly_periods(
                day=parse_monthly_rule(series.recurrence_rule),
                series_start=series.start_date,
                series_end=series.end_date,
                window_start=today,
                window_end=today + dt.timedelta(days=horizon_days),
            ):
                title = f"{series.title} — {period_label(period)}"
                made += self._repo.insert_period_once(
                    organization_id=organization_id, series=series, period=period, title=title
                )
            if made:
                self._audit.record(
                    organization_id=organization_id,
                    actor_user_id=None,
                    action="bill.generated",
                    entity_type="recurring_bill",
                    entity_id=series.id,
                    metadata={"created": str(made)},
                )
            created += made
        return created

    # ------------------------------------------------------------------ facturas
    def create_bill(self, ctx: AuthContext, body: BillBody) -> BillDetail:
        organization_id = require_org(ctx)
        self._check_category(body.category_id)
        start = body.period_start or body.due_date.replace(day=1)
        end = body.period_end or body.due_date
        if end < start:
            invalid(
                "invalid_period", "Periodo no válido", "El fin no puede ser anterior al inicio."
            )
        bill = self._repo.add(
            BillOccurrence(
                organization_id=organization_id,
                created_by=ctx.user_id,
                title=body.title,
                provider=body.provider,
                category_id=body.category_id,
                invoice_number=body.invoice_number,
                period_start=start,
                period_end=end,
                due_date=body.due_date,
                amount=body.amount,
                notes=body.notes,
            )
        )
        self._record(ctx, "bill.created", "bill", bill.id, organization_id, self._money_meta(bill))
        return self._detail(ctx, bill)

    def update_bill(self, ctx: AuthContext, bill_id: uuid.UUID, body: BillUpdateBody) -> BillDetail:
        bill = self._load(bill_id, lock=True)
        if bill.status == "cancelled":
            conflict("bill_cancelled", "La factura está cancelada")
        self._check_category(body.category_id, current=bill.category_id)
        paid = self._balances.paid_by_occurrence({bill.id}).get(bill.id, ZERO)
        if body.amount is None and paid > 0:
            invalid(
                "amount_required",
                "La factura tiene pagos",
                "No puede quitarle el valor mientras tenga pagos registrados.",
            )
        if body.amount is not None and body.amount < paid:
            invalid(
                "amount_below_paid",
                "El valor no puede ser menor a lo ya pagado",
                f"Lo pagado hasta ahora es {paid:.2f}. Anule primero el pago si fue un error.",
            )
        changes: dict[str, str] = {}
        if body.amount != bill.amount:
            changes["amount"] = (
                f"{bill.amount if bill.amount is not None else 'null'}->{body.amount}"
            )
        if body.due_date != bill.due_date:
            changes["due_date"] = f"{bill.due_date.isoformat()}->{body.due_date.isoformat()}"
        bill.title = body.title
        bill.provider = body.provider
        bill.category_id = body.category_id
        bill.invoice_number = body.invoice_number
        bill.due_date = body.due_date
        bill.amount = body.amount
        bill.notes = body.notes
        self._s.flush()
        self._record(ctx, "bill.updated", "bill", bill.id, bill.organization_id, changes)
        return self._detail(ctx, bill)

    def cancel_bill(self, ctx: AuthContext, bill_id: uuid.UUID) -> BillDetail:
        bill = self._load(bill_id, lock=True)
        if bill.status == "cancelled":
            return self._detail(ctx, bill)
        if self._repo.has_live_payments(bill_id=bill.id):
            conflict(
                "bill_has_payments",
                "La factura tiene pagos",
                "Anule primero sus pagos para poder cancelarla.",
            )
        bill.status = "cancelled"
        self._s.flush()
        self._record(ctx, "bill.cancelled", "bill", bill.id, bill.organization_id)
        return self._detail(ctx, bill)

    def register_payment(
        self, ctx: AuthContext, bill_id: uuid.UUID, body: PaymentBody
    ) -> BillDetail:
        bill = self._load(bill_id, lock=True)  # serializa pagos simultáneos
        self._ledger.register(
            ctx,
            organization_id=bill.organization_id,
            obligation_id=None,
            bill_id=bill.id,
            total=bill.amount,
            active=bill.status == "active",
            body=body,
            today=local_today(self._s, bill.organization_id, self._now()),
        )
        return self._detail(ctx, bill)

    def void_payment(
        self, ctx: AuthContext, bill_id: uuid.UUID, payment_id: uuid.UUID, body: PaymentVoidBody
    ) -> BillDetail:
        bill = self._load(bill_id, lock=True)
        payment = self._repo.get_payment(payment_id)
        if payment is None or payment.bill_occurrence_id != bill.id:
            not_found("payment_not_found", "Pago no encontrado")
        self._ledger.void(ctx, payment, body.reason, now=self._now())
        return self._detail(ctx, bill)

    # ------------------------------------------------------------------ lectura
    def get(self, ctx: AuthContext, bill_id: uuid.UUID) -> BillDetail:
        return self._detail(ctx, self._load(bill_id))

    def listing(
        self, ctx: AuthContext, filters: BillFilters, *, page: int, page_size: int
    ) -> BillPage:
        page, page_size = max(page, 1), min(max(page_size, 1), MAX_PAGE_SIZE)
        today = local_today(self._s, require_org(ctx), self._now())
        rows, total = self._repo.page(filters, today, page=page, page_size=page_size)
        return BillPage(items=self._outs(rows, today), total=total, page=page, page_size=page_size)

    def due_for_dashboard(
        self, ctx: AuthContext, window_days: int, limit: int
    ) -> tuple[list[BillOut], int, int]:
        """Facturas sin pagar por completo que vencen dentro de ``window_days`` (o ya vencidas)."""
        today = local_today(self._s, require_org(ctx), self._now())
        horizon = today + dt.timedelta(days=window_days)
        rows = [
            b
            for b, paid in self._repo.open_rows()
            if (b.amount is None or paid < b.amount) and b.due_date <= horizon
        ]
        rows.sort(key=lambda b: (b.due_date, str(b.id)))
        overdue = sum(1 for b in rows if b.due_date < today)
        return self._outs(rows[:limit], today), len(rows), overdue

    # ------------------------------------------------------------------ internos
    def _load_series(self, series_id: uuid.UUID) -> RecurringBill:
        series = self._repo.get_series(series_id)
        if series is None:
            not_found("bill_series_not_found", "Factura recurrente no encontrada")
        return series

    def _load(self, bill_id: uuid.UUID, *, lock: bool = False) -> BillOccurrence:
        bill = self._repo.get(bill_id, lock=lock)
        if bill is None:
            not_found("bill_not_found", "Factura no encontrada")
        return bill

    def _check_category(self, category_id: uuid.UUID, *, current: uuid.UUID | None = None) -> None:
        category = self._lookups.category(category_id)
        # Una categoría archivada se tolera si la factura ya la tenía (no obliga a re-categorizar).
        archived_ok = current is not None and category_id == current
        if (
            category is None
            or category.scope != "bill"
            or (category.archived_at is not None and not archived_ok)
        ):
            invalid(
                "invalid_category", "Categoría no válida", "Elija una categoría de facturas activa."
            )

    @staticmethod
    def _series_fields(body: RecurringBillBody) -> dict[str, object]:
        try:
            rule = monthly_rule(body.day_of_month)
        except BillingError as exc:  # el esquema ya lo limita; defensa en profundidad
            invalid("invalid_recurrence", "Recurrencia no válida", str(exc))
        return {
            "title": body.title,
            "provider": body.provider,
            "category_id": body.category_id,
            "recurrence_rule": rule,
            "start_date": body.start_date,
            "end_date": body.end_date,
            "expected_amount": body.expected_amount,
            "notes": body.notes,
        }

    def _category_ref(self, category_id: uuid.UUID) -> CategoryRef:
        category = self._lookups.category_map({category_id})[category_id]
        return CategoryRef(id=category.id, name=category.name, color=category.color)

    def _series_out(self, series: RecurringBill) -> RecurringBillOut:
        return RecurringBillOut(
            id=series.id,
            title=series.title,
            provider=series.provider,
            category=self._category_ref(series.category_id),
            day_of_month=parse_monthly_rule(series.recurrence_rule),
            start_date=series.start_date,
            end_date=series.end_date,
            expected_amount=series.expected_amount,
            status=series.status,
            notes=series.notes,
            created_at=series.created_at,
            updated_at=series.updated_at,
        )

    def _outs(self, rows: list[BillOccurrence], today: dt.date) -> list[BillOut]:
        paid_by = self._balances.paid_by_occurrence({b.id for b in rows})
        categories = self._lookups.category_map({b.category_id for b in rows})
        series = self._repo.series_map({b.recurring_bill_id for b in rows if b.recurring_bill_id})
        outs: list[BillOut] = []
        for b in rows:
            paid = paid_by.get(b.id, ZERO)
            category = categories[b.category_id]
            parent = series.get(b.recurring_bill_id) if b.recurring_bill_id else None
            outs.append(
                BillOut(
                    id=b.id,
                    recurring_bill_id=b.recurring_bill_id,
                    title=b.title,
                    provider=b.provider,
                    category=CategoryRef(id=category.id, name=category.name, color=category.color),
                    invoice_number=b.invoice_number,
                    period_start=b.period_start,
                    period_end=b.period_end,
                    due_date=b.due_date,
                    amount=b.amount,
                    amount_pending=b.amount is None,
                    expected_amount=parent.expected_amount if parent else None,
                    paid=paid,
                    balance=balance(b.amount, paid),
                    status=b.status,
                    payment_status=derive_payment_status(
                        total=b.amount,
                        paid=paid,
                        due_date=b.due_date,
                        today=today,
                        active=b.status == "active",
                    ),
                    notes=b.notes,
                    created_at=b.created_at,
                    updated_at=b.updated_at,
                )
            )
        return outs

    def _detail(self, ctx: AuthContext, bill: BillOccurrence) -> BillDetail:
        today = local_today(self._s, require_org(ctx), self._now())
        base = self._outs([bill], today)[0]
        payments = [payment_out(p, name) for p, name in self._repo.payments_of_bill(bill.id)]
        return BillDetail(**base.model_dump(), payments=payments)

    @staticmethod
    def _money_meta(bill: BillOccurrence) -> dict[str, str]:
        meta = {"due_date": bill.due_date.isoformat()}
        if bill.amount is not None:
            meta["amount"] = f"{bill.amount:.2f}"
        return meta

    def _record(
        self,
        ctx: AuthContext,
        action: str,
        entity_type: str,
        entity_id: uuid.UUID,
        organization_id: uuid.UUID,
        extra: dict[str, str] | None = None,
    ) -> None:
        self._audit.record(
            organization_id=organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
