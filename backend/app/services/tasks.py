"""Tareas: CRUD, transiciones de estado y filtros (K-01 a K-06)."""

import datetime as dt
import uuid
from dataclasses import replace

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.errors import AppError
from app.core.permissions import Permission
from app.models import Task
from app.repositories.lookups import LookupRepository
from app.repositories.meetings import MeetingRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.projects import ProjectRepository
from app.repositories.tasks import OPEN_STATUSES, TaskFilters, TaskRepository
from app.schemas.lookups import CategoryRef, MemberRef
from app.schemas.projects import ProjectRef
from app.schemas.tasks import (
    STATUSES,
    AgreementRef,
    TaskBoard,
    TaskBody,
    TaskOut,
    TaskPage,
    TaskStatus,
)
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, invalid, not_found, require_org

BOARD_LIMIT = 500
BOARD_CLOSED_DAYS = 30
MAX_PAGE_SIZE = 100

# Transiciones permitidas (regla de negocio en backend). Reabrir lleva a «en curso» (completada) o «pendiente» (cancelada).
TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"in_progress", "blocked", "completed", "cancelled"}),
    "in_progress": frozenset({"pending", "blocked", "completed", "cancelled"}),
    "blocked": frozenset({"pending", "in_progress", "completed", "cancelled"}),
    "completed": frozenset({"in_progress"}),
    "cancelled": frozenset({"pending"}),
}


