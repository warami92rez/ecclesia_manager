"""Contrato de reuniones, actas y acuerdos."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.lookups import MemberRef
from app.schemas.tasks import TaskPriority, TaskStatus

MeetingStatus = Literal["draft", "approved"]
AgreementStatus = Literal["open", "in_progress", "completed", "cancelled"]
AGREEMENT_STATUSES: tuple[AgreementStatus, ...] = ("open", "in_progress", "completed", "cancelled")
MAX_PARTICIPANTS = 60


def _clean(value: str) -> str:
    return value.strip()


class ParticipantBody(BaseModel):
    """Una persona de la iglesia (``membership_id``) o un invitado sin cuenta (``display_name``)."""

    membership_id: uuid.UUID | None = None
    display_name: Annotated[str, Field(max_length=160)] | None = None

    @model_validator(mode="after")
    def _one_of(self) -> "ParticipantBody":
        name = (self.display_name or "").strip()
        if self.membership_id is None and not name:
            raise ValueError("Indique la persona de la iglesia o el nombre del invitado.")
        self.display_name = name or None
        return self


class MeetingBody(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    held_at: AwareDatetime
    development: str | None = Field(default=None, max_length=20000)
    decisions: str | None = Field(default=None, max_length=20000)
    participants: list[ParticipantBody] = Field(default_factory=list, max_length=MAX_PARTICIPANTS)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return _clean(value)


class AgreementBody(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: str | None = Field(default=None, max_length=4000)
    owner_membership_id: uuid.UUID | None = None
    due_date: dt.date | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return _clean(value)


class AgreementUpdateBody(BaseModel):
    """Seguimiento inmutable. Si ``status`` cambia, el acuerdo adopta ese estado y el seguimiento lo registra."""

    body: Annotated[str, Field(min_length=1, max_length=4000)]
    status: AgreementStatus | None = None

    @field_validator("body")
    @classmethod
    def _body(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El seguimiento no puede estar vacío.")
        return _clean(value)


class AgreementConvertBody(BaseModel):
    """Datos de la tarea que nace del acuerdo: título, responsable y fecha se copian del acuerdo."""

    category_id: uuid.UUID
    project_id: uuid.UUID | None = None
    priority: TaskPriority = "normal"


class MeetingRef(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str


class AgreementTaskRef(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    status: TaskStatus


class ParticipantOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    membership_id: uuid.UUID | None
    display_name: str


class AgreementOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    meeting: MeetingRef
    title: str
    description: str | None
    owner: MemberRef | None
    due_date: dt.date | None
    status: AgreementStatus
    is_overdue: bool = Field(
        description="Derivado: vence antes de hoy (zona de la iglesia) y sigue abierto o en curso."
    )
    task: AgreementTaskRef | None
    created_at: dt.datetime
    updated_at: dt.datetime


class AgreementUpdateOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    body: str
    status_snapshot: AgreementStatus
    author: str | None
    created_at: dt.datetime


class AgreementDetail(AgreementOut):
    updates: list[AgreementUpdateOut]


class AgreementPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[AgreementOut]
    total: int
    page: int
    page_size: int


class MeetingSummary(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    held_at: dt.datetime
    status: MeetingStatus
    participants_count: int
    agreements_count: int
    agreements_pending: int
    created_at: dt.datetime
    updated_at: dt.datetime


class MeetingDetail(MeetingSummary):
    development: str | None
    decisions: str | None
    approved_at: dt.datetime | None
    approved_by: str | None
    participants: list[ParticipantOut]
    agreements: list[AgreementOut]


class MeetingPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[MeetingSummary]
    total: int
    page: int
    page_size: int
