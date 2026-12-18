"""Listas de apoyo para formularios: categorías y miembros de la iglesia activa."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CategoryOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    name: str
    color: str | None


class MemberOut(BaseModel):
    """Una persona con acceso a la iglesia. ``id`` es el de la **membresía** (lo que referencian responsables y tareas)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    full_name: str
    role: Literal["church_admin", "secretary", "pastor", "treasurer", "deacon", "viewer"]


class MemberRef(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    full_name: str


class CategoryRef(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    name: str
    color: str | None


class OrganizationSettingsOut(BaseModel):
    """Ajustes de la iglesia activa que la interfaz necesita para mostrar y capturar horas (solo lectura)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    timezone: str
    reminder_time: str
    due_alert_offsets: list[int]
