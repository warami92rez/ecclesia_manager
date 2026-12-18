"""Registro y anulación de pagos: **una sola implementación** para obligaciones y facturas (ADR-0011).

El llamador debe haber bloqueado la fila padre (``SELECT … FOR UPDATE``) en la misma transacción: así dos pagos
simultáneos se serializan y la validación del saldo se hace sobre datos que nadie más puede cambiar.
"""

import datetime as dt
import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.context import AuthContext
from app.models import Payment
from app.repositories.balances import BalanceRepository
from app.repositories.organizations import OrganizationRepository
from app.schemas.finance import PaymentBody, PaymentOut
from app.services.audit import AuditService
from app.services.common import conflict, invalid


def local_today(session: Session, organization_id: uuid.UUID, now: dt.datetime) -> dt.date:
    """Fecha de hoy en la zona horaria de la iglesia."""
    zone = OrganizationRepository(session).timezone_of(organization_id)
    return now.astimezone(ZoneInfo(zone or "UTC")).date()


def payment_out(payment: Payment, registered_by: str | None) -> PaymentOut:
    return PaymentOut(
        id=payment.id,
        amount=payment.amount,
        paid_on=payment.paid_on,
        reference=payment.reference,
        notes=payment.notes,
        voided=payment.voided_at is not None,
        voided_at=payment.voided_at,
        void_reason=payment.void_reason,
        registered_by=registered_by,
        created_at=payment.created_at,
    )


class PaymentLedger:
    def __init__(self, session: Session) -> None:
        self._s = session
        self._balances = BalanceRepository(session)
        self._audit = AuditService(session)

    def _paid(self, *, obligation_id: uuid.UUID | None, bill_id: uuid.UUID | None) -> Decimal:
        if obligation_id is not None:
            return self._balances.paid_by_obligation({obligation_id}).get(obligation_id, Decimal(0))
        if bill_id is None:  # los dos nulos es un error de programación, no de uso
            raise ValueError("Falta el destino del pago.")
        return self._balances.paid_by_occurrence({bill_id}).get(bill_id, Decimal(0))

    def register(
        self,
        ctx: AuthContext,
        *,
        organization_id: uuid.UUID,
        obligation_id: uuid.UUID | None,
        bill_id: uuid.UUID | None,
        total: Decimal | None,
        active: bool,
        body: PaymentBody,
        today: dt.date,
    ) -> Payment:
        if not active:
            conflict(
                "payment_target_cancelled",
                "No se puede registrar el pago",
                "El registro está cancelado.",
            )
        if total is None:
            invalid(
                "amount_unknown",
                "Falta el valor facturado",
                "Registre primero el valor de la factura («valor por confirmar»).",
            )
        if body.paid_on > today:
            invalid("payment_in_future", "Fecha de pago no válida", "El pago no puede ser futuro.")
        paid = self._paid(obligation_id=obligation_id, bill_id=bill_id)
        remaining = total - paid
        if body.amount > remaining:
            # D-09: no se admiten sobrepagos; un exceso suele ser un error de digitación.
            invalid(
                "payment_exceeds_balance",
                "El pago supera el saldo",
                f"El saldo pendiente es {remaining:.2f}.",
            )
        payment = Payment(
            organization_id=organization_id,
            obligation_id=obligation_id,
            bill_occurrence_id=bill_id,
            amount=body.amount,
            paid_on=body.paid_on,
            reference=body.reference,
            notes=body.notes,
            created_by=ctx.user_id,
        )
        self._s.add(payment)
        self._s.flush()
        self._audit.record(
            organization_id=organization_id,
            actor_user_id=ctx.user_id,
            action="payment.registered",
            entity_type="payment",
            entity_id=payment.id,
            metadata={
                "amount": f"{body.amount:.2f}",
                "paid_on": body.paid_on.isoformat(),
                "target": "obligation" if obligation_id else "bill",
                "target_id": str(obligation_id or bill_id),
            },
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
        return payment

    def void(
        self,
        ctx: AuthContext,
        payment: Payment,
        reason: str,
        *,
        now: dt.datetime,
    ) -> Payment:
        if payment.voided_at is not None:
            conflict("payment_already_voided", "El pago ya está anulado")
        payment.voided_at = now
        payment.voided_by = ctx.user_id
        payment.void_reason = reason
        self._s.flush()
        self._audit.record(
            organization_id=payment.organization_id,
            actor_user_id=ctx.user_id,
            action="payment.voided",
            entity_type="payment",
            entity_id=payment.id,
            metadata={
                "amount": f"{payment.amount:.2f}",
                "target": "obligation" if payment.obligation_id else "bill",
                "target_id": str(payment.obligation_id or payment.bill_occurrence_id),
            },
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
        return payment
