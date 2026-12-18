"""Contrato de la familia pastoral (permiso propio ``pastoral:*``; ADR-0018)."""

import calendar as _calendar
import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import clean_offsets

Relationship = Literal["pastor", "spouse", "child", "other"]
SpecialKind = Literal[
    "birthday", "wedding_anniversary", "ministry_anniversary", "recognition", "other"
]
Name = Annotated[str, Field(min_length=1, max_length=120)]


class PersonBody(BaseModel):
    display_name: Name
    relationship: Relationship

    @field_validator("display_name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El nombre no puede estar vacío.")
        return value.strip()


class PersonOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    display_name: str
    relationship: Relationship
    archived: bool


class SpecialDateBody(BaseModel):
    person_id: uuid.UUID | None = None
    kind: SpecialKind
    title: Annotated[str, Field(min_length=1, max_length=160)]
    month: int = Field(ge=1, le=12)
    day: int = Field(ge=1, le=31)
    year: int | None = Field(
        default=None,
        ge=1900,
        le=2200,
        description="Año de origen, opcional (privacidad: se recomienda omitirlo en menores).",
    )
    recurs_annually: bool = True
    reminder_offsets: list[int] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("reminder_offsets")
    @classmethod
    def _offsets(cls, value: list[int]) -> list[int]:
        return clean_offsets(value)

    @model_validator(mode="after")
    def _valid_day_and_year(self) -> "SpecialDateBody":
        # Año bisiesto de referencia: admite el 29 de febrero (D-04).
        if self.day > _calendar.monthrange(2000, self.month)[1]:
            raise ValueError("Ese mes no tiene ese día.")
        if not self.recurs_annually and self.year is None:
            raise ValueError("Una fecha que no se repite necesita su año.")
        return self


class SpecialDateOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    person_id: uuid.UUID | None
    person_name: str | None
    kind: SpecialKind
    title: str
    month: int
    day: int
    year: int | None
    recurs_annually: bool
    reminder_offsets: list[int]
    archived: bool
    next_date: dt.date | None = Field(
        description="Próxima vez que ocurre (null si ya pasó y no se repite)."
    )
    next_years: int | None = Field(
        description="Años que se cumplen en esa fecha, si se conoce el año de origen."
    )
