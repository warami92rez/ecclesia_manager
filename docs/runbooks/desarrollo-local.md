# Desarrollo local

## Requisitos
Node ≥ 22.12, Python 3.13, [uv](https://docs.astral.sh/uv/), PostgreSQL 16 (cliente `psql` y servidor) o Docker + Compose.

## Opción A — Docker Compose (todo el sistema)

```bash
docker compose up --build
```

Frontend `http://localhost:3000` · API `http://localhost:8000/api/v1/docs` · Mailpit `http://localhost:8025`.
Las contraseñas por defecto de `docker-compose.yml` son **solo de desarrollo**; se pueden cambiar con variables de entorno
(`IPUC_APP_PASSWORD`, etc.). Los roles se crean una sola vez, al inicializar el volumen; para repetirlo:
`docker compose down -v`.

> Estado de verificación: `docker compose config` valida el archivo, pero las imágenes **no se construyeron** en la
> sesión de la Fase 1 (sin daemon de Docker). Verifíquelo en su máquina o en CI antes de confiar en él.

## Opción B — sin Docker

```bash
# 1. Roles y base de datos (administrador de su PostgreSQL local)
export ADMIN_DATABASE_URL=postgresql://postgres:<su-clave>@localhost:5432/postgres
export IPUC_OWNER_PASSWORD=<elija> IPUC_APP_PASSWORD=<elija> IPUC_WORKER_PASSWORD=<elija> IPUC_DB_NAME=ipuc
infra/scripts/provision_db_roles.sh

# 2. Backend
cd backend
cp .env.example .env            # complete las contraseñas y SECRET_KEY (>= 32 caracteres)
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload --no-access-log

# 3. Frontend (otra terminal)
cd frontend
cp .env.example .env.local
npm ci && npm run dev
```

## Pruebas

```bash
# Backend: necesita un PostgreSQL DESECHABLE (ver advertencia)
cd backend
TEST_ADMIN_DATABASE_URL=postgresql://postgres:<clave>@localhost:5433/postgres REQUIRE_DB_TESTS=1 uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run mypy

# Frontend
cd frontend
npm run lint && npm run typecheck && npm test && npm run format:check

# E2E (con el sistema ya arrancado; usa API y base de datos reales)
npx playwright install chromium      # una vez
npm run test:e2e
```

> ⚠ **Las pruebas de backend reprovisionan los roles `ipuc_*`**, que son globales del clúster de PostgreSQL, y cambian sus
> contraseñas. Por eso se niegan a ejecutarse si el clúster contiene otras bases de datos (como `ipuc`). Use una instancia
> aparte (otro puerto, otro clúster o un contenedor temporal) para `TEST_ADMIN_DATABASE_URL`.
>
> Sin `TEST_ADMIN_DATABASE_URL`, las pruebas con base de datos se **omiten** (aparecen como `skipped`); con
> `REQUIRE_DB_TESTS=1` fallan. CI siempre define ambas.

## Regenerar el contrato de la API

Tras cambiar endpoints o esquemas del backend:

```bash
cd frontend && npm run gen:api     # actualiza openapi.json y src/types/api.d.ts; commitee ambos
```
CI falla si el contrato commiteado no coincide con el backend.

## Variables de autenticación (Fase 2)

| Variable | Uso |
|----------|-----|
| `SECRET_KEY` | Obligatoria, ≥ 32 caracteres aleatorios, distinta por entorno. Firma el token CSRF. Genere una con `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `COOKIE_SECURE` | `false` **solo** en desarrollo por `http`; en producción `true` (cookie `__Host-`) |
| `SESSION_IDLE_MINUTES`, `SESSION_ABSOLUTE_DAYS`, `RESET_TOKEN_MINUTES` | Caducidades (12 h, 7 días, 120 min por defecto) |
| `LOGIN_MAX_FAILURES`, `LOGIN_IP_MAX_FAILURES`, `LOGIN_WINDOW_MINUTES` | Límite de intentos (5 y 30 por 15 min) |
| `ARGON2_*` | Parámetros de Argon2id |
| `EXTRA_ALLOWED_ORIGINS` | Orígenes adicionales aceptados por la comprobación CSRF (lista separada por comas) |

> Si ya tenía roles de la Fase 1, **vuelva a ejecutar** `infra/scripts/provision_db_roles.sh`: la migración `0002` exige el
> nuevo rol `ipuc_definer` y falla con un mensaje claro si no existe.

## Alta de una iglesia y de usuarios (línea de comandos)

No existe endpoint público de alta. Con `DATABASE_URL_OWNER` definido (rol `ipuc_owner`):

```bash
cd backend
uv run python -m app.cli.admin create-organization --name "<nombre>" --short-name "<corto>" --city "<ciudad>" \
  --admin-email <correo> --admin-name "<nombre del administrador>"      # pide la contraseña por terminal
uv run python -m app.cli.admin create-user --org <slug> --email <correo> --name "<nombre>" --role secretary
uv run python -m app.cli.admin reset-link --email <correo>              # imprime un enlace de un solo uso
```

La contraseña se solicita con `getpass` (o por entrada estándar con `--password-stdin`); nunca va en argumentos ni en logs.
Entregue el enlace de restablecimiento en persona o por WhatsApp manualmente; caduca a los 120 minutos y es de un solo uso.

## Datos para las pruebas e2e

Las pruebas `e2e/auth.spec.ts` usan una iglesia de prueba **en una base de datos de desarrollo** (nunca en producción) y se
omiten si faltan estas variables: `E2E_ADMIN_EMAIL/PASSWORD` (`church_admin`), `E2E_SECRETARY_EMAIL/PASSWORD` y
`E2E_RESET_EMAIL/PASSWORD` (ambos `secretary`; el último restablece su propia contraseña). La Fase 3 añade `E2E_VIEWER_*`
(rol `viewer`) y `E2E_ACCOUNT_*` (rol `secretary`; sus pruebas cambian la contraseña y cierran sesiones, por eso no se comparte).
Créelos con los comandos de arriba (`create-organization` + `create-user` por cada rol). Con el sistema arrancado: `npm run test:e2e`.

> El comando `admin` carga la configuración completa: además de `DATABASE_URL_OWNER` necesita `DATABASE_URL` y `SECRET_KEY` definidos.
>
> **Límite de intentos:** repetir muchas veces el e2e desde la misma IP agota el límite de fallos (30 por 15 min por IP) y los inicios
> de sesión devuelven 429. Espere 15 minutos o, **solo en su base de datos de desarrollo**, ejecute `DELETE FROM login_attempts;`.
>
> Si reinicia el servidor de Next.js de pruebas, deténgalo por su PID (el proceso se llama `next-server`); un servidor viejo con el
> *build* borrado produce fallos engañosos.

## Worker y recordatorios (Fase 4)

```bash
cd backend
DATABASE_URL=<DSN del rol ipuc_worker> uv run python -m app.workers.main          # bucle continuo
DATABASE_URL=<DSN del rol ipuc_worker> uv run python -m app.workers.main --once   # una sola pasada; código 1 si un trabajo falló
```
Es idempotente: ejecutarlo varias veces no duplica avisos. La hora de aviso de cada iglesia es `organizations.reminder_time` (07:00 por defecto).

**Worker y facturas recurrentes (Fase 5):** además de los recordatorios, el worker genera cada pasada las facturas de las series activas dentro de `BILL_GENERATION_HORIZON_DAYS` (60 por defecto, 1–366). Es idempotente: se puede ejecutar `--once` las veces que haga falta. **E2E de la Fase 5** (`e2e/fase5.spec.ts`): usa los mismos `E2E_*` y `E2E_WORKER_CMD`; la prueba de la serie se omite si falta el comando del worker.

**Limpieza y personas (Fase 6):** cada pasada del worker llama a `purge_auth_data` con `AUTH_RETENTION_DAYS` (30 por defecto, 1–3650); es idempotente. Para invitar a alguien: `Configuración → Personas → Invitar persona`, copiar el enlace (se muestra una vez, sirve una vez y vence según `RESET_TOKEN_MINUTES` (120 por defecto)) y entregarlo en persona o por un canal privado. **E2E de la Fase 6** (`e2e/fase6.spec.ts`): usa `E2E_ADMIN_*`, `E2E_SECRETARY_*` y `E2E_VIEWER_*`; crea una persona nueva por corrida en la base de desarrollo.

**E2E de la Fase 4** (`e2e/fase4.spec.ts`): además de las variables `E2E_*` de arriba, el aviso necesita `E2E_WORKER_CMD` (un comando que ejecute una pasada del worker; la prueba se omite si falta) y,
en la iglesia de prueba, `UPDATE organizations SET reminder_time = '00:00'` para que el aviso de «1 día antes» ya esté vencido. Como un aviso nunca se genera para una hora anterior a la creación de su regla,
el comando de la prueba retrocede `reminder_rules.created_at` en la **base de desarrollo** antes de ejecutar el worker (la regla real de la ventana se prueba en `backend/tests/integration/test_reminders.py`).
Las pruebas que crean datos corren solo en escritorio y en serie.
