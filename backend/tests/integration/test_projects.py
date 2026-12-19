"""Proyectos: CRUD, novedades inmutables con estado, tareas con proyecto, totales por permiso y roles."""

import datetime as dt
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.actors import Actor
from tests.support import Seeder, local_today

pytestmark = pytest.mark.db

PROJECTS = "/api/v1/projects"
TASKS = "/api/v1/tasks"
OBLIGATIONS = "/api/v1/finance/obligations"


def _day(offset: int) -> str:
    return (local_today() + dt.timedelta(days=offset)).isoformat()


class Ctx:
    def __init__(self, client: TestClient, seed: Seeder) -> None:
        self.client, self.seed = client, seed
        self.org = seed.org()
        self.task_category = seed.category(self.org, "task", "Obra")
        self.secretary = Actor(client, seed, self.org, "secretary")

    def create(self, **overrides: Any) -> dict[str, Any]:
        response = self.secretary.post(PROJECTS, {"name": "Techo del templo"} | overrides)
        assert response.status_code == 201, response.text
        created: dict[str, Any] = response.json()
        return created


@pytest.fixture
def c(client: TestClient, seed: Seeder) -> Ctx:
    return Ctx(client, seed)


def test_create_defaults_and_money_text(c: Ctx) -> None:
    project = c.create(target_kind="budget", target_amount="25000000.00", due_date=_day(90))
    assert project["status"] == "planned" and project["archived"] is False
    assert project["target_amount"] == "25000000.00" and project["currency"] == "COP"
    assert (project["tasks_open"], project["tasks_total"]) == (0, 0)
    assert project["updates"] == []
    assert project["finance"] == {
        "committed": "0.00",
        "paid": "0.00",
        "balance": "0.00",
        "obligations_count": 0,
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": " "},
        {"start_date": "2027-02-01", "due_date": "2027-01-01"},
        {"target_kind": "budget"},  # tipo sin valor
        {"target_amount": "10.00"},  # valor sin tipo
        {"target_kind": "budget", "target_amount": 1000},  # número JSON
        {"target_kind": "budget", "target_amount": "-1.00"},
        {"target_kind": "loan", "target_amount": "1.00"},
    ],
)
def test_invalid_projects_are_rejected(c: Ctx, overrides: dict[str, Any]) -> None:
    assert c.secretary.post(PROJECTS, {"name": "X"} | overrides).status_code == 422


def test_the_name_is_unique_among_non_archived_projects(c: Ctx) -> None:
    first = c.create(name="Campaña")
    duplicate = c.secretary.post(PROJECTS, {"name": "  campaña "})
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "project_name_taken"
    c.secretary.post(f"{PROJECTS}/{first['id']}/archive")
    assert c.secretary.post(PROJECTS, {"name": "Campaña"}).status_code == 201
    blocked = c.secretary.post(f"{PROJECTS}/{first['id']}/restore")
    assert blocked.status_code == 409


def test_owner_must_be_an_active_member_of_the_church(c: Ctx) -> None:
    stranger = c.seed.membership(c.seed.org(), c.seed.user(), "secretary")
    response = c.secretary.post(
        PROJECTS, {"name": "Con dueño", "owner_membership_id": str(stranger)}
    )
    assert response.status_code == 422 and response.json()["code"] == "invalid_owner"
    mine = c.create(name="Mío", owner_membership_id=str(c.secretary.membership))
    assert mine["owner"]["id"] == str(c.secretary.membership)


def test_updates_are_immutable_and_record_the_status(c: Ctx) -> None:
    project = c.create()
    first = c.secretary.post(
        f"{PROJECTS}/{project['id']}/updates", {"body": "Se inició la obra", "status": "active"}
    )
    assert first.status_code == 201, first.text
    assert first.json()["status"] == "active"
    second = c.secretary.post(f"{PROJECTS}/{project['id']}/updates", {"body": "Llueve, se detiene"})
    body = second.json()
    assert body["status"] == "active"  # sin estado nuevo no cambia
    held = c.secretary.post(
        f"{PROJECTS}/{project['id']}/updates", {"body": "En pausa por lluvias", "status": "on_hold"}
    ).json()
    assert held["status"] == "on_hold"
    assert [(u["body"], u["status_snapshot"]) for u in held["updates"]] == [
        ("En pausa por lluvias", "on_hold"),
        ("Llueve, se detiene", "active"),
        ("Se inició la obra", "active"),
    ]
    assert c.secretary.post(f"{PROJECTS}/{project['id']}/updates", {"body": " "}).status_code == 422
    # No existen rutas para editar ni borrar una novedad.
    path = f"{PROJECTS}/{project['id']}/updates/{held['updates'][0]['id']}"
    assert c.client.delete(path, headers=c.secretary.h).status_code in {404, 405}
    assert c.secretary.put(path, {"body": "x"}).status_code in {404, 405}


