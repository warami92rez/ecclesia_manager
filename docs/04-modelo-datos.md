# 4. Modelo de datos inicial (PostgreSQL 16+)

> Diseño de la Fase 0. **No se ha creado ninguna tabla.** Las migraciones Alembic se escribirán en
> las Fases 1–6 y se revisarán a mano (RLS, triggers y funciones no se autogeneran).

## 4.1 Convenciones comunes

| Aspecto | Regla |
|---------|-------|
| Identificadores | `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` (integrado desde PG 13; no requiere `pgcrypto`) |
| Tenant | Toda tabla de negocio: `organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT` y `UNIQUE (organization_id, id)` |
| FKs entre entidades de negocio | **Compuestas**: `FOREIGN KEY (organization_id, parent_id) REFERENCES parent (organization_id, id)`. La BD impide relacionar filas de iglesias distintas |
| FKs opcionales | Con `MATCH SIMPLE` (por defecto) una FK compuesta con `parent_id NULL` no se valida; correcto. Para `ON DELETE SET NULL` se usa la forma por columnas de PG 15+: `ON DELETE SET NULL (parent_id)` para no anular `organization_id` |
| Auditoría de fila | `created_at timestamptz NOT NULL DEFAULT now()`; `updated_at timestamptz NOT NULL DEFAULT now()` mantenido por trigger `set_updated_at()` en tablas modificables. Tablas inmutables solo llevan `created_at` |
| Instantes / fechas | Instantes en `timestamptz` (UTC). Fechas puramente administrativas (vencimientos, periodos, cumpleaños) en `date` |
| Dinero | `NUMERIC(14,2)`, `CHECK (… > 0)` o `>= 0`; `currency CHAR(3) NOT NULL DEFAULT 'COP'` |
| Estados | `TEXT` + `CHECK (status IN (...))` (más simple de migrar que `ENUM` nativos) |
| Borrado | `ON DELETE RESTRICT` por defecto. Sin borrado físico de datos con valor histórico: se usa `status`/`archived_at`/`voided_at` |
| Cadenas | `CHECK (length(btrim(title)) > 0)` en textos obligatorios; longitudes máximas validadas en Pydantic y en `CHECK` donde importe |
| Índices | Siempre comienzan por `organization_id` en tablas de negocio |

