"""Listas de apoyo para formularios."""

from typing import Literal

from sqlalchemy.orm import Session

from app.repositories.lookups import LookupRepository
from app.schemas.lookups import CategoryOut, MemberOut


class LookupService:
    def __init__(self, session: Session) -> None:
        self._repo = LookupRepository(session)

    def categories(self, scope: Literal["event", "task"]) -> list[CategoryOut]:
        return [
            CategoryOut(id=c.id, name=c.name, color=c.color) for c in self._repo.categories(scope)
        ]

    def members(self) -> list[MemberOut]:
        return [
            MemberOut(id=m.id, full_name=u.full_name, role=m.role) for m, u in self._repo.members()
        ]
