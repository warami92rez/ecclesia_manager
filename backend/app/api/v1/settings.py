"""Configuración de la iglesia (solo administración): ajustes, categorías y avisos propios."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_password_service, get_settings_dep, require_permission
from app.core.config import Settings
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.core.security import PasswordService
from app.schemas.admin import (
    CategoryAdminOut,
    CategoryBody,
    CategoryCreateBody,
    CategoryScope,
    InviteBody,
    InviteOut,
    OrganizationSettingsBody,
    OrganizationSettingsFull,
    PreferencesBody,
    PreferencesOut,
    RoleBody,
    UserOut,
)
from app.schemas.common import Problem
from app.services.admin import AdminService

router = APIRouter(tags=["settings"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
Config = Annotated[AuthContext, Depends(require_permission(Permission.SETTINGS_WRITE))]
Manager = Annotated[AuthContext, Depends(require_permission(Permission.USERS_MANAGE))]
Anyone = Annotated[AuthContext, Depends(require_permission())]
AppSettings = Annotated[Settings, Depends(get_settings_dep)]
Passwords = Annotated[PasswordService, Depends(get_password_service)]


def _service(session: Session, settings: Settings, passwords: PasswordService) -> AdminService:
    return AdminService(session, settings, passwords)


# ---------------------------------------------------------------- ajustes
@router.get(
    "/settings/organization",
    response_model=OrganizationSettingsFull,
    responses=_ERRORS,
    summary="Datos y horas de aviso de la iglesia (edición)",
)
def get_settings(ctx: Config, session: Db) -> OrganizationSettingsFull:
    return AdminService(session).get_settings(ctx)


@router.put(
    "/settings/organization",
    response_model=OrganizationSettingsFull,
    responses=_ERRORS,
    summary="Editar los datos de la iglesia, la hora de los avisos y los días de anticipación de vencimientos",
)
def put_settings(
    ctx: Config, session: Db, body: OrganizationSettingsBody
) -> OrganizationSettingsFull:
    return AdminService(session).update_settings(ctx, body)


# ---------------------------------------------------------------- personas con acceso
@router.get(
    "/users",
    response_model=list[UserOut],
    responses=_ERRORS,
    summary="Personas con acceso a la iglesia",
)
def list_users(ctx: Manager, session: Db) -> list[UserOut]:
    return AdminService(session).users(ctx)


@router.post(
    "/users",
    response_model=InviteOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Invitar a una persona: crea el acceso y un enlace de un solo uso (sin correo)",
)
def invite_user(
    ctx: Manager, session: Db, settings: AppSettings, passwords: Passwords, body: InviteBody
) -> InviteOut:
    return _service(session, settings, passwords).invite(ctx, body)


@router.put(
    "/users/{membership_id}/role",
    response_model=UserOut,
    responses=_ERRORS,
    summary="Cambiar el rol de una persona (la iglesia conserva siempre una administración activa)",
)
def change_role(membership_id: uuid.UUID, ctx: Manager, session: Db, body: RoleBody) -> UserOut:
    return AdminService(session).change_role(ctx, membership_id, body.role)


@router.post(
    "/users/{membership_id}/deactivate",
    response_model=UserOut,
    responses=_ERRORS,
    summary="Quitar el acceso a una persona (sus sesiones dejan de servir de inmediato)",
)
def deactivate_user(membership_id: uuid.UUID, ctx: Manager, session: Db) -> UserOut:
    return AdminService(session).set_active(ctx, membership_id, active=False)


@router.post(
    "/users/{membership_id}/reactivate",
    response_model=UserOut,
    responses=_ERRORS,
    summary="Devolver el acceso a una persona",
)
def reactivate_user(membership_id: uuid.UUID, ctx: Manager, session: Db) -> UserOut:
    return AdminService(session).set_active(ctx, membership_id, active=True)


# ---------------------------------------------------------------- categorías
@router.get(
    "/settings/categories",
    response_model=list[CategoryAdminOut],
    responses=_ERRORS,
    summary="Todas las categorías, incluidas las archivadas",
)
def list_categories(
    ctx: Config, session: Db, scope: Annotated[CategoryScope | None, Query()] = None
) -> list[CategoryAdminOut]:
    return AdminService(session).categories(scope)


@router.post(
    "/settings/categories",
    response_model=CategoryAdminOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear una categoría",
)
def create_category(ctx: Config, session: Db, body: CategoryCreateBody) -> CategoryAdminOut:
    return AdminService(session).create_category(ctx, body)


@router.put(
    "/settings/categories/{category_id}",
    response_model=CategoryAdminOut,
    responses=_ERRORS,
    summary="Renombrar o cambiar el color de una categoría",
)
def update_category(
    category_id: uuid.UUID, ctx: Config, session: Db, body: CategoryBody
) -> CategoryAdminOut:
    return AdminService(session).update_category(ctx, category_id, body)


@router.post(
    "/settings/categories/{category_id}/archive",
    response_model=CategoryAdminOut,
    responses=_ERRORS,
    summary="Archivar una categoría (deja de ofrecerse; lo ya registrado la conserva)",
)
def archive_category(category_id: uuid.UUID, ctx: Config, session: Db) -> CategoryAdminOut:
    return AdminService(session).set_category_archived(ctx, category_id, archived=True)


@router.post(
    "/settings/categories/{category_id}/restore",
    response_model=CategoryAdminOut,
    responses=_ERRORS,
    summary="Restaurar una categoría archivada",
)
def restore_category(category_id: uuid.UUID, ctx: Config, session: Db) -> CategoryAdminOut:
    return AdminService(session).set_category_archived(ctx, category_id, archived=False)


# ---------------------------------------------------------------- avisos propios
@router.get(
    "/notifications/preferences",
    response_model=PreferencesOut,
    responses=_ERRORS,
    summary="Qué avisos recibo en mi bandeja",
)
def get_preferences(ctx: Anyone, session: Db) -> PreferencesOut:
    return AdminService(session).preferences(ctx)


@router.put(
    "/notifications/preferences",
    response_model=PreferencesOut,
    responses=_ERRORS,
    summary="Silenciar tipos de aviso (la bandeja es el único canal por ahora)",
)
def put_preferences(ctx: Anyone, session: Db, body: PreferencesBody) -> PreferencesOut:
    return AdminService(session).set_preferences(ctx, body)
