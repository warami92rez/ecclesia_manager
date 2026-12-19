"""Administración de la iglesia: ajustes, personas con acceso y categorías (aisladas por RLS)."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import AuditLog, Category, Membership, Organization, User


@dataclass(frozen=True)
class MemberRow:
    membership: Membership
    user: User


class AdminRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    # ------------------------------------------------------------------ ajustes
    def organization(self, organization_id: uuid.UUID) -> Organization | None:
        return self._s.scalar(select(Organization).where(Organization.id == organization_id))

    # ------------------------------------------------------------------ personas
    def members(self) -> list[MemberRow]:
        stmt = (
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .order_by(Membership.status, User.full_name)
        )
        return [MemberRow(m, u) for m, u in self._s.execute(stmt).all()]

    def member(self, membership_id: uuid.UUID, *, for_update: bool = False) -> MemberRow | None:
        stmt = (
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.id == membership_id)
        )
        if for_update:
            stmt = stmt.with_for_update(of=Membership)
        row = self._s.execute(stmt).first()
        return MemberRow(row[0], row[1]) if row else None

    def invite(
        self,
        *,
        email: str,
        full_name: str,
        role: str,
        password_hash: str,
        token_hash: bytes,
        expires_at: dt.datetime,
    ) -> uuid.UUID:
        """Crea la cuenta y su membresía con un enlace de un solo uso (función SECURITY DEFINER, ADR-0020)."""
        user_id: uuid.UUID = self._s.execute(
            text("SELECT admin_invite_user(:e, :n, :r, :p, :h, :x)"),
            {
                "e": email,
                "n": full_name,
                "r": role,
                "p": password_hash,
                "h": token_hash,
                "x": expires_at,
            },
        ).scalar_one()
        return user_id

    def membership_of_user(self, user_id: uuid.UUID) -> Membership | None:
        return self._s.scalar(select(Membership).where(Membership.user_id == user_id))

    # ------------------------------------------------------------------ categorías
    def categories(self, scope: str | None) -> list[Category]:
        stmt = select(Category)
        if scope:
            stmt = stmt.where(Category.scope == scope)
        return list(
            self._s.scalars(stmt.order_by(Category.scope, Category.sort_order, Category.name))
        )

    def category(self, category_id: uuid.UUID) -> Category | None:
        return self._s.scalar(select(Category).where(Category.id == category_id))

    def category_name_taken(
        self, scope: str, name: str, *, excluding: uuid.UUID | None = None
    ) -> bool:
        stmt = select(Category.id).where(
            Category.scope == scope, func.lower(Category.name) == name.lower()
        )
        if excluding is not None:
            stmt = stmt.where(Category.id != excluding)
        return self._s.scalar(stmt.limit(1)) is not None

    def add_category(self, category: Category) -> Category:
        self._s.add(category)
        self._s.flush()
        return category

    # ------------------------------------------------------------------ actividad reciente
    def recent_audit(
        self, limit: int, actions: tuple[str, ...]
    ) -> list[tuple[AuditLog, str | None]]:
        stmt = (
            select(AuditLog, User.full_name)
            .outerjoin(User, User.id == AuditLog.actor_user_id)
            .where(AuditLog.action.in_(actions))
            .order_by(AuditLog.created_at.desc(), AuditLog.id)
            .limit(limit)
        )
        return [(a, name) for a, name in self._s.execute(stmt).all()]