## 4.2 Diagrama de relaciones

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ MEMBERSHIPS : "tiene"
    USERS ||--o{ MEMBERSHIPS : "pertenece"
    USERS ||--o{ USER_SESSIONS : "abre"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "solicita"
    MEMBERSHIPS ||--o| USER_SESSIONS : "activa en"
    ORGANIZATIONS ||--o{ CATEGORIES : "define"

    CATEGORIES ||--o{ EVENTS : "clasifica"
    CATEGORIES ||--o{ TASKS : "clasifica"
    CATEGORIES ||--o{ RECURRING_BILLS : "clasifica"
    MEMBERSHIPS ||--o{ EVENTS : "responsable"
    EVENTS ||--o{ EVENT_EXCEPTIONS : "excepciones"
    EVENTS ||--o{ REMINDER_RULES : "recordatorios"
    SPECIAL_DATES ||--o{ REMINDER_RULES : "recordatorios"
    PEOPLE_RECORDS ||--o{ SPECIAL_DATES : "fechas"

    MEMBERSHIPS ||--o{ TASKS : "responsable"
    PROJECTS ||--o{ TASKS : "actividades (opcional, D-08)"
    MEETINGS ||--o{ AGREEMENTS : "genera"
    AGREEMENTS ||--o| TASKS : "se convierte en"
    AGREEMENTS ||--o{ AGREEMENT_UPDATES : "seguimiento"
    MEETINGS ||--o{ MEETING_PARTICIPANTS : "asisten"
    MEMBERSHIPS ||--o{ AGREEMENTS : "responsable"

    MEMBERSHIPS ||--o{ PROJECTS : "responsable"
    PROJECTS ||--o{ PROJECT_UPDATES : "bitácora"
    PROJECTS ||--o{ OBLIGATIONS : "compromisos"
    OBLIGATIONS ||--o{ PAYMENTS : "pagos"
    RECURRING_BILLS ||--o{ BILL_OCCURRENCES : "periodos"
    BILL_OCCURRENCES ||--o{ PAYMENTS : "pagos"

    DOCUMENTS ||--o{ DOCUMENT_LINKS : "vinculado a"
    PROJECTS ||--o{ DOCUMENT_LINKS : "soporte"
    OBLIGATIONS ||--o{ DOCUMENT_LINKS : "soporte"
    PAYMENTS ||--o{ DOCUMENT_LINKS : "soporte"
    BILL_OCCURRENCES ||--o{ DOCUMENT_LINKS : "soporte"
    MEETINGS ||--o{ DOCUMENT_LINKS : "soporte"

    MEMBERSHIPS ||--o{ NOTIFICATIONS : "recibe"
    NOTIFICATIONS ||--o{ NOTIFICATION_DELIVERIES : "canales"
    MEMBERSHIPS ||--o{ NOTIFICATION_PREFERENCES : "prefiere"
    USERS ||--o{ AUDIT_LOGS : "actor"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "registra"
```

*(Toda entidad de negocio además lleva `organization_id → organizations`; se omite del diagrama por legibilidad.
`created_by`/`uploaded_by` apuntan a `users`.)*

## 4.3 Políticas RLS

```sql
-- Funciones auxiliares (esquema; propietario ipuc_owner)
CREATE FUNCTION app_current_org() RETURNS uuid LANGUAGE sql STABLE AS
  $$ SELECT nullif(current_setting('app.current_org', true), '')::uuid $$;
CREATE FUNCTION app_current_user() RETURNS uuid LANGUAGE sql STABLE AS
  $$ SELECT nullif(current_setting('app.current_user', true), '')::uuid $$;

-- Patrón para TODA tabla de negocio (generado por helper de migración, verificado por test de arquitectura)
ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks FORCE  ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON tasks
  USING      (organization_id = app_current_org())
  WITH CHECK (organization_id = app_current_org());
```

| Tabla | Política |
|-------|----------|
| Todas las de §4.4.3 en adelante | `tenant_isolation` (arriba) |
| `organizations` | `SELECT` si `id = app_current_org()`; `UPDATE` solo `church_admin` vía servicio; `INSERT`/`DELETE` solo con `ipuc_owner` (comando administrativo) |
| `memberships` | `organization_id = app_current_org() OR user_id = app_current_user()` (necesario para listar «mis iglesias» tras el login); escritura solo con `organization_id = app_current_org()` |
| `users` | Fila propia, o usuarios con membresía en la organización activa |
| `user_sessions`, `password_reset_tokens` | `user_id = app_current_user()`; resolución por token mediante funciones `SECURITY DEFINER` |
| `audit_logs` | `SELECT`/`INSERT` por tenant; **sin** `UPDATE`/`DELETE` para `ipuc_app` (`REVOKE`) |

`list_active_organizations()` (`SECURITY DEFINER`, `EXECUTE` solo para `ipuc_worker`) devuelve ids de iglesias
activas; el worker itera fijando el contexto de cada una.

**Prueba de arquitectura:** consulta `pg_class`/`pg_policy` y falla si existe una tabla con columna
`organization_id` sin RLS forzado + política, o sin `UNIQUE (organization_id, id)`.

## 4.4 Especificación de entidades

Tipos abreviados: `uuid`, `text`, `tstz` = `timestamptz`, `num` = `NUMERIC(14,2)`. «PK» = clave primaria.
En todas: `id uuid PK`, y las tablas de negocio llevan `organization_id` + `UNIQUE (organization_id, id)` (no se repite).

### 4.4.1 Identidad y acceso (globales)

**organizations** — tenant raíz.
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| name | text | NOT NULL, no vacío (nombre visible) |
| short_name | text | NOT NULL |
| slug | text | NOT NULL UNIQUE, `CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$')` |
| city | text | NULL |
| status | text | NOT NULL DEFAULT `'active'`, `IN ('active','suspended','archived')` |
| timezone | text | NOT NULL DEFAULT `'America/Bogota'` (validada contra `zoneinfo` en la aplicación) |
| currency | char(3) | NOT NULL DEFAULT `'COP'` |
| reminder_time | time | NOT NULL DEFAULT `'07:00'` — hora local de envío de recordatorios por día |
| due_alert_offsets | smallint[] | NOT NULL DEFAULT `'{7,1,0}'` — días de aviso para vencimientos (obligaciones, facturas) |
| created_at, updated_at | tstz | |
Índices: `UNIQUE(slug)`.

**users**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| email | citext | NOT NULL, UNIQUE (extensión `citext`; alternativa: índice único sobre `lower(email)`) |
| full_name | text | NOT NULL |
| password_hash | text | NOT NULL (Argon2id; nunca texto plano) |
| status | text | NOT NULL DEFAULT `'active'`, `IN ('active','invited','disabled')` |
| is_platform_admin | boolean | NOT NULL DEFAULT false |
| last_login_at | tstz | NULL |
| created_at, updated_at | tstz | |

**memberships** — une usuario con iglesia. *(tenant)*
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| organization_id | uuid | FK `organizations` |
| user_id | uuid | FK `users` ON DELETE RESTRICT |
| role | text | NOT NULL, `IN ('church_admin','secretary','pastor','treasurer','deacon','viewer')` |
| status | text | NOT NULL DEFAULT `'active'`, `IN ('invited','active','revoked')` |
| created_at, updated_at | tstz | |
Restricciones: `UNIQUE (organization_id, user_id)`. Índice: `(user_id) WHERE status='active'`.
Regla de servicio: toda iglesia activa conserva ≥ 1 `church_admin` activo.

**user_sessions** — sesiones server-side.
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| user_id | uuid | FK `users` ON DELETE CASCADE |
| token_hash | bytea | NOT NULL UNIQUE (SHA-256 del token; el token solo existe en la cookie) |
| active_membership_id | uuid | NULL, FK compuesta `(user_id, active_membership_id) → memberships(user_id, id)`; define la organización activa |
| ip | inet | NULL |
| user_agent | text | NULL (truncado) |
| created_at, last_seen_at, expires_at | tstz | NOT NULL |
| revoked_at | tstz | NULL |
Índices: `(user_id) WHERE revoked_at IS NULL`, `(expires_at)` (limpieza).

**password_reset_tokens**: `user_id` FK CASCADE · `created_by_user_id` (quién generó el enlace asistido) · `token_hash bytea UNIQUE` · `expires_at tstz` · `used_at tstz NULL` · `created_at`. Índice `(user_id, created_at)`.

**login_attempts**: `identifier_hash bytea` (hash del correo) · `ip inet` · `succeeded boolean` · `attempted_at tstz`. Índice `(identifier_hash, attempted_at)`, `(ip, attempted_at)`; limpieza periódica por el worker.

### 4.4.2 Catálogos

**categories** *(tenant)* — categorías configurables por iglesia (ADR-0013); se siembran al crear la iglesia.
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| scope | text | NOT NULL, `IN ('event','task','bill')` |
| name | text | NOT NULL |
| color | text | NULL, `CHECK (color ~ '^#[0-9a-fA-F]{6}$')` |
| is_system | boolean | NOT NULL DEFAULT false (las semilla no se borran, se archivan) |
| sort_order | smallint | NOT NULL DEFAULT 0 |
| archived_at | tstz | NULL |
Restricciones: `UNIQUE (organization_id, scope, lower(name))`.
Semillas **de tareas** (prompt): Aseo, Apertura, Preparación del templo, Cierre, Mantenimiento, Administración, Actividades especiales.
Semillas de eventos y de facturas: **por confirmar** (D-11); propuesta mínima: eventos «Culto», «Reunión», «Actividad especial», «Otro»; facturas «Arriendo», «Agua», «Energía», «Gas», «Internet», «Otro».

### 4.4.3 Calendario

**events**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| title | text | NOT NULL |
| description | text | NULL |
| category_id | uuid | NOT NULL, FK compuesta `categories` |
| starts_at | tstz | NOT NULL |
| ends_at | tstz | NULL, `CHECK (ends_at IS NULL OR ends_at >= starts_at)` |
| all_day | boolean | NOT NULL DEFAULT false |
| timezone | text | NOT NULL (copia de la zona de la iglesia al crear; fija la interpretación de la RRULE) |
| recurrence_rule | text | NULL — RRULE RFC 5545 (sin DTSTART; este es `starts_at`). Validada y acotada (p. ej. máx. 5 años / `COUNT`) en el servicio |
| responsible_membership_id | uuid | NULL, FK compuesta `memberships` |
| status | text | NOT NULL DEFAULT `'scheduled'`, `IN ('scheduled','completed','cancelled')` |
| created_by | uuid | NOT NULL FK `users` |
| created_at, updated_at | tstz | |
Índices: `(organization_id, starts_at)`, `(organization_id, status, starts_at)`, `(organization_id, responsible_membership_id)`.

**event_exceptions** — ocurrencias canceladas de una serie.
`event_id` FK compuesta · `original_start tstz NOT NULL` · `kind text NOT NULL DEFAULT 'cancelled' CHECK (kind IN ('cancelled'))` (ampliable a `moved` → D-07) · `created_by` · `created_at`. `UNIQUE (event_id, original_start)`.

**reminder_rules** — recordatorios de eventos y de fechas especiales.
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| event_id | uuid | NULL, FK compuesta `events` ON DELETE CASCADE |
| special_date_id | uuid | NULL, FK compuesta `special_dates` ON DELETE CASCADE |
| offset_days | smallint | NOT NULL, `CHECK (offset_days IN (0,1,7,14,30))` (extensible por migración) |
| created_at | tstz | NOT NULL — el worker ignora disparos anteriores a este instante |
Restricciones: `CHECK (num_nonnulls(event_id, special_date_id) = 1)`; `UNIQUE (organization_id, event_id, offset_days)` y `UNIQUE (organization_id, special_date_id, offset_days)` (parciales sobre no nulos).

### 4.4.4 Familia pastoral *(permiso propio `pastoral:*`)*

**people_records** — registro mínimo.
`display_name text NOT NULL` · `relationship text NOT NULL CHECK IN ('pastor','spouse','child','other')` · `privacy_level text NOT NULL DEFAULT 'pastoral_only' CHECK IN ('pastoral_only','organization')` · `notes text NULL` (uso desaconsejado; sin datos sensibles) · `archived_at`.

**special_dates**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| person_id | uuid | NULL, FK compuesta `people_records` |
| kind | text | NOT NULL, `IN ('birthday','wedding_anniversary','ministry_anniversary','recognition','other')` |
| title | text | NOT NULL |
| month, day | smallint | NOT NULL, `month BETWEEN 1 AND 12`, `day BETWEEN 1 AND 31` + CHECK de combinación válida (permite 29-feb) |
| year | smallint | NULL — año de origen (permite calcular «cumple N años / N años de ministerio»); opcional por privacidad, especialmente para menores |
| recurs_annually | boolean | NOT NULL DEFAULT true |
| archived_at | tstz | NULL |
Índices: `(organization_id, month, day)`.
No contiene ningún campo de evaluación, asistencia o desempeño (requisito de privacidad).

### 4.4.5 Tareas

**tasks**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| title | text | NOT NULL |
| description | text | NULL |
| observations | text | NULL |
| category_id | uuid | NOT NULL, FK compuesta `categories` |
| assignee_membership_id | uuid | NULL, FK compuesta `memberships` |
| project_id | uuid | NULL, FK compuesta `projects` — **solo si D-08 se aprueba** |
| source_agreement_id | uuid | NULL, FK compuesta `agreements`, **UNIQUE** (conversión idempotente) |
| starts_at | tstz | NULL |
| due_at | tstz | NULL, `CHECK (due_at IS NULL OR starts_at IS NULL OR due_at >= starts_at)` |
| status | text | NOT NULL DEFAULT `'pending'`, `IN ('pending','in_progress','blocked','completed','cancelled')` |
| priority | text | NOT NULL DEFAULT `'normal'`, `IN ('low','normal','high','urgent')` |
| completed_at | tstz | NULL, `CHECK ((status = 'completed') = (completed_at IS NOT NULL))` |
| created_by | uuid | NOT NULL FK `users` |
| created_at, updated_at | tstz | |
Índices: `(organization_id, status, due_at)`, `(organization_id, assignee_membership_id, status)`, `(organization_id, category_id)`.
«Vencida» es **derivado**: `due_at < now() AND status NOT IN ('completed','cancelled')`.

### 4.4.6 Proyectos

**projects**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| name | text | NOT NULL, `UNIQUE (organization_id, lower(name)) WHERE archived_at IS NULL` |
| description, objective | text | NULL |
| owner_membership_id | uuid | NULL, FK compuesta `memberships` |
| start_date, due_date | date | NULL, `CHECK (due_date >= start_date)` |
| status | text | NOT NULL DEFAULT `'planned'`, `IN ('planned','active','on_hold','completed','cancelled')` |
| target_kind | text | NULL, `IN ('budget','fundraising_goal')` |
| target_amount | num | NULL, `CHECK (target_amount >= 0)`; `CHECK ((target_amount IS NULL) = (target_kind IS NULL))` |
| currency | char(3) | NOT NULL DEFAULT `'COP'` |
| archived_at | tstz | NULL |
| created_at, updated_at | tstz | |
Índices: `(organization_id, status)`, `(organization_id, due_date)`.

**project_updates** *(inmutable)*: `project_id` FK compuesta · `body text NOT NULL` · `status_snapshot text NOT NULL` (copia de `projects.status`) · `created_by` · `created_at`. Índice `(organization_id, project_id, created_at DESC)`.

### 4.4.7 Finanzas administrativas

**obligations**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| project_id | uuid | NULL, FK compuesta `projects` |
| title | text | NOT NULL |
| counterparty | text | NULL (acreedor/beneficiario) |
| reference | text | NULL |
| amount_total | num | NOT NULL, `CHECK (amount_total > 0)` |
| currency | char(3) | NOT NULL DEFAULT `'COP'` |
| due_date | date | NULL |
| status | text | NOT NULL DEFAULT `'active'`, `IN ('active','cancelled')` — **ciclo de vida**; el estado de pago es derivado |
| notes | text | NULL |
| created_by | uuid | NOT NULL FK `users` |
| created_at, updated_at | tstz | |
Índices: `(organization_id, due_date) WHERE status='active'`, `(organization_id, project_id)`.
**Vista/consulta de saldo:** `balance = amount_total − COALESCE(SUM(p.amount) FILTER (WHERE p.voided_at IS NULL),0)`;
estado de pago: `paid` (balance = 0) · `partial` (0 < pagado < total) · `overdue` (balance > 0 y `due_date < hoy`) · `pending`.

**payments** *(inmutables; se anulan, no se editan ni borran)*
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| obligation_id | uuid | NULL, FK compuesta `obligations` ON DELETE RESTRICT |
| bill_occurrence_id | uuid | NULL, FK compuesta `bill_occurrences` ON DELETE RESTRICT |
| amount | num | NOT NULL, `CHECK (amount > 0)` |
| paid_on | date | NOT NULL |
| reference | text | NULL (n.º de comprobante/transferencia) |
| notes | text | NULL |
| voided_at | tstz | NULL |
| voided_by | uuid | NULL FK `users` |
| void_reason | text | NULL |
| created_by | uuid | NOT NULL FK `users` |
| created_at | tstz | |
Restricciones: `CHECK (num_nonnulls(obligation_id, bill_occurrence_id) = 1)`; `CHECK ((voided_at IS NULL) = (void_reason IS NULL))`.
Índices: `(organization_id, obligation_id)`, `(organization_id, bill_occurrence_id)`, `(organization_id, paid_on)`.

### 4.4.8 Secretaría

**recurring_bills**
`title text NOT NULL` · `provider text NULL` · `category_id` FK compuesta (scope `bill`) · `recurrence_rule text NOT NULL` (p. ej. `FREQ=MONTHLY;BYMONTHDAY=5`) · `start_date date NOT NULL` · `end_date date NULL` · `expected_amount num NULL CHECK (>0)` · `currency` · `status text CHECK IN ('active','paused','ended') DEFAULT 'active'` · `notes`. Índice `(organization_id, status)`.

**bill_occurrences** — factura/periodo individual (también facturas sueltas).
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| recurring_bill_id | uuid | NULL, FK compuesta (NULL = factura puntual) |
| title | text | NOT NULL (copiado de la plantilla o escrito) |
| invoice_number | text | NULL |
| period_start, period_end | date | NOT NULL, `CHECK (period_end >= period_start)` |
| due_date | date | NOT NULL |
| amount | num | NULL (**valor por confirmar** hasta que llegue la factura), `CHECK (amount > 0)` |
| currency | char(3) | NOT NULL DEFAULT `'COP'` |
| status | text | NOT NULL DEFAULT `'active'`, `IN ('active','cancelled')` — pago derivado, igual que obligaciones |
| notes | text | NULL |
| created_at, updated_at | tstz | |
Restricciones: `UNIQUE (organization_id, recurring_bill_id, period_start) WHERE recurring_bill_id IS NOT NULL` (la generación por el worker es idempotente).
Índices: `(organization_id, due_date) WHERE status='active'`.
Regla de servicio: no se registran pagos mientras `amount IS NULL`.

### 4.4.9 Reuniones y actas

**meetings**: `title text NOT NULL` · `held_at tstz NOT NULL` · `development text NULL` (desarrollo) · `decisions text NULL` · `status text CHECK IN ('draft','approved') DEFAULT 'draft'` · `created_by` · timestamps. Índice `(organization_id, held_at DESC)`.

**meeting_participants**: `meeting_id` FK compuesta CASCADE · `membership_id uuid NULL` FK compuesta · `display_name text NOT NULL` (permite invitados sin cuenta). `UNIQUE (organization_id, meeting_id, display_name)`.

**agreements**
`meeting_id` FK compuesta NOT NULL · `title text NOT NULL` · `description text NULL` · `owner_membership_id uuid NULL` FK compuesta · `due_date date NULL` · `status text CHECK IN ('open','in_progress','completed','cancelled') DEFAULT 'open'` · timestamps. Índices `(organization_id, status, due_date)`, `(organization_id, meeting_id)`.

**agreement_updates** *(inmutable)*: `agreement_id` FK compuesta · `body text NOT NULL` · `status_snapshot text NOT NULL` · `created_by` · `created_at`. (Seguimiento del acuerdo.)

### 4.4.10 Documentos

**documents**
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| storage_key | text | NOT NULL UNIQUE, `CHECK (storage_key LIKE 'org/' \|\| organization_id::text \|\| '/%')` — la clave del objeto incluye el tenant |
| file_name | text | NOT NULL (nombre original; solo metadato) |
| mime_type | text | NOT NULL (detectado por contenido) |
| size_bytes | bigint | NOT NULL, `CHECK (size_bytes > 0)` |
| sha256 | bytea | NOT NULL |
| uploaded_by | uuid | NOT NULL FK `users` |
| created_at | tstz | |
| deleted_at | tstz | NULL — borrado lógico; el objeto se purga tras un periodo de retención |

**document_links** — vínculo tipado (ADR-0012).
`document_id` FK compuesta · `project_id`, `obligation_id`, `payment_id`, `bill_occurrence_id`, `meeting_id` (todas NULL, FK compuestas) ·
`CHECK (num_nonnulls(project_id, obligation_id, payment_id, bill_occurrence_id, meeting_id) = 1)` · `created_by` · `created_at`.
Un índice único parcial por cada objetivo evita vincular el mismo documento dos veces. Índices `(organization_id, <fk>)`.
Acceso a un documento = acceso de lectura a **alguna** entidad vinculada.

### 4.4.11 Notificaciones

**notifications** — bandeja in-app (una fila por destinatario).
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| recipient_membership_id | uuid | NOT NULL, FK compuesta `memberships` |
| type | text | NOT NULL, p. ej. `event_reminder`, `special_date_reminder`, `due_alert`, `task_assigned` |
| title | text | NOT NULL |
| body | text | NULL (sin datos sensibles: los correos y avisos enlazan, no vuelcan contenido) |
| entity_type | text | NULL (para navegar; **referencia blanda**, el servicio valida acceso al abrir) |
| entity_id | uuid | NULL |
| dedupe_key | text | NOT NULL, `UNIQUE (organization_id, dedupe_key)` |
| read_at | tstz | NULL |
| created_at | tstz | |
Índices: `(organization_id, recipient_membership_id, created_at DESC)`, parcial `(organization_id, recipient_membership_id) WHERE read_at IS NULL`.

**notification_deliveries** — **outbox** por canal.
| Columna | Tipo | Restricciones |
|---------|------|---------------|
| notification_id | uuid | NOT NULL, FK compuesta |
| channel | text | NOT NULL, `IN ('email')` (ampliable: `whatsapp` futuro) |
| recipient_address | text | NOT NULL (copia del correo en el momento del envío) |
| status | text | NOT NULL DEFAULT `'pending'`, `IN ('pending','sending','sent','failed','dead')` |
| attempts | smallint | NOT NULL DEFAULT 0 |
| next_attempt_at | tstz | NOT NULL DEFAULT now() |
| locked_until | tstz | NULL (lease del worker) |
| last_error | text | NULL (sin datos sensibles) |
| provider_message_id | text | NULL |
| sent_at | tstz | NULL |
| created_at, updated_at | tstz | |
Restricciones: `UNIQUE (notification_id, channel)`. Índice parcial `(next_attempt_at) WHERE status IN ('pending','failed')`.

**notification_preferences**: `membership_id` FK compuesta · `channel text` · `enabled boolean` · `UNIQUE (organization_id, membership_id, channel)`. Por defecto: bandeja siempre activa; correo activo.

### 4.4.12 Auditoría

**audit_logs** *(append-only)*
`organization_id uuid NOT NULL` *(implementado así en la Fase 2; los eventos de plataforma van en la bitácora de la CLI/logs hasta que haga falta otra cosa)* · `actor_user_id uuid NULL` (NULL = sistema/worker) · `action text NOT NULL` (p. ej. `payment.created`, `payment.voided`, `membership.role_changed`, `document.downloaded`, `pastoral.viewed`) ·
`entity_type text NOT NULL` · `entity_id uuid NULL` · `metadata jsonb NOT NULL DEFAULT '{}'` (cambios mínimos; **sin contraseñas, tokens ni contenido de actas**) · `ip inet NULL` · `request_id text NULL` · `created_at tstz`.
Índices: `(organization_id, created_at DESC)`, `(organization_id, entity_type, entity_id)`.
`REVOKE UPDATE, DELETE ON audit_logs FROM ipuc_app, ipuc_worker`. A diferencia del resto, sin FK a `users` por si se elimina una cuenta (se conserva el id).

## 4.5 Reglas de integridad que deben hacerse cumplir

| Regla | Mecanismo |
|-------|-----------|
| Una fila de la iglesia A no referencia una fila de la iglesia B | FKs compuestas + RLS `WITH CHECK` |
| Cada iglesia conserva ≥ 1 `church_admin` activo | Servicio + prueba |
| Un acuerdo genera como máximo una tarea | `UNIQUE (source_agreement_id)` |
| Un recordatorio se notifica una sola vez por ocurrencia/destinatario | `UNIQUE (organization_id, dedupe_key)` + `ON CONFLICT DO NOTHING` |
| Una factura recurrente no duplica periodos | `UNIQUE (organization_id, recurring_bill_id, period_start)` |
| Un pago no supera el saldo | Servicio con `SELECT … FOR UPDATE` sobre la obligación/factura (sin CHECK, depende de otras filas) |
| `completed_at` coherente con `status` | `CHECK` |
| Pagos no se editan ni borran | Sin endpoints de edición/borrado; `voided_at` en lugar de `DELETE` |
| Logs de auditoría no se alteran | `REVOKE UPDATE, DELETE` |

## 4.6 Diferencias con el Anexo A del DOCX (y por qué)

| DOCX | Aquí | Motivo |
|------|------|--------|
| `events.category TEXT` | `category_id` FK a `categories` | Categorías configurables sin migración |
| `tasks.status 'open'` | `'pending'` | Coincide con el vocabulario del prompt |
| `memberships.role` sin admin | Añade `church_admin`; `platform_admin` va en `users` | Prompt maestro |
| `UNIQUE(organization_id,id)` solo en algunas tablas | En **todas** las de negocio | Habilita FKs compuestas |
| FKs simples | FKs compuestas | Aislamiento por esquema |
| `event_reminders (channel, recipient)` | `reminder_rules (offset_days)` + `notification_preferences` | Evita duplicar reglas para fechas pastorales; canal por preferencia |
| `notifications` = cola | `notifications` + `notification_deliveries` | Separa bandeja de outbox |
| `documents (entity_type, entity_id)` | `document_links` tipada | Integridad referencial |
| `payments` solo de obligaciones | Obligación o factura | Un solo cálculo de saldo para ambos |
| `gen_random_uuid()` con `pgcrypto` | Sin extensión | Integrado desde PG 13 |
| `user_sessions.csrf_secret_hash` | Eliminada (Fase 2): el token CSRF se deriva con HMAC del token de sesión | No hay secreto que almacenar (ADR-0005) |
| `password_reset_tokens` sin autor | Añade `created_by_user_id` | Auditar el restablecimiento asistido (ADR-0006) |
| `audit_logs.organization_id` nulo | `NOT NULL` | RLS simple por tenant; ver nota en §4.4.12 |
| Sin rol de definidor | Rol `ipuc_definer` y funciones `SECURITY DEFINER` | Flujo previo al contexto de tenant sin `BYPASSRLS` en la aplicación (ADR-0004) |
