# ADR-0015 — Versiones y toolchain

**Estado:** Propuesto · **Actualizado en la Fase 1** (ver «Correcciones de la Fase 1») *(prompt: «verifica la documentación oficial actualizada antes de elegir versiones»)*

## Verificación
Consulta realizada el **2026-12-17** a los registros oficiales (npm y PyPI) y a la documentación de Railway (vía su MCP).
Se fijarán versiones exactas con *lockfiles* en la Fase 1; esta tabla es el punto de partida.

### Frontend (Node ≥ 22.12, LTS; en esta sesión: v22.23.5)

| Paquete | Última estable | Decisión | Nota |
|---------|---------------|----------|------|
| next | 16.5.2 | **16.5.x** | Requiere Node ≥ 20.9; React 18.2+/19 |
| react / react-dom | 19.3.1 | **19.3.x** | |
| typescript | 7.0.2 | **5.9.3** ⚠ | `typescript-eslint` 8.76 y `eslint-config-next` 16.5 exigen `< 6.1`, y `openapi-typescript` 7.13 exige `^5.x`. Ver correcciones. Se reevalúa tras el MVP (D-13) |
| tailwindcss + @tailwindcss/postcss | 4.3.5 | **4.3.x** | |
| shadcn (CLI) | 4.24.1 | última | Componentes copiados al repo, no es dependencia de ejecución |
| @fullcalendar/react (+ `temporal-polyfill`) | 7.2.0 | **7.2.0** | MIT. En v7 las vistas se importan de subrutas de `@fullcalendar/react/*` (ya no hay paquetes `daygrid`/`timegrid`/`list` 7.x). Verificado en el spike F-07; plan B: 6.1.22 |
| recharts | 3.11.3 | **3.11.x** | |
| react-hook-form | 7.93.0 | **7.93.x** | |
| zod | 4.6.7 | **4.6.x** | + `@hookform/resolvers` compatible (verificar en Fase 1) |
| @tanstack/react-query | — | última 5.x | Verificar versión exacta en Fase 1 |
| vitest | 5.1.2 | **5.1.x** | Requiere Node `^22.12 \|\| ^24 \|\| >=26` |
| @playwright/test | 1.66.0 | **1.66.x** | Navegadores preinstalados en el entorno; no reinstalar |
| eslint | 10.17.0 | **10.x** si `eslint-config-next` lo soporta (peer `>=9`); si no, 9.x | |
| typescript-eslint | 8.76.0 | **8.76.x** | peer eslint `^8.57 \|\| ^9 \|\| ^10` |
| prettier | 3.10.3 | **3.10.x** | |
| openapi-typescript | — | última | Generación de tipos desde OpenAPI (verificar en Fase 1) |
| Kanban DnD (`@dnd-kit/*`) | — | evaluar en Fase 4 | Alternativa accesible por teclado obligatoria |

### Backend (Python 3.13; en esta sesión: 3.13.18; todas las librerías requieren ≥ 3.11)

| Paquete | Última estable | Decisión |
|---------|---------------|----------|
| fastapi | 0.168.1 | **0.168.x** |
| uvicorn | 0.58.0 | **0.58.x** (con `uvicorn[standard]` solo si se justifica) |
| pydantic / pydantic-settings | 2.14.4 / 2.16.4 | **2.14.x / 2.16.x** |
| sqlalchemy | 2.1.10 | **2.1.x** (el prompt pide 2.x; la serie 2.1 es la vigente) |
| alembic | 1.20.1 | **1.20.x** |
| psycopg (v3) | 3.3.10 | **3.3.x** (`psycopg[binary,pool]`) |
| argon2-cffi | 25.1.0 | **25.1.x** |
| python-dateutil | 4.0.0 | **4.x** (`rrule`); verificar que sigue soportando RRULE completo |
| structlog | 26.1.0 | **26.x** |
| boto3 (S3) | 1.45.2 | **1.45.x** |
| httpx2 | 2.18.1 | **2.18.x** (cliente de pruebas; Starlette 1.10 declara obsoleto `httpx` en su `TestClient`) |
| pytest | 9.2.0 | **9.2.x** |
| testcontainers | 4.15.0 | **4.15.x** (si el daemon Docker está disponible; si no, PostgreSQL de servicio en CI) |
| ruff / mypy | 0.17.7 / 2.5.0 | **0.17.x / 2.5.x** (mypy `strict` + plugin de pydantic si procede) |

### Infraestructura
- **PostgreSQL 16 o superior** (el cliente local es 16.15; Railway permite elegir imagen — verificar versión disponible en Fase 7).
  Se requiere ≥ 15 para `ON DELETE SET NULL (col)` y ≥ 13 para `gen_random_uuid()` nativo.
- **Docker** (CLI 29.9 disponible; daemon no verificado — riesgo R-16) y Docker Compose.
- **Railway**: `railway.toml` por servicio (config-as-code) con `preDeployCommand`, `healthcheckPath` y `startCommand`;
  Buckets S3 privados; backups de volumen y PITR para PostgreSQL. Detalle en ADR-0017.

## Correcciones de la Fase 1 (versiones realmente instaladas)

Fijadas con `uv.lock` y `package-lock.json` (versiones exactas, sin rangos abiertos en el frontend):

- Frontend: next 16.5.2, react/react-dom 19.3.1, **typescript 5.9.3**, tailwindcss + @tailwindcss/postcss 4.3.5,
  eslint 10.17.0, typescript-eslint 8.76.0, prettier 3.10.3, vitest 5.1.2, vite 8.4.4, @playwright/test 1.66.0,
  @tanstack/react-query 5.108.7, openapi-typescript 7.13.0 + openapi-fetch 0.17.0, @types/node 22.20.8 (alineado con Node 22).
- Backend: las de la tabla anterior (`~=` en `pyproject.toml`) más `httpx2` en lugar de `httpx`.
- **No instaladas todavía** (se añaden en la fase que las usa): recharts, react-hook-form, zod, @hookform/resolvers,
  @fullcalendar/react, @dnd-kit, argon2-cffi, python-dateutil, boto3.
- Imágenes: `python:3.13-slim`, `node:22-slim`, `postgres:16`, `axllent/mailpit:v1.35.1`, `ghcr.io/astral-sh/uv:0.11` (existencia verificada en los registros).

## Política de actualización
Dependabot/Renovate semanal; las mayores se aprueban con CI verde; `npm ci` / `uv sync --frozen` en Docker.
Sin versiones `latest` ni rangos abiertos en Dockerfiles.
