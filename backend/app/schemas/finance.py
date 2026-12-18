"""Contrato de finanzas: obligaciones y pagos (informativo, no es contabilidad)."""

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.money import Money, MoneyOut
from app.schemas.projects import ProjectRef

PaymentStatus = Literal["pending", "partial", "paid", "overdue", "cancelled"]
PAYMENT_STATUSES: tuple[PaymentStatus, ...] = ("pending", "partial", "paid", "overdue", "cancelled")
LifecycleStatus = Literal["active", "cancelled"]


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class ObligationBody(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    counterparty: str | None = Field(default=None, max_length=200)
    reference: str | None = Field(default=None, max_length=120)
    amount_total: Money
    due_date: dt.date
    project_id: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El título no puede estar vacío.")
        return value.strip()

    @field_validator("counterparty", "reference", "notes")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return _clean(value)


class PaymentBody(BaseModel):
    amount: Money
    paid_on: dt.date
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("reference", "notes")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return _clean(value)


class PaymentVoidBody(BaseModel):
    reason: Annotated[str, Field(min_length=1, max_length=500)]

    @field_validator("reason")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Indique el motivo de la anulación.")
        return value.strip()


class PaymentOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    amount: MoneyOut
    paid_on: dt.date
    reference: str | None
    notes: str | None
    voided: bool
    voided_at: dt.datetime | None
    void_reason: str | None
    registered_by: str | None
    created_at: dt.datetime


class ObligationOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    title: str
    counterparty: str | None
    reference: str | None
    amount_total: MoneyOut
    paid: MoneyOut
    balance: MoneyOut
    due_date: dt.date
    status: LifecycleStatus
    payment_status: PaymentStatus
    project: ProjectRef | None
    notes: str | None
    created_at: dt.datetime
    updated_at: dt.datetime


class ObligationDetail(ObligationOut):
    payments: list[PaymentOut]


class ObligationPage(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[ObligationOut]
    total: int
    page: int
    page_size: int


class FinanceSummary(BaseModel):
    """Cifras informativas de las obligaciones activas; no sustituyen a la contabilidad."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    open_balance: MoneyOut
    overdue_balance: MoneyOut
    overdue_count: int
    due_soon_count: int
    paid_this_month: MoneyOut
