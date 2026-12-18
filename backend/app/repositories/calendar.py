"""Eventos y excepciones de ocurrencia (aislados por RLS)."""

import datetime as dt
import uuid

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.models import Event, EventException


class CalendarRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, event_id: uuid.UUID) -> Event | None:
        return self._s.scalar(select(Event).where(Event.id == event_id))

    def add(self, event: Event) -> Event:
        self._s.add(event)
        self._s.flush()
        return event

    def candidates(
        self, window_start: dt.datetime, window_end: dt.datetime, category_id: uuid.UUID | None
    ) -> list[Event]:
        """Eventos no cancelados que podrían tener ocurrencias en la ventana (se afina al expandir)."""
        end_of_single = func.coalesce(Event.ends_at, Event.starts_at)
        stmt = select(Event).where(
            Event.status != "cancelled",
            Event.starts_at < window_end,
            or_(Event.recurrence_rule.is_not(None), end_of_single >= window_start),
        )
        if category_id is not None:
            stmt = stmt.where(Event.category_id == category_id)
        return list(self._s.scalars(stmt.order_by(Event.starts_at)))

    def cancelled_starts(self, event_ids: list[uuid.UUID]) -> set[tuple[uuid.UUID, dt.datetime]]:
        if not event_ids:
            return set()
        stmt = select(EventException.event_id, EventException.original_start).where(
            EventException.event_id.in_(event_ids), EventException.kind == "cancelled"
        )
        return {(event_id, start) for event_id, start in self._s.execute(stmt).all()}

    def has_exception(self, event_id: uuid.UUID, original_start: dt.datetime) -> bool:
        stmt = select(EventException.id).where(
            EventException.event_id == event_id, EventException.original_start == original_start
        )
        return self._s.scalar(stmt) is not None

    def add_exception(
        self,
        *,
        organization_id: uuid.UUID,
        event_id: uuid.UUID,
        original_start: dt.datetime,
        user_id: uuid.UUID,
    ) -> None:
        self._s.add(
            EventException(
                organization_id=organization_id,
                event_id=event_id,
                original_start=original_start,
                created_by=user_id,
            )
        )
        self._s.flush()

    def delete_exceptions(self, event_id: uuid.UUID) -> None:
        self._s.execute(delete(EventException).where(EventException.event_id == event_id))
