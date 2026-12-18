"""Contrato de proyectos y sus novedades."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.lookups import MemberRef
from app.schemas.money import MoneyOrZero, MoneyOut

ProjectStatus = Literal["planned", "active", "on_hold", "completed", "cancelled"]
TargetKind = Literal["budget", "fundraising_goal"]
PROJECT_STATUSES: tuple[ProjectStatus, ...] = (
    "planned",
    "active",
    "on_hold",
    "completed",
    "cancelled",
)
_OPEN: frozenset[str] = frozenset({"planned", "active", "on_hold"})


def is_open(status: str) -> bool:
    return status in _OPEN


class ProjectBody(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=160)]
    description: str | None = Field(default=None, max_length=4000)
    objective: str | None = Field(default=None, max_length=2000)
    owner_membership_id: uuid.UUID | None = None
    start_date: dt.date | None = None
    due_date: dt.date | None = None
    target_kind: TargetKind | None = None
    target_amount: MoneyOrZero | None = None

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El nombre no puede estar vacío.")
        return value.strip()

    @model_validator(mode="after")
    def _consistent(self) -> "ProjectBody":
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("La fecha límite no puede ser anterior al inicio.")
        if (self.target_kind is None) != (self.target_amount is None):
            raise ValueError("Indique el tipo de meta y su valor, o ninguno de los dos.")
        return self


class ProjectUpdateBody(BaseModel):
    """Novedad inmutable. Si ``status`` cambia, el proyecto adopta ese estado y la novedad lo registra."""

    body: Annotated[str, Field(min_length=1, max_length=4000)]
    status: ProjectStatus | None = None

    @field_validator("body")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("La novedad no puede estar vacía.")
        return value.strip()


class ProjectRef(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    name: str


class ProjectFinance(BaseModel):
    """Totales informativos de las obligaciones del proyecto (solo con ``finance:read``)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    committed: MoneyOut
    paid: MoneyOut
    balance: MoneyOut
    obligations_count: int


class ProjectOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    name: str
    description: str | None
    objective: str | None
    owner: MemberRef | None
    start_date: dt.date | None
    due_date: dt.date | None
    status: ProjectStatus
    target_kind: TargetKind | None
    target_amount: MoneyOut | None
    currency: Literal["COP"]
    archived: bool
    is_overdue: bool
    tasks_open: int
    tasks_total: int
    finance: ProjectFinance | None
    created_at: dt.datetime
    updated_at: dt.datetime


class ProjectUpdateOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    body: str
    status_snapshot: ProjectStatus
    author: str | None
    created_at: dt.datetime


class ProjectDetail(ProjectOut):
    updates: list[ProjectUpdateOut]


class ProjectPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[ProjectOut]
    total: int
    page: int
    page_size: int
