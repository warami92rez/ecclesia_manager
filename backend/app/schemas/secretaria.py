"""Contrato de Secretaría: facturas de servicios recurrentes y puntuales."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.finance import PaymentOut, PaymentStatus
from app.schemas.lookups import CategoryRef
from app.schemas.money import Money, MoneyOut

SeriesStatus = Literal["active", "paused", "ended"]


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class RecurringBillBody(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    provider: str | None = Field(default=None, max_length=200)
    category_id: uuid.UUID
    day_of_month: Annotated[int, Field(ge=1, le=31, description="Día de vencimiento de cada mes.")]
    start_date: dt.date
    end_date: dt.date | None = None
    expected_amount: Money | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("provider", "notes")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return _clean(value)

    @model_validator(mode="after")
    def _dates(self) -> "RecurringBillBody":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("La fecha final no puede ser anterior al inicio.")
        return self


class RecurringBillStatusBody(BaseModel):
    status: SeriesStatus


class RecurringBillOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    provider: str | None
    category: CategoryRef
    day_of_month: int
    start_date: dt.date
    end_date: dt.date | None
    expected_amount: MoneyOut | None
    status: SeriesStatus
    notes: str | None
    created_at: dt.datetime
    updated_at: dt.datetime


class BillBody(BaseModel):
    """Factura puntual. ``amount`` vacío = «valor por confirmar»: no admite pagos hasta registrarlo."""

    title: Annotated[str, Field(min_length=1, max_length=200)]
    provider: str | None = Field(default=None, max_length=200)
    category_id: uuid.UUID
    invoice_number: str | None = Field(default=None, max_length=80)
    period_start: dt.date | None = None
    period_end: dt.date | None = None
    due_date: dt.date
    amount: Money | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("provider", "invoice_number", "notes")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return _clean(value)

    @model_validator(mode="after")
    def _period(self) -> "BillBody":
        if (self.period_start is None) != (self.period_end is None):
            raise ValueError("Indique el inicio y el fin del periodo, o ninguno de los dos.")
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("El fin del periodo no puede ser anterior a su inicio.")
        return self


class BillUpdateBody(BaseModel):
    """Edición de una factura. El periodo no cambia; sí el valor facturado, el vencimiento y los datos de la factura."""

    title: Annotated[str, Field(min_length=1, max_length=200)]
    provider: str | None = Field(default=None, max_length=200)
    category_id: uuid.UUID
    invoice_number: str | None = Field(default=None, max_length=80)
    due_date: dt.date
    amount: Money | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("provider", "invoice_number", "notes")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return _clean(value)


class BillOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    recurring_bill_id: uuid.UUID | None
    title: str
    provider: str | None
    category: CategoryRef
    invoice_number: str | None
    period_start: dt.date
    period_end: dt.date
    due_date: dt.date
    amount: MoneyOut | None
    amount_pending: bool
    expected_amount: MoneyOut | None
    paid: MoneyOut
    balance: MoneyOut | None
    status: Literal["active", "cancelled"]
    payment_status: PaymentStatus
    notes: str | None
    created_at: dt.datetime
    updated_at: dt.datetime


class BillDetail(BillOut):
    payments: list[PaymentOut]


class BillPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[BillOut]
    total: int
    page: int
    page_size: int


class GenerationOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    created: int
