"""Listas de apoyo para formularios."""

import uuid
from typing import Literal

from sqlalchemy.orm import Session

from app.repositories.lookups import LookupRepository
from app.repositories.organizations import OrganizationRepository
from app.schemas.lookups import CategoryOut, MemberOut, OrganizationSettingsOut


class LookupService:
    def __init__(self, session: Session) -> None:
        self._repo = LookupRepository(session)
        self._orgs = OrganizationRepository(session)

    def categories(self, scope: Literal["event", "task", "bill"]) -> list[CategoryOut]:
        return [
            CategoryOut(id=c.id, name=c.name, color=c.color) for c in self._repo.categories(scope)
        ]

    def members(self) -> list[MemberOut]:
        return [
            MemberOut(id=m.id, full_name=u.full_name, role=m.role) for m, u in self._repo.members()
        ]

    def settings(self, organization_id: uuid.UUID) -> OrganizationSettingsOut | None:
        found = self._orgs.settings_of(organization_id)
        if found is None:
            return None
        return OrganizationSettingsOut(
            timezone=found.timezone,
            reminder_time=found.reminder_time.strftime("%H:%M"),
            due_alert_offsets=sorted(found.due_alert_offsets, reverse=True),
        )
