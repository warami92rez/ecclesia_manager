"""Proyectos: CRUD, novedades inmutables y totales informativos (J-01 a J-04)."""

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.context import AuthContext
from app.core.permissions import Permission
from app.models import Project, ProjectUpdate
from app.repositories.lookups import LookupRepository
from app.repositories.projects import OPEN_STATUSES, ProjectFilters, ProjectRepository
from app.schemas.lookups import MemberRef
from app.schemas.projects import (
    ProjectBody,
    ProjectDetail,
    ProjectFinance,
    ProjectOut,
    ProjectPage,
    ProjectUpdateBody,
    ProjectUpdateOut,
)
from app.services.audit import AuditService
from app.services.calendar import Clock
from app.services.common import conflict, invalid, not_found, require_org
from app.services.payments import local_today

MAX_PAGE_SIZE = 100
DETAIL_UPDATES = 50


class ProjectService:
    def __init__(self, session: Session, now: Clock | None = None) -> None:
        self._s = session
        self._projects = ProjectRepository(session)
        self._lookups = LookupRepository(session)
        self._audit = AuditService(session)
        self._now = now or utcnow

    # ------------------------------------------------------------------ escritura
    def create(self, ctx: AuthContext, body: ProjectBody) -> ProjectDetail:
        organization_id = require_org(ctx)
        self._check(body)
        project = self._projects.add(
            Project(
                organization_id=organization_id,
                created_by=ctx.user_id,
                status="planned",
                **self._fields(body),
            )
        )
        self._record(ctx, "project.created", project)
        return self._detail(ctx, project)

    def update(self, ctx: AuthContext, project_id: uuid.UUID, body: ProjectBody) -> ProjectDetail:
        project = self._load(project_id)
        self._check(body, excluding=project.id)
        for name, value in self._fields(body).items():
            setattr(project, name, value)
        self._s.flush()
        self._record(ctx, "project.updated", project)
        return self._detail(ctx, project)

    def set_archived(
        self, ctx: AuthContext, project_id: uuid.UUID, *, archived: bool
    ) -> ProjectDetail:
        project = self._load(project_id)
        if archived and project.archived_at is None:
            project.archived_at = self._now()
        elif not archived and project.archived_at is not None:
            if self._projects.name_taken(project.name, excluding=project.id):
                conflict(
                    "project_name_taken",
                    "Ya existe un proyecto activo con ese nombre",
                    "Renombre el otro proyecto antes de restaurar este.",
                )
            project.archived_at = None
        self._s.flush()
        self._record(ctx, "project.archived" if archived else "project.restored", project)
        return self._detail(ctx, project)

    def add_update(
        self, ctx: AuthContext, project_id: uuid.UUID, body: ProjectUpdateBody
    ) -> ProjectDetail:
        project = self._load(project_id)
        previous = project.status
        if body.status is not None and body.status != previous:
            project.status = body.status
        self._projects.add_update(
            ProjectUpdate(
                organization_id=project.organization_id,
                project_id=project.id,
                body=body.body,
                status_snapshot=project.status,
                created_by=ctx.user_id,
            )
        )
        self._s.flush()
        extra = {"from": previous, "to": project.status} if previous != project.status else {}
        self._record(ctx, "project.update_posted", project, extra)
        return self._detail(ctx, project)

    # ------------------------------------------------------------------ lectura
    def get(self, ctx: AuthContext, project_id: uuid.UUID) -> ProjectDetail:
        return self._detail(ctx, self._load(project_id))

    def listing(
        self, ctx: AuthContext, filters: ProjectFilters, *, page: int, page_size: int
    ) -> ProjectPage:
        page, page_size = max(page, 1), min(max(page_size, 1), MAX_PAGE_SIZE)
        rows, total = self._projects.page(filters, page=page, page_size=page_size)
        return ProjectPage(items=self._outs(ctx, rows), total=total, page=page, page_size=page_size)

    def open_for_dashboard(self, ctx: AuthContext, limit: int) -> tuple[list[ProjectOut], int]:
        rows, total = self._projects.open_projects(limit)
        return self._outs(ctx, rows), total

    # ------------------------------------------------------------------ internos
    def _load(self, project_id: uuid.UUID) -> Project:
        project = self._projects.get(project_id)
        if project is None:
            not_found("project_not_found", "Proyecto no encontrado")
        return project

    def _check(self, body: ProjectBody, *, excluding: uuid.UUID | None = None) -> None:
        if body.owner_membership_id is not None and (
            self._lookups.active_member(body.owner_membership_id) is None
        ):
            invalid("invalid_owner", "Responsable no válido", "Elija una persona de la iglesia.")
        if self._projects.name_taken(body.name, excluding=excluding):
            conflict(
                "project_name_taken",
                "Ya existe un proyecto con ese nombre",
                "Elija otro nombre o archive el anterior.",
            )

    @staticmethod
    def _fields(body: ProjectBody) -> dict[str, object]:
        return {
            "name": body.name,
            "description": body.description,
            "objective": body.objective,
            "owner_membership_id": body.owner_membership_id,
            "start_date": body.start_date,
            "due_date": body.due_date,
            "target_kind": body.target_kind,
            "target_amount": body.target_amount,
        }

    def _outs(self, ctx: AuthContext, projects: list[Project]) -> list[ProjectOut]:
        ids = {p.id for p in projects}
        names = self._lookups.member_names(
            {p.owner_membership_id for p in projects if p.owner_membership_id}
        )
        counts = self._projects.task_counts(ids)
        money = (
            self._projects.finance_totals(ids)
            if Permission.FINANCE_READ in ctx.permissions
            else None
        )
        today = local_today(self._s, require_org(ctx), self._now())
        outs: list[ProjectOut] = []
        for p in projects:
            owner = p.owner_membership_id
            tasks_open, tasks_total = counts.get(p.id, (0, 0))
            finance: ProjectFinance | None = None
            if money is not None:
                committed, paid, n = money.get(p.id, (Decimal(0), Decimal(0), 0))
                finance = ProjectFinance(
                    committed=committed,
                    paid=paid,
                    balance=max(committed - paid, Decimal(0)),
                    obligations_count=n,
                )
            outs.append(
                ProjectOut(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    objective=p.objective,
                    owner=MemberRef(id=owner, full_name=names[owner])
                    if owner and owner in names
                    else None,
                    start_date=p.start_date,
                    due_date=p.due_date,
                    status=p.status,
                    target_kind=p.target_kind,
                    target_amount=p.target_amount,
                    currency="COP",
                    archived=p.archived_at is not None,
                    is_overdue=p.status in OPEN_STATUSES
                    and p.due_date is not None
                    and p.due_date < today,
                    tasks_open=tasks_open,
                    tasks_total=tasks_total,
                    finance=finance,
                    created_at=p.created_at,
                    updated_at=p.updated_at,
                )
            )
        return outs

    def _detail(self, ctx: AuthContext, project: Project) -> ProjectDetail:
        base = self._outs(ctx, [project])[0]
        updates = [
            ProjectUpdateOut(
                id=u.id,
                body=u.body,
                status_snapshot=u.status_snapshot,
                author=name,
                created_at=u.created_at,
            )
            for u, name in self._projects.updates(project.id, DETAIL_UPDATES)
        ]
        return ProjectDetail(**base.model_dump(), updates=updates)

    def _record(
        self,
        ctx: AuthContext,
        action: str,
        project: Project,
        extra: dict[str, str] | None = None,
    ) -> None:
        self._audit.record(
            organization_id=project.organization_id,
            actor_user_id=ctx.user_id,
            action=action,
            entity_type="project",
            entity_id=project.id,
            metadata=extra or {},
            ip=ctx.ip,
            request_id=ctx.request_id,
        )
