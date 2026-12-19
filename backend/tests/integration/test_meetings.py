"""Reuniones, actas y acuerdos: aprobación, seguimiento inmutable y conversión idempotente en tarea."""

import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.actors import Actor
from tests.support import Seeder, local_today

pytestmark = pytest.mark.db

MEETINGS = "/api/v1/meetings"
AGREEMENTS = "/api/v1/agreements"
TASKS = "/api/v1/tasks"


def _day(offset: int) -> str:
    return (local_today() + dt.timedelta(days=offset)).isoformat()


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.task_category = seed.category(self.org, "task", "Servicio")
        self.secretary = Actor(client, seed, self.org, "secretary")
        self.pastor = Actor(client, seed, self.org, "pastor")
        self.deacon = Actor(client, seed, self.org, "deacon")
        self.treasurer = Actor(client, seed, self.org, "treasurer")
        self.viewer = Actor(client, seed, self.org, "viewer")
        self.secretary.activate()

    def meeting(self, **overrides: Any) -> dict[str, Any]:
        body = {
            "title": "Junta directiva de enero",
            "held_at": "2027-01-10T15:00:00Z",
            "development": "Se revisó el estado del templo.",
            "decisions": "Se aprobó el cambio del techo.",
            "participants": [
                {"membership_id": str(self.pastor.membership)},
                {"display_name": "Visitante"},
            ],
        } | overrides
        response = self.secretary.post(MEETINGS, body)
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created

    def agreement(self, meeting_id: str, **overrides: Any) -> dict[str, Any]:
        body = {
            "title": "Cotizar el techo",
            "owner_membership_id": str(self.deacon.membership),
            "due_date": _day(10),
        } | overrides
        response = self.secretary.post(f"{MEETINGS}/{meeting_id}/agreements", body)
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


def test_create_a_draft_with_participants(c: Ctx) -> None:
    meeting = c.meeting()
    assert meeting["status"] == "draft" and meeting["approved_at"] is None
    names = sorted(p["display_name"] for p in meeting["participants"])
    assert "Visitante" in names and len(names) == 2
    assert meeting["participants_count"] == 2 and meeting["agreements"] == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"title": "  "},
        {"held_at": "2027-01-10T15:00:00"},  # sin zona horaria
        {"participants": [{}]},
        {"participants": [{"display_name": "Ana"}, {"display_name": "ana"}]},
        {"participants": [{"membership_id": "00000000-0000-0000-0000-000000000001"}]},
    ],
)
def test_invalid_meetings_are_rejected(c: Ctx, overrides: dict[str, Any]) -> None:
    body = {"title": "Junta", "held_at": "2027-01-10T15:00:00Z"} | overrides
    assert c.secretary.post(MEETINGS, body).status_code == 422


def test_approval_locks_the_minutes_and_reopening_is_audited(c: Ctx) -> None:
    meeting = c.meeting()
    approved = c.secretary.post(f"{MEETINGS}/{meeting['id']}/approve")
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "approved" and body["approved_at"] and body["approved_by"]

    edit = c.secretary.put(
        f"{MEETINGS}/{meeting['id']}",
        {"title": "Otro", "held_at": "2027-01-10T15:00:00Z"},
    )
    assert edit.status_code == 409 and edit.json()["code"] == "meeting_approved"

    reopened = c.secretary.post(f"{MEETINGS}/{meeting['id']}/reopen").json()
    assert reopened["status"] == "draft" and reopened["approved_at"] is None
    edit = c.secretary.put(
        f"{MEETINGS}/{meeting['id']}",
        {"title": "Junta corregida", "held_at": "2027-01-10T15:00:00Z", "participants": []},
    )
    assert edit.status_code == 200 and edit.json()["title"] == "Junta corregida"
    actions = {
        row[0]
        for row in c.seed.rows(
            "SELECT action FROM audit_logs WHERE entity_id = :i", i=meeting["id"]
        )
    }
    assert {"meeting.created", "meeting.approved", "meeting.reopened", "meeting.updated"} <= actions


def test_the_database_blocks_editing_an_approved_minute_even_without_the_service(
    c: Ctx,
) -> None:
    meeting = c.meeting()
    c.secretary.post(f"{MEETINGS}/{meeting['id']}/approve")
    with pytest.raises(Exception, match="no se puede editar"):
        c.seed.execute("UPDATE meetings SET decisions = 'x' WHERE id = :i", i=meeting["id"])


def test_minutes_content_never_reaches_the_audit_log(c: Ctx) -> None:
    meeting = c.meeting(decisions="Texto reservado de la junta")
    dump = str(c.seed.rows("SELECT metadata FROM audit_logs WHERE entity_id = :i", i=meeting["id"]))
    assert "reservado" not in dump


def test_agreements_follow_up_is_immutable_and_changes_status(c: Ctx) -> None:
    meeting = c.meeting()
    agreement = c.agreement(meeting["id"])
    assert agreement["status"] == "open" and agreement["is_overdue"] is False
    assert agreement["owner"]["id"] == str(c.deacon.membership)

    posted = c.secretary.post(
        f"{AGREEMENTS}/{agreement['id']}/updates",
        {"body": "Ya pedimos dos cotizaciones.", "status": "in_progress"},
    )
    assert posted.status_code == 201
    detail = posted.json()
    assert detail["status"] == "in_progress"
    assert detail["updates"][0]["status_snapshot"] == "in_progress"
    assert (
        c.secretary.post(f"{AGREEMENTS}/{agreement['id']}/updates", {"body": " "}).status_code
        == 422
    )


