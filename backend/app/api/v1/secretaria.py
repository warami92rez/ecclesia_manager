"""Secretaría: facturas recurrentes (servicios) y puntuales, con sus pagos."""

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_settings_dep, require_permission
from app.core.config import Settings
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.repositories.bills import BillFilters
from app.schemas.common import Problem
from app.schemas.finance import PaymentBody, PaymentStatus, PaymentVoidBody
from app.schemas.secretaria import (
    BillBody,
    BillDetail,
    BillPage,
    BillUpdateBody,
    RecurringBillBody,
    RecurringBillOut,
    RecurringBillStatusBody,
)
from app.services.bills import BillService

router = APIRouter(prefix="/secretaria", tags=["secretaria"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
Reader = Annotated[AuthContext, Depends(require_permission(Permission.SECRETARIA_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.SECRETARIA_WRITE))]
Config = Annotated[Settings, Depends(get_settings_dep)]


@router.get(
    "/recurring-bills",
    response_model=list[RecurringBillOut],
    responses=_ERRORS,
    summary="Facturas recurrentes (servicios con vencimiento mensual)",
)
def list_recurring_bills(ctx: Reader, session: Db) -> list[RecurringBillOut]:
    return BillService(session).list_series()


@router.post(
    "/recurring-bills",
    response_model=RecurringBillOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear una factura recurrente y generar sus periodos próximos",
)
def create_recurring_bill(
    ctx: Writer, session: Db, settings: Config, body: RecurringBillBody
) -> RecurringBillOut:
    return BillService(session).create_series(
        ctx, body, horizon_days=settings.bill_generation_horizon_days
    )


@router.put(
    "/recurring-bills/{series_id}",
    response_model=RecurringBillOut,
    responses=_ERRORS,
    summary="Editar una factura recurrente (lo ya generado no cambia)",
)
def update_recurring_bill(
    series_id: uuid.UUID, ctx: Writer, session: Db, settings: Config, body: RecurringBillBody
) -> RecurringBillOut:
    return BillService(session).update_series(
        ctx, series_id, body, horizon_days=settings.bill_generation_horizon_days
    )


@router.post(
    "/recurring-bills/{series_id}/status",
    response_model=RecurringBillOut,
    responses=_ERRORS,
    summary="Pausar, reanudar o finalizar una factura recurrente",
)
def set_recurring_bill_status(
    series_id: uuid.UUID,
    ctx: Writer,
    session: Db,
    settings: Config,
    body: RecurringBillStatusBody,
) -> RecurringBillOut:
    return BillService(session).set_series_status(
        ctx, series_id, body.status, horizon_days=settings.bill_generation_horizon_days
    )


@router.get(
    "/bills",
    response_model=BillPage,
    responses=_ERRORS,
    summary="Facturas por periodo (recurrentes y puntuales) con su saldo derivado",
)
def list_bills(
    ctx: Reader,
    session: Db,
    payment_status: Annotated[list[PaymentStatus] | None, Query()] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    recurring_bill_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    due_from: Annotated[dt.date | None, Query()] = None,
    due_to: Annotated[dt.date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> BillPage:
    filters = BillFilters(
        payment_statuses=tuple(payment_status or ()),
        category_id=category_id,
        recurring_bill_id=recurring_bill_id,
        query=(q or "").strip() or None,
        due_from=due_from,
        due_to=due_to,
    )
    return BillService(session).listing(ctx, filters, page=page, page_size=page_size)


@router.post(
    "/bills",
    response_model=BillDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar una factura puntual",
)
def create_bill(ctx: Writer, session: Db, body: BillBody) -> BillDetail:
    return BillService(session).create_bill(ctx, body)


@router.get(
    "/bills/{bill_id}",
    response_model=BillDetail,
    responses=_ERRORS,
    summary="Detalle de una factura con sus pagos",
)
def get_bill(bill_id: uuid.UUID, ctx: Reader, session: Db) -> BillDetail:
    return BillService(session).get(ctx, bill_id)


@router.put(
    "/bills/{bill_id}",
    response_model=BillDetail,
    responses=_ERRORS,
    summary="Editar una factura (registrar el valor facturado, fecha de vencimiento, número)",
)
def update_bill(bill_id: uuid.UUID, ctx: Writer, session: Db, body: BillUpdateBody) -> BillDetail:
    return BillService(session).update_bill(ctx, bill_id, body)


@router.post(
    "/bills/{bill_id}/cancel",
    response_model=BillDetail,
    responses=_ERRORS,
    summary="Cancelar una factura sin pagos vigentes",
)
def cancel_bill(bill_id: uuid.UUID, ctx: Writer, session: Db) -> BillDetail:
    return BillService(session).cancel_bill(ctx, bill_id)


@router.post(
    "/bills/{bill_id}/payments",
    response_model=BillDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar un pago de una factura; exige el valor facturado y no admite exceder el saldo",
)
def register_bill_payment(
    bill_id: uuid.UUID, ctx: Writer, session: Db, body: PaymentBody
) -> BillDetail:
    return BillService(session).register_payment(ctx, bill_id, body)


@router.post(
    "/bills/{bill_id}/payments/{payment_id}/void",
    response_model=BillDetail,
    responses=_ERRORS,
    summary="Anular un pago de una factura con motivo",
)
def void_bill_payment(
    bill_id: uuid.UUID, payment_id: uuid.UUID, ctx: Writer, session: Db, body: PaymentVoidBody
) -> BillDetail:
    return BillService(session).void_payment(ctx, bill_id, payment_id, body)
