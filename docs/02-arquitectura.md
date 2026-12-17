# 2. Arquitectura propuesta

## 2.1 Vista general

Monolito modular desplegado como **4 servicios en Railway** (ADR-0001, ADR-0017):

```mermaid
flowchart LR
    U[Navegador] -->|HTTPS| FE[Frontend Next.js<br/>servicio 1]
    FE -->|"/api/* reescrito (mismo origen)<br/>red privada Railway"| BE[Backend FastAPI<br/>servicio 2]
    BE -->|SQL, rol ipuc_app, RLS| DB[(PostgreSQL<br/>servicio 3)]
    BE -->|S3 API, privado| OBJ[(Bucket S3 privado)]
    WK[Worker<br/>servicio 4] -->|SQL, rol ipuc_worker, RLS| DB
    WK -->|SMTP / API| MAIL[Proveedor de correo]
    CI[GitHub Actions] -.->|pytest, vitest, playwright| BE
```

- **Frontend** y **backend** están desacoplados y solo se comunican por API REST (OpenAPI).
- El **worker** reutiliza el mismo código Python del backend (`app.services`, `app.repositories`)
  con otro punto de entrada; nunca importa nada de `app.api`.
- No hay microservicios, colas externas ni Redis en el MVP: PostgreSQL es la cola (outbox con
  `FOR UPDATE SKIP LOCKED`) y también el almacén de sesiones y de límites de intentos de login.

## 2.2 Capas del backend

```
HTTP request
   │
   ▼
api/        Routers FastAPI: parseo, dependencias de auth/permisos, códigos HTTP. SIN lógica de negocio.
   │
   ▼
services/   Casos de uso y reglas de negocio (saldos, recurrencias, estados, permisos de dominio,
   │        transacciones, auditoría, outbox). Única capa que decide «qué se puede hacer».
   ▼
repositories/  Consultas SQLAlchemy. Únicas que tocan la sesión. Siempre dentro de una
   │           transacción con contexto de tenant ya fijado.
   ▼
models/     Entidades SQLAlchemy 2.x (typed, Mapped[]).
schemas/    DTO Pydantic (entrada/salida). Nunca se devuelven modelos ORM al cliente.
core/       Configuración, seguridad, sesión de BD y contexto de tenant, logging, errores, reloj.
workers/    Punto de entrada del worker y jobs (usan services/repositories).
```

**Reglas de dependencia:** `api → services → repositories → models`; `schemas` y `core` son
transversales; `repositories` no importan `services`; `models` no importan nada del proyecto salvo
`core.db.Base`. Se verificará con una prueba de arquitectura (import-linter o test propio, Fase 1).

**Módulos de dominio** (cada capa tiene un archivo por dominio): `auth`, `organizations`,
`memberships/permissions`, `calendar` (events, reminders), `pastoral`, `tasks`, `projects`,
`finance` (obligations, payments), `secretariat` (bills), `meetings` (meetings, agreements),
`documents`, `notifications`, `audit`.

## 2.3 Multi-tenancy (defensa en profundidad)

Base de datos y esquema compartidos; cada fila de negocio lleva `organization_id NOT NULL`
(ADR-0003, ADR-0004). Seis capas independientes, de modo que un fallo en una no expone datos:

| # | Capa | Mecanismo |
|---|------|-----------|
| 1 | Identidad | La **organización activa sale de la sesión** (`user_sessions.active_membership_id`), validada contra membresías `active`. Ningún endpoint acepta `organization_id` del cliente para decidir el tenant |
| 2 | Autorización | Dependencia `require_permission("tasks:write")` en cada router; deniega por defecto. Una prueba recorre `app.routes` y falla si hay una ruta sin dependencia de auth ni lista explícita de rutas públicas |
| 3 | Consultas | Los repositorios reciben un `TenantContext` y filtran por `organization_id` explícitamente |
| 4 | **RLS en PostgreSQL** | Política `organization_id = app_current_org()` en **todas** las tablas de negocio, con `FORCE ROW LEVEL SECURITY`. La app conecta con un rol **sin** `BYPASSRLS`, no propietario de las tablas |
| 5 | Integridad referencial | FKs **compuestas** `(organization_id, x_id) → x(organization_id, id)`: la BD rechaza relaciones entre iglesias distintas |
| 6 | Pruebas | Suite de aislamiento: para cada recurso, usuario de la iglesia A intenta leer/editar/borrar/listar/buscar/exportar/descargar datos de la iglesia B. Incluye pruebas directas contra la BD con el rol `ipuc_app` |

