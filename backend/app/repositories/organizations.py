"""Lecturas de la iglesia activa (aisladas por RLS: solo se ve la organización del contexto)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Organization


class OrganizationRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def timezone_of(self, organization_id: uuid.UUID) -> str | None:
        return self._s.scalar(
            select(Organization.timezone).where(Organization.id == organization_id)
        )
