"""Reuniones y actas, acuerdos con seguimiento y conversión de un acuerdo en tarea."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.repositories.meetings import AgreementFilters, MeetingFilters
from app.schemas.common import Problem
from app.schemas.meetings import (
    AgreementBody,
    AgreementConvertBody,
    AgreementDetail,
    AgreementPage,
    AgreementStatus,
    AgreementUpdateBody,
    MeetingBody,
    MeetingDetail,
    MeetingPage,
    MeetingStatus,
)
from app.services.meetings import MeetingService

router = APIRouter(tags=["meetings"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
Reader = Annotated[AuthContext, Depends(require_permission(Permission.MEETINGS_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.MEETINGS_WRITE))]
# Convertir en tarea crea una tarea: se exigen ambos permisos.
Converter = Annotated[
    AuthContext,
    Depends(require_permission(Permission.MEETINGS_WRITE, Permission.TASKS_WRITE)),
]


@router.get(
    "/meetings",
    response_model=MeetingPage,
    responses=_ERRORS,
    summary="Lista paginada de reuniones",
)
def list_meetings(
    ctx: Reader,
    session: Db,
    status_: Annotated[MeetingStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> MeetingPage:
    filters = MeetingFilters(status=status_, query=(q or "").strip() or None)
    return MeetingService(session).listing(filters, page=page, page_size=page_size)


@router.post(
    "/meetings",
    response_model=MeetingDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear una reunión (borrador de acta)",
)
def create_meeting(ctx: Writer, session: Db, body: MeetingBody) -> MeetingDetail:
    return MeetingService(session).create(ctx, body)


@router.get(
    "/meetings/{meeting_id}",
    response_model=MeetingDetail,
    responses=_ERRORS,
    summary="Detalle de una reunión con participantes y acuerdos",
)
def get_meeting(meeting_id: uuid.UUID, ctx: Reader, session: Db) -> MeetingDetail:
    return MeetingService(session).get(meeting_id)


@router.put(
    "/meetings/{meeting_id}",
    response_model=MeetingDetail,
    responses=_ERRORS,
    summary="Editar una reunión (solo en borrador)",
)
def update_meeting(
    meeting_id: uuid.UUID, ctx: Writer, session: Db, body: MeetingBody
) -> MeetingDetail:
    return MeetingService(session).update(ctx, meeting_id, body)


@router.post(
    "/meetings/{meeting_id}/approve",
    response_model=MeetingDetail,
    responses=_ERRORS,
    summary="Aprobar el acta: queda como registro y ya no se edita",
)
def approve_meeting(meeting_id: uuid.UUID, ctx: Writer, session: Db) -> MeetingDetail:
    return MeetingService(session).approve(ctx, meeting_id)


@router.post(
    "/meetings/{meeting_id}/reopen",
    response_model=MeetingDetail,
    responses=_ERRORS,
    summary="Reabrir un acta aprobada para corregirla (queda auditado)",
)
def reopen_meeting(meeting_id: uuid.UUID, ctx: Writer, session: Db) -> MeetingDetail:
    return MeetingService(session).reopen(ctx, meeting_id)


@router.post(
    "/meetings/{meeting_id}/agreements",
    response_model=AgreementDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar un acuerdo de la reunión",
)
def create_agreement(
    meeting_id: uuid.UUID, ctx: Writer, session: Db, body: AgreementBody
) -> AgreementDetail:
    return MeetingService(session).add_agreement(ctx, meeting_id, body)


@router.get(
    "/agreements",
    response_model=AgreementPage,
    responses=_ERRORS,
    summary="Acuerdos de todas las reuniones, con filtros de seguimiento",
)
def list_agreements(
    ctx: Reader,
    session: Db,
    status_: Annotated[list[AgreementStatus] | None, Query(alias="status")] = None,
    owner_id: Annotated[uuid.UUID | None, Query()] = None,
    meeting_id: Annotated[uuid.UUID | None, Query()] = None,
    overdue: Annotated[bool, Query()] = False,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AgreementPage:
    filters = AgreementFilters(
        statuses=tuple(status_ or ()),
        owner_membership_id=owner_id,
        meeting_id=meeting_id,
        query=(q or "").strip() or None,
    )
    return MeetingService(session).agreement_listing(
        ctx, filters, overdue_only=overdue, page=page, page_size=page_size
    )


@router.get(
    "/agreements/{agreement_id}",
    response_model=AgreementDetail,
    responses=_ERRORS,
    summary="Detalle de un acuerdo con su seguimiento",
)
def get_agreement(agreement_id: uuid.UUID, ctx: Reader, session: Db) -> AgreementDetail:
    return MeetingService(session).get_agreement(agreement_id)


@router.put(
    "/agreements/{agreement_id}",
    response_model=AgreementDetail,
    responses=_ERRORS,
    summary="Editar un acuerdo",
)
def update_agreement(
    agreement_id: uuid.UUID, ctx: Writer, session: Db, body: AgreementBody
) -> AgreementDetail:
    return MeetingService(session).update_agreement(ctx, agreement_id, body)


@router.post(
    "/agreements/{agreement_id}/updates",
    response_model=AgreementDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Registrar seguimiento (inmutable); puede cambiar el estado del acuerdo",
)
def post_agreement_update(
    agreement_id: uuid.UUID, ctx: Writer, session: Db, body: AgreementUpdateBody
) -> AgreementDetail:
    return MeetingService(session).add_agreement_update(ctx, agreement_id, body)


@router.post(
    "/agreements/{agreement_id}/task",
    response_model=AgreementDetail,
    responses=_ERRORS,
    summary="Convertir el acuerdo en una tarea (idempotente: como máximo una por acuerdo)",
)
def convert_agreement(
    agreement_id: uuid.UUID, ctx: Converter, session: Db, body: AgreementConvertBody
) -> AgreementDetail:
    return MeetingService(session).convert_to_task(ctx, agreement_id, body)
