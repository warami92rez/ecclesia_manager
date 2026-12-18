"""Proyectos y novedades (aislados por RLS)."""

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import Obligation, Project, ProjectUpdate, Task, User
from app.repositories.balances import paid_of_obligation

OPEN_STATUSES = ("planned", "active", "on_hold")
TASK_OPEN = ("pending", "in_progress", "blocked")


@dataclass(frozen=True)
class ProjectFilters:
    statuses: tuple[str, ...] = ()
    owner_membership_id: uuid.UUID | None = None
    query: str | None = None
    include_archived: bool = False


def _conditions(filters: ProjectFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if not filters.include_archived:
        conditions.append(Project.archived_at.is_(None))
    if filters.statuses:
        conditions.append(Project.status.in_(filters.statuses))
    if filters.owner_membership_id is not None:
        conditions.append(Project.owner_membership_id == filters.owner_membership_id)
    if filters.query:
        pattern = (
            "%" + filters.query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        )
        conditions.append(Project.name.ilike(pattern, escape="\\"))
    return conditions


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, project_id: uuid.UUID) -> Project | None:
        return self._s.scalar(select(Project).where(Project.id == project_id))

    def add(self, project: Project) -> Project:
        self._s.add(project)
        self._s.flush()
        return project

    def name_taken(self, name: str, *, excluding: uuid.UUID | None = None) -> bool:
        stmt = select(Project.id).where(
            func.lower(Project.name) == name.lower(), Project.archived_at.is_(None)
        )
        if excluding is not None:
            stmt = stmt.where(Project.id != excluding)
        return self._s.scalar(stmt.limit(1)) is not None

    def page(
        self, filters: ProjectFilters, *, page: int, page_size: int
    ) -> tuple[list[Project], int]:
        conditions = _conditions(filters)
        total = self._s.scalar(select(func.count()).select_from(Project).where(*conditions)) or 0
        stmt = (
            select(Project)
            .where(*conditions)
            # Vigentes antes que archivados; abiertos primero (por fecha límite), luego los cerrados.
            .order_by(
                Project.archived_at.is_(None).desc(),
                Project.status.in_(OPEN_STATUSES).desc(),
                Project.due_date.asc().nulls_last(),
                Project.created_at.desc(),
                Project.id,
            )
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def open_projects(self, limit: int) -> tuple[list[Project], int]:
        """Proyectos no archivados y no cerrados (alimenta el panel de inicio)."""
        conditions = [Project.archived_at.is_(None), Project.status.in_(OPEN_STATUSES)]
        total = self._s.scalar(select(func.count()).select_from(Project).where(*conditions)) or 0
        stmt = (
            select(Project)
            .where(*conditions)
            .order_by(Project.due_date.asc().nulls_last(), Project.created_at.desc())
            .limit(limit)
        )
        return list(self._s.scalars(stmt)), total

    def refs(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, Project]:
        if not ids:
            return {}
        return {p.id: p for p in self._s.scalars(select(Project).where(Project.id.in_(ids)))}

    def task_counts(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
        """(abiertas, total) de tareas por proyecto; las canceladas no cuentan."""
        if not ids:
            return {}
        stmt = (
            select(
                Task.project_id,
                func.count().filter(Task.status.in_(TASK_OPEN)),
                func.count().filter(Task.status != "cancelled"),
            )
            .where(Task.project_id.in_(ids))
            .group_by(Task.project_id)
        )
        return {pid: (int(o), int(t)) for pid, o, t in self._s.execute(stmt).all() if pid}

    def finance_totals(self, ids: set[uuid.UUID]) -> dict[uuid.UUID, tuple[Decimal, Decimal, int]]:
        """(comprometido, pagado, n.º de obligaciones) por proyecto; las obligaciones canceladas no cuentan."""
        if not ids:
            return {}
        paid = paid_of_obligation()
        stmt = select(Obligation.project_id, Obligation.amount_total, paid).where(
            Obligation.project_id.in_(ids), Obligation.status == "active"
        )
        totals: dict[uuid.UUID, tuple[Decimal, Decimal, int]] = {}
        for project_id, amount, paid_amount in self._s.execute(stmt).all():
            if project_id is None:
                continue
            committed, paid_sum, count = totals.get(project_id, (Decimal(0), Decimal(0), 0))
            totals[project_id] = (committed + amount, paid_sum + paid_amount, count + 1)
        return totals

    # ------------------------------------------------------------------ novedades
    def add_update(self, update: ProjectUpdate) -> ProjectUpdate:
        self._s.add(update)
        self._s.flush()
        return update

    def updates(self, project_id: uuid.UUID, limit: int) -> list[tuple[ProjectUpdate, str | None]]:
        stmt = (
            select(ProjectUpdate, User.full_name)
            .outerjoin(User, User.id == ProjectUpdate.created_by)
            .where(ProjectUpdate.project_id == project_id)
            .order_by(ProjectUpdate.created_at.desc(), ProjectUpdate.id)
            .limit(limit)
        )
        return [(u, name) for u, name in self._s.execute(stmt).all()]
