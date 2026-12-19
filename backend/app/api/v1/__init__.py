from fastapi import APIRouter

from app.api.v1 import (
    auth,
    calendar,
    dashboard,
    finance,
    lookups,
    meetings,
    notifications,
    pastoral,
    projects,
    secretaria,
    settings,
    system,
    tasks,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(dashboard.router)
api_router.include_router(lookups.router)
api_router.include_router(calendar.router)
api_router.include_router(pastoral.router)
api_router.include_router(tasks.router)
api_router.include_router(notifications.router)
api_router.include_router(projects.router)
api_router.include_router(finance.router)
api_router.include_router(secretaria.router)
api_router.include_router(meetings.router)
api_router.include_router(settings.router)
