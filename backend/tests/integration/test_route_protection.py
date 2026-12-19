"""Toda ruta de la API exige sesión salvo una lista explícita de rutas públicas (denegar por defecto)."""

import re

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.db

PUBLIC_ROUTES = {
    ("GET", "/api/v1/system/status"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/password/reset"),
}

# Rutas autenticadas que además exigen un permiso concreto (iglesia activa + rol).
PERMISSION_ROUTES = {
    ("POST", "/api/v1/users/{user_id}/password-reset"),
    ("GET", "/api/v1/dashboard/summary"),
    ("GET", "/api/v1/calendar/occurrences"),
    ("POST", "/api/v1/events"),
    ("PUT", "/api/v1/events/{event_id}"),
    ("GET", "/api/v1/pastoral/special-dates"),
    ("POST", "/api/v1/pastoral/special-dates"),
    ("GET", "/api/v1/tasks"),
    ("GET", "/api/v1/tasks/board"),
    ("POST", "/api/v1/tasks/{task_id}/status"),
    ("GET", "/api/v1/notifications"),
    ("GET", "/api/v1/categories"),
    ("GET", "/api/v1/members"),
    ("GET", "/api/v1/organization/settings"),
    ("GET", "/api/v1/projects"),
    ("POST", "/api/v1/projects/{project_id}/updates"),
    ("GET", "/api/v1/finance/obligations"),
    ("POST", "/api/v1/finance/obligations/{obligation_id}/payments"),
    ("POST", "/api/v1/finance/obligations/{obligation_id}/payments/{payment_id}/void"),
    ("GET", "/api/v1/finance/summary"),
    ("GET", "/api/v1/secretaria/recurring-bills"),
    ("GET", "/api/v1/secretaria/bills"),
    ("POST", "/api/v1/secretaria/bills/{bill_id}/payments"),
    ("POST", "/api/v1/secretaria/bills/{bill_id}/payments/{payment_id}/void"),
    ("GET", "/api/v1/meetings"),
    ("POST", "/api/v1/meetings/{meeting_id}/approve"),
    ("POST", "/api/v1/agreements/{agreement_id}/task"),
    ("GET", "/api/v1/settings/organization"),
    ("GET", "/api/v1/users"),
    ("POST", "/api/v1/users"),
    ("PUT", "/api/v1/users/{membership_id}/role"),
    ("GET", "/api/v1/settings/categories"),
    ("GET", "/api/v1/notifications/preferences"),
    ("PUT", "/api/v1/notifications/preferences"),
}


def _routes(client: TestClient) -> list[tuple[str, str]]:
    """Rutas desde el esquema OpenAPI: FastAPI anida routers y no conviene depender de su estructura interna."""
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    return [
        (method.upper(), path)
        for path, operations in paths.items()
        if path.startswith("/api/v1")
        for method in operations
    ]


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)


def test_the_api_exposes_the_expected_routes(client: TestClient) -> None:
    routes = _routes(client)
    assert set(routes) >= PUBLIC_ROUTES
    assert set(routes) >= PERMISSION_ROUTES
    assert len(routes) >= 55


def test_every_non_public_route_returns_401_without_a_session(client: TestClient) -> None:
    for method, path in _routes(client):
        if (method, path) in PUBLIC_ROUTES:
            continue
        response = client.request(
            method, _concrete(path), headers={"Origin": "http://testserver"}, json={}
        )
        assert response.status_code == 401, f"{method} {path} respondió {response.status_code}"
        assert response.json()["code"] == "not_authenticated"


def test_every_non_public_route_rejects_a_forged_cookie(client: TestClient) -> None:
    client.cookies.set("ipuc_session", "f" * 43)
    for method, path in _routes(client):
        if (method, path) in PUBLIC_ROUTES:
            continue
        response = client.request(
            method, _concrete(path), headers={"Origin": "http://testserver"}, json={}
        )
        assert response.status_code == 401, f"{method} {path}"


def test_public_routes_are_only_the_documented_ones(client: TestClient) -> None:
    """Si alguien añade una ruta pública sin querer, esta prueba la detecta: toda ruta nueva exige sesión."""
    for method, path in _routes(client):
        if (method, path) in PUBLIC_ROUTES:
            continue
        response = client.request(method, _concrete(path), json={})
        assert response.status_code in {401, 403}, f"{method} {path} es accesible sin sesión"
