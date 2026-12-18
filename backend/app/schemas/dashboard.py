"""Contrato del resumen del panel de inicio (``GET /dashboard/summary``)."""

import datetime as dt
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class WidgetKey(StrEnum):
    UPCOMING_EVENTS = "upcoming_events"
    SPECIAL_DATES = "special_dates"
    TASKS = "tasks"
    PROJECTS = "projects"
    DUE_COMMITMENTS = "due_commitments"
    PENDING_UTILITIES = "pending_utilities"
    RECENT_ACTIVITY = "recent_activity"


class DashboardItem(BaseModel):
    # Las respuestas siempre incluyen todos los campos: el contrato los declara obligatorios.
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    """Una fila de un widget. ``href`` es una ruta interna de la aplicación (nunca una URL externa)."""

    id: str
    title: str
    detail: str | None = None
    date: dt.date | None = None
    href: str = Field(pattern=r"^/[^/]")


class DashboardWidget(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    key: WidgetKey
    state: Literal["unavailable", "empty", "ready"] = Field(
        description=(
            "unavailable: el módulo que alimenta este widget aún no existe (no se inventan cifras); "
            "empty: el módulo existe pero no hay registros; ready: hay registros."
        )
    )
    count: int = Field(ge=0, description="Total de registros que cumplen el criterio del widget.")
    overdue_count: int = Field(
        default=0,
        ge=0,
        description="Tareas, proyectos, compromisos y facturas: cuántos de los abiertos están vencidos.",
    )
    items: list[DashboardItem] = Field(default_factory=list, max_length=10)


class DashboardSummary(BaseModel):
    generated_at: dt.datetime
    timezone: str = Field(description="Zona horaria de la iglesia (IANA).")
    widgets: list[DashboardWidget] = Field(
        description="Solo los widgets que el rol del usuario puede ver, en orden de presentación."
    )
