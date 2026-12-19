"""Reuniones, participantes, acuerdos y su seguimiento (aislados por RLS)."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.orm import Session

from app.models import Agreement, AgreementUpdate, Meeting, MeetingParticipant, Task, User

PENDING_STATUSES = ("open", "in_progress")


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@dataclass(frozen=True)
class MeetingFilters:
    status: str | None = None
    query: str | None = None


@dataclass(frozen=True)
class AgreementFilters:
    statuses: tuple[str, ...] = ()
    owner_membership_id: uuid.UUID | None = None
    meeting_id: uuid.UUID | None = None
    overdue_before: dt.date | None = (
        None  # solo vencidos: fecha de hoy (ya calculada en la zona de la iglesia)
    )
    query: str | None = None


class MeetingRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ reuniones
    def get(self, meeting_id: uuid.UUID) -> Meeting | None:
        return self._s.scalar(select(Meeting).where(Meeting.id == meeting_id))

    def get_for_update(self, meeting_id: uuid.UUID) -> Meeting | None:
        return self._s.scalar(select(Meeting).where(Meeting.id == meeting_id).with_for_update())

    def add(self, meeting: Meeting) -> Meeting:
        self._s.add(meeting)
        self._s.flush()
        return meeting

    def page(
        self, filters: MeetingFilters, *, page: int, page_size: int
    ) -> tuple[list[Meeting], int]:
        conditions: list[ColumnElement[bool]] = []
        if filters.status:
            conditions.append(Meeting.status == filters.status)
        if filters.query:
            conditions.append(Meeting.title.ilike(_like(filters.query), escape="\\"))
        total = self._s.scalar(select(func.count()).select_from(Meeting).where(*conditions)) or 0
        stmt = (
            select(Meeting)
            .where(*conditions)
            .order_by(Meeting.held_at.desc(), Meeting.id)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def refs(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, Meeting]:
        if not ids:
            return {}
        return {m.id: m for m in self._s.scalars(select(Meeting).where(Meeting.id.in_(ids)))}

    def counts(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int, int]]:
        """(participantes, acuerdos, acuerdos pendientes) por reunión."""
        if not ids:
            return {}
        result = dict.fromkeys(ids, (0, 0, 0))
        people = self._s.execute(
            select(MeetingParticipant.meeting_id, func.count())
            .where(MeetingParticipant.meeting_id.in_(ids))
            .group_by(MeetingParticipant.meeting_id)
        ).all()
        for meeting_id, n in people:
            result[meeting_id] = (int(n), *result[meeting_id][1:])
        agreements = self._s.execute(
            select(
                Agreement.meeting_id,
                func.count(),
                func.count().filter(Agreement.status.in_(PENDING_STATUSES)),
            )
            .where(Agreement.meeting_id.in_(ids))
            .group_by(Agreement.meeting_id)
        ).all()
        for meeting_id, total, pending in agreements:
            result[meeting_id] = (result[meeting_id][0], int(total), int(pending))
        return result

    # ------------------------------------------------------------------ participantes
    def participants(self, meeting_id: uuid.UUID) -> list[MeetingParticipant]:
        stmt = (
            select(MeetingParticipant)
            .where(MeetingParticipant.meeting_id == meeting_id)
            .order_by(MeetingParticipant.created_at, MeetingParticipant.display_name)
        )
        return list(self._s.scalars(stmt))

    def replace_participants(
        self,
        organization_id: uuid.UUID,
        meeting_id: uuid.UUID,
        rows: list[tuple[uuid.UUID | None, str]],
    ) -> None:
        self._s.execute(
            delete(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting_id)
        )
        for membership_id, name in rows:
            self._s.add(
                MeetingParticipant(
                    organization_id=organization_id,
                    meeting_id=meeting_id,
                    membership_id=membership_id,
                    display_name=name,
                )
            )
        self._s.flush()

    # ------------------------------------------------------------------ acuerdos
    def agreement(self, agreement_id: uuid.UUID) -> Agreement | None:
        return self._s.scalar(select(Agreement).where(Agreement.id == agreement_id))

    def agreement_for_update(self, agreement_id: uuid.UUID) -> Agreement | None:
        return self._s.scalar(
            select(Agreement).where(Agreement.id == agreement_id).with_for_update()
        )

    def add_agreement(self, agreement: Agreement) -> Agreement:
        self._s.add(agreement)
        self._s.flush()
        return agreement

    def agreements_of(self, meeting_id: uuid.UUID) -> list[Agreement]:
        stmt = (
            select(Agreement)
            .where(Agreement.meeting_id == meeting_id)
            .order_by(Agreement.created_at, Agreement.id)
        )
        return list(self._s.scalars(stmt))

    def agreement_page(
        self, filters: AgreementFilters, *, page: int, page_size: int
    ) -> tuple[list[Agreement], int]:
        conditions: list[ColumnElement[bool]] = []
        if filters.statuses:
            conditions.append(Agreement.status.in_(filters.statuses))
        if filters.owner_membership_id is not None:
            conditions.append(Agreement.owner_membership_id == filters.owner_membership_id)
        if filters.meeting_id is not None:
            conditions.append(Agreement.meeting_id == filters.meeting_id)
        if filters.overdue_before is not None:
            conditions.append(Agreement.status.in_(PENDING_STATUSES))
            conditions.append(Agreement.due_date < filters.overdue_before)
        if filters.query:
            pattern = _like(filters.query)
            conditions.append(
                or_(
                    Agreement.title.ilike(pattern, escape="\\"),
                    Agreement.description.ilike(pattern, escape="\\"),
                )
            )
        total = self._s.scalar(select(func.count()).select_from(Agreement).where(*conditions)) or 0
        stmt = (
            select(Agreement)
            .where(*conditions)
            # Pendientes primero (por fecha límite, sin fecha al final), luego los cerrados.
            .order_by(
                Agreement.status.in_(PENDING_STATUSES).desc(),
                Agreement.due_date.asc().nulls_last(),
                Agreement.created_at.desc(),
                Agreement.id,
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def agreement_refs(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, Agreement]:
        if not ids:
            return {}
        stmt = select(Agreement).where(Agreement.id.in_(ids))
        return {a.id: a for a in self._s.scalars(stmt)}

    def tasks_of(self, agreement_ids: set[uuid.UUID]) -> dict[uuid.UUID, Task]:
        if not agreement_ids:
            return {}
        stmt = select(Task).where(Task.source_agreement_id.in_(agreement_ids))
        return {t.source_agreement_id: t for t in self._s.scalars(stmt) if t.source_agreement_id}

    # ------------------------------------------------------------------ seguimiento
    def add_update(self, update: AgreementUpdate) -> AgreementUpdate:
        self._s.add(update)
        self._s.flush()
        return update

    def updates(
        self, agreement_id: uuid.UUID, limit: int
    ) -> list[tuple[AgreementUpdate, str | None]]:
        stmt = (
            select(AgreementUpdate, User.full_name)
            .outerjoin(User, User.id == AgreementUpdate.created_by)
            .where(AgreementUpdate.agreement_id == agreement_id)
            .order_by(AgreementUpdate.created_at.desc(), AgreementUpdate.id)
            .limit(limit)
        )
        return [(u, name) for u, name in self._s.execute(stmt).all()]

    def approver_names(self, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not user_ids:
            return {}
        return dict(
            self._s.execute(select(User.id, User.full_name).where(User.id.in_(user_ids))).all()
        )
