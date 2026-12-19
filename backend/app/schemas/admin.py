"""Contrato de configuración: ajustes de la iglesia, personas con acceso y categorías (G-01 a G-03)."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.auth import validate_email_format

RoleName = Literal["church_admin", "secretary", "pastor", "treasurer", "deacon", "viewer"]
MembershipStatus = Literal["active", "revoked"]
CategoryScope = Literal["event", "task", "bill"]
MAX_OFFSET_DAYS = 60


# ---------------------------------------------------------------- ajustes de la iglesia (G-01)
class OrganizationSettingsBody(BaseModel):
    """La zona horaria no se edita aquí: cambiarla movería las horas ya guardadas de eventos y recurrencias."""

    name: Annotated[str, Field(min_length=1, max_length=160)]
    short_name: Annotated[str, Field(min_length=1, max_length=60)]
    city: Annotated[str, Field(max_length=100)] | None = None
    reminder_time: Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
    due_alert_offsets: Annotated[list[int], Field(min_length=1, max_length=6)]

    @field_validator("name", "short_name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("No puede estar vacío.")
        return value.strip()

    @field_validator("city")
    @classmethod
    def _city(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @field_validator("due_alert_offsets")
    @classmethod
    def _offsets(cls, value: list[int]) -> list[int]:
        if any(v < 0 or v > MAX_OFFSET_DAYS for v in value):
            raise ValueError(f"Los días deben estar entre 0 y {MAX_OFFSET_DAYS}.")
        if len(set(value)) != len(value):
            raise ValueError("No repita días.")
        return sorted(value, reverse=True)


class OrganizationSettingsFull(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    name: str
    short_name: str
    city: str | None
    timezone: str
    reminder_time: str
    due_alert_offsets: list[int]


# ---------------------------------------------------------------- personas con acceso (G-02)
class UserOut(BaseModel):
    """``id`` es el de la **membresía**; ``user_id`` sirve para emitir un enlace de restablecimiento."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    role: RoleName
    status: MembershipStatus
    last_login_at: dt.datetime | None
    is_you: bool


class InviteBody(BaseModel):
    email: Annotated[str, Field(min_length=3, max_length=254)]
    full_name: Annotated[str, Field(min_length=1, max_length=160)]
    role: RoleName

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return validate_email_format(value)

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El nombre no puede estar vacío.")
        return value.strip()


class InviteOut(BaseModel):
    """El enlace se muestra UNA vez; entréguelo en persona o por un canal privado (no hay correo, D-01/D-19)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    user: UserOut
    token: str
    reset_path: str
    expires_at: str


class RoleBody(BaseModel):
    role: RoleName


# ---------------------------------------------------------------- categorías (G-03)
class CategoryAdminOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    scope: CategoryScope
    name: str
    color: str | None
    is_system: bool
    archived: bool


class CategoryBody(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    color: Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")] | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El nombre no puede estar vacío.")
        return value.strip()


class CategoryCreateBody(CategoryBody):
    scope: CategoryScope


# ---------------------------------------------------------------- avisos que cada persona recibe (W-05)
NotificationTypeName = Literal[
    "event_reminder",
    "special_date_reminder",
    "task_assigned",
    "task_due",
    "obligation_due",
    "bill_due",
]


class PreferenceOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    type: NotificationTypeName
    muted: bool


class PreferencesOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[PreferenceOut]


class PreferencesBody(BaseModel):
    """Tipos de aviso que la persona NO quiere recibir (el resto sigue llegando a la bandeja)."""

    muted: list[NotificationTypeName] = Field(max_length=6)


# ---------------------------------------------------------------- actividad reciente
class ActivityOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    summary: str
    href: str = Field(pattern=r"^/[^/]")
    actor: str | None
    created_at: dt.datetime
