"""Identidad autenticada de una petición."""

import uuid
from dataclasses import dataclass

from app.core.permissions import Permission


@dataclass(frozen=True)
class AuthContext:
    """Resultado de resolver la cookie de sesión. ``organization_id`` es None si aún no hay iglesia activa."""

    user_id: uuid.UUID
    email: str
    full_name: str
    is_platform_admin: bool
    session_id: uuid.UUID
    membership_id: uuid.UUID | None
    organization_id: uuid.UUID | None
    role: str | None
    permissions: frozenset[Permission]
    ip: str | None = None
    request_id: str | None = None


@dataclass(frozen=True)
class RequestInfo:
    """Datos de la petición que se registran en sesiones y auditoría."""

    ip: str | None
    user_agent: str | None
    request_id: str | None
