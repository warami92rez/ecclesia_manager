"""Dependencias de FastAPI: autenticación por cookie de sesión, CSRF y autorización por permiso."""

import ipaddress
from collections.abc import Callable
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.context import AuthContext, RequestInfo
from app.core.db import get_session
from app.core.errors import AppError, get_request_id
from app.core.permissions import Permission
from app.core.security import PasswordService, constant_time_equals, csrf_token_for
from app.services.auth import AuthService

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_HEADER = "X-CSRF-Token"


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def session_cookie_name(settings: Settings) -> str:
    # El prefijo __Host- obliga a Secure + Path=/ + sin Domain: la cookie no puede fijarse desde un subdominio.
    return "__Host-ipuc_session" if settings.cookie_secure else "ipuc_session"


def client_ip(request: Request) -> str | None:
    """IP del cliente para limitar intentos y auditar.

    Detrás del proxy de Next.js se usa la ÚLTIMA entrada de X-Forwarded-For (la añadida por el proxy más
    cercano; la primera la controla el cliente). El backend solo es accesible por red privada (ADR-0005).
    """
    forwarded = request.headers.get("x-forwarded-for")
    candidate = forwarded.split(",")[-1].strip() if forwarded else None
    if not candidate and request.client:
        candidate = request.client.host
    try:
        return str(ipaddress.ip_address(candidate)) if candidate else None
    except ValueError:
        return None  # no es una IP válida (p. ej. "testclient"): no se registra


def get_request_info(request: Request) -> RequestInfo:
    return RequestInfo(
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=get_request_id(request),
    )


def _csrf_error(code: str) -> AppError:
    return AppError(
        status_code=403,
        code=code,
        title="Solicitud rechazada",
        detail="No se pudo verificar el origen de la solicitud.",
    )


def enforce_same_origin(request: Request, settings: Settings) -> None:
    """Rechaza peticiones con efectos cuyo ``Origin`` no coincide con el sitio (ADR-0005).

    El host del sitio se toma de X-Forwarded-Host (el proxy de Next.js reescribe ``Host``) o, en su ausencia,
    de ``Host``. Se exige ``Origin``: los navegadores lo envían en toda petición no segura.
    """
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if not origin:
        raise _csrf_error("csrf_origin_missing")
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    host = host.split(",")[0].strip().lower()
    origin_host = urlsplit(origin).netloc.lower()
    if origin.rstrip("/") in settings.extra_origins:
        return
    if not host or origin_host != host:
        raise _csrf_error("csrf_origin_mismatch")


def public_post_guard(
    request: Request, settings: Annotated[Settings, Depends(get_settings_dep)]
) -> None:
    """Rutas públicas con efectos (login, restablecimiento): solo comprobación de origen."""
    enforce_same_origin(request, settings)


def get_password_service(request: Request) -> PasswordService:
    service: PasswordService = request.app.state.passwords
    return service


def get_auth_service(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    passwords: Annotated[PasswordService, Depends(get_password_service)],
) -> AuthService:
    return AuthService(session, settings, passwords)


def get_session_token(
    request: Request, settings: Annotated[Settings, Depends(get_settings_dep)]
) -> str:
    token = request.cookies.get(session_cookie_name(settings))
    if not token:
        raise AppError(status_code=401, code="not_authenticated", title="No autenticado")
    return token


def get_auth_context(
    request: Request,
    token: Annotated[str, Depends(get_session_token)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    info: Annotated[RequestInfo, Depends(get_request_info)],
) -> AuthContext:
    ctx = service.resolve(token, info)
    if ctx is None:
        raise AppError(status_code=401, code="not_authenticated", title="No autenticado")
    if request.method not in SAFE_METHODS:
        enforce_same_origin(request, settings)
        provided = request.headers.get(CSRF_HEADER, "")
        expected = csrf_token_for(token, settings.secret_key.get_secret_value())
        if not provided or not constant_time_equals(provided, expected):
            raise _csrf_error("csrf_token_invalid")
    return ctx


def require_permission(*permissions: Permission) -> Callable[..., AuthContext]:
    """Exige sesión válida, iglesia activa y TODOS los permisos indicados (deniega por defecto)."""

    def dependency(ctx: Annotated[AuthContext, Depends(get_auth_context)]) -> AuthContext:
        if ctx.organization_id is None:
            raise AppError(
                status_code=403,
                code="organization_required",
                title="Seleccione una iglesia",
                detail="Debe seleccionar una iglesia activa para continuar.",
            )
        missing = [p for p in permissions if p not in ctx.permissions]
        if missing:
            raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
        return ctx

    return dependency
