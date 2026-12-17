from collections.abc import Iterator

import pytest
from app.core.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.dbtools import TestDatabase, scratch_database


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def database() -> Iterator[TestDatabase]:
    """BD real con roles ipuc_owner/ipuc_app/ipuc_worker y migraciones aplicadas."""
    with scratch_database() as db:
        yield db


@pytest.fixture
def settings(database: TestDatabase) -> Settings:
    return Settings(
        environment="test",
        log_format="console",
        database_url=database.app_url,
        database_url_owner=database.owner_url,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
