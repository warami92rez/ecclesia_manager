import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.dbtools import TestDatabase

pytestmark = pytest.mark.db


def test_live_ok(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_ok_with_unprivileged_role(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "database_role": "ok"},
    }


def test_ready_fails_when_database_unreachable(settings: Settings) -> None:
    broken = settings.model_copy(
        update={
            "database_url": "postgresql+psycopg://x:y@127.0.0.1:1/none",
            "db_pool_timeout_seconds": 1,
        }
    )
    with TestClient(create_app(broken)) as client:
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "database_unavailable"


def test_ready_fails_with_superuser_role(database: TestDatabase, settings: Settings) -> None:
    """RLS no protegería nada con un superusuario: la API no debe declararse lista (ADR-0004)."""
    unsafe = settings.model_copy(update={"database_url": database.admin_sqlalchemy_url})
    with TestClient(create_app(unsafe)) as client:
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "unsafe_database_role"


def test_ready_check_can_be_disabled_explicitly(database: TestDatabase, settings: Settings) -> None:
    relaxed = settings.model_copy(
        update={"database_url": database.admin_sqlalchemy_url, "enforce_safe_db_role": False}
    )
    with TestClient(create_app(relaxed)) as client:
        response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["checks"]["database_role"] == "unchecked"


def test_system_status_reports_database(client: TestClient) -> None:
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "ipuc-api"
    assert body["database"] == "ok"
    assert body["version"]


def test_system_status_degrades_without_database(settings: Settings) -> None:
    broken = settings.model_copy(
        update={
            "database_url": "postgresql+psycopg://x:y@127.0.0.1:1/none",
            "db_pool_timeout_seconds": 1,
        }
    )
    with TestClient(create_app(broken)) as client:
        response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    assert response.json()["database"] == "unavailable"


def _app_with_failing_route(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("detalle interno secreto: SELECT * FROM users")

    return app


def test_unhandled_error_does_not_leak_details(settings: Settings) -> None:
    with TestClient(_app_with_failing_route(settings), raise_server_exceptions=False) as client:
        response = client.get("/boom", headers={"X-Request-ID": "req-12345678"})
    assert response.status_code == 500
    assert "secreto" not in response.text
    assert "SELECT" not in response.text
    body = response.json()
    assert body["code"] == "internal_error"
    assert body["request_id"] == "req-12345678"
    assert response.headers["x-request-id"] == "req-12345678"
