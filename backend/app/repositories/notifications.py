"""Bandeja de notificaciones (aislada por RLS)."""

import datetime as dt
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Notification

MAX_LISTED = 100


class NotificationRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def insert_once(
        self,
        *,
        organization_id: uuid.UUID,
        recipient_membership_id: uuid.UUID,
        type_: str,
        title: str,
        body: str | None,
        entity_type: str | None,
        entity_id: uuid.UUID | None,
        dedupe_key: str,
    ) -> bool:
        """Inserta el aviso salvo que ya exista ``dedupe_key`` (idempotente). Devuelve True si se creó."""
        stmt = (
            insert(Notification)
            .values(
                organization_id=organization_id,
                recipient_membership_id=recipient_membership_id,
                type=type_,
                title=title,
                body=body,
                entity_type=entity_type,
                entity_id=entity_id,
                dedupe_key=dedupe_key,
            )
            .on_conflict_do_nothing(constraint="uq_notifications_org_dedupe")
            .returning(Notification.id)
        )
        return self._s.execute(stmt).first() is not None

    def listing(
        self, membership_id: uuid.UUID, *, unread_only: bool, hidden_types: tuple[str, ...]
    ) -> list[Notification]:
        stmt = select(Notification).where(Notification.recipient_membership_id == membership_id)
        if unread_only:
            stmt = stmt.where(Notification.read_at.is_(None))
        if hidden_types:
            stmt = stmt.where(Notification.type.not_in(hidden_types))
        return list(
            self._s.scalars(stmt.order_by(Notification.created_at.desc()).limit(MAX_LISTED))
        )

    def unread_count(self, membership_id: uuid.UUID, hidden_types: tuple[str, ...]) -> int:
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_membership_id == membership_id,
                Notification.read_at.is_(None),
            )
        )
        if hidden_types:
            stmt = stmt.where(Notification.type.not_in(hidden_types))
        return self._s.scalar(stmt) or 0

    def mark_read(
        self, membership_id: uuid.UUID, notification_id: uuid.UUID, now: dt.datetime
    ) -> bool:
        stmt = (
            update(Notification)
            .where(
                Notification.id == notification_id,
                Notification.recipient_membership_id == membership_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=now)
            .returning(Notification.id)
        )
        return self._s.execute(stmt).first() is not None

    def exists_for(self, membership_id: uuid.UUID, notification_id: uuid.UUID) -> bool:
        stmt = select(Notification.id).where(
            Notification.id == notification_id,
            Notification.recipient_membership_id == membership_id,
        )
        return self._s.scalar(stmt) is not None

    def mark_all_read(
        self, membership_id: uuid.UUID, now: dt.datetime, hidden_types: tuple[str, ...]
    ) -> int:
        stmt = (
            update(Notification)
            .where(
                Notification.recipient_membership_id == membership_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=now)
            .returning(Notification.id)
        )
        if hidden_types:
            stmt = stmt.where(Notification.type.not_in(hidden_types))
        return len(self._s.execute(stmt).all())
