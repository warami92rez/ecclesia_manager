"""Contrato de tareas (lista y tablero Kanban)."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.lookups import CategoryRef, MemberRef
from app.schemas.projects import ProjectRef

TaskStatus = Literal["pending", "in_progress", "blocked", "completed", "cancelled"]
TaskPriority = Literal["low", "normal", "high", "urgent"]
DueFilter = Literal["overdue", "upcoming", "none"]
STATUSES: tuple[TaskStatus, ...] = ("pending", "in_progress", "blocked", "completed", "cancelled")


class TaskBody(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: str | None = Field(default=None, max_length=4000)
    observations: str | None = Field(default=None, max_length=4000)
    category_id: uuid.UUID
    assignee_membership_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    priority: TaskPriority = "normal"

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @model_validator(mode="after")
    def _due_after_start(self) -> "TaskBody":
        if self.starts_at and self.due_at and self.due_at < self.starts_at:
            raise ValueError("El vencimiento no puede ser anterior al inicio.")
        return self


class TaskStatusBody(BaseModel):
    status: TaskStatus


class AgreementRef(BaseModel):
    """Acuerdo de acta del que nació la tarea (enlace bidireccional, M-03)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    meeting_id: uuid.UUID


class TaskOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    description: str | None
    observations: str | None
    category: CategoryRef
    assignee: MemberRef | None
    project: ProjectRef | None
    agreement: AgreementRef | None
    starts_at: dt.datetime | None
    due_at: dt.datetime | None
    status: TaskStatus
    priority: TaskPriority
    completed_at: dt.datetime | None
    is_overdue: bool = Field(
        description="Derivado: vence antes de ahora y no está completada ni cancelada."
    )
    created_at: dt.datetime
    updated_at: dt.datetime


class TaskPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[TaskOut]
    total: int
    page: int
    page_size: int


class TaskBoard(BaseModel):
    """Tablero: todas las tareas abiertas y las cerradas en los últimos ``closed_days`` días."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    columns: dict[TaskStatus, list[TaskOut]]
    closed_days: int
    truncated: bool = Field(
        description="True si había más tareas que el máximo y se recortó la lista."
    )
