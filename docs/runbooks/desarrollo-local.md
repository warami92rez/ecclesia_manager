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
cp .env.example .env            # complete las contraseñas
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
