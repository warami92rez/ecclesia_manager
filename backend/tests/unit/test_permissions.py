"""La matriz rol x permiso se verifica contra una tabla escrita aparte (docs/01 §1.3 y D-03)."""

import pytest
from app.core.permissions import ROLE_PERMISSIONS, Permission, Role, permissions_for

P = Permission

EXPECTED: dict[str, set[str]] = {
    "church_admin": {p.value for p in Permission},
    "secretary": {
        "dashboard:read", "events:read", "events:write", "pastoral:read", "pastoral:write",
        "tasks:read", "tasks:write", "projects:read", "projects:write", "finance:read",
        "finance:write", "secretaria:read", "secretaria:write", "meetings:read",
        "meetings:write", "documents:read", "documents:write",
    },
    "pastor": {
        "dashboard:read", "events:read", "pastoral:read", "tasks:read", "projects:read",
        "finance:read", "secretaria:read", "meetings:read", "documents:read",
    },
    "treasurer": {
        "dashboard:read", "events:read", "tasks:read", "projects:read", "finance:read",
        "finance:write", "secretaria:read", "secretaria:write", "meetings:read",
        "documents:read", "documents:write",
    },
    "deacon": {
        "dashboard:read", "events:read", "tasks:read_own", "tasks:update_own", "meetings:read",
    },
    "viewer": {"dashboard:read", "events:read", "tasks:read", "projects:read", "meetings:read"},
}  # fmt: skip


@pytest.mark.parametrize("role", [r.value for r in Role])
def test_role_matches_expected_matrix(role: str) -> None:
    assert {p.value for p in permissions_for(role)} == EXPECTED[role]


def test_every_role_is_covered_by_the_expected_matrix() -> None:
    assert set(EXPECTED) == {r.value for r in Role} == {r.value for r in ROLE_PERMISSIONS}


def test_unknown_role_has_no_permissions() -> None:
    assert permissions_for("platform_admin") == frozenset()
    assert permissions_for("") == frozenset()


@pytest.mark.parametrize("role", ["secretary", "pastor", "treasurer", "deacon", "viewer"])
def test_only_church_admin_manages_users_audit_and_settings(role: str) -> None:
    perms = permissions_for(role)
    assert not {P.USERS_MANAGE, P.AUDIT_READ, P.SETTINGS_WRITE} & perms


@pytest.mark.parametrize("role", ["treasurer", "deacon", "viewer"])
def test_pastoral_family_is_restricted(role: str) -> None:
    assert not {P.PASTORAL_READ, P.PASTORAL_WRITE} & permissions_for(role)


def test_secretary_edits_pastoral_family_by_decision_d03() -> None:
    assert {P.PASTORAL_READ, P.PASTORAL_WRITE} <= permissions_for("secretary")
