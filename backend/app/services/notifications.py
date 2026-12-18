"""Bandeja de notificaciones de la persona autenticada."""

import uuid

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.permissions import Permission
from app.repositories.notifications import NotificationRepository
from app.schemas.notifications import MarkedReadOut, NotificationList, NotificationOut
from app.services.calendar import Clock
from app.services.common import not_found, require_org


def _hidden_types(ctx: AuthContext) -> tuple[str, ...]:
    """Cada aviso exige el permiso de su módulo hoy (ADR-0018 para lo pastoral), aunque el rol haya cambiado."""
    needed = {
        "special_date_reminder": Permission.PASTORAL_READ,
        "obligation_due": Permission.FINANCE_READ,
        "bill_due": Permission.SECRETARIA_READ,
    }
    return tuple(kind for kind, permission in needed.items() if permission not in ctx.permissions)


class NotificationService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._repo = NotificationRepository(session)
        self._now = now or utcnow

    def _membership(self, ctx: AuthContext) -> uuid.UUID:
        require_org(ctx)
        if ctx.membership_id is None:
            not_found("membership_not_found", "Membresía no encontrada")
        return ctx.membership_id

    def listing(self, ctx: AuthContext, *, unread_only: bool) -> NotificationList:
        membership_id = self._membership(ctx)
        hidden = _hidden_types(ctx)
        rows = self._repo.listing(membership_id, unread_only=unread_only, hidden_types=hidden)
        return NotificationList(
            items=[
                NotificationOut(
                    id=row.id,
                    type=row.type,
                    title=row.title,
                    body=row.body,
                    entity_type=row.entity_type,
                    entity_id=row.entity_id,
                    read=row.read_at is not None,
                    created_at=row.created_at,
                )
                for row in rows
            ],
            unread_count=self._repo.unread_count(membership_id, hidden),
        )

    def unread_count(self, ctx: AuthContext) -> int:
        return self._repo.unread_count(self._membership(ctx), _hidden_types(ctx))

    def mark_read(self, ctx: AuthContext, notification_id: uuid.UUID) -> None:
        membership_id = self._membership(ctx)
        if not self._repo.exists_for(membership_id, notification_id):
            not_found("notification_not_found", "Notificación no encontrada")
        self._repo.mark_read(
            membership_id, notification_id, self._now()
        )  # ya leída: no es un error

    def mark_all_read(self, ctx: AuthContext) -> MarkedReadOut:
        marked = self._repo.mark_all_read(self._membership(ctx), self._now(), _hidden_types(ctx))
        return MarkedReadOut(marked=marked)
