import os
from collections.abc import Iterator

import pytest
from app.core.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.dbtools import TestDatabase, scratch_database
from tests.support import Seeder, seeder

# Clave de pruebas (>= 32 caracteres). Las pruebas que construyen Settings(...) la toman del entorno.
TEST_SECRET_KEY = "clave-solo-para-pruebas-0123456789abcdef"
os.environ.setdefault("SECRET_KEY", TEST_SECRET_KEY)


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
        cookie_secure=False,  # TestClient usa http://testserver: una cookie Secure no se reenviaría
        # Argon2 mínimo: las pruebas verifican lógica, no la fortaleza del hash.
        argon2_time_cost=1,
        argon2_memory_kib=8192,
    )


@pytest.fixture
def seed(database: TestDatabase, settings: Settings) -> Iterator[Seeder]:
    with seeder(database, settings) as s:
        yield s


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client
