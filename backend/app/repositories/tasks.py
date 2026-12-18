"""Tareas (aisladas por RLS)."""

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.models import Task

OPEN_STATUSES = ("pending", "in_progress", "blocked")


@dataclass(frozen=True)
class TaskFilters:
    statuses: tuple[str, ...] = ()
    assignee_membership_id: uuid.UUID | None = None
    priority: str | None = None
    category_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    due: str | None = None  # overdue | upcoming | none
    query: str | None = None
    only_assigned_to: uuid.UUID | None = None  # alcance de quien solo ve las suyas (tasks:read_own)


def _conditions(filters: TaskFilters, now: dt.datetime) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.statuses:
        conditions.append(Task.status.in_(filters.statuses))
    if filters.assignee_membership_id is not None:
        conditions.append(Task.assignee_membership_id == filters.assignee_membership_id)
    if filters.only_assigned_to is not None:
        conditions.append(Task.assignee_membership_id == filters.only_assigned_to)
    if filters.priority:
        conditions.append(Task.priority == filters.priority)
    if filters.category_id is not None:
        conditions.append(Task.category_id == filters.category_id)
    if filters.project_id is not None:
        conditions.append(Task.project_id == filters.project_id)
    if filters.due == "overdue":
        conditions.append(Task.status.in_(OPEN_STATUSES))
        conditions.append(Task.due_at < now)
    elif filters.due == "upcoming":
        conditions.append(Task.status.in_(OPEN_STATUSES))
        conditions.append(Task.due_at >= now)
    elif filters.due == "none":
        conditions.append(Task.due_at.is_(None))
    if filters.query:
        pattern = (
            "%" + filters.query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        )
        conditions.append(
            or_(
                Task.title.ilike(pattern, escape="\\"), Task.description.ilike(pattern, escape="\\")
            )
        )
    return conditions


class TaskRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, task_id: uuid.UUID) -> Task | None:
        return self._s.scalar(select(Task).where(Task.id == task_id))

    def add(self, task: Task) -> Task:
        self._s.add(task)
        self._s.flush()
        return task

    def page(
        self, filters: TaskFilters, now: dt.datetime, *, page: int, page_size: int
    ) -> tuple[list[Task], int]:
        conditions = _conditions(filters, now)
        total = self._s.scalar(select(func.count()).select_from(Task).where(*conditions)) or 0
        stmt = (
            select(Task)
            .where(*conditions)
            # Las que vencen antes primero; sin vencimiento al final; desempate estable.
            .order_by(Task.due_at.asc().nulls_last(), Task.created_at.desc(), Task.id)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return list(self._s.scalars(stmt)), total

    def board(
        self, filters: TaskFilters, closed_since: dt.datetime, *, limit: int
    ) -> tuple[list[Task], bool]:
        now = closed_since  # no se usa el filtro de vencimiento en el tablero
        conditions = _conditions(filters, now)
        conditions.append(
            or_(
                Task.status.in_(OPEN_STATUSES),
                Task.updated_at >= closed_since,
            )
        )
        stmt = (
            select(Task)
            .where(*conditions)
            .order_by(Task.due_at.asc().nulls_last(), Task.created_at.desc(), Task.id)
            .limit(limit + 1)
        )
        rows = list(self._s.scalars(stmt))
        return rows[:limit], len(rows) > limit

    def open_with_due_date(self) -> list[Task]:
        """Tareas abiertas, con responsable y vencimiento: insumo de los avisos de vencimiento."""
        stmt = select(Task).where(
            Task.status.in_(OPEN_STATUSES),
            Task.due_at.is_not(None),
            Task.assignee_membership_id.is_not(None),
        )
        return list(self._s.scalars(stmt))

    def count_open_and_overdue(
        self, now: dt.datetime, only_assigned_to: uuid.UUID | None
    ) -> tuple[int, int]:
        scope: list[ColumnElement[bool]] = [Task.status.in_(OPEN_STATUSES)]
        if only_assigned_to is not None:
            scope.append(Task.assignee_membership_id == only_assigned_to)
        open_count = self._s.scalar(select(func.count()).select_from(Task).where(*scope)) or 0
        overdue = (
            self._s.scalar(select(func.count()).select_from(Task).where(*scope, Task.due_at < now))
            or 0
        )
        return open_count, overdue
