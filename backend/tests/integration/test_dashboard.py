"""GET /dashboard/summary: permisos por rol, aislamiento y honestidad (nunca cifras inventadas)."""

import datetime as dt
from zoneinfo import ZoneInfo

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


IMPLEMENTED = {
    "upcoming_events",
    "special_dates",
    "tasks",
    "projects",
    "due_commitments",
    "pending_utilities",
}  # Fases 4 y 5; lo demás (actividad reciente) llega en la Fase 6


def test_modules_that_do_not_exist_yet_never_invent_figures(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    login(client, seed.member(org, "church_admin"))
    body = client.get(URL).json()
    assert body["widgets"], "el administrador debe ver widgets"
    for widget in body["widgets"]:
        if widget["key"] in IMPLEMENTED:
            assert widget["state"] == "empty", widget[
                "key"
            ]  # el módulo existe pero no hay registros
        else:
            assert widget["state"] == "unavailable", widget["key"]
        assert widget["count"] == 0
        assert widget["items"] == []


def _utc(days: float) -> str:
    return (dt.datetime.now(dt.UTC) + dt.timedelta(days=days)).isoformat()


def test_widgets_show_real_records_of_the_active_church_only(
    client: TestClient, seed: Seeder
) -> None:
    mine, other = seed.org(), seed.org()
    user = seed.member(mine, "secretary")
    event_cat, task_cat = seed.category(mine, "event", "Culto"), seed.category(mine, "task", "Aseo")
    other_cat = seed.category(other, "event")
    seed.execute(
        "INSERT INTO events (organization_id, title, category_id, starts_at, timezone, created_by) VALUES "
        "(:o, 'Culto próximo', :c, now() + interval '2 days', 'America/Bogota', :u), "
        "(:o, 'Culto lejano', :c, now() + interval '40 days', 'America/Bogota', :u)",
        o=mine.id, c=event_cat, u=user.id,
    )  # fmt: skip
    seed.execute(
        "INSERT INTO events (organization_id, title, category_id, starts_at, timezone, created_by) VALUES "
        "(:o, 'De otra iglesia', :c, now() + interval '2 days', 'America/Bogota', :u)",
        o=other.id, c=other_cat, u=user.id,
    )  # fmt: skip
    seed.execute(
        "INSERT INTO tasks (organization_id, title, category_id, created_by, due_at) VALUES "
        "(:o, 'Vencida', :c, :u, now() - interval '1 day'), (:o, 'Al día', :c, :u, now() + interval '5 days')",
        o=mine.id, c=task_cat, u=user.id,
    )  # fmt: skip
    login(client, user)
    widgets = {w["key"]: w for w in client.get(URL).json()["widgets"]}
    events = widgets["upcoming_events"]
    assert (events["state"], events["count"]) == ("ready", 1)
    assert [i["title"] for i in events["items"]] == ["Culto próximo"]
    assert events["items"][0]["href"] == "/calendario"
    tasks = widgets["tasks"]
    assert (tasks["state"], tasks["count"], tasks["overdue_count"]) == ("ready", 2, 1)
    assert [i["title"] for i in tasks["items"]] == ["Vencida", "Al día"]
    assert tasks["items"][0]["detail"] == "Vencida"


def test_task_widget_for_a_deacon_counts_only_their_own_tasks(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    user = seed.user()
    membership = seed.membership(org, user, "deacon")
    category = seed.category(org, "task")
    seed.execute(
        "INSERT INTO tasks (organization_id, title, category_id, created_by, assignee_membership_id) VALUES "
        "(:o, 'Mía', :c, :u, :m), (:o, 'Ajena', :c, :u, NULL)",
        o=org.id, c=category, u=user.id, m=membership,
    )  # fmt: skip
    login(client, user)
    tasks = next(w for w in client.get(URL).json()["widgets"] if w["key"] == "tasks")
    assert (tasks["count"], [i["title"] for i in tasks["items"]]) == (1, ["Mía"])


def test_special_dates_widget_is_minimal_and_only_for_pastoral_readers(
    client: TestClient, seed: Seeder
) -> None:
    org = seed.org()
    user = seed.member(org, "secretary")
    today = dt.datetime.now(dt.UTC).astimezone(ZoneInfo("America/Bogota")).date() + dt.timedelta(
        days=3
    )
    seed.execute(
        "INSERT INTO special_dates (organization_id, kind, title, month, day, year, created_by) "
        "VALUES (:o, 'birthday', 'Cumpleaños pastoral', :m, :d, 1980, :u)",
        o=org.id, m=today.month, d=today.day, u=user.id,
    )  # fmt: skip
    login(client, user)
    widget = next(w for w in client.get(URL).json()["widgets"] if w["key"] == "special_dates")
    assert (widget["state"], widget["count"]) == ("ready", 1)
    item = widget["items"][0]
    assert item["title"] == "Cumpleaños pastoral" and item["date"] == today.isoformat()
    assert item["detail"] == f"{today.year - 1980} años"
    client.cookies.clear()
    login(client, seed.member(org, "viewer"))
    body = client.get(URL)
    assert "special_dates" not in [w["key"] for w in body.json()["widgets"]]
    assert "Cumpleaños pastoral" not in body.text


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
