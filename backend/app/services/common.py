"""Ayudas compartidas por los servicios de negocio."""

import uuid
from typing import NoReturn

from app.core.context import AuthContext
from app.core.errors import AppError


def require_org(ctx: AuthContext) -> uuid.UUID:
    """Iglesia activa del contexto. ``require_permission`` ya lo exige; aquí es defensa en profundidad."""
    if ctx.organization_id is None:
        raise AppError(
            status_code=403, code="organization_required", title="Seleccione una iglesia"
        )
    return ctx.organization_id


def not_found(code: str, title: str) -> NoReturn:
    raise AppError(status_code=404, code=code, title=title)


def invalid(code: str, title: str, detail: str | None = None) -> NoReturn:
    raise AppError(status_code=422, code=code, title=title, detail=detail)


def conflict(code: str, title: str, detail: str | None = None) -> NoReturn:
    raise AppError(status_code=409, code=code, title=title, detail=detail)
