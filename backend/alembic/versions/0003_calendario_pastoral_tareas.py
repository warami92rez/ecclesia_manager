"""Calendario, familia pastoral, tareas y bandeja de notificaciones (Fase 4).

Todas son tablas de tenant: ``organization_id``, ``UNIQUE (organization_id, id)``, claves foráneas compuestas
(la base impide relacionar filas de iglesias distintas) y RLS forzado (ADR-0004).

Diferencias deliberadas con el diseño de la Fase 0 (docs/04-modelo-datos.md), por minimización de datos y para no
dejar columnas sin función (ADR-0018): ``people_records`` no lleva ``privacy_level`` ni ``notes``; la bandeja no
lleva todavía ``notification_deliveries`` (el correo está descartado por la decisión D-01/D-19).

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "notifications",
    "tasks",
    "reminder_rules",
    "special_dates",
    "people_records",
    "event_exceptions",
    "events",
)


def _tenant_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} "
        "USING (organization_id = app_current_org()) "
        "WITH CHECK (organization_id = app_current_org())"
    )


def _updated_at_trigger(table: str) -> None:
    op.execute(
        f"CREATE TRIGGER {table}_set_updated_at BEFORE UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def upgrade() -> None:
    # ------------------------------------------------------------------ events
    op.execute(
        """
        CREATE TABLE events (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            title text NOT NULL,
            description text,
            category_id uuid NOT NULL,
            starts_at timestamptz NOT NULL,
            ends_at timestamptz,
            all_day boolean NOT NULL DEFAULT false,
            timezone text NOT NULL,
            recurrence_rule text,
            responsible_membership_id uuid,
            status text NOT NULL DEFAULT 'scheduled',
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_events_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_events_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_events_ends_after_start CHECK (ends_at IS NULL OR ends_at >= starts_at),
            CONSTRAINT ck_events_status CHECK (status IN ('scheduled', 'completed', 'cancelled')),
            CONSTRAINT ck_events_recurrence_rule CHECK (recurrence_rule IS NULL OR length(btrim(recurrence_rule)) > 0),
            CONSTRAINT fk_events_category FOREIGN KEY (organization_id, category_id)
                REFERENCES categories (organization_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_events_responsible FOREIGN KEY (organization_id, responsible_membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE SET NULL (responsible_membership_id)
        )
        """
    )
    op.execute("CREATE INDEX ix_events_org_starts ON events (organization_id, starts_at)")
    op.execute(
        "CREATE INDEX ix_events_org_status_starts ON events (organization_id, status, starts_at)"
    )
    op.execute(
        "CREATE INDEX ix_events_org_responsible ON events (organization_id, responsible_membership_id)"
    )
    _updated_at_trigger("events")

    # ------------------------------------------------------------------ event_exceptions (D-07: solo cancelación)
    op.execute(
        """
        CREATE TABLE event_exceptions (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            event_id uuid NOT NULL,
            original_start timestamptz NOT NULL,
            kind text NOT NULL DEFAULT 'cancelled',
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_event_exceptions_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT uq_event_exceptions_event_start UNIQUE (organization_id, event_id, original_start),
            CONSTRAINT ck_event_exceptions_kind CHECK (kind IN ('cancelled')),
            CONSTRAINT fk_event_exceptions_event FOREIGN KEY (organization_id, event_id)
                REFERENCES events (organization_id, id) ON DELETE CASCADE
        )
        """
    )

    # ------------------------------------------------------------------ familia pastoral (permiso propio pastoral:*)
    op.execute(
        """
        CREATE TABLE people_records (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            display_name text NOT NULL,
            relationship text NOT NULL,
            archived_at timestamptz,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_people_records_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_people_records_display_name CHECK (length(btrim(display_name)) > 0),
            CONSTRAINT ck_people_records_relationship CHECK (relationship IN ('pastor', 'spouse', 'child', 'other'))
        )
        """
    )
    _updated_at_trigger("people_records")

    op.execute(
        """
        CREATE TABLE special_dates (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            person_id uuid,
            kind text NOT NULL,
            title text NOT NULL,
            month smallint NOT NULL,
            day smallint NOT NULL,
            year smallint,
            recurs_annually boolean NOT NULL DEFAULT true,
            archived_at timestamptz,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_special_dates_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_special_dates_kind CHECK (
                kind IN ('birthday', 'wedding_anniversary', 'ministry_anniversary', 'recognition', 'other')),
            CONSTRAINT ck_special_dates_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_special_dates_month CHECK (month BETWEEN 1 AND 12),
            -- Combinación mes/día válida; el 29 de febrero se admite (D-04: en años no bisiestos se celebra el 28).
            CONSTRAINT ck_special_dates_day CHECK (
                day BETWEEN 1 AND CASE month WHEN 2 THEN 29 WHEN 4 THEN 30 WHEN 6 THEN 30 WHEN 9 THEN 30
                                              WHEN 11 THEN 30 ELSE 31 END),
            CONSTRAINT ck_special_dates_year CHECK (year IS NULL OR year BETWEEN 1900 AND 2200),
            -- Una fecha que no se repite necesita su año completo.
            CONSTRAINT ck_special_dates_single_needs_year CHECK (recurs_annually OR year IS NOT NULL),
            CONSTRAINT fk_special_dates_person FOREIGN KEY (organization_id, person_id)
                REFERENCES people_records (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_special_dates_org_month_day ON special_dates (organization_id, month, day)"
    )
    _updated_at_trigger("special_dates")

    # ------------------------------------------------------------------ reminder_rules
    op.execute(
        """
        CREATE TABLE reminder_rules (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            event_id uuid,
            special_date_id uuid,
            offset_days smallint NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_reminder_rules_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_reminder_rules_offset CHECK (offset_days IN (0, 1, 7, 14, 30)),
            CONSTRAINT ck_reminder_rules_one_target CHECK (num_nonnulls(event_id, special_date_id) = 1),
            CONSTRAINT fk_reminder_rules_event FOREIGN KEY (organization_id, event_id)
                REFERENCES events (organization_id, id) ON DELETE CASCADE,
            CONSTRAINT fk_reminder_rules_special_date FOREIGN KEY (organization_id, special_date_id)
                REFERENCES special_dates (organization_id, id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_reminder_rules_event_offset ON reminder_rules "
        "(organization_id, event_id, offset_days) WHERE event_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_reminder_rules_special_offset ON reminder_rules "
        "(organization_id, special_date_id, offset_days) WHERE special_date_id IS NOT NULL"
    )

    # ------------------------------------------------------------------ tasks
    op.execute(
        """
        CREATE TABLE tasks (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            title text NOT NULL,
            description text,
            observations text,
            category_id uuid NOT NULL,
            assignee_membership_id uuid,
            starts_at timestamptz,
            due_at timestamptz,
            status text NOT NULL DEFAULT 'pending',
            priority text NOT NULL DEFAULT 'normal',
            completed_at timestamptz,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_tasks_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_tasks_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_tasks_due_after_start CHECK (due_at IS NULL OR starts_at IS NULL OR due_at >= starts_at),
            CONSTRAINT ck_tasks_status CHECK (status IN ('pending', 'in_progress', 'blocked', 'completed', 'cancelled')),
            CONSTRAINT ck_tasks_priority CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
            CONSTRAINT ck_tasks_completed_at CHECK ((status = 'completed') = (completed_at IS NOT NULL)),
            CONSTRAINT fk_tasks_category FOREIGN KEY (organization_id, category_id)
                REFERENCES categories (organization_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_tasks_assignee FOREIGN KEY (organization_id, assignee_membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE SET NULL (assignee_membership_id)
        )
        """
    )
    op.execute("CREATE INDEX ix_tasks_org_status_due ON tasks (organization_id, status, due_at)")
    op.execute(
        "CREATE INDEX ix_tasks_org_assignee_status ON tasks (organization_id, assignee_membership_id, status)"
    )
    op.execute("CREATE INDEX ix_tasks_org_category ON tasks (organization_id, category_id)")
    _updated_at_trigger("tasks")

    # ------------------------------------------------------------------ notifications (bandeja en la aplicación)
    op.execute(
        """
        CREATE TABLE notifications (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            recipient_membership_id uuid NOT NULL,
            type text NOT NULL,
            title text NOT NULL,
            body text,
            entity_type text,
            entity_id uuid,
            dedupe_key text NOT NULL,
            read_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_notifications_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT uq_notifications_org_dedupe UNIQUE (organization_id, dedupe_key),
            CONSTRAINT ck_notifications_type CHECK (
                type IN ('event_reminder', 'special_date_reminder', 'task_assigned', 'task_due')),
            CONSTRAINT ck_notifications_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_notifications_dedupe CHECK (length(dedupe_key) > 0),
            CONSTRAINT fk_notifications_recipient FOREIGN KEY (organization_id, recipient_membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_notifications_recipient_created ON notifications "
        "(organization_id, recipient_membership_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_notifications_unread ON notifications "
        "(organization_id, recipient_membership_id) WHERE read_at IS NULL"
    )

    for table in _TABLES:
        _tenant_rls(table)

    # Privilegios mínimos de la bandeja: nadie reescribe ni borra avisos; el usuario solo marca «leído».
    op.execute("REVOKE ALL ON notifications FROM ipuc_app, ipuc_worker")
    op.execute("GRANT SELECT, INSERT ON notifications TO ipuc_app, ipuc_worker")
    op.execute("GRANT UPDATE (read_at) ON notifications TO ipuc_app")


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"DROP TABLE {table}")
