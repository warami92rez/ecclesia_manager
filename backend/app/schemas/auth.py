"""Contratos de autenticación y sesiones."""

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, SecretStr

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str = Field(min_length=3, max_length=254, examples=["secretaria@ejemplo.org"])
    password: SecretStr = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_platform_admin: bool


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    short_name: str


class MembershipOut(BaseModel):
    membership_id: uuid.UUID
    organization: OrganizationOut
    role: str


class MeResponse(BaseModel):
    """Estado de la sesión. ``permissions`` solo sirve para adaptar la interfaz: el backend decide siempre."""

    user: UserOut
    organization: OrganizationOut | None
    role: str | None
    permissions: list[str]
    memberships: list[MembershipOut]
    csrf_token: str = Field(
        description="Enviar en la cabecera X-CSRF-Token en peticiones que modifican datos."
    )


class SelectOrganizationRequest(BaseModel):
    membership_id: uuid.UUID


class ChangePasswordRequest(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=1, max_length=256)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=100)
    new_password: SecretStr = Field(min_length=1, max_length=256)


class SessionOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    last_seen_at: datetime
    user_agent: str | None
    ip: str | None
    current: bool


class RevokedSessionsOut(BaseModel):
    revoked: int = Field(ge=0, description="Cantidad de sesiones cerradas.")


class ResetTokenOut(BaseModel):
    """El token se muestra UNA vez; entréguelo en persona o por un canal privado."""

    token: str
    reset_path: str
    expires_at: str


def validate_email_format(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL.match(value) or len(value) > 254:
        raise ValueError("Correo electrónico inválido")
    return value
