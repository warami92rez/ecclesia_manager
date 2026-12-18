"""Lecturas de la iglesia activa (aisladas por RLS: solo se ve la organización del contexto)."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Organization


@dataclass(frozen=True)
class OrganizationSettings:
    timezone: str
    reminder_time: dt.time
    due_alert_offsets: tuple[int, ...]


class OrganizationRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def timezone_of(self, organization_id: uuid.UUID) -> str | None:
        return self._s.scalar(
            select(Organization.timezone).where(Organization.id == organization_id)
        )

    def settings_of(self, organization_id: uuid.UUID) -> OrganizationSettings | None:
        row = self._s.execute(
            select(
                Organization.timezone, Organization.reminder_time, Organization.due_alert_offsets
            ).where(Organization.id == organization_id)
        ).first()
        if row is None:
            return None
        return OrganizationSettings(
            timezone=row.timezone,
            reminder_time=row.reminder_time,
            due_alert_offsets=tuple(row.due_alert_offsets),
        )
