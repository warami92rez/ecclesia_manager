"""Familia pastoral: permiso propio, privacidad, auditoría de lectura y regla del 29 de febrero (ADR-0018, D-04)."""

import datetime as dt
import uuid
from typing import Any

import pytest
from app.core.recurrence import special_date_in_year
from fastapi.testclient import TestClient

from tests.support import SeededOrg, Seeder, login, write_headers

pytestmark = pytest.mark.db

PEOPLE = "/api/v1/pastoral/people"
DATES = "/api/v1/pastoral/special-dates"


def special(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "kind": "birthday",
        "title": "Cumpleaños de la hermana María",
        "month": 3,
        "day": 15,
        "year": 1980,
        "recurs_annually": True,
        "reminder_offsets": [],
    }
    body.update(overrides)
    return body


class Session:
    def __init__(self, client: TestClient, seed: Seeder, org: SeededOrg, role: str) -> None:
        self.client = client
        self.user = seed.member(org, role)
        client.cookies.clear()
        self.h = write_headers(login(client, self.user))

    def post(self, url: str, body: Any = None) -> Any:
        return self.client.post(url, json=body if body is not None else {}, headers=self.h)

    def put(self, url: str, body: Any) -> Any:
        return self.client.put(url, json=body, headers=self.h)


@pytest.fixture
def org(seed: Seeder) -> SeededOrg:
    return seed.org()


@pytest.mark.parametrize("role", ["church_admin", "secretary"])
def test_pastoral_roles_can_manage_the_records(
    client: TestClient, seed: Seeder, org: SeededOrg, role: str
) -> None:
    s = Session(client, seed, org, role)
    person = s.post(PEOPLE, {"display_name": "  Hna. María  ", "relationship": "spouse"})
    assert person.status_code == 201, person.text
    assert person.json()["display_name"] == "Hna. María"
    created = s.post(DATES, special(person_id=person.json()["id"], reminder_offsets=[1, 7]))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["person_name"] == "Hna. María"
    assert body["reminder_offsets"] == [7, 1]
    renamed = s.put(
        f"{DATES}/{body['id']}", special(title="Cumpleaños de María", month=4, day=2, year=None)
    )
    assert renamed.status_code == 200
    assert (renamed.json()["month"], renamed.json()["day"], renamed.json()["year"]) == (4, 2, None)
    assert renamed.json()["next_years"] is None  # sin año de origen no se calcula la edad
    assert s.post(f"{DATES}/{body['id']}/archive").json()["archived"] is True
    assert [d["id"] for d in client.get(DATES).json()] == []
    assert [d["id"] for d in client.get(DATES, params={"include_archived": "true"}).json()] == [
        body["id"]
    ]
    assert s.post(f"{PEOPLE}/{person.json()['id']}/archive").json()["archived"] is True


def test_the_pastor_reads_but_cannot_write(
    client: TestClient, seed: Seeder, org: SeededOrg
) -> None:
    s = Session(client, seed, org, "pastor")
    assert client.get(PEOPLE).status_code == 200
    assert client.get(DATES).status_code == 200
    assert s.post(PEOPLE, {"display_name": "X", "relationship": "child"}).status_code == 403
    assert s.post(DATES, special()).status_code == 403


@pytest.mark.parametrize("role", ["treasurer", "deacon", "viewer"])
def test_other_roles_get_403_everywhere(
    client: TestClient, seed: Seeder, org: SeededOrg, role: str
) -> None:
    admin = Session(client, seed, org, "secretary")
    made = admin.post(DATES, special()).json()
    person = admin.post(PEOPLE, {"display_name": "Y", "relationship": "child"}).json()
    s = Session(client, seed, org, role)
    assert client.get(PEOPLE).status_code == 403
    assert client.get(DATES).status_code == 403
    assert s.post(PEOPLE, {"display_name": "X", "relationship": "child"}).status_code == 403
    assert s.post(DATES, special()).status_code == 403
    assert s.put(f"{DATES}/{made['id']}", special()).status_code == 403
    assert s.post(f"{DATES}/{made['id']}/archive").status_code == 403
    assert (
        s.put(
            f"{PEOPLE}/{person['id']}", {"display_name": "Z", "relationship": "other"}
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"month": 2, "day": 30},
        {"month": 4, "day": 31},
        {"month": 13},
        {"year": 1800},
        {"recurs_annually": False, "year": None},
        {"title": "   "},
        {"kind": "performance_score"},
        {"reminder_offsets": [2]},
    ],
)
def test_invalid_special_dates_are_rejected(
    client: TestClient, seed: Seeder, org: SeededOrg, overrides: dict[str, Any]
) -> None:
    s = Session(client, seed, org, "secretary")
    response = s.post(DATES, special(**overrides))
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "validation_error"


