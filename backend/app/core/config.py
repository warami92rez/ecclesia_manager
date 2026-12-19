"""Configuración por variables de entorno (ninguna credencial vive en el repositorio)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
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
    # Cuántos días hacia adelante se generan las facturas de las series recurrentes (Secretaría, S-02).
    bill_generation_horizon_days: int = Field(default=60, ge=1, le=366)
    auth_retention_days: int = Field(default=30, ge=1, le=3650)

    # --- Autenticación (ADR-0005/0006) ---
    # Clave del servidor para derivar HMAC (identificador de intentos de login, token CSRF). >= 32 caracteres.
    secret_key: SecretStr = Field(min_length=32)
    # Cookie `Secure` (y prefijo `__Host-`). Solo se desactiva en desarrollo local sin HTTPS.
    cookie_secure: bool = True
    session_idle_minutes: int = Field(default=12 * 60, ge=5)
    session_absolute_days: int = Field(default=7, ge=1)
    # Los tokens de restablecimiento (asistido por church_admin o CLI) caducan pronto.
    reset_token_minutes: int = Field(default=120, ge=5, le=24 * 60)
    login_max_failures: int = Field(default=5, ge=1)
    login_ip_max_failures: int = Field(default=30, ge=1)
    login_window_minutes: int = Field(default=15, ge=1)
    # Parámetros Argon2id (por defecto: perfil mínimo de OWASP; se calibran en la Fase 7 con el contenedor real).
    argon2_time_cost: int = Field(default=2, ge=1)
    argon2_memory_kib: int = Field(default=19456, ge=8192)
    argon2_parallelism: int = Field(default=1, ge=1)
    argon2_max_concurrent: int = Field(default=4, ge=1)
    # Orígenes adicionales aceptados para peticiones con efectos (lista separada por comas). El origen del
    # propio sitio se deduce de X-Forwarded-Host/Host.
    extra_allowed_origins: str = ""

    @property
    def extra_origins(self) -> frozenset[str]:
        return frozenset(
            o.strip().rstrip("/") for o in self.extra_allowed_origins.split(",") if o.strip()
        )

    @field_validator("database_url", "database_url_owner")
    @classmethod
    def _normalize_url(cls, value: str | None) -> str | None:
        return None if value is None else normalize_database_url(value)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # database_url proviene del entorno
