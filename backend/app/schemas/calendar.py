"""Contrato del calendario: eventos, recurrencia y ocurrencias expandidas (ADR-0009)."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.recurrence import Frequency, MonthlyMode
from app.schemas.common import clean_offsets
from app.schemas.lookups import CategoryRef, MemberRef

EventStatus = Literal["scheduled", "completed", "cancelled"]
Title = Annotated[str, Field(min_length=1, max_length=200)]


class RecurrenceBody(BaseModel):
    """Repetición de un evento. El backend la convierte a RRULE y es el único que expande ocurrencias."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    frequency: Frequency
    interval: int = Field(default=1, ge=1, le=12)
    weekdays: list[int] = Field(
        default_factory=list,
        description="Solo semanal. 0 = lunes … 6 = domingo; vacío = día del inicio.",
    )
    monthly_mode: MonthlyMode = MonthlyMode.MONTH_DAY
    until: dt.date | None = Field(default=None, description="Último día (inclusive, fecha local).")
    count: int | None = Field(default=None, ge=1, le=1000)


class EventBody(BaseModel):
    title: Title
    description: str | None = Field(default=None, max_length=4000)
    category_id: uuid.UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime | None = None
    all_day: bool = False
    responsible_membership_id: uuid.UUID | None = None
    recurrence: RecurrenceBody | None = None
    reminder_offsets: list[int] = Field(
        default_factory=list, description="Días de anticipación: 30, 14, 7, 1 o 0 (el mismo día)."
    )

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("reminder_offsets")
    @classmethod
    def _offsets(cls, value: list[int]) -> list[int]:
        return clean_offsets(value)

    @model_validator(mode="after")
    def _ends_after_start(self) -> "EventBody":
        if self.ends_at is not None and self.ends_at < self.starts_at:
            raise ValueError("El fin no puede ser anterior al inicio.")
        return self


class EventOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    description: str | None
    category: CategoryRef
    starts_at: dt.datetime
    ends_at: dt.datetime | None
    all_day: bool
    timezone: str
    recurrence: RecurrenceBody | None
    responsible: MemberRef | None
    status: EventStatus
    reminder_offsets: list[int]
    created_at: dt.datetime
    updated_at: dt.datetime


class OccurrenceOut(BaseModel):
    """Una ocurrencia concreta (ya expandida). ``original_start`` la identifica dentro de su serie."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    event_id: uuid.UUID
    original_start: dt.datetime
    title: str
    category_id: uuid.UUID
    category_name: str
    color: str | None
    starts_at: dt.datetime
    ends_at: dt.datetime | None
    all_day: bool
    is_recurring: bool
    status: Literal["scheduled", "completed"]
    responsible_name: str | None


class SpecialDateOccurrenceOut(BaseModel):
    """Fecha pastoral en el calendario. Solo se incluye para quien tiene ``pastoral:read`` (ADR-0018)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    special_date_id: uuid.UUID
    title: str
    kind: str
    date: dt.date
    years: int | None


class CalendarOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    range_start: dt.datetime
    range_end: dt.datetime
    timezone: str
    occurrences: list[OccurrenceOut]
    special_dates: list[SpecialDateOccurrenceOut]


class CancelOccurrenceBody(BaseModel):
    original_start: AwareDatetime
