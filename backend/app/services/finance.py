"""Finanzas: obligaciones y pagos (N-01 a N-04). Informativo: no es contabilidad (ADR-0011)."""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.billing import ZERO, balance, derive_payment_status
from app.core.clock import utcnow
from app.core.context import AuthContext
from app.models import Obligation
from app.repositories.balances import BalanceRepository
from app.repositories.finance import FinanceRepository, ObligationFilters
from app.repositories.projects import ProjectRepository
from app.schemas.finance import (
    FinanceSummary,
    ObligationBody,
    ObligationDetail,
    ObligationOut,
    ObligationPage,
    PaymentBody,
    PaymentVoidBody,
)
from app.schemas.projects import ProjectRef
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, invalid, not_found, require_org
from app.services.payments import PaymentLedger, local_today, payment_out

MAX_PAGE_SIZE = 100
DUE_SOON_DAYS = 7


class FinanceService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._repo = FinanceRepository(session)
        self._projects = ProjectRepository(session)
        self._balances = BalanceRepository(session)
        self._ledger = PaymentLedger(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ escritura
    def create(self, ctx: AuthContext, body: ObligationBody) -> ObligationDetail:
        organization_id = require_org(ctx)
        self._check_project(body.project_id)
        obligation = self._repo.add(
            Obligation(
                organization_id=organization_id, created_by=ctx.user_id, **self._fields(body)
            )
        )
        self._record(
            ctx,
            "obligation.created",
            obligation,
            {
                "amount_total": f"{obligation.amount_total:.2f}",
                "due_date": body.due_date.isoformat(),
            },
        )
        return self._detail(ctx, obligation)

    def update(
        self, ctx: AuthContext, obligation_id: uuid.UUID, body: ObligationBody
    ) -> ObligationDetail:
        obligation = self._load(obligation_id, lock=True)
        if obligation.status == "cancelled":
            conflict("obligation_cancelled", "La obligación está cancelada")
        if body.project_id != obligation.project_id:
            self._check_project(body.project_id)
        paid = self._balances.paid_by_obligation({obligation.id}).get(obligation.id, ZERO)
        if body.amount_total < paid:
            invalid(
                "amount_below_paid",
                "El total no puede ser menor a lo ya pagado",
                f"Lo pagado hasta ahora es {paid:.2f}. Anule primero el pago si fue un error.",
            )
        changes: dict[str, str] = {}
        if body.amount_total != obligation.amount_total:
            changes["amount_total"] = f"{obligation.amount_total:.2f}->{body.amount_total:.2f}"
        if body.due_date != obligation.due_date:
            changes["due_date"] = f"{obligation.due_date.isoformat()}->{body.due_date.isoformat()}"
        for name, value in self._fields(body).items():
            setattr(obligation, name, value)
        self._s.flush()
        self._record(ctx, "obligation.updated", obligation, changes)
        return self._detail(ctx, obligation)

    def cancel(self, ctx: AuthContext, obligation_id: uuid.UUID) -> ObligationDetail:
        obligation = self._load(obligation_id, lock=True)
        if obligation.status == "cancelled":
            return self._detail(ctx, obligation)
        if self._repo.has_live_payments(obligation_id=obligation.id):
            conflict(
                "obligation_has_payments",
                "La obligación tiene pagos",
                "Anule primero sus pagos para poder cancelarla.",
            )
        obligation.status = "cancelled"
        self._s.flush()
        self._record(ctx, "obligation.cancelled", obligation)
        return self._detail(ctx, obligation)

    def register_payment(
        self, ctx: AuthContext, obligation_id: uuid.UUID, body: PaymentBody
    ) -> ObligationDetail:
        obligation = self._load(obligation_id, lock=True)  # serializa pagos simultáneos
        self._ledger.register(
            ctx,
            organization_id=obligation.organization_id,
            obligation_id=obligation.id,
            bill_id=None,
            total=obligation.amount_total,
            active=obligation.status == "active",
            body=body,
            today=local_today(self._s, obligation.organization_id, self._now()),
        )
        return self._detail(ctx, obligation)

    def void_payment(
        self,
        ctx: AuthContext,
        obligation_id: uuid.UUID,
        payment_id: uuid.UUID,
        body: PaymentVoidBody,
    ) -> ObligationDetail:
        obligation = self._load(obligation_id, lock=True)
        payment = self._repo.get_payment(payment_id)
        if payment is None or payment.obligation_id != obligation.id:
            not_found("payment_not_found", "Pago no encontrado")
        self._ledger.void(ctx, payment, body.reason, now=self._now())
        return self._detail(ctx, obligation)

    # ------------------------------------------------------------------ lectura
    def get(self, ctx: AuthContext, obligation_id: uuid.UUID) -> ObligationDetail:
        return self._detail(ctx, self._load(obligation_id))

    def listing(
        self, ctx: AuthContext, filters: ObligationFilters, *, page: int, page_size: int
    ) -> ObligationPage:
        page, page_size = max(page, 1), min(max(page_size, 1), MAX_PAGE_SIZE)
        today = local_today(self._s, require_org(ctx), self._now())
        rows, total = self._repo.page(filters, today, page=page, page_size=page_size)
        return ObligationPage(
            items=self._outs(rows, today), total=total, page=page, page_size=page_size
        )

    def summary(self, ctx: AuthContext) -> FinanceSummary:
        today = local_today(self._s, require_org(ctx), self._now())
        open_balance = overdue_balance = ZERO
        overdue_count = due_soon = 0
        soon_limit = today + dt.timedelta(days=DUE_SOON_DAYS)
        for obligation, paid in self._repo.open_rows():
            pending = obligation.amount_total - paid
            if pending <= 0:
                continue
            open_balance += pending
            if obligation.due_date < today:
                overdue_balance += pending
                overdue_count += 1
            elif obligation.due_date <= soon_limit:
                due_soon += 1
        return FinanceSummary(
            open_balance=open_balance,
            overdue_balance=overdue_balance,
            overdue_count=overdue_count,
            due_soon_count=due_soon,
            paid_this_month=self._repo.paid_in_period(today.replace(day=1), today),
        )

    def due_for_dashboard(
        self, ctx: AuthContext, window_days: int, limit: int
    ) -> tuple[list[ObligationOut], int, int]:
        """Obligaciones sin pagar por completo que vencen dentro de ``window_days`` (o ya vencidas)."""
        today = local_today(self._s, require_org(ctx), self._now())
        horizon = today + dt.timedelta(days=window_days)
        rows = [
            (o, paid)
            for o, paid in self._repo.open_rows()
            if paid < o.amount_total and o.due_date <= horizon
        ]
        rows.sort(key=lambda r: (r[0].due_date, str(r[0].id)))
        overdue = sum(1 for o, _ in rows if o.due_date < today)
        shown = self._outs([o for o, _ in rows[:limit]], today)
        return shown, len(rows), overdue

    # ------------------------------------------------------------------ internos
    def _load(self, obligation_id: uuid.UUID, *, lock: bool = False) -> Obligation:
        obligation = self._repo.get(obligation_id, lock=lock)
        if obligation is None:
            not_found("obligation_not_found", "Obligación no encontrada")
        return obligation

    def _check_project(self, project_id: uuid.UUID | None) -> None:
        if project_id is None:
            return
        project = self._projects.get(project_id)
        if project is None or project.archived_at is not None:
            invalid("invalid_project", "Proyecto no válido", "Elija un proyecto activo.")

    @staticmethod
    def _fields(body: ObligationBody) -> dict[str, object]:
        return {
            "title": body.title,
            "counterparty": body.counterparty,
            "reference": body.reference,
            "amount_total": body.amount_total,
            "due_date": body.due_date,
            "project_id": body.project_id,
            "notes": body.notes,
        }

    def _outs(self, rows: list[Obligation], today: dt.date) -> list[ObligationOut]:
        paid_by = self._balances.paid_by_obligation({o.id for o in rows})
        projects = self._projects.refs({o.project_id for o in rows if o.project_id})
        outs: list[ObligationOut] = []
        for o in rows:
            paid = paid_by.get(o.id, ZERO)
            project = projects.get(o.project_id) if o.project_id else None
            outs.append(
                ObligationOut(
                    id=o.id,
                    title=o.title,
                    counterparty=o.counterparty,
                    reference=o.reference,
                    amount_total=o.amount_total,
                    paid=paid,
                    balance=balance(o.amount_total, paid) or Decimal(0),
                    due_date=o.due_date,
                    status=o.status,
                    payment_status=derive_payment_status(
                        total=o.amount_total,
                        paid=paid,
                        due_date=o.due_date,
                        today=today,
                        active=o.status == "active",
                    ),
                    project=ProjectRef(id=project.id, name=project.name) if project else None,
                    notes=o.notes,
                    created_at=o.created_at,
                    updated_at=o.updated_at,
                )
            )
        return outs

    def _detail(self, ctx: AuthContext, obligation: Obligation) -> ObligationDetail:
        today = local_today(self._s, require_org(ctx), self._now())
        base = self._outs([obligation], today)[0]
        payments = [
            payment_out(p, name) for p, name in self._repo.payments_of_obligation(obligation.id)
        ]
        return ObligationDetail(**base.model_dump(), payments=payments)

    def _record(
        self,
        ctx: AuthContext,
        action: str,
        obligation: Obligation,
        extra: dict[str, str] | None = None,
    ) -> None:
        self._audit.record(
            organization_id=obligation.organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type="obligation",
            entity_id=obligation.id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