def test_an_overdue_agreement_is_derived_and_filterable(c: Ctx) -> None:
    meeting = c.meeting()
    late = c.agreement(meeting["id"], title="Atrasado", due_date=_day(-3))
    c.agreement(meeting["id"], title="A tiempo", due_date=_day(5))
    assert late["is_overdue"] is True
    overdue = c.secretary.get(AGREEMENTS, overdue="true").json()
    assert [a["title"] for a in overdue["items"]] == ["Atrasado"]
    c.secretary.post(f"{AGREEMENTS}/{late['id']}/updates", {"body": "Hecho", "status": "completed"})
    assert c.secretary.get(AGREEMENTS, overdue="true").json()["items"] == []


def test_convert_to_task_copies_the_fields_and_links_both_ways(c: Ctx) -> None:
    meeting = c.meeting()
    agreement = c.agreement(meeting["id"], description="Dos cotizaciones")
    response = c.secretary.post(
        f"{AGREEMENTS}/{agreement['id']}/task",
        {"category_id": str(c.task_category), "priority": "high"},
    )
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["task"]["title"] == "Cotizar el techo"
    task = c.secretary.get(f"{TASKS}/{detail['task']['id']}").json()
    assert task["title"] == "Cotizar el techo" and task["description"] == "Dos cotizaciones"
    assert task["assignee"]["id"] == str(c.deacon.membership) and task["priority"] == "high"
    # 23:59 de la zona de la iglesia (Bogotá, UTC-5) = 04:59 UTC del día siguiente.
    assert task["due_at"] == f"{_day(11)}T04:59:00Z"
    assert task["agreement"] == {
        "id": agreement["id"],
        "title": "Cotizar el techo",
        "meeting_id": meeting["id"],
    }
    assert any("Se creó la tarea" in u["body"] for u in detail["updates"])
    # El responsable recibe el aviso de asignación.
    assert (
        c.seed.scalar(
            "SELECT count(*) FROM notifications WHERE type = 'task_assigned' AND entity_id = :t",
            t=task["id"],
        )
        == 1
    )


def test_convert_is_idempotent_even_when_called_concurrently(c: Ctx) -> None:
    meeting = c.meeting()
    agreement = c.agreement(meeting["id"])
    body = {"category_id": str(c.task_category)}

    def convert(_: int) -> Any:
        client = TestClient(c.client.app, cookies=dict(c.client.cookies))
        return client.post(f"{AGREEMENTS}/{agreement['id']}/task", json=body, headers=c.secretary.h)

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(convert, range(4)))
    assert [r.status_code for r in responses] == [200, 200, 200, 200]
    assert len({r.json()["task"]["id"] for r in responses}) == 1
    assert (
        c.seed.scalar(
            "SELECT count(*) FROM tasks WHERE source_agreement_id = :a", a=agreement["id"]
        )
        == 1
    )


def test_convert_validates_the_category_and_closed_agreements(c: Ctx) -> None:
    meeting = c.meeting()
    agreement = c.agreement(meeting["id"])
    event_category = c.seed.category(c.org, "event", "Culto")
    bad = c.secretary.post(
        f"{AGREEMENTS}/{agreement['id']}/task", {"category_id": str(event_category)}
    )
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_category"
    c.secretary.post(
        f"{AGREEMENTS}/{agreement['id']}/updates", {"body": "Listo", "status": "completed"}
    )
    closed = c.secretary.post(
        f"{AGREEMENTS}/{agreement['id']}/task", {"category_id": str(c.task_category)}
    )
    assert closed.status_code == 409 and closed.json()["code"] == "agreement_closed"


def test_permissions_by_role(c: Ctx) -> None:
    meeting = c.meeting()
    agreement = c.agreement(meeting["id"])
    for actor in (c.pastor, c.treasurer, c.viewer, c.deacon):
        actor.activate()
        assert actor.get(MEETINGS).status_code == 200
        assert actor.get(f"{MEETINGS}/{meeting['id']}").status_code == 200
        assert actor.get(AGREEMENTS).status_code == 200
        assert (
            actor.post(MEETINGS, {"title": "x", "held_at": "2027-01-10T15:00:00Z"}).status_code
            == 403
        )
        assert actor.post(f"{MEETINGS}/{meeting['id']}/approve").status_code == 403
        assert (
            actor.post(f"{AGREEMENTS}/{agreement['id']}/updates", {"body": "x"}).status_code == 403
        )
        assert (
            actor.post(
                f"{AGREEMENTS}/{agreement['id']}/task", {"category_id": str(c.task_category)}
            ).status_code
            == 403
        )


def test_listing_counts_and_filters(c: Ctx) -> None:
    first = c.meeting(title="Junta A", held_at="2027-01-10T15:00:00Z")
    c.meeting(title="Junta B", held_at="2027-02-10T15:00:00Z")
    c.agreement(first["id"])
    c.agreement(first["id"], title="Otro")
    c.secretary.post(f"{MEETINGS}/{first['id']}/approve")
    page = c.secretary.get(MEETINGS).json()
    assert [m["title"] for m in page["items"]] == ["Junta B", "Junta A"]  # más reciente primero
    a = next(m for m in page["items"] if m["title"] == "Junta A")
    assert (a["agreements_count"], a["agreements_pending"], a["participants_count"]) == (2, 2, 2)
    assert [m["title"] for m in c.secretary.get(MEETINGS, status="approved").json()["items"]] == [
        "Junta A"
    ]
    assert [m["title"] for m in c.secretary.get(MEETINGS, q="junta b").json()["items"]] == [
        "Junta B"
    ]
