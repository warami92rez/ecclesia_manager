"""Tareas: lista, tablero y cambios de estado."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_auth_context, require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.errors import AppError
from app.core.permissions import Permission
from app.repositories.tasks import TaskFilters
from app.schemas.common import Problem
from app.schemas.tasks import (
    DueFilter,
    TaskBoard,
    TaskBody,
    TaskOut,
    TaskPage,
    TaskPriority,
    TaskStatus,
    TaskStatusBody,
)
from app.services.tasks import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
# Ver tareas: todas (tasks:read) o solo las propias (tasks:read_own); el alcance lo aplica el servicio.
Viewer = Annotated[AuthContext, Depends(require_permission())]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.TASKS_WRITE))]


def _viewer(ctx: AuthContext) -> AuthContext:
    if not {Permission.TASKS_READ, Permission.TASKS_READ_OWN} & ctx.permissions:
        raise AppError(status_code=403, code="forbidden", title="Acceso denegado")
    return ctx


def _actor(ctx: AuthContext) -> AuthContext:
    """Quien edita: ``tasks:write`` (todas) o ``tasks:update_own`` (solo cambiar estado de las propias)."""
    if {Permission.TASKS_WRITE, Permission.TASKS_UPDATE_OWN} & ctx.permissions:
        return ctx
    raise AppError(status_code=403, code="forbidden", title="Acceso denegado")


def _filters(
    status_: list[TaskStatus] | None,
    assignee_id: uuid.UUID | None,
    priority: TaskPriority | None,
    category_id: uuid.UUID | None,
    due: DueFilter | None,
    q: str | None,
    project_id: uuid.UUID | None = None,
) -> TaskFilters:
    return TaskFilters(
        statuses=tuple(status_ or ()),
        assignee_membership_id=assignee_id,
        priority=priority,
        category_id=category_id,
        project_id=project_id,
        due=due,
        query=(q or "").strip() or None,
    )


@router.get(
    "", response_model=TaskPage, responses=_ERRORS, summary="Lista paginada de tareas con filtros"
)
def list_tasks(
    ctx: Viewer,
    session: Db,
    status_: Annotated[list[TaskStatus] | None, Query(alias="status")] = None,
    assignee_id: Annotated[uuid.UUID | None, Query()] = None,
    priority: Annotated[TaskPriority | None, Query()] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    due: Annotated[DueFilter | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    project_id: Annotated[uuid.UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> TaskPage:
    _viewer(ctx)
    return TaskService(session).listing(
        ctx,
        _filters(status_, assignee_id, priority, category_id, due, q, project_id),
        page=page,
        page_size=page_size,
    )


@router.get("/board", response_model=TaskBoard, responses=_ERRORS, summary="Tablero Kanban")
def task_board(
    ctx: Viewer,
    session: Db,
    assignee_id: Annotated[uuid.UUID | None, Query()] = None,
    priority: Annotated[TaskPriority | None, Query()] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    project_id: Annotated[uuid.UUID | None, Query()] = None,
) -> TaskBoard:
    _viewer(ctx)
    return TaskService(session).board(
        ctx, _filters(None, assignee_id, priority, category_id, None, q, project_id)
    )


@router.post(
    "",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear una tarea",
)
def create_task(ctx: Writer, session: Db, body: TaskBody) -> TaskOut:
    return TaskService(session).create(ctx, body)


@router.get("/{task_id}", response_model=TaskOut, responses=_ERRORS, summary="Detalle de una tarea")
def get_task(task_id: uuid.UUID, ctx: Viewer, session: Db) -> TaskOut:
    _viewer(ctx)
    return TaskService(session).get(ctx, task_id)


@router.put("/{task_id}", response_model=TaskOut, responses=_ERRORS, summary="Editar una tarea")
def update_task(task_id: uuid.UUID, ctx: Writer, session: Db, body: TaskBody) -> TaskOut:
    return TaskService(session).update(ctx, task_id, body)


@router.post(
    "/{task_id}/status",
    response_model=TaskOut,
    responses=_ERRORS,
    summary="Cambiar el estado de una tarea (reglas de transición en el servidor)",
)
def change_task_status(
    task_id: uuid.UUID,
    body: TaskStatusBody,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Db,
) -> TaskOut:
    if ctx.organization_id is None:
        raise AppError(
            status_code=403, code="organization_required", title="Seleccione una iglesia"
        )
    _actor(ctx)
    return TaskService(session).change_status(ctx, task_id, body.status)