def test_feb_29_is_allowed_and_next_date_follows_decision_d04(
    client: TestClient, seed: Seeder, org: SeededOrg
) -> None:
    s = Session(client, seed, org, "secretary")
    made = s.post(DATES, special(title="Cumple bisiesto", month=2, day=29, year=2000)).json()
    today = dt.datetime.now(dt.UTC).date()
    year = today.year if special_date_in_year(2, 29, today.year) >= today else today.year + 1
    assert made["next_date"] == special_date_in_year(2, 29, year).isoformat()
    assert made["next_years"] == year - 2000


def test_a_person_must_be_active_and_belong_to_the_same_church(
    client: TestClient, seed: Seeder, org: SeededOrg
) -> None:
    other_org = seed.org()
    s_other = Session(client, seed, other_org, "secretary")
    foreign = s_other.post(PEOPLE, {"display_name": "Ajena", "relationship": "other"}).json()
    s = Session(client, seed, org, "secretary")
    mine = s.post(PEOPLE, {"display_name": "Mía", "relationship": "other"}).json()
    s.post(f"{PEOPLE}/{mine['id']}/archive")
    for person_id in (foreign["id"], mine["id"], str(uuid.uuid4())):
        response = s.post(DATES, special(person_id=person_id))
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_person"


def test_reading_pastoral_data_is_audited(client: TestClient, seed: Seeder, org: SeededOrg) -> None:
    s = Session(client, seed, org, "secretary")
    s.post(DATES, special())
    client.get(DATES)
    client.get(PEOPLE)
    actions = [
        r[0]
        for r in seed.rows(
            "SELECT action FROM audit_logs WHERE organization_id = :o ORDER BY created_at", o=org.id
        )
    ]
    assert actions.count("pastoral.viewed") == 2
    assert "pastoral.special_date_created" in actions


def test_special_dates_appear_in_the_calendar_only_for_pastoral_readers(
    client: TestClient, seed: Seeder, org: SeededOrg
) -> None:
    Session(client, seed, org, "secretary").post(
        DATES, special(title="Aniversario pastoral", month=3, day=15, year=2001)
    )
    params = {"from": "2026-03-01T00:00:00-05:00", "to": "2026-04-01T00:00:00-05:00"}
    for role, visible in (
        ("secretary", True),
        ("pastor", True),
        ("viewer", False),
        ("deacon", False),
        ("treasurer", False),
    ):
        Session(client, seed, org, role)
        body = client.get("/api/v1/calendar/occurrences", params=params).json()
        titles = [d["title"] for d in body["special_dates"]]
        assert titles == (["Aniversario pastoral"] if visible else []), role
        if visible:
            assert body["special_dates"][0]["date"] == "2026-03-15"
            assert body["special_dates"][0]["years"] == 25


def test_special_dates_never_leak_to_the_dashboard_of_other_roles(
    client: TestClient, seed: Seeder, org: SeededOrg
) -> None:
    Session(client, seed, org, "secretary").post(DATES, special(title="Fecha reservada"))
    Session(client, seed, org, "viewer")
    keys = [w["key"] for w in client.get("/api/v1/dashboard/summary").json()["widgets"]]
    assert "special_dates" not in keys
    assert "Fecha reservada" not in client.get("/api/v1/dashboard/summary").text


def test_another_church_sees_nothing(client: TestClient, seed: Seeder, org: SeededOrg) -> None:
    s = Session(client, seed, org, "secretary")
    made = s.post(DATES, special()).json()
    other = Session(client, seed, seed.org(), "church_admin")
    assert client.get(DATES).json() == []
    assert client.get(PEOPLE).json() == []
    assert other.put(f"{DATES}/{made['id']}", special()).status_code == 404
    assert other.post(f"{DATES}/{made['id']}/archive").status_code == 404
