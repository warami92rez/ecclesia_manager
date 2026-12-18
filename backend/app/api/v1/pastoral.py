"""Familia pastoral. Permiso propio ``pastoral:*`` (ADR-0018); toda lectura queda auditada."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.schemas.common import Problem
from app.schemas.pastoral import PersonBody, PersonOut, SpecialDateBody, SpecialDateOut
from app.services.pastoral import PastoralService

router = APIRouter(prefix="/pastoral", tags=["pastoral"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    422: {"model": Problem},
}
Reader = Annotated[AuthContext, Depends(require_permission(Permission.PASTORAL_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.PASTORAL_WRITE))]
Db = Annotated[Session, Depends(get_session)]


@router.get(
    "/people",
    response_model=list[PersonOut],
    responses=_ERRORS,
    summary="Personas del registro pastoral",
)
def list_people(
    ctx: Reader, session: Db, include_archived: Annotated[bool, Query()] = False
) -> list[PersonOut]:
    return PastoralService(session).list_people(ctx, include_archived=include_archived)


@router.post(
    "/people",
    response_model=PersonOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Agregar una persona",
)
def create_person(ctx: Writer, session: Db, body: PersonBody) -> PersonOut:
    return PastoralService(session).create_person(ctx, body)


@router.put(
    "/people/{person_id}", response_model=PersonOut, responses=_ERRORS, summary="Editar una persona"
)
def update_person(person_id: uuid.UUID, ctx: Writer, session: Db, body: PersonBody) -> PersonOut:
    return PastoralService(session).update_person(ctx, person_id, body)


@router.post(
    "/people/{person_id}/archive",
    response_model=PersonOut,
    responses=_ERRORS,
    summary="Archivar una persona",
)
def archive_person(person_id: uuid.UUID, ctx: Writer, session: Db) -> PersonOut:
    return PastoralService(session).archive_person(ctx, person_id)


@router.get(
    "/special-dates",
    response_model=list[SpecialDateOut],
    responses=_ERRORS,
    summary="Fechas especiales, ordenadas por la próxima vez que ocurren",
)
def list_special_dates(
    ctx: Reader, session: Db, include_archived: Annotated[bool, Query()] = False
) -> list[SpecialDateOut]:
    return PastoralService(session).list_special_dates(ctx, include_archived=include_archived)


@router.post(
    "/special-dates",
    response_model=SpecialDateOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Agregar una fecha especial",
)
def create_special_date(ctx: Writer, session: Db, body: SpecialDateBody) -> SpecialDateOut:
    return PastoralService(session).create_special_date(ctx, body)


@router.put(
    "/special-dates/{special_date_id}",
    response_model=SpecialDateOut,
    responses=_ERRORS,
    summary="Editar una fecha especial",
)
def update_special_date(
    special_date_id: uuid.UUID, ctx: Writer, session: Db, body: SpecialDateBody
) -> SpecialDateOut:
    return PastoralService(session).update_special_date(ctx, special_date_id, body)


@router.post(
    "/special-dates/{special_date_id}/archive",
    response_model=SpecialDateOut,
    responses=_ERRORS,
    summary="Archivar una fecha especial",
)
def archive_special_date(special_date_id: uuid.UUID, ctx: Writer, session: Db) -> SpecialDateOut:
    return PastoralService(session).archive_special_date(ctx, special_date_id)
