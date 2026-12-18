"""Calendario: eventos, ocurrencias y cancelaciones."""

import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.schemas.calendar import CalendarOut, CancelOccurrenceBody, EventBody, EventOut
from app.schemas.common import Problem
from app.services.calendar import CalendarService

router = APIRouter(tags=["calendar"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Reader = Annotated[AuthContext, Depends(require_permission(Permission.EVENTS_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.EVENTS_WRITE))]
Db = Annotated[Session, Depends(get_session)]


@router.get(
    "/calendar/occurrences",
    response_model=CalendarOut,
    responses=_ERRORS,
    summary="Ocurrencias de eventos (ya expandidas) y fechas pastorales en un rango",
)
def calendar_occurrences(
    ctx: Reader,
    session: Db,
    range_start: Annotated[AwareDatetime, Query(alias="from")],
    range_end: Annotated[AwareDatetime, Query(alias="to")],
    category_id: Annotated[uuid.UUID | None, Query()] = None,
) -> CalendarOut:
    return CalendarService(session).calendar(
        ctx, range_start.astimezone(dt.UTC), range_end.astimezone(dt.UTC), category_id
    )


@router.post(
    "/events",
    response_model=EventOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear un evento (único o recurrente)",
)
def create_event(ctx: Writer, session: Db, body: EventBody) -> EventOut:
    return CalendarService(session).create(ctx, body)


@router.get(
    "/events/{event_id}", response_model=EventOut, responses=_ERRORS, summary="Detalle de un evento"
)
def get_event(event_id: uuid.UUID, ctx: Reader, session: Db) -> EventOut:
    return CalendarService(session).get(event_id)


@router.put(
    "/events/{event_id}",
    response_model=EventOut,
    responses=_ERRORS,
    summary="Reemplazar los datos de un evento (toda la serie si es recurrente)",
)
def update_event(event_id: uuid.UUID, ctx: Writer, session: Db, body: EventBody) -> EventOut:
    return CalendarService(session).update(ctx, event_id, body)


@router.post(
    "/events/{event_id}/cancel",
    response_model=EventOut,
    responses=_ERRORS,
    summary="Cancelar el evento (o toda la serie)",
)
def cancel_event(event_id: uuid.UUID, ctx: Writer, session: Db) -> EventOut:
    return CalendarService(session).cancel_series(ctx, event_id)


@router.post(
    "/events/{event_id}/occurrences/cancel",
    response_model=EventOut,
    responses=_ERRORS,
    summary="Cancelar una sola ocurrencia de un evento recurrente",
)
def cancel_occurrence(
    event_id: uuid.UUID, ctx: Writer, session: Db, body: CancelOccurrenceBody
) -> EventOut:
    return CalendarService(session).cancel_occurrence(
        ctx, event_id, body.original_start.astimezone(dt.UTC)
    )


@router.post(
    "/events/{event_id}/complete",
    response_model=EventOut,
    responses=_ERRORS,
    summary="Marcar un evento único como atendido",
)
def complete_event(event_id: uuid.UUID, ctx: Writer, session: Db) -> EventOut:
    return CalendarService(session).complete(ctx, event_id)


@router.post(
    "/events/{event_id}/reopen",
    response_model=EventOut,
    responses=_ERRORS,
    summary="Volver a programar un evento marcado como atendido",
)
def reopen_event(event_id: uuid.UUID, ctx: Writer, session: Db) -> EventOut:
    return CalendarService(session).reopen(ctx, event_id)
