"""Calendario por la API: CRUD, recurrencia, cancelaciones, permisos y aislamiento entre iglesias."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.support import SeededOrg, Seeder, login, write_headers

pytestmark = pytest.mark.db


def event_body(category_id: uuid.UUID, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": "Culto dominical",
        "category_id": str(category_id),
        "starts_at": "2026-03-01T10:00:00-05:00",
        "ends_at": "2026-03-01T12:00:00-05:00",
        "reminder_offsets": [],
    }
    body.update(overrides)
    return body


class World:
    def __init__(self, client: TestClient, seed: Seeder, role: str = "secretary") -> None:
        self.client = client
        self.seed = seed
        self.org: SeededOrg = seed.org()
        self.category = seed.category(self.org, "event", "Culto")
        self.user = seed.member(self.org, role)
        self.me = login(client, self.user)
        self.h = write_headers(self.me)

    def post(self, url: str, body: Any = None) -> Any:
        return self.client.post(url, json=body if body is not None else {}, headers=self.h)

    def put(self, url: str, body: Any) -> Any:
        return self.client.put(url, json=body, headers=self.h)

    def create(self, **overrides: Any) -> dict[str, Any]:
        response = self.post("/api/v1/events", event_body(self.category, **overrides))
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created

    def occurrences(self, start: str, end: str, **params: Any) -> dict[str, Any]:
        response = self.client.get(
            "/api/v1/calendar/occurrences", params={"from": start, "to": end, **params}
        )
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body


@pytest.fixture
def w(client: TestClient, seed: Seeder) -> World:
    return World(client, seed)


MARCH = ("2026-03-01T00:00:00-05:00", "2026-04-01T00:00:00-05:00")


def test_create_and_read_a_single_event(w: World) -> None:
    created = w.create(description="Servicio", reminder_offsets=[1, 7, 7])
    assert created["status"] == "scheduled"
    assert created["timezone"] == "America/Bogota"
    assert created["recurrence"] is None
    assert created["reminder_offsets"] == [7, 1]
    assert created["category"]["name"] == "Culto"
    again = w.client.get(f"/api/v1/events/{created['id']}").json()
    assert again["title"] == "Culto dominical"
    occurrences = w.occurrences(*MARCH)["occurrences"]
    assert [o["title"] for o in occurrences] == ["Culto dominical"]
    assert occurrences[0]["is_recurring"] is False


def test_weekly_series_is_expanded_by_the_backend(w: World) -> None:
    w.create(recurrence={"frequency": "weekly", "weekdays": [6]})
    got = w.occurrences(*MARCH)["occurrences"]
    assert [o["starts_at"][:10] for o in got] == [
        "2026-03-01",
        "2026-03-08",
        "2026-03-15",
        "2026-03-22",
        "2026-03-29",
    ]
    assert all(o["is_recurring"] for o in got)


def test_cancelling_one_occurrence_keeps_the_rest(w: World) -> None:
    created = w.create(recurrence={"frequency": "weekly"})
    target = w.occurrences(*MARCH)["occurrences"][1]
    response = w.post(
        f"/api/v1/events/{created['id']}/occurrences/cancel",
        {"original_start": target["original_start"]},
    )
    assert response.status_code == 200, response.text
    days = [o["starts_at"][:10] for o in w.occurrences(*MARCH)["occurrences"]]
    assert "2026-03-08" not in days and "2026-03-15" in days and len(days) == 4
    again = w.post(
        f"/api/v1/events/{created['id']}/occurrences/cancel",
        {"original_start": target["original_start"]},
    )
    assert again.status_code == 409
    assert again.json()["code"] == "occurrence_already_cancelled"


def test_cannot_cancel_an_occurrence_that_does_not_exist_in_the_series(w: World) -> None:
    created = w.create(recurrence={"frequency": "weekly"})
    response = w.post(
        f"/api/v1/events/{created['id']}/occurrences/cancel",
        {"original_start": "2026-03-02T10:00:00-05:00"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "occurrence_not_found"


def test_occurrence_cancel_requires_a_recurring_event(w: World) -> None:
    created = w.create()
    response = w.post(
        f"/api/v1/events/{created['id']}/occurrences/cancel",
        {"original_start": created["starts_at"]},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "event_not_recurring"


def test_cancelling_the_series_removes_it_from_the_calendar(w: World) -> None:
    created = w.create(recurrence={"frequency": "weekly"})
    assert w.post(f"/api/v1/events/{created['id']}/cancel").json()["status"] == "cancelled"
    assert w.occurrences(*MARCH)["occurrences"] == []
    # Un evento cancelado ya no se edita.
    response = w.put(f"/api/v1/events/{created['id']}", event_body(w.category))
    assert response.status_code == 409
    assert response.json()["code"] == "event_cancelled"


def test_editing_the_series_replaces_it_and_drops_stale_cancellations(w: World) -> None:
    created = w.create(recurrence={"frequency": "weekly"})
    first = w.occurrences(*MARCH)["occurrences"][0]
    w.post(
        f"/api/v1/events/{created['id']}/occurrences/cancel",
        {"original_start": first["original_start"]},
    )
    updated = w.put(
        f"/api/v1/events/{created['id']}",
        event_body(
            w.category,
            title="Culto de oración",
            starts_at="2026-03-02T19:00:00-05:00",
            ends_at=None,
            recurrence={"frequency": "weekly"},
        ),
    )
    assert updated.status_code == 200, updated.text
    got = w.occurrences(*MARCH)["occurrences"]
    assert {o["title"] for o in got} == {"Culto de oración"}
    assert got[0]["starts_at"].startswith(
        "2026-03-03T00:00:00"
    )  # 19:00 Bogotá = 00:00 UTC del día siguiente
    assert len(got) == 5  # el cambio de serie descarta la cancelación anterior


def test_complete_and_reopen_a_single_event(w: World) -> None:
    created = w.create()
    done = w.post(f"/api/v1/events/{created['id']}/complete")
    assert done.json()["status"] == "completed"
    assert w.occurrences(*MARCH)["occurrences"][0]["status"] == "completed"
    assert w.post(f"/api/v1/events/{created['id']}/reopen").json()["status"] == "scheduled"
    assert w.post(f"/api/v1/events/{created['id']}/reopen").status_code == 409


def test_a_recurring_event_cannot_be_marked_attended(w: World) -> None:
    created = w.create(recurrence={"frequency": "weekly"})
    response = w.post(f"/api/v1/events/{created['id']}/complete")
    assert response.status_code == 409
    assert response.json()["code"] == "recurring_event_cannot_be_completed"


def test_all_day_events_are_normalised_to_local_midnight(w: World) -> None:
    created = w.create(
        all_day=True, starts_at="2026-03-05T15:45:00-05:00", ends_at="2026-03-06T08:00:00-05:00"
    )
    assert created["starts_at"].startswith("2026-03-05T05:00:00")  # 00:00 en Bogotá
    assert created["ends_at"].startswith("2026-03-06T05:00:00")


def test_category_filter(w: World) -> None:
    other = w.seed.category(w.org, "event", "Reunión")
    w.create()
    w.post("/api/v1/events", event_body(other, title="Reunión de líderes"))
    only = w.occurrences(*MARCH, category_id=str(other))["occurrences"]
    assert [o["title"] for o in only] == ["Reunión de líderes"]


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"reminder_offsets": [3]}, "validation_error"),
        ({"title": "   "}, "validation_error"),
        ({"ends_at": "2026-02-28T10:00:00-05:00"}, "validation_error"),
        ({"starts_at": "2026-03-01T10:00:00"}, "validation_error"),  # sin zona horaria
        (
            {"recurrence": {"frequency": "weekly", "count": 3, "until": "2027-01-01"}},
            "invalid_recurrence",
        ),
        ({"recurrence": {"frequency": "weekly", "until": "2026-02-01"}}, "invalid_recurrence"),
        ({"recurrence": {"frequency": "monthly", "weekdays": [1]}}, "invalid_recurrence"),
        ({"recurrence": {"frequency": "weekly", "interval": 99}}, "validation_error"),
    ],
)
def test_invalid_events_are_rejected(w: World, overrides: dict[str, Any], code: str) -> None:
    response = w.post("/api/v1/events", event_body(w.category, **overrides))
    assert response.status_code == 422, response.text
    assert response.json()["code"] == code


def test_category_must_be_an_active_event_category_of_the_same_church(w: World) -> None:
    other_org = w.seed.org()
    foreign = w.seed.category(other_org, "event")
    task_category = w.seed.category(w.org, "task")
    archived = w.seed.category(w.org, "event")
    w.seed.execute("UPDATE categories SET archived_at = now() WHERE id = :i", i=archived)
    for category in (foreign, task_category, archived, uuid.uuid4()):
        response = w.post("/api/v1/events", event_body(category))
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "invalid_category"


def test_responsible_must_be_an_active_member_of_the_same_church(w: World) -> None:
    other = w.seed.org()
    stranger = w.seed.membership(other, w.seed.user(), "secretary")
    revoked = w.seed.membership(w.org, w.seed.user(), "deacon", status="revoked")
    for membership in (stranger, revoked, uuid.uuid4()):
        response = w.post(
            "/api/v1/events", event_body(w.category, responsible_membership_id=str(membership))
        )
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_responsible"
    mine = w.seed.membership(w.org, w.seed.user(full_name="Ana Pérez"), "deacon")
    ok = w.post("/api/v1/events", event_body(w.category, responsible_membership_id=str(mine)))
    assert ok.status_code == 201
    assert ok.json()["responsible"]["full_name"] == "Ana Pérez"


def test_range_is_validated_and_bounded(w: World) -> None:
    for start, end, code in (
        ("2026-03-02T00:00:00-05:00", "2026-03-01T00:00:00-05:00", "invalid_range"),
        ("2026-01-01T00:00:00-05:00", "2027-06-01T00:00:00-05:00", "range_too_large"),
    ):
        response = w.client.get("/api/v1/calendar/occurrences", params={"from": start, "to": end})
        assert response.status_code == 422
        assert response.json()["code"] == code


def test_the_range_endpoint_does_not_expand_beyond_the_requested_window(w: World) -> None:
    w.create(recurrence={"frequency": "weekly"})
    got = w.occurrences("2030-06-01T00:00:00-05:00", "2030-06-08T00:00:00-05:00")["occurrences"]
    assert len(got) == 1


# ---------------------------------------------------------------------------------------------- permisos
@pytest.mark.parametrize("role", ["pastor", "treasurer", "deacon", "viewer"])
def test_roles_without_events_write_can_read_but_not_change(
    client: TestClient, seed: Seeder, role: str
) -> None:
    admin = World(client, seed, "secretary")
    created = admin.create()
    member = seed.member(admin.org, role)
    client.cookies.clear()
    me = login(client, member)
    h = write_headers(me)
    assert client.get(f"/api/v1/events/{created['id']}").status_code == 200
    assert (
        client.get(
            "/api/v1/calendar/occurrences", params={"from": MARCH[0], "to": MARCH[1]}
        ).status_code
        == 200
    )
    body = event_body(admin.category)
    assert client.post("/api/v1/events", json=body, headers=h).status_code == 403
    assert client.put(f"/api/v1/events/{created['id']}", json=body, headers=h).status_code == 403
    for action in ("cancel", "complete", "reopen"):
        assert client.post(f"/api/v1/events/{created['id']}/{action}", headers=h).status_code == 403
    assert (
        client.post(
            f"/api/v1/events/{created['id']}/occurrences/cancel",
            json={"original_start": created["starts_at"]},
            headers=h,
        ).status_code
        == 403
    )


def test_writes_require_the_csrf_token(w: World) -> None:
    response = w.client.post(
        "/api/v1/events", json=event_body(w.category), headers={"Origin": "http://testserver"}
    )
    assert response.status_code == 403
    assert response.json()["code"] == "csrf_token_invalid"


# ---------------------------------------------------------------------------------------------- aislamiento
def test_a_church_never_sees_or_touches_another_churchs_events(
    client: TestClient, seed: Seeder
) -> None:
    a = World(client, seed)
    created = a.create(recurrence={"frequency": "weekly"})
    client.cookies.clear()
    b = World(client, seed)
    assert b.occurrences(*MARCH)["occurrences"] == []
    assert client.get(f"/api/v1/events/{created['id']}").status_code == 404
    assert b.put(f"/api/v1/events/{created['id']}", event_body(b.category)).status_code == 404
    assert b.post(f"/api/v1/events/{created['id']}/cancel").status_code == 404
    assert b.post(f"/api/v1/events/{created['id']}/complete").status_code == 404


def test_event_changes_are_audited(w: World, seed: Seeder) -> None:
    created = w.create()
    w.put(f"/api/v1/events/{created['id']}", event_body(w.category, title="Otro título"))
    w.post(f"/api/v1/events/{created['id']}/cancel")
    actions = [
        r[0]
        for r in seed.rows(
            "SELECT action FROM audit_logs WHERE entity_id = :i ORDER BY created_at",
            i=uuid.UUID(created["id"]),
        )
    ]
    assert actions == ["event.created", "event.updated", "event.cancelled"]


def test_organization_settings_expose_timezone_and_reminder_hour(w: World) -> None:
    response = w.client.get("/api/v1/organization/settings")
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "America/Bogota"
    assert body["reminder_time"] == "07:00"
    assert body["due_alert_offsets"] == [7, 1, 0]