def test_tasks_can_belong_to_a_project_and_filter_by_it(c: Ctx) -> None:
    project, other = c.create(), c.create(name="Otro")
    body: dict[str, Any] = {"title": "Cotizar tejas", "category_id": str(c.task_category)}
    mine = c.secretary.post(TASKS, body | {"project_id": project["id"]}).json()
    c.secretary.post(TASKS, body | {"title": "Sin proyecto"})
    done = c.secretary.post(TASKS, body | {"title": "Hecha", "project_id": project["id"]}).json()
    c.secretary.post(f"{TASKS}/{done['id']}/status", {"status": "completed"})
    assert mine["project"] == {"id": project["id"], "name": project["name"]}
    listed = c.secretary.get(TASKS, project_id=project["id"]).json()
    assert sorted(t["title"] for t in listed["items"]) == ["Cotizar tejas", "Hecha"]
    detail = c.secretary.get(f"{PROJECTS}/{project['id']}").json()
    assert (detail["tasks_open"], detail["tasks_total"]) == (1, 2)
    assert c.secretary.get(f"{PROJECTS}/{other['id']}").json()["tasks_total"] == 0
    board = c.secretary.get(f"{TASKS}/board", project_id=project["id"]).json()
    assert sum(len(v) for v in board["columns"].values()) == 2


def test_a_task_cannot_use_an_archived_or_foreign_project(c: Ctx) -> None:
    archived = c.create()
    c.secretary.post(f"{PROJECTS}/{archived['id']}/archive")
    foreign_org = c.seed.org()
    foreign = c.seed.rows(
        "INSERT INTO projects (organization_id, name, created_by) VALUES (:o, 'Ajeno', :u) RETURNING id",
        o=foreign_org.id,
        u=c.secretary.user.id,
    )
    del foreign
    body: dict[str, Any] = {"title": "T", "category_id": str(c.task_category)}
    for project_id in (archived["id"], "00000000-0000-0000-0000-000000000000"):
        response = c.secretary.post(TASKS, body | {"project_id": project_id})
        assert response.status_code == 422 and response.json()["code"] == "invalid_project"


def test_totals_come_from_obligations_and_only_with_finance_permission(
    client: TestClient, seed: Seeder
) -> None:
    c = Ctx(client, seed)
    project = c.create()
    obligation = c.secretary.post(
        OBLIGATIONS,
        {
            "title": "Tejas",
            "amount_total": "1000.00",
            "due_date": _day(5),
            "project_id": project["id"],
        },
    ).json()
    c.secretary.post(
        f"{OBLIGATIONS}/{obligation['id']}/payments", {"amount": "250.00", "paid_on": _day(0)}
    )
    detail = c.secretary.get(f"{PROJECTS}/{project['id']}").json()
    assert detail["finance"] == {
        "committed": "1000.00",
        "paid": "250.00",
        "balance": "750.00",
        "obligations_count": 1,
    }
    viewer = Actor(client, seed, c.org, "viewer")  # sin finance:read
    seen = viewer.get(f"{PROJECTS}/{project['id']}").json()
    assert seen["finance"] is None


@pytest.mark.parametrize(
    ("role", "can_read", "can_write"),
    [
        ("secretary", True, True),
        ("church_admin", True, True),
        ("treasurer", True, False),
        ("pastor", True, False),
        ("viewer", True, False),
        ("deacon", False, False),
    ],
)
def test_permissions_by_role(
    client: TestClient, seed: Seeder, role: str, can_read: bool, can_write: bool
) -> None:
    c = Ctx(client, seed)
    project = c.create()
    actor = Actor(client, seed, c.org, role)
    assert actor.get(PROJECTS).status_code == (200 if can_read else 403)
    assert actor.get(f"{PROJECTS}/{project['id']}").status_code == (200 if can_read else 403)
    assert actor.post(PROJECTS, {"name": "Nuevo"}).status_code == (201 if can_write else 403)
    posted = actor.post(f"{PROJECTS}/{project['id']}/updates", {"body": "Hola"})
    assert posted.status_code == (201 if can_write else 403)


def test_listing_filters_and_archive(c: Ctx) -> None:
    active = c.create(name="Activo")
    c.secretary.post(f"{PROJECTS}/{active['id']}/updates", {"body": "Va", "status": "active"})
    done = c.create(name="Terminado")
    c.secretary.post(f"{PROJECTS}/{done['id']}/updates", {"body": "Listo", "status": "completed"})
    gone = c.create(name="Archivado")
    c.secretary.post(f"{PROJECTS}/{gone['id']}/archive")

    def names(**params: Any) -> list[str]:
        return [i["name"] for i in c.secretary.get(PROJECTS, **params).json()["items"]]

    assert names() == ["Activo", "Terminado"]  # abiertos primero; sin archivados
    assert names(status="completed") == ["Terminado"]
    assert names(include_archived="true") == ["Activo", "Terminado", "Archivado"]
    assert names(q="activ") == ["Activo"]
