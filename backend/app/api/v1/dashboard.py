"""Panel de inicio."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.context import AuthContext
from app.core.db import get_session
from app.core.permissions import Permission
from app.schemas.common import Problem
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummary,
    responses={401: {"model": Problem}, 403: {"model": Problem}},
    summary="Resumen del panel de inicio de la iglesia activa",
)
def dashboard_summary(
    ctx: Annotated[AuthContext, Depends(require_permission(Permission.DASHBOARD_READ))],
    session: Annotated[Session, Depends(get_session)],
) -> DashboardSummary:
    return DashboardService(session).summary(ctx)
