"""Comportamiento HTTP que no depende de la base de datos."""

from collections.abc import Iterator

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> Iterator[TestClient]:
    # La URL es ficticia: estas pruebas no abren conexiones.
    settings = Settings(
        environment="test",
        log_format="console",
        database_url="postgresql://nobody:nothing@127.0.0.1:1/none",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def test_unknown_route_is_problem_json(client: TestClient) -> None:
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["code"] == "http_404"
    assert body["instance"] == "/api/v1/nope"


def test_request_id_is_generated_and_returned(client: TestClient) -> None:
    response = client.get("/health/live")
    assert len(response.headers["x-request-id"]) >= 8


def test_valid_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "abc-12345678"})
    assert response.headers["x-request-id"] == "abc-12345678"


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "x\ty<script>"})
    assert "script" not in response.headers["x-request-id"]


def test_openapi_documents_health_and_status(client: TestClient) -> None:
    schema = client.get("/api/v1/openapi.json").json()
    assert "/health/live" in schema["paths"]
    assert "/health/ready" in schema["paths"]
    assert "/api/v1/system/status" in schema["paths"]


def test_docs_can_be_disabled() -> None:
    settings = Settings(
        environment="production",
        docs_enabled=False,
        log_format="console",
        database_url="postgresql://nobody:nothing@127.0.0.1:1/none",
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/docs").status_code == 404
        assert client.get("/api/v1/openapi.json").status_code == 200


def test_api_responses_are_nosniff_and_not_cacheable(client: TestClient) -> None:
    response = client.get("/api/v1/nope")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
