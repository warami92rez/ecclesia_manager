"""Contrato de la bandeja de notificaciones."""

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict

NotificationType = Literal[
    "event_reminder",
    "special_date_reminder",
    "task_assigned",
    "task_due",
    "obligation_due",
    "bill_due",
]


class NotificationOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: uuid.UUID
    type: NotificationType
    title: str
    body: str | None
    entity_type: Literal["event", "special_date", "task", "obligation", "bill"] | None
    entity_id: uuid.UUID | None
    read: bool
    created_at: dt.datetime


class NotificationList(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    items: list[NotificationOut]
    unread_count: int


class MarkedReadOut(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    marked: int
