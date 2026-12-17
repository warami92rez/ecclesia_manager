"""Administración de usuarios de la iglesia activa (solo church_admin)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service, require_permission
from app.core.context import AuthContext
from app.core.permissions import Permission
from app.schemas.auth import ResetTokenOut
from app.schemas.common import Problem
from app.services.auth import AuthService

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "/{user_id}/password-reset",
    response_model=ResetTokenOut,
    responses={401: {"model": Problem}, 403: {"model": Problem}},
    summary="Emitir un enlace de restablecimiento de contraseña (un solo uso, se entrega fuera de banda)",
)
def issue_password_reset(
    user_id: uuid.UUID,
    ctx: Annotated[AuthContext, Depends(require_permission(Permission.USERS_MANAGE))],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ResetTokenOut:
    issued = service.issue_reset_token(ctx, user_id)
    return ResetTokenOut(
        token=issued.token,
        reset_path=f"/restablecer-contrasena?token={issued.token}",
        expires_at=issued.expires_at_iso,
    )
