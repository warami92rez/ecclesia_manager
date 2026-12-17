"""Configuración por variables de entorno (ninguna credencial vive en el repositorio)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Convierte URLs ``postgres://`` / ``postgresql://`` (formato Railway) al driver psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Settings(BaseSettings):
    """Ajustes del backend y del worker."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "json"
    docs_enabled: bool = True

    # Conexión de la API y del worker: rol SIN privilegios (ipuc_app / ipuc_worker). Ver ADR-0004.
    database_url: str
    # Solo para migraciones Alembic (rol propietario ipuc_owner). La API nunca lo usa.
    database_url_owner: str | None = None
    # Si es True, /health/ready y el worker fallan si el rol de BD es superusuario o BYPASSRLS.
    enforce_safe_db_role: bool = True

    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)
    db_pool_timeout_seconds: float = Field(default=10.0, gt=0)

    worker_poll_interval_seconds: float = Field(default=60.0, gt=0)

    @field_validator("database_url", "database_url_owner")
    @classmethod
    def _normalize_url(cls, value: str | None) -> str | None:
        return None if value is None else normalize_database_url(value)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # database_url proviene del entorno
