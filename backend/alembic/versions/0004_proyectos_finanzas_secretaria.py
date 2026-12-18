"""Proyectos, obligaciones, pagos, facturas recurrentes y facturas puntuales (Fase 5).

Todas son tablas de tenant: ``organization_id``, ``UNIQUE (organization_id, id)``, claves foráneas compuestas y RLS
forzado (ADR-0004). Reglas financieras (ADR-0011): importes ``NUMERIC(14,2)`` positivos, **sin saldo almacenado**
(el saldo se deriva de los pagos no anulados), pagos inmutables (solo se anulan con motivo) y ``ON DELETE RESTRICT``
en toda clave financiera.

También añade ``tasks.project_id`` (D-08: tareas de un proyecto) y amplía los tipos de aviso de la bandeja con los
vencimientos de obligaciones y facturas.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "payments",
    "bill_occurrences",
    "recurring_bills",
    "obligations",
    "project_updates",
    "projects",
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
    # ------------------------------------------------------------------ projects
    op.execute(
        """
        CREATE TABLE projects (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            name text NOT NULL,
            description text,
            objective text,
            owner_membership_id uuid,
            start_date date,
            due_date date,
            status text NOT NULL DEFAULT 'planned',
            target_kind text,
            target_amount numeric(14, 2),
            currency char(3) NOT NULL DEFAULT 'COP',
            archived_at timestamptz,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_projects_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_projects_name CHECK (length(btrim(name)) > 0),
            CONSTRAINT ck_projects_dates CHECK (start_date IS NULL OR due_date IS NULL OR due_date >= start_date),
            CONSTRAINT ck_projects_status CHECK (status IN ('planned', 'active', 'on_hold', 'completed', 'cancelled')),
            CONSTRAINT ck_projects_target_kind CHECK (target_kind IS NULL OR target_kind IN ('budget', 'fundraising_goal')),
            CONSTRAINT ck_projects_target_amount CHECK (target_amount IS NULL OR target_amount >= 0),
            CONSTRAINT ck_projects_target_pair CHECK ((target_kind IS NULL) = (target_amount IS NULL)),
            CONSTRAINT ck_projects_currency CHECK (currency = 'COP'),
            CONSTRAINT fk_projects_owner FOREIGN KEY (organization_id, owner_membership_id)
                REFERENCES memberships (organization_id, id) ON DELETE SET NULL (owner_membership_id)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_projects_org_name ON projects (organization_id, lower(name)) "
        "WHERE archived_at IS NULL"
    )
    op.execute("CREATE INDEX ix_projects_org_status ON projects (organization_id, status)")
    op.execute("CREATE INDEX ix_projects_org_due ON projects (organization_id, due_date)")
    _updated_at_trigger("projects")

    # ------------------------------------------------------------------ project_updates (inmutables)
    op.execute(
        """
        CREATE TABLE project_updates (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            project_id uuid NOT NULL,
            body text NOT NULL,
            status_snapshot text NOT NULL,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_project_updates_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_project_updates_body CHECK (length(btrim(body)) > 0),
            CONSTRAINT ck_project_updates_status CHECK (
                status_snapshot IN ('planned', 'active', 'on_hold', 'completed', 'cancelled')),
            CONSTRAINT fk_project_updates_project FOREIGN KEY (organization_id, project_id)
                REFERENCES projects (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_project_updates_project_created ON project_updates "
        "(organization_id, project_id, created_at DESC)"
    )

    # ------------------------------------------------------------------ tasks.project_id (D-08)
    op.execute("ALTER TABLE tasks ADD COLUMN project_id uuid")
    op.execute(
        "ALTER TABLE tasks ADD CONSTRAINT fk_tasks_project FOREIGN KEY (organization_id, project_id) "
        "REFERENCES projects (organization_id, id) ON DELETE RESTRICT"
    )
    op.execute(
        "CREATE INDEX ix_tasks_org_project ON tasks (organization_id, project_id) "
        "WHERE project_id IS NOT NULL"
    )

    # ------------------------------------------------------------------ obligations
    op.execute(
        """
        CREATE TABLE obligations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            project_id uuid,
            title text NOT NULL,
            counterparty text,
            reference text,
            amount_total numeric(14, 2) NOT NULL,
            currency char(3) NOT NULL DEFAULT 'COP',
            due_date date NOT NULL,
            status text NOT NULL DEFAULT 'active',
            notes text,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_obligations_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_obligations_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_obligations_amount CHECK (amount_total > 0),
            CONSTRAINT ck_obligations_status CHECK (status IN ('active', 'cancelled')),
            CONSTRAINT ck_obligations_currency CHECK (currency = 'COP'),
            CONSTRAINT fk_obligations_project FOREIGN KEY (organization_id, project_id)
                REFERENCES projects (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_obligations_org_due ON obligations (organization_id, due_date) "
        "WHERE status = 'active'"
    )
    op.execute(
        "CREATE INDEX ix_obligations_org_project ON obligations (organization_id, project_id)"
    )
    _updated_at_trigger("obligations")

    # ------------------------------------------------------------------ recurring_bills (Secretaría)
    op.execute(
        """
        CREATE TABLE recurring_bills (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            title text NOT NULL,
            provider text,
            category_id uuid NOT NULL,
            recurrence_rule text NOT NULL,
            start_date date NOT NULL,
            end_date date,
            expected_amount numeric(14, 2),
            currency char(3) NOT NULL DEFAULT 'COP',
            status text NOT NULL DEFAULT 'active',
            notes text,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_recurring_bills_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_recurring_bills_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_recurring_bills_rule CHECK (recurrence_rule ~ '^FREQ=MONTHLY;BYMONTHDAY=([1-9]|[12][0-9]|3[01])$'),
            CONSTRAINT ck_recurring_bills_dates CHECK (end_date IS NULL OR end_date >= start_date),
            CONSTRAINT ck_recurring_bills_expected CHECK (expected_amount IS NULL OR expected_amount > 0),
            CONSTRAINT ck_recurring_bills_status CHECK (status IN ('active', 'paused', 'ended')),
            CONSTRAINT ck_recurring_bills_currency CHECK (currency = 'COP'),
            CONSTRAINT fk_recurring_bills_category FOREIGN KEY (organization_id, category_id)
                REFERENCES categories (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_recurring_bills_org_status ON recurring_bills (organization_id, status)"
    )
    _updated_at_trigger("recurring_bills")

    # ------------------------------------------------------------------ bill_occurrences
    # recurring_bill_id NULL = factura puntual. created_by NULL = la generó el worker.
    op.execute(
        """
        CREATE TABLE bill_occurrences (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            recurring_bill_id uuid,
            title text NOT NULL,
            provider text,
            category_id uuid NOT NULL,
            invoice_number text,
            period_start date NOT NULL,
            period_end date NOT NULL,
            due_date date NOT NULL,
            amount numeric(14, 2),
            currency char(3) NOT NULL DEFAULT 'COP',
            status text NOT NULL DEFAULT 'active',
            notes text,
            created_by uuid REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_bill_occurrences_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_bill_occurrences_title CHECK (length(btrim(title)) > 0),
            CONSTRAINT ck_bill_occurrences_period CHECK (period_end >= period_start),
            CONSTRAINT ck_bill_occurrences_amount CHECK (amount IS NULL OR amount > 0),
            CONSTRAINT ck_bill_occurrences_status CHECK (status IN ('active', 'cancelled')),
            CONSTRAINT ck_bill_occurrences_currency CHECK (currency = 'COP'),
            CONSTRAINT fk_bill_occurrences_recurring FOREIGN KEY (organization_id, recurring_bill_id)
                REFERENCES recurring_bills (organization_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_bill_occurrences_category FOREIGN KEY (organization_id, category_id)
                REFERENCES categories (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    # Idempotencia de la generación periódica: una sola factura por serie y periodo.
    op.execute(
        "CREATE UNIQUE INDEX uq_bill_occurrences_recurring_period ON bill_occurrences "
        "(organization_id, recurring_bill_id, period_start) WHERE recurring_bill_id IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX ix_bill_occurrences_org_due ON bill_occurrences (organization_id, due_date) "
        "WHERE status = 'active'"
    )
    _updated_at_trigger("bill_occurrences")

    # ------------------------------------------------------------------ payments (inmutables; se anulan, no se editan)
    op.execute(
        """
        CREATE TABLE payments (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            organization_id uuid NOT NULL REFERENCES organizations (id) ON DELETE RESTRICT,
            obligation_id uuid,
            bill_occurrence_id uuid,
            amount numeric(14, 2) NOT NULL,
            currency char(3) NOT NULL DEFAULT 'COP',
            paid_on date NOT NULL,
            reference text,
            notes text,
            voided_at timestamptz,
            voided_by uuid REFERENCES users (id) ON DELETE RESTRICT,
            void_reason text,
            created_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_payments_organization_id_id UNIQUE (organization_id, id),
            CONSTRAINT ck_payments_amount CHECK (amount > 0),
            CONSTRAINT ck_payments_currency CHECK (currency = 'COP'),
            CONSTRAINT ck_payments_one_target CHECK (num_nonnulls(obligation_id, bill_occurrence_id) = 1),
            CONSTRAINT ck_payments_void CHECK (
                (voided_at IS NULL) = (void_reason IS NULL) AND (voided_at IS NULL) = (voided_by IS NULL)),
            CONSTRAINT ck_payments_void_reason CHECK (void_reason IS NULL OR length(btrim(void_reason)) > 0),
            CONSTRAINT fk_payments_obligation FOREIGN KEY (organization_id, obligation_id)
                REFERENCES obligations (organization_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_payments_bill_occurrence FOREIGN KEY (organization_id, bill_occurrence_id)
                REFERENCES bill_occurrences (organization_id, id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_payments_org_obligation ON payments (organization_id, obligation_id)"
    )
    op.execute(
        "CREATE INDEX ix_payments_org_bill_occurrence ON payments (organization_id, bill_occurrence_id)"
    )
    op.execute("CREATE INDEX ix_payments_org_paid_on ON payments (organization_id, paid_on)")

    for table in _TABLES:
        _tenant_rls(table)

    # ------------------------------------------------------------------ avisos de vencimiento
    op.execute("ALTER TABLE notifications DROP CONSTRAINT ck_notifications_type")
    op.execute(
        "ALTER TABLE notifications ADD CONSTRAINT ck_notifications_type CHECK (type IN ("
        "'event_reminder', 'special_date_reminder', 'task_assigned', 'task_due', "
        "'obligation_due', 'bill_due'))"
    )

    # ------------------------------------------------------------------ privilegios mínimos
    # El historial no se reescribe ni se borra: las novedades de proyecto solo se insertan, y un pago solo admite
    # el cambio de su anulación (voided_*). Los importes, fechas y referencias de un pago no se pueden modificar.
    op.execute("REVOKE ALL ON project_updates, payments FROM ipuc_app, ipuc_worker")
    op.execute("GRANT SELECT, INSERT ON project_updates TO ipuc_app")
    op.execute("GRANT SELECT, INSERT ON payments TO ipuc_app")
    op.execute("GRANT UPDATE (voided_at, voided_by, void_reason) ON payments TO ipuc_app")
    # El worker solo genera facturas del periodo y lee lo necesario para avisar.
    op.execute(
        "REVOKE ALL ON projects, obligations, recurring_bills, bill_occurrences FROM ipuc_worker"
    )
    op.execute("GRANT SELECT ON obligations, recurring_bills TO ipuc_worker")
    op.execute("GRANT SELECT, INSERT ON bill_occurrences TO ipuc_worker")
    op.execute("GRANT SELECT ON payments TO ipuc_worker")
    # Lo financiero no se borra desde la aplicación: se cancela (los pagos, además, solo se anulan).
    op.execute("REVOKE DELETE ON obligations, recurring_bills, bill_occurrences FROM ipuc_app")


def downgrade() -> None:
    op.execute("DELETE FROM notifications WHERE type IN ('obligation_due', 'bill_due')")
    op.execute("ALTER TABLE notifications DROP CONSTRAINT ck_notifications_type")
    op.execute(
        "ALTER TABLE notifications ADD CONSTRAINT ck_notifications_type CHECK (type IN ("
        "'event_reminder', 'special_date_reminder', 'task_assigned', 'task_due'))"
    )
    op.execute("ALTER TABLE tasks DROP COLUMN project_id")
    for table in _TABLES:
        op.execute(f"DROP TABLE {table}")
