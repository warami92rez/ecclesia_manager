"""GET /dashboard/summary: permisos por rol, aislamiento y honestidad (nunca cifras inventadas)."""

import pytest
from fastapi.testclient import TestClient

from tests.support import Seeder, login

pytestmark = pytest.mark.db

URL = "/api/v1/dashboard/summary"

# Widgets visibles por rol según la matriz de permisos (docs/01-analisis-producto.md §1.3 + D-03).
EXPECTED = {
    "church_admin": [
        "upcoming_events",
        "special_dates",
        "tasks",
        "projects",
        "due_commitments",
        "pending_utilities",
        "recent_activity",
    ],
    "secretary": [
        "upcoming_events",
        "special_dates",
        "tasks",
        "projects",
        "due_commitments",
        "pending_utilities",
    ],
    "pastor": [
        "upcoming_events",
        "special_dates",
        "tasks",
        "projects",
        "due_commitments",
        "pending_utilities",
    ],
    "treasurer": [
        "upcoming_events",
        "tasks",
        "projects",
        "due_commitments",
        "pending_utilities",
    ],
    "deacon": ["upcoming_events", "tasks"],
    "viewer": ["upcoming_events", "tasks", "projects"],
}


@pytest.mark.parametrize(("role", "keys"), EXPECTED.items())
def test_each_role_sees_only_its_widgets(
    client: TestClient, seed: Seeder, role: str, keys: list[str]
) -> None:
    org = seed.org()
    user = seed.member(org, role)
    login(client, user)
    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert [w["key"] for w in body["widgets"]] == keys


def test_no_module_exists_yet_so_no_widget_invents_figures(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    login(client, seed.member(org, "church_admin"))
    body = client.get(URL).json()
    assert body["widgets"], "el administrador debe ver widgets"
    for widget in body["widgets"]:
        assert widget["state"] == "unavailable"
        assert widget["count"] == 0
        assert widget["items"] == []


def test_summary_reports_the_church_timezone_and_a_timestamp(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    seed.execute("UPDATE organizations SET timezone = 'America/Bogota' WHERE id = :o", o=org.id)
    login(client, seed.member(org, "secretary"))
    body = client.get(URL).json()
    assert body["timezone"] == "America/Bogota"
    assert body["generated_at"].endswith(("Z", "+00:00"))


def test_summary_is_not_cacheable(client: TestClient, seed: Seeder) -> None:
    login(client, seed.member(seed.org(), "secretary"))
    assert client.get(URL).headers["cache-control"] == "no-store"


def test_user_without_active_organization_is_asked_to_choose(
    client: TestClient, seed: Seeder
) -> None:
    user = seed.user()
    seed.membership(seed.org(), user, "secretary")
    seed.membership(seed.org(), user, "viewer")  # dos iglesias: no hay activa tras el login
    me = login(client, user)
    assert me["organization"] is None
    response = client.get(URL)
    assert response.status_code == 403
    assert response.json()["code"] == "organization_required"


def test_summary_uses_the_timezone_of_the_active_church_only(
    client: TestClient, seed: Seeder
) -> None:
    mine = seed.org()
    other = seed.org()
    seed.execute("UPDATE organizations SET timezone = 'America/Lima' WHERE id = :o", o=other.id)
    seed.execute("UPDATE organizations SET timezone = 'America/Bogota' WHERE id = :o", o=mine.id)
    login(client, seed.member(mine, "secretary"))
    assert client.get(URL).json()["timezone"] == "America/Bogota"
