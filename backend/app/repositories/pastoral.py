"""Familia pastoral (aislada por RLS; el acceso lo restringe el permiso ``pastoral:*`` en el servicio)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PeopleRecord, SpecialDate


class PastoralRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def person(self, person_id: uuid.UUID) -> PeopleRecord | None:
        return self._s.scalar(select(PeopleRecord).where(PeopleRecord.id == person_id))

    def people(self, *, include_archived: bool) -> list[PeopleRecord]:
        stmt = select(PeopleRecord)
        if not include_archived:
            stmt = stmt.where(PeopleRecord.archived_at.is_(None))
        return list(self._s.scalars(stmt.order_by(PeopleRecord.display_name)))

    def add_person(self, person: PeopleRecord) -> PeopleRecord:
        self._s.add(person)
        self._s.flush()
        return person

    def special_date(self, special_date_id: uuid.UUID) -> SpecialDate | None:
        return self._s.scalar(select(SpecialDate).where(SpecialDate.id == special_date_id))

    def special_dates(self, *, include_archived: bool) -> list[SpecialDate]:
        stmt = select(SpecialDate)
        if not include_archived:
            stmt = stmt.where(SpecialDate.archived_at.is_(None))
        return list(
            self._s.scalars(stmt.order_by(SpecialDate.month, SpecialDate.day, SpecialDate.title))
        )

    def add_special_date(self, special_date: SpecialDate) -> SpecialDate:
        self._s.add(special_date)
        self._s.flush()
        return special_date

    def person_names(self, person_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not person_ids:
            return {}
        stmt = select(PeopleRecord.id, PeopleRecord.display_name).where(
            PeopleRecord.id.in_(person_ids)
        )
        return dict(self._s.execute(stmt).all())
