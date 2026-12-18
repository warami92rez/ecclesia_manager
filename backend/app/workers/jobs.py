"""Trabajos periódicos del worker. Cada uno es idempotente: puede ejecutarse N veces con el mismo resultado."""

import datetime as dt
import uuid
from collections.abc import Callable

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.logging import get_logger
from app.core.tenancy import apply_tenant_context
from app.services.reminders import GenerationResult, ReminderService

log = get_logger(__name__)


def generate_reminders_at(
    engine: Engine, now: dt.datetime, *, only: uuid.UUID | None = None
) -> dict[uuid.UUID, GenerationResult]:
    """Genera los avisos pendientes de cada iglesia activa (o solo de ``only``). Devuelve lo creado por iglesia.

    Cada iglesia se procesa en su propia transacción con su contexto de tenant (RLS): un fallo en una no afecta a
    las demás ni deja avisos a medias.
    """
    with engine.connect() as connection:
        organization_ids = [
            row[0] for row in connection.execute(text("SELECT id FROM list_active_organizations()"))
        ]
        connection.rollback()
    results: dict[uuid.UUID, GenerationResult] = {}
    for organization_id in organization_ids:
        if only is not None and organization_id != only:
            continue
        try:
            with Session(engine) as session:
                apply_tenant_context(session, organization_id=organization_id, user_id=None)
                result = ReminderService(session).generate(organization_id, now)
                session.commit()
        except Exception:  # una iglesia con error no detiene a las demás
            log.exception("worker.reminders_failed", organization_id=str(organization_id))
            continue
        results[organization_id] = result
        if result.total:
            log.info(
                "worker.reminders_created",
                organization_id=str(organization_id),
                events=result.event_reminders,
                special_dates=result.special_date_reminders,
                task_due=result.task_due_alerts,
            )
    return results


def generate_reminders(engine: Engine) -> None:
    generate_reminders_at(engine, utcnow())


JOBS: list[Callable[[Engine], None]] = [generate_reminders]
