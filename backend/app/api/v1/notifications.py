"""Bandeja de notificaciones de la persona autenticada."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.schemas.common import Problem
from app.schemas.notifications import MarkedReadOut, NotificationList
from app.services.notifications import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
}
Ctx = Annotated[AuthContext, Depends(require_permission())]
Db = Annotated[Session, Depends(get_session)]


@router.get("", response_model=NotificationList, responses=_ERRORS, summary="Mis notificaciones")
def list_notifications(
    ctx: Ctx, session: Db, unread_only: Annotated[bool, Query()] = False
) -> NotificationList:
    return NotificationService(session).listing(ctx, unread_only=unread_only)


@router.post(
    "/read-all", response_model=MarkedReadOut, responses=_ERRORS, summary="Marcar todas como leídas"
)
def mark_all_read(ctx: Ctx, session: Db) -> MarkedReadOut:
    return NotificationService(session).mark_all_read(ctx)


@router.post(
    "/{notification_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=_ERRORS,
    summary="Marcar una notificación como leída",
)
def mark_read(notification_id: uuid.UUID, ctx: Ctx, session: Db) -> Response:
    NotificationService(session).mark_read(ctx, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