### Contexto de tenant por transacción

```python
# core/tenancy.py (esquema; se implementa en Fase 2)
with session.begin():                       # una transacción por request
    session.execute(text("SELECT set_config('app.current_org',  :org,  true)"), {"org": str(org_id)})
    session.execute(text("SELECT set_config('app.current_user', :user, true)"), {"user": str(user_id)})
    ...                                      # `true` = local a la transacción → no se filtra a otras
                                             # conexiones del pool al hacer COMMIT/ROLLBACK
```

- `set_config(..., is_local := true)` equivale a `SET LOCAL`: el valor muere con la transacción, por
  lo que **no puede contaminar** a la siguiente petición que reutilice la conexión del pool.
- Si el contexto no está fijado, `app_current_org()` devuelve `NULL` y las políticas no devuelven
  filas: **falla cerrado**.
- Una prueba dedicada verifica que tras un `COMMIT`/`ROLLBACK` el valor desaparece de la conexión.

### Roles de base de datos

| Rol | Uso | Privilegios |
|-----|-----|-------------|
| `ipuc_owner` | Migraciones Alembic | Propietario de objetos; ejecuta DDL. **No** lo usa la app en ejecución |
| `ipuc_app` | API | `SELECT/INSERT/UPDATE/DELETE` según tabla; sin `BYPASSRLS`; sin `CREATE`; sin `UPDATE/DELETE` en `audit_logs` |
| `ipuc_worker` | Worker | Igual que `ipuc_app` + `EXECUTE` sobre `list_active_organizations()` (función `SECURITY DEFINER`); recorre iglesias fijando el contexto de cada una |

> **Atención Railway:** la plantilla de PostgreSQL crea un usuario `postgres` con privilegios de
> superusuario, que **ignora RLS**. La aplicación nunca debe usar esa credencial en ejecución. Un
> script de aprovisionamiento (Fase 1/7) crea `ipuc_app` e `ipuc_worker` con contraseñas
> generadas en variables de Railway; ninguna contraseña vive en el repositorio ni en las migraciones.

### Tablas globales (sin `organization_id`)

