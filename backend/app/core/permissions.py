"""RBAC: única fuente de verdad de rol → permisos (ADR-0007; matriz en docs/01-analisis-producto.md §1.3).

Los permisos se evalúan SIEMPRE en el backend; el frontend solo los recibe para adaptar la interfaz.
Denegar por defecto: un rol sin el permiso no accede, y un permiso desconocido es un error de programación.
"""

from enum import StrEnum


class Role(StrEnum):
    CHURCH_ADMIN = "church_admin"
    SECRETARY = "secretary"
    PASTOR = "pastor"
    TREASURER = "treasurer"
    DEACON = "deacon"
    VIEWER = "viewer"


class Permission(StrEnum):
    DASHBOARD_READ = "dashboard:read"
    EVENTS_READ = "events:read"
    EVENTS_WRITE = "events:write"
    PASTORAL_READ = "pastoral:read"
    PASTORAL_WRITE = "pastoral:write"
    TASKS_READ = "tasks:read"
    TASKS_READ_OWN = "tasks:read_own"
    TASKS_WRITE = "tasks:write"
    TASKS_UPDATE_OWN = "tasks:update_own"
    PROJECTS_READ = "projects:read"
    PROJECTS_WRITE = "projects:write"
    FINANCE_READ = "finance:read"
    FINANCE_WRITE = "finance:write"
    SECRETARIA_READ = "secretaria:read"
    SECRETARIA_WRITE = "secretaria:write"
    MEETINGS_READ = "meetings:read"
    MEETINGS_WRITE = "meetings:write"
    DOCUMENTS_READ = "documents:read"
    DOCUMENTS_WRITE = "documents:write"
    USERS_MANAGE = "users:manage"
    AUDIT_READ = "audit:read"
    SETTINGS_WRITE = "settings:write"


P = Permission

_READ_ALL = frozenset(
    {
        P.DASHBOARD_READ,
        P.EVENTS_READ,
        P.TASKS_READ,
        P.PROJECTS_READ,
        P.FINANCE_READ,
        P.SECRETARIA_READ,
        P.MEETINGS_READ,
        P.DOCUMENTS_READ,
    }
)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.CHURCH_ADMIN: frozenset(Permission),
    Role.SECRETARY: frozenset(
        {
            P.DASHBOARD_READ,
            P.EVENTS_READ,
            P.EVENTS_WRITE,
            # D-03 (respondida): Secretaría ve y edita la familia pastoral; permiso propio y revocable.
            P.PASTORAL_READ,
            P.PASTORAL_WRITE,
            P.TASKS_READ,
            P.TASKS_WRITE,
            P.PROJECTS_READ,
            P.PROJECTS_WRITE,
            P.FINANCE_READ,
            P.FINANCE_WRITE,
            P.SECRETARIA_READ,
            P.SECRETARIA_WRITE,
            P.MEETINGS_READ,
            P.MEETINGS_WRITE,
            P.DOCUMENTS_READ,
            P.DOCUMENTS_WRITE,
        }
    ),
    Role.PASTOR: _READ_ALL | {P.PASTORAL_READ},
    Role.TREASURER: frozenset(
        {
            P.DASHBOARD_READ,
            P.EVENTS_READ,
            P.TASKS_READ,
            P.PROJECTS_READ,
            P.FINANCE_READ,
            P.FINANCE_WRITE,
            P.SECRETARIA_READ,
            P.SECRETARIA_WRITE,
            P.MEETINGS_READ,
            P.DOCUMENTS_READ,
            P.DOCUMENTS_WRITE,
        }
    ),
    Role.DEACON: frozenset(
        {P.DASHBOARD_READ, P.EVENTS_READ, P.TASKS_READ_OWN, P.TASKS_UPDATE_OWN, P.MEETINGS_READ}
    ),
    Role.VIEWER: frozenset(
        {P.DASHBOARD_READ, P.EVENTS_READ, P.TASKS_READ, P.PROJECTS_READ, P.MEETINGS_READ}
    ),
}


def permissions_for(role: str) -> frozenset[Permission]:
    """Permisos del rol; un rol desconocido no tiene ninguno (deniega por defecto)."""
    try:
        return ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return frozenset()
