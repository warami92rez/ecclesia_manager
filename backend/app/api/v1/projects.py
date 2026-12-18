"""Proyectos: lista, detalle, novedades inmutables y archivo."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.repositories.projects import ProjectFilters
from app.schemas.common import Problem
from app.schemas.projects import (
    ProjectBody,
    ProjectDetail,
    ProjectPage,
    ProjectStatus,
    ProjectUpdateBody,
)
from app.services.projects import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])
_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": Problem},
    403: {"model": Problem},
    404: {"model": Problem},
    409: {"model": Problem},
    422: {"model": Problem},
}
Db = Annotated[Session, Depends(get_session)]
Reader = Annotated[AuthContext, Depends(require_permission(Permission.PROJECTS_READ))]
Writer = Annotated[AuthContext, Depends(require_permission(Permission.PROJECTS_WRITE))]


@router.get(
    "", response_model=ProjectPage, responses=_ERRORS, summary="Lista paginada de proyectos"
)
def list_projects(
    ctx: Reader,
    session: Db,
    status_: Annotated[list[ProjectStatus] | None, Query(alias="status")] = None,
    owner_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    include_archived: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ProjectPage:
    filters = ProjectFilters(
        statuses=tuple(status_ or ()),
        owner_membership_id=owner_id,
        query=(q or "").strip() or None,
        include_archived=include_archived,
    )
    return ProjectService(session).listing(ctx, filters, page=page, page_size=page_size)


@router.post(
    "",
    response_model=ProjectDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Crear un proyecto",
)
def create_project(ctx: Writer, session: Db, body: ProjectBody) -> ProjectDetail:
    return ProjectService(session).create(ctx, body)


@router.get(
    "/{project_id}",
    response_model=ProjectDetail,
    responses=_ERRORS,
    summary="Detalle de un proyecto con sus novedades",
)
def get_project(project_id: uuid.UUID, ctx: Reader, session: Db) -> ProjectDetail:
    return ProjectService(session).get(ctx, project_id)


@router.put(
    "/{project_id}", response_model=ProjectDetail, responses=_ERRORS, summary="Editar un proyecto"
)
def update_project(
    project_id: uuid.UUID, ctx: Writer, session: Db, body: ProjectBody
) -> ProjectDetail:
    return ProjectService(session).update(ctx, project_id, body)


@router.post(
    "/{project_id}/updates",
    response_model=ProjectDetail,
    status_code=status.HTTP_201_CREATED,
    responses=_ERRORS,
    summary="Publicar una novedad (inmutable); puede cambiar el estado del proyecto",
)
def post_project_update(
    project_id: uuid.UUID, ctx: Writer, session: Db, body: ProjectUpdateBody
) -> ProjectDetail:
    return ProjectService(session).add_update(ctx, project_id, body)


@router.post(
    "/{project_id}/archive",
    response_model=ProjectDetail,
    responses=_ERRORS,
    summary="Archivar un proyecto",
)
def archive_project(project_id: uuid.UUID, ctx: Writer, session: Db) -> ProjectDetail:
    return ProjectService(session).set_archived(ctx, project_id, archived=True)


@router.post(
    "/{project_id}/restore",
    response_model=ProjectDetail,
    responses=_ERRORS,
    summary="Restaurar un proyecto archivado",
)
def restore_project(project_id: uuid.UUID, ctx: Writer, session: Db) -> ProjectDetail:
    return ProjectService(session).set_archived(ctx, project_id, archived=False)
