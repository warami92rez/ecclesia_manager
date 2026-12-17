"""Autenticación: login, logout, sesión actual, cambio de iglesia, sesiones y contraseñas."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import (
    get_auth_context,
    get_auth_service,
    get_request_info,
    get_session_token,
    get_settings_dep,
    public_post_guard,
    session_cookie_name,
)
from app.core.config import Settings
from app.core.context import AuthContext, RequestInfo
from app.core.errors import AppError, problem_response
from app.core.security import csrf_token_for
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MembershipOut,
    MeResponse,
    OrganizationOut,
    ResetPasswordRequest,
    RevokedSessionsOut,
    SelectOrganizationRequest,
    SessionOut,
    UserOut,
)
from app.schemas.common import Problem
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": Problem, "description": "No autenticado"},
    403: {"model": Problem, "description": "Acceso denegado o CSRF"},
}


def _build_me(ctx: AuthContext, service: AuthService, token: str, settings: Settings) -> MeResponse:
    memberships = service.memberships()
    active = next((m for m in memberships if m.membership_id == ctx.membership_id), None)
    return MeResponse(
        user=UserOut(
            id=ctx.user_id,
            email=ctx.email,
            full_name=ctx.full_name,
            is_platform_admin=ctx.is_platform_admin,
        ),
        organization=(
            OrganizationOut(
                id=active.organization_id,
                name=active.organization_name,
                short_name=active.organization_short_name,
            )
            if active
            else None
        ),
        role=ctx.role,
        permissions=sorted(p.value for p in ctx.permissions),
        memberships=[
            MembershipOut(
                membership_id=m.membership_id,
                organization=OrganizationOut(
                    id=m.organization_id,
                    name=m.organization_name,
                    short_name=m.organization_short_name,
                ),
                role=m.role,
            )
            for m in memberships
        ],
        csrf_token=csrf_token_for(token, settings.secret_key.get_secret_value()),
    )


def _set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        session_cookie_name(settings),
        token,
        max_age=settings.session_absolute_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post(
    "/login",
    response_model=MeResponse,
    dependencies=[Depends(public_post_guard)],
    responses={401: _ERRORS[401], 429: {"model": Problem, "description": "Demasiados intentos"}},
    summary="Iniciar sesión (cookie HttpOnly)",
)
def login(
    body: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    info: Annotated[RequestInfo, Depends(get_request_info)],
) -> MeResponse:
    result = service.login(email=body.email, password=body.password.get_secret_value(), info=info)
    token = result.session_token
    ctx = service.resolve(token, info)
    if ctx is None:  # no debería ocurrir: la sesión se acaba de crear
        raise AppError(status_code=500, code="internal_error", title="Error interno del servidor")
    _set_cookie(response, token, settings)
    return _build_me(ctx, service, token, settings)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    responses=_ERRORS,
    summary="Cerrar la sesión actual",
)
def logout(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> Response:
    service.logout(ctx)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        session_cookie_name(settings),
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get(
    "/me", response_model=MeResponse, responses={401: _ERRORS[401]}, summary="Sesión actual"
)
def me(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    token: Annotated[str, Depends(get_session_token)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
) -> MeResponse:
    return _build_me(ctx, service, token, settings)


@router.post(
    "/organization",
    response_model=MeResponse,
    responses=_ERRORS,
    summary="Cambiar la iglesia activa de la sesión",
)
def select_organization(
    body: SelectOrganizationRequest,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    token: Annotated[str, Depends(get_session_token)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    info: Annotated[RequestInfo, Depends(get_request_info)],
) -> MeResponse:
    service.select_organization(ctx, body.membership_id)
    updated = service.resolve(token, info)
    if updated is None:
        raise AppError(status_code=401, code="not_authenticated", title="No autenticado")
    return _build_me(updated, service, token, settings)


@router.get(
    "/sessions", response_model=list[SessionOut], responses=_ERRORS, summary="Mis sesiones activas"
)
def list_sessions(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> list[SessionOut]:
    return [
        SessionOut(
            id=s.id,
            created_at=s.created_at,
            last_seen_at=s.last_seen_at,
            user_agent=s.user_agent,
            ip=str(s.ip) if s.ip else None,
            current=s.id == ctx.session_id,
        )
        for s in service.list_sessions()
    ]


@router.post(
    "/sessions/revoke-others",
    response_model=RevokedSessionsOut,
    responses=_ERRORS,
    summary="Cerrar mis otras sesiones",
)
def revoke_other_sessions(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> RevokedSessionsOut:
    return RevokedSessionsOut(revoked=service.revoke_other_sessions(ctx))


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    responses={**_ERRORS, 404: {"model": Problem}},
    summary="Cerrar una de mis sesiones",
)
def revoke_session(
    session_id: uuid.UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    request: Request,
) -> Response | JSONResponse:
    if service.revoke_session(ctx, session_id):
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    return problem_response(
        request, status_code=404, code="not_found", title="Recurso no encontrado"
    )


@router.post(
    "/password/change",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    responses=_ERRORS,
    summary="Cambiar mi contraseña (cierra mis otras sesiones)",
)
def change_password(
    body: ChangePasswordRequest,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    service.change_password(
        ctx,
        current_password=body.current_password.get_secret_value(),
        new_password=body.new_password.get_secret_value(),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    dependencies=[Depends(public_post_guard)],
    responses={400: {"model": Problem, "description": "Enlace inválido o vencido"}},
    summary="Completar un restablecimiento con el enlace de un solo uso",
)
def reset_password(
    body: ResetPasswordRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
    info: Annotated[RequestInfo, Depends(get_request_info)],
) -> Response:
    service.complete_reset(
        token=body.token, new_password=body.new_password.get_secret_value(), info=info
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