`organizations`, `users`, `user_sessions`, `password_reset_tokens`, `login_attempts` también tienen
RLS (política por usuario/organización) y se acceden por funciones `SECURITY DEFINER` mínimas para
el flujo de login (`auth_lookup_user(email)`, `auth_resolve_session(token_hash)`), de modo que una
inyección SQL no pueda listar usuarios de otras iglesias. Detalle en [04-modelo-datos.md](04-modelo-datos.md#43-políticas-rls).

### Archivos, búsquedas, exportaciones y notificaciones

- **Archivos:** clave de objeto `org/{organization_id}/{uuid}`; la descarga pasa por el backend, que
  verifica permiso sobre la entidad vinculada y el tenant **antes** de leer el bucket. No hay URLs
  públicas ni listados del bucket desde el cliente (ADR-0012).
- **Búsquedas/listados:** siempre a través de repositorios con RLS activo; no existe «búsqueda global».
- **Exportaciones (futuras):** deben ejecutarse en una transacción con contexto de tenant.
- **Notificaciones:** `notifications.recipient_membership_id` con FK compuesta a `memberships`;
  el worker fija el contexto de cada iglesia antes de generar/enviar.
- **Logs:** incluyen `organization_id` y `request_id`; nunca contenido (descripciones, actas, importes).

## 2.4 Autenticación y sesiones (ADR-0005, ADR-0006)

- Contraseñas: **Argon2id** (`argon2-cffi`, parámetros por defecto OWASP revisados en Fase 2, con rehash transparente).
- Sesiones **server-side**: token opaco aleatorio de 256 bits en cookie `HttpOnly; Secure; SameSite=Lax; Path=/`;
  en BD solo se guarda su **hash SHA-256**. Expiración inactiva y absoluta configurables; revocación individual
  y «cerrar otras sesiones». Nada en `localStorage`.
- **Mismo origen:** el navegador solo habla con el dominio del frontend; Next.js reescribe `/api/*` hacia
  el backend por la red privada de Railway. Así la cookie es *first-party*, `SameSite` funciona sin
  excepciones y se evita CORS abierto. (Los dominios `*.up.railway.app` no comparten cookies entre
  servicios; esto evita depender de un dominio propio.)
- **CSRF:** protección para métodos no seguros: verificación de cabecera `Origin`/`Host` + token CSRF
  (cabecera `X-CSRF-Token` emparejada con cookie legible) además de `SameSite`.
- **Recuperación de contraseña:** token de un solo uso, 256 bits, hash en BD, caducidad corta, respuesta
  uniforme para correos inexistentes, invalida las sesiones activas al completar.
- **Límite de intentos:** contador por (correo, IP) en PostgreSQL con bloqueo temporal progresivo.
- **Organización activa:** si el usuario tiene varias membresías, `POST /auth/switch-organization` valida la
  membresía y actualiza `active_membership_id` de la sesión.

## 2.5 Fechas, zonas horarias y recurrencia (ADR-0009)

- Instantes en **UTC** (`timestamptz`); cada evento guarda la zona IANA de su iglesia (inicial `America/Bogota`).
- Recurrencia como **RRULE (RFC 5545)** en texto, interpretada en la zona de la iglesia con `zoneinfo`
  (hora de pared estable ante cambios de horario). Bogotá no tiene horario de verano, pero el modelo no lo asume.
- **El backend expande ocurrencias** para un rango (`GET /calendar/occurrences?from&to`); FullCalendar solo
  pinta. Sin lógica de recurrencia duplicada en TypeScript.
- Excepciones: `event_exceptions` (ocurrencia cancelada). Fechas anuales del 29 de febrero → decisión D-04.
- Fechas pastorales anuales: mes/día (+ año opcional) en `special_dates`; recordatorios a hora local fija.

## 2.6 Recordatorios, notificaciones y worker (ADR-0010)

```mermaid
sequenceDiagram
    participant W as Worker (bucle cada ~60 s)
    participant DB as PostgreSQL
    participant M as Proveedor de correo
    W->>DB: list_active_organizations()
    loop por iglesia (contexto RLS fijado)
        W->>DB: reminder_rules + ocurrencias en horizonte
        Note over W: fire_at = fecha local − offset_days a hora configurada<br/>solo si fire_at ≥ rule.created_at y ocurrencia futura
        W->>DB: INSERT notifications ... ON CONFLICT (organization_id, dedupe_key) DO NOTHING
        W->>DB: INSERT notification_deliveries (canal email) si el usuario lo permite
    end
    loop entregas pendientes
        W->>DB: reclamar lote (FOR UPDATE SKIP LOCKED, lease)
        W->>M: enviar correo
        W->>DB: sent / failed + next_attempt_at (backoff) / dead tras N intentos
    end
```

- **Idempotencia:** `dedupe_key = reminder_rule_id + fecha_ocurrencia + offset + destinatario`; restricción
  `UNIQUE (organization_id, dedupe_key)`. Reejecutar el worker no duplica avisos.
- **Entrega:** semántica *al menos una vez* con lease; la ventana entre «correo enviado» y «marcado enviado»
  puede duplicar un correo si el proceso cae justo ahí (se documenta; se minimiza con `provider_message_id`).
- **Varias réplicas del worker** son seguras gracias a `SKIP LOCKED`; en el MVP se despliega una.
- Los vencimientos de compromisos, facturas y tareas generan alertas con el mismo mecanismo y
  desplazamientos configurables por iglesia.
- **Reloj inyectable** (`core/clock.py`) para probar recordatorios y vencimientos sin esperar.

## 2.7 Dinero y finanzas administrativas (ADR-0011)

- `NUMERIC(14,2)` en BD; `Decimal` en Python; en JSON los importes viajan como **cadena** (`"1250000.00"`),
  nunca `float`.
- Una obligación **no almacena saldo**: `saldo = monto − Σ pagos no anulados`, calculado en SQL/servicio.
  El estado de pago (`pendiente / parcial / pagada / vencida`) es **derivado**; solo se persiste el
  ciclo de vida (`active / cancelled`).
- Los pagos son **inmutables**: se corrigen anulándolos (`voided_at`, motivo) para no perder historia.
  Registrar un pago bloquea la fila de la obligación (`SELECT … FOR UPDATE`) para evitar condiciones de carrera;
  un pago que excedería el saldo se rechaza (409) → D-09.
- Auditoría de toda mutación financiera.

## 2.8 Documentos (ADR-0012)

Metadatos en `documents`; binarios en bucket S3 privado (Railway Buckets, API compatible con S3).
Validación de tamaño, extensión y tipo MIME por **contenido** (no solo cabecera), nombre de objeto
generado (`uuid`), nombre original solo como metadato, `Content-Disposition: attachment` y
`X-Content-Type-Options: nosniff` en descarga. Sin análisis antivirus en el MVP (riesgo R-11).

## 2.9 Frontend

- **Next.js (App Router)** con rutas protegidas por *middleware* (comprobación ligera de cookie) y
  verificación real en el backend (`GET /auth/me`). Ocultar un botón **no** es control de acceso.
- **Servicios API** tipados a partir de OpenAPI (`openapi-typescript`) → los tipos del backend son la fuente de verdad.
- **TanStack Query** para estado de servidor (caché, invalidación, reintentos); sin estado global complejo.
- **Formularios:** React Hook Form + Zod; Zod valida la forma, el backend sigue siendo la autoridad.
- **Estructura por funcionalidad:** `features/<modulo>/{components,hooks,api,schemas}`; los componentes visuales no contienen reglas de negocio.
- **Diseño:** azul oscuro primario, superficies blancas/gris claro, acento dorado discreto, sidebar de 10 ítems,
  *drawer* en móvil, estados vacíos/errores/cargando en cada vista, estados con color **y** icono/texto (accesibilidad).

## 2.10 Infraestructura y operación (ADR-0017)

| Servicio Railway | Build | Notas |
|------------------|-------|-------|
| `frontend` | `frontend/Dockerfile` (Next.js `standalone`) | Variable `BACKEND_INTERNAL_URL` para el rewrite |
| `backend` | `backend/Dockerfile` (uvicorn, usuario no root) | `preDeployCommand`: `alembic upgrade head`; health check `/health/ready` |
| `worker` | Mismo Dockerfile, otro `startCommand` | Sin puerto público; reinicia ante fallo |
| `postgres` | Plantilla Railway | Backups de volumen programados + restauración a punto en el tiempo si el plan lo permite; **prueba de restauración documentada antes de producción** |
| bucket | Railway Bucket (privado) | Credenciales como variables del backend |

- Entornos `development` (Docker Compose local), `staging` y `production` con variables separadas → D-10 (costo).
- Migraciones **solo** vía Alembic; la de producción se ejecuta como paso previo al despliegue con el rol `ipuc_owner`.
- Logs JSON a stdout (`structlog`), `request_id` propagado, manejo de errores uniforme (RFC 9457 `application/problem+json`).
- `.env.example` por servicio, sin valores reales. Escaneo de secretos en CI.

## 2.11 Calidad

| Nivel | Herramienta | Qué cubre |
|-------|-------------|-----------|
| Unidad backend | pytest | Recurrencias, saldos, vencimientos, estados, reglas de recordatorio con reloj inyectado |
| Integración backend | pytest + PostgreSQL real (contenedor) | Endpoints, transacciones, constraints, **RLS con el rol `ipuc_app`** |
| Seguridad | pytest | Autenticación, autorización por rol, aislamiento entre iglesias, inyección de `organization_id`, acceso a documentos |
| Arquitectura | pytest | Rutas sin auth, tablas sin RLS/`organization_id`, capas que se saltan reglas de dependencia |
| Frontend | Vitest + Testing Library | Formularios, validaciones Zod, componentes con lógica de presentación |
| E2E | Playwright (desktop y móvil) | Login, flujo evento→recordatorio, tareas Kanban, pago parcial, aislamiento visible |
| Estático | Ruff, MyPy (strict), ESLint, Prettier, `tsc --noEmit` | En CI; sin `type: ignore` ni `eslint-disable` sin justificación |
