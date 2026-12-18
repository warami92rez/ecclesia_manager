"""Listas de apoyo para formularios (categorías y personas de la iglesia)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.errors import AppError
from app.core.permissions import Permission
from app.schemas.common import Problem
from app.schemas.lookups import CategoryOut, MemberOut, OrganizationSettingsOut
from app.services.lookups import LookupService

router = APIRouter(tags=["lookups"])
_ERRORS: dict[int | str, dict[str, object]] = {401: {"model": Problem}, 403: {"model": Problem}}


@router.get(
    "/categories",
    response_model=list[CategoryOut],
    responses=_ERRORS,
    summary="Categorías activas de eventos, tareas o facturas",
)
def list_categories(
    ctx: Annotated[
        AuthContext,
        Depends(require_permission()),
    ],
    session: Annotated[Session, Depends(get_session)],
    scope: Annotated[Literal["event", "task", "bill"], Query()],
) -> list[CategoryOut]:
    needed = {
        "event": {Permission.EVENTS_READ},
        "task": {Permission.TASKS_READ, Permission.TASKS_READ_OWN},
        "bill": {Permission.SECRETARIA_READ},
    }[scope]
    if not needed & ctx.permissions:
        raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
    return LookupService(session).categories(scope)


@router.get(
    "/members",
    response_model=list[MemberOut],
    responses=_ERRORS,
    summary="Personas con acceso a la iglesia activa (para elegir responsables)",
)
def list_members(
    ctx: Annotated[AuthContext, Depends(require_permission())],
    session: Annotated[Session, Depends(get_session)],
) -> list[MemberOut]:
    # Quien puede asignar o ver responsables: eventos, tareas con escritura o lectura general.
    needed = {
        Permission.EVENTS_READ,
        Permission.TASKS_READ,
        Permission.TASKS_WRITE,
        Permission.PROJECTS_READ,
    }
    if not needed & ctx.permissions:
        raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
    return LookupService(session).members()


@router.get(
    "/organization/settings",
    response_model=OrganizationSettingsOut,
    responses=_ERRORS,
    summary="Zona horaria y horas de aviso de la iglesia activa",
)
def organization_settings(
    ctx: Annotated[AuthContext, Depends(require_permission())],
    session: Annotated[Session, Depends(get_session)],
) -> OrganizationSettingsOut:
    found = None
    if ctx.organization_id is not None:
        found = LookupService(session).settings(ctx.organization_id)
    if found is None:
        raise AppError(status_code=404, code="not_found", title="No encontrado")
    return found
