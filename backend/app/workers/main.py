"""Worker: bucle de ejecución continua con apagado ordenado.

Latido (conexión a BD, comprobación del rol) y los trabajos registrados en ``app.workers.jobs`` (Fase 4: generación
de recordatorios; las fases 5 y 6 añaden vencimientos de facturas y limpieza).

Ejecución continua: ``python -m app.workers.main``.
Una sola pasada (para una tarea programada externa o para probar): ``python -m app.workers.main --once``; termina con
código 1 si algún trabajo falló.
"""

import argparse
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


def run_worker(settings: Settings, stop: threading.Event, *, max_ticks: int | None = None) -> int:
    """Ejecuta el bucle hasta que ``stop`` se active (o tras ``max_ticks``). Devuelve cuántos trabajos fallaron."""
    failures = 0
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
                    failures += 1
                    log.exception("worker.job_failed", job=job.__name__)
            ticks += 1
            if max_ticks is not None and ticks >= max_ticks:
                break
            stop.wait(settings.worker_poll_interval_seconds)
    finally:
        engine.dispose()
        log.info("worker.stopped")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Worker de IPUC (recordatorios y tareas periódicas)."
    )
    parser.add_argument("--once", action="store_true", help="ejecuta una sola pasada y termina")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    failures = run_worker(settings, stop, max_ticks=1 if args.once else None)
    return 1 if args.once and failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
