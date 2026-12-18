"""Reglas de recordatorio y consultas que alimentan la generación de avisos."""

import uuid
from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Event, Membership, ReminderRule, SpecialDate


class ReminderRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ reglas
    def offsets(
        self, *, event_ids: Iterable[uuid.UUID] = (), special_date_ids: Iterable[uuid.UUID] = ()
    ) -> dict[uuid.UUID, list[int]]:
        result: dict[uuid.UUID, list[int]] = {}
        event_ids, special_date_ids = list(event_ids), list(special_date_ids)
        if event_ids:
            for rule in self._s.scalars(
                select(ReminderRule).where(ReminderRule.event_id.in_(event_ids))
            ):
                if rule.event_id is not None:
                    result.setdefault(rule.event_id, []).append(rule.offset_days)
        if special_date_ids:
            rows = self._s.scalars(
                select(ReminderRule).where(ReminderRule.special_date_id.in_(special_date_ids))
            )
            for rule in rows:
                if rule.special_date_id is not None:
                    result.setdefault(rule.special_date_id, []).append(rule.offset_days)
        return {key: sorted(values, reverse=True) for key, values in result.items()}

    def replace(
        self,
        *,
        organization_id: uuid.UUID,
        offsets: list[int],
        event_id: uuid.UUID | None = None,
        special_date_id: uuid.UUID | None = None,
    ) -> None:
        """Sincroniza las reglas con ``offsets`` conservando las que ya existen.

        Las reglas vigentes no se recrean: conservan su ``created_at``, que impide disparar avisos anteriores a su
        creación (C-06).
        """
        stmt = select(ReminderRule)
        stmt = stmt.where(
            ReminderRule.event_id == event_id
            if event_id is not None
            else ReminderRule.special_date_id == special_date_id
        )
        existing = {rule.offset_days: rule for rule in self._s.scalars(stmt)}
        for offset, rule in existing.items():
            if offset not in offsets:
                self._s.execute(delete(ReminderRule).where(ReminderRule.id == rule.id))
        for offset in offsets:
            if offset not in existing:
                self._s.add(
                    ReminderRule(
                        organization_id=organization_id,
                        event_id=event_id,
                        special_date_id=special_date_id,
                        offset_days=offset,
                    )
                )
        self._s.flush()

    # ------------------------------------------------------------------ insumos del worker
    def event_rules(self) -> list[tuple[ReminderRule, Event]]:
        stmt = (
            select(ReminderRule, Event)
            .join(
                Event,
                (Event.id == ReminderRule.event_id)
                & (Event.organization_id == ReminderRule.organization_id),
            )
            .where(Event.status == "scheduled")
        )
        return [(rule, event) for rule, event in self._s.execute(stmt).all()]

    def special_date_rules(self) -> list[tuple[ReminderRule, SpecialDate]]:
        stmt = (
            select(ReminderRule, SpecialDate)
            .join(
                SpecialDate,
                (SpecialDate.id == ReminderRule.special_date_id)
                & (SpecialDate.organization_id == ReminderRule.organization_id),
            )
            .where(SpecialDate.archived_at.is_(None))
        )
        return [(rule, sd) for rule, sd in self._s.execute(stmt).all()]

    def active_memberships(self) -> list[Membership]:
        return list(self._s.scalars(select(Membership).where(Membership.status == "active")))