class TaskService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._tasks = TaskRepository(session)
        self._lookups = LookupRepository(session)
        self._notifications = NotificationRepository(session)
        self._projects = ProjectRepository(session)
        self._meetings = MeetingRepository(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ alcance por permiso
    @staticmethod
    def _only_own(ctx: AuthContext) -> uuid.UUID | None:
        """Quien solo tiene ``tasks:read_own`` ve únicamente las tareas que se le asignaron."""
        if Permission.TASKS_READ in ctx.permissions:
            return None
        if ctx.membership_id is None:
            raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
        return ctx.membership_id

    def _readable(self, ctx: AuthContext, task_id: uuid.UUID) -> Task:
        task = self._tasks.get(task_id)
        own = self._only_own(ctx)
        # Para quien no puede verla, la tarea «no existe» (no se revela su existencia).
        if task is None or (own is not None and task.assignee_membership_id != own):
            not_found("task_not_found", "Tarea no encontrada")
        return task

    # ------------------------------------------------------------------ escritura
    def create(
        self,
        ctx: AuthContext,
        body: TaskBody,
        *,
        source_agreement_id: uuid.UUID | None = None,
    ) -> TaskOut:
        organization_id = require_org(ctx)
        self._check_refs(body)
        task = self._tasks.add(
            Task(
                organization_id=organization_id,
                created_by=ctx.user_id,
                status="pending",
                source_agreement_id=source_agreement_id,
                **self._fields(body),
            )
        )
        self._notify_assignment(ctx, task)
        self._record(ctx, "task.created", task)
        return self._out(task)

    def update(self, ctx: AuthContext, task_id: uuid.UUID, body: TaskBody) -> TaskOut:
        task = self._readable(ctx, task_id)
        self._check_refs(body)
        for name, value in self._fields(body).items():
            setattr(task, name, value)
        self._s.flush()
        self._notify_assignment(ctx, task)
        self._record(ctx, "task.updated", task)
        return self._out(task)

    def change_status(self, ctx: AuthContext, task_id: uuid.UUID, target: TaskStatus) -> TaskOut:
        task = self._readable(ctx, task_id)
        if task.status == target:
            return self._out(task)
        if target not in TRANSITIONS[task.status]:
            conflict(
                "invalid_status_transition",
                "Ese cambio de estado no está permitido",
                f"No se puede pasar de «{task.status}» a «{target}».",
            )
        previous = task.status
        task.status = target
        task.completed_at = self._now() if target == "completed" else None
        self._s.flush()
        self._record(ctx, "task.status_changed", task, {"from": previous, "to": target})
        return self._out(task)

    # ------------------------------------------------------------------ lectura
    def get(self, ctx: AuthContext, task_id: uuid.UUID) -> TaskOut:
        return self._out(self._readable(ctx, task_id))

    def listing(
        self,
        ctx: AuthContext,
        filters: TaskFilters,
        *,
        page: int,
        page_size: int,
    ) -> TaskPage:
        page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
        scoped = self._scoped(ctx, filters)
        rows, total = self._tasks.page(scoped, self._now(), page=max(page, 1), page_size=page_size)
        return TaskPage(items=self._outs(rows), total=total, page=max(page, 1), page_size=page_size)

    def board(self, ctx: AuthContext, filters: TaskFilters) -> TaskBoard:
        scoped = self._scoped(ctx, filters)
        closed_since = self._now() - dt.timedelta(days=BOARD_CLOSED_DAYS)
        rows, truncated = self._tasks.board(scoped, closed_since, limit=BOARD_LIMIT)
        columns: dict[TaskStatus, list[TaskOut]] = {status: [] for status in STATUSES}
        for out in self._outs(rows):
            columns[out.status].append(out)
        return TaskBoard(columns=columns, closed_days=BOARD_CLOSED_DAYS, truncated=truncated)

    def summary(self, ctx: AuthContext) -> tuple[int, int]:
        """(abiertas, vencidas) dentro del alcance del usuario; alimenta el panel de inicio."""
        return self._tasks.count_open_and_overdue(self._now(), self._only_own(ctx))

    def overdue_first(self, ctx: AuthContext, limit: int) -> list[TaskOut]:
        scoped = self._scoped(ctx, TaskFilters(statuses=OPEN_STATUSES))
        rows, _ = self._tasks.page(scoped, self._now(), page=1, page_size=limit)
        return self._outs(rows)

    # ------------------------------------------------------------------ internos
    def _scoped(self, ctx: AuthContext, filters: TaskFilters) -> TaskFilters:
        own = self._only_own(ctx)
        if own is None:
            return filters
        return replace(filters, only_assigned_to=own)

    def _check_refs(self, body: TaskBody) -> None:
        category = self._lookups.category(body.category_id)
        if category is None or category.scope != "task" or category.archived_at is not None:
            invalid(
                "invalid_category", "Categoría no válida", "Elija una categoría de tareas activa."
            )
        if body.assignee_membership_id is not None and (
            self._lookups.active_member(body.assignee_membership_id) is None
        ):
            invalid("invalid_assignee", "Responsable no válido", "Elija una persona de la iglesia.")
        if body.project_id is not None:
            project = self._projects.get(body.project_id)
            if project is None or project.archived_at is not None:
                invalid("invalid_project", "Proyecto no válido", "Elija un proyecto activo.")

    @staticmethod
    def _fields(body: TaskBody) -> dict[str, object]:
        return {
            "title": body.title,
            "description": body.description,
            "observations": body.observations,
            "category_id": body.category_id,
            "assignee_membership_id": body.assignee_membership_id,
            "project_id": body.project_id,
            "starts_at": body.starts_at,
            "due_at": body.due_at,
            "priority": body.priority,
        }

    def _notify_assignment(self, ctx: AuthContext, task: Task) -> None:
        """Avisa a la persona asignada (no a quien se asigna a sí misma). Idempotente por tarea y persona."""
        assignee = task.assignee_membership_id
        if assignee is None or assignee == ctx.membership_id:
            return
        self._notifications.insert_once(
            organization_id=task.organization_id,
            recipient_membership_id=assignee,
            type_="task_assigned",
            title="Le asignaron una tarea",
            body=task.title,
            entity_type="task",
            entity_id=task.id,
            dedupe_key=f"task_assigned:{task.id}:{assignee}",
        )

    def _outs(self, tasks: list[Task]) -> list[TaskOut]:
        categories = self._lookups.category_map({t.category_id for t in tasks})
        names = self._lookups.member_names(
            {t.assignee_membership_id for t in tasks if t.assignee_membership_id}
        )
        projects = self._projects.refs({t.project_id for t in tasks if t.project_id})
        agreements = self._meetings.agreement_refs(
            {t.source_agreement_id for t in tasks if t.source_agreement_id}
        )
        now = self._now()
        outs: list[TaskOut] = []
        for task in tasks:
            category = categories[task.category_id]
            assignee = task.assignee_membership_id
            project = projects.get(task.project_id) if task.project_id else None
            agreement = (
                agreements.get(task.source_agreement_id) if task.source_agreement_id else None
            )
            outs.append(
                TaskOut(
                    id=task.id,
                    title=task.title,
                    description=task.description,
                    observations=task.observations,
                    category=CategoryRef(id=category.id, name=category.name, color=category.color),
                    assignee=MemberRef(id=assignee, full_name=names[assignee])
                    if assignee and assignee in names
                    else None,
                    project=ProjectRef(id=project.id, name=project.name) if project else None,
                    agreement=AgreementRef(
                        id=agreement.id, title=agreement.title, meeting_id=agreement.meeting_id
                    )
                    if agreement
                    else None,
                    starts_at=task.starts_at,
                    due_at=task.due_at,
                    status=task.status,
                    priority=task.priority,
                    completed_at=task.completed_at,
                    is_overdue=task.status in OPEN_STATUSES
                    and task.due_at is not None
                    and task.due_at < now,
                    created_at=task.created_at,
                    updated_at=task.updated_at,
                )
            )
        return outs

    def _out(self, task: Task) -> TaskOut:
        return self._outs([task])[0]

    def _record(
        self, ctx: AuthContext, action: str, task: Task, extra: dict[str, str] | None = None
    ) -> None:
        self._audit.record(
            organization_id=task.organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type="task",
            entity_id=task.id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
