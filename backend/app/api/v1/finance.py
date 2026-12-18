"""Finanzas: obligaciones y pagos (informativo: no es contabilidad)."""

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.repositories.finance import ObligationFilters
from app.schemas.common import Problem
from app.schemas.finance import (
    FinanceSummary,
    ObligationBody,
    ObligationDetail,
    ObligationPage,
    PaymentBody,
    PaymentStatus,
    PaymentVoidBody,
)
from app.services.finance import FinanceService

router = APIRouter(prefix="/finance", tags=["finance"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
Reader = Annotated[AuthContext, Depends(require_permission(Permission.FINANCE_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.FINANCE_WRITE))]


@router.get(
    "/summary",
    response_model=FinanceSummary,
    responses=_ERRORS,
    summary="Cifras informativas de las obligaciones activas",
)
def finance_summary(ctx: Reader, session: Db) -> FinanceSummary:
    return FinanceService(session).summary(ctx)


@router.get(
    "/obligations",
    response_model=ObligationPage,
    responses=_ERRORS,
    summary="Lista paginada de obligaciones con su saldo derivado",
)
def list_obligations(
    ctx: Reader,
    session: Db,
    payment_status: Annotated[list[PaymentStatus] | None, Query()] = None,
    project_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    due_from: Annotated[dt.date | None, Query()] = None,
    due_to: Annotated[dt.date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ObligationPage:
    filters = ObligationFilters(
        payment_statuses=tuple(payment_status or ()),
        project_id=project_id,
        query=(q or "").strip() or None,
        due_from=due_from,
        due_to=due_to,
    )
    return FinanceService(session).listing(ctx, filters, page=page, page_size=page_size)


@router.post(
    "/obligations",
    response_model=ObligationDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar una obligación (compromiso de pago)",
)
def create_obligation(ctx: Writer, session: Db, body: ObligationBody) -> ObligationDetail:
    return FinanceService(session).create(ctx, body)


@router.get(
    "/obligations/{obligation_id}",
    response_model=ObligationDetail,
    responses=_ERRORS,
    summary="Detalle de una obligación con sus pagos",
)
def get_obligation(obligation_id: uuid.UUID, ctx: Reader, session: Db) -> ObligationDetail:
    return FinanceService(session).get(ctx, obligation_id)


@router.put(
    "/obligations/{obligation_id}",
    response_model=ObligationDetail,
    responses=_ERRORS,
    summary="Editar una obligación",
)
def update_obligation(
    obligation_id: uuid.UUID, ctx: Writer, session: Db, body: ObligationBody
) -> ObligationDetail:
    return FinanceService(session).update(ctx, obligation_id, body)


@router.post(
    "/obligations/{obligation_id}/cancel",
    response_model=ObligationDetail,
    responses=_ERRORS,
    summary="Cancelar una obligación sin pagos vigentes",
)
def cancel_obligation(obligation_id: uuid.UUID, ctx: Writer, session: Db) -> ObligationDetail:
    return FinanceService(session).cancel(ctx, obligation_id)


@router.post(
    "/obligations/{obligation_id}/payments",
    response_model=ObligationDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar un pago (parcial o total); no admite exceder el saldo",
)
def register_obligation_payment(
    obligation_id: uuid.UUID, ctx: Writer, session: Db, body: PaymentBody
) -> ObligationDetail:
    return FinanceService(session).register_payment(ctx, obligation_id, body)


@router.post(
    "/obligations/{obligation_id}/payments/{payment_id}/void",
    response_model=ObligationDetail,
    responses=_ERRORS,
    summary="Anular un pago con motivo (los pagos no se editan ni se borran)",
)
def void_obligation_payment(
    obligation_id: uuid.UUID,
    payment_id: uuid.UUID,
    ctx: Writer,
    session: Db,
    body: PaymentVoidBody,
) -> ObligationDetail:
    return FinanceService(session).void_payment(ctx, obligation_id, payment_id, body)
