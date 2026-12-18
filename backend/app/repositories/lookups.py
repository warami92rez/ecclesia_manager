"""Categorías y miembros de la iglesia activa (aisladas por RLS)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Membership, User


class LookupRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def categories(self, scope: str, *, include_archived: bool = False) -> list[Category]:
        stmt = select(Category).where(Category.scope == scope)
        if not include_archived:
            stmt = stmt.where(Category.archived_at.is_(None))
        return list(self._s.scalars(stmt.order_by(Category.sort_order, Category.name)))

    def category(self, category_id: uuid.UUID) -> Category | None:
        return self._s.scalar(select(Category).where(Category.id == category_id))

    def members(self) -> list[tuple[Membership, User]]:
        stmt = (
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.status == "active", User.status == "active")
            .order_by(User.full_name)
        )
        return [(m, u) for m, u in self._s.execute(stmt).all()]

    def active_member(self, membership_id: uuid.UUID) -> tuple[Membership, User] | None:
        stmt = (
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.id == membership_id, Membership.status == "active")
        )
        row = self._s.execute(stmt).first()
        return (row[0], row[1]) if row else None

    def member_names(self, membership_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not membership_ids:
            return {}
        stmt = (
            select(Membership.id, User.full_name)
            .join(User, User.id == Membership.user_id)
            .where(Membership.id.in_(membership_ids))
        )
        return dict(self._s.execute(stmt).all())

    def category_map(self, category_ids: set[uuid.UUID]) -> dict[uuid.UUID, Category]:
        if not category_ids:
            return {}
        stmt = select(Category).where(Category.id.in_(category_ids))
        return {c.id: c for c in self._s.scalars(stmt)}
