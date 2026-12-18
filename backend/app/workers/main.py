"""Worker: bucle de ejecución continua con apagado ordenado.

Latido (conexión a BD, comprobación del rol) y los trabajos registrados en ``app.workers.jobs`` (Fase 4: generación
de recordatorios; las fases 5 y 6 añaden vencimientos de facturas y limpieza).

Ejecución: ``python -m app.workers.main``.
"""

import signal
import threading
from collections.abc import Callable

from sqlalchemy import Engine, text

from app.core.config import Settings, get_settings
from app.core.db import UnsafeDatabaseRoleError, create_db_engine, fetch_database_role
from app.core.logging import configure_logging, get_logger
from app.workers.jobs import JOBS as JOB_REGISTRY

log = get_logger(__name__)

Job = Callable[[Engine], None]
# Trabajos periódicos (definidos en app.workers.jobs). Cada uno debe ser idempotente.
JOBS: list[Job] = [*JOB_REGISTRY]


def heartbeat(engine: Engine) -> None:
    """Comprueba que la BD responde; si no, la excepción se registra y el bucle continúa."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def run_worker(settings: Settings, stop: threading.Event, *, max_ticks: int | None = None) -> None:
    """Ejecuta el bucle hasta que ``stop`` se active (o tras ``max_ticks``, útil en pruebas)."""
    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            role = fetch_database_role(connection)
        if settings.enforce_safe_db_role and not role.is_safe:
            raise UnsafeDatabaseRoleError(
                f"El rol de BD '{role.name}' ignora RLS (superusuario o BYPASSRLS): no se arranca."
            )
        log.info("worker.started", role=role.name, jobs=len(JOBS))

        ticks = 0
        while not stop.is_set():
            for job in (heartbeat, *JOBS):
                try:
                    job(engine)
                except Exception:  # un trabajo fallido no debe tumbar el bucle
                    log.exception("worker.job_failed", job=job.__name__)
            ticks += 1
            if max_ticks is not None and ticks >= max_ticks:
                break
            stop.wait(settings.worker_poll_interval_seconds)
    finally:
        engine.dispose()
        log.info("worker.stopped")


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    run_worker(settings, stop)


if __name__ == "__main__":
    main()
