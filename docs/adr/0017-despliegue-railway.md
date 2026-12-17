# ADR-0017 — Despliegue en Railway

**Estado:** Propuesto *(prompt: Railway, PostgreSQL administrado, worker independiente)*

## Verificación en documentación de Railway (2026-12-17)
- *Monorepo:* cada servicio se despliega de forma independiente; se configura el directorio raíz/Dockerfile por servicio.
- *Config as code:* `railway.toml` admite `[build]` y `[deploy]` con `preDeployCommand`, `startCommand`, `healthcheckPath`,
  `healthcheckTimeout` y `restartPolicyType`.
- *Pre-deploy:* los comandos previos (migraciones) se ejecutan antes de enrutar tráfico a la nueva versión.
- *Buckets:* almacenamiento de objetos **privado** y **compatible con S3**.
- *Backups:* backups de volumen programables y recuperación a un punto en el tiempo (PITR) para PostgreSQL, que restaura
  **a un servicio nuevo**; la disponibilidad depende del plan (verificar al contratar).

## Decisión
| Servicio | Contenido | Configuración clave |
|----------|-----------|---------------------|
| `frontend` | Next.js `output: 'standalone'`, usuario no root | `BACKEND_INTERNAL_URL` (red privada); health `/healthz` |
| `backend` | FastAPI/uvicorn | `preDeployCommand = alembic upgrade head` (con `DATABASE_URL_OWNER`); `healthcheckPath = /health/ready`; `DATABASE_URL` con rol `ipuc_app` |
| `worker` | Mismo imagen, `startCommand = python -m app.workers.main` | `DATABASE_URL` con rol `ipuc_worker`; reinicio ante fallo |
| `postgres` | Plantilla de Railway | Roles creados por script de aprovisionamiento; backups programados; PITR si el plan lo permite |
| bucket | Railway Bucket | Credenciales en variables del backend/worker; sin acceso público |

- **Entornos:** `development` (compose local), `staging`, `production` con variables separadas (decisión D-10).
- **Secretos:** solo en variables de Railway; `.env.example` sin valores; rotación documentada.
- **Logs:** JSON a stdout; `request_id`; sin datos de negocio. **Health:** `live` (proceso) y `ready` (BD + rol sin `BYPASSRLS`).
- **Migraciones de producción:** solo Alembic, previa revisión; nunca modificar la BD de producción a mano.
- **Restauración:** procedimiento documentado y **probado** antes de usar datos reales.
- **Autorización:** las operaciones sobre Railway (crear servicios, variables, despliegues, restauraciones) **no se
  ejecutarán sin su confirmación explícita**.

## Alternativas
- *Un solo servicio con backend y worker*: más barato pero acopla ciclos de vida y escalado; descartado por el prompt.
- *Vercel para el frontend*: viable; se mantiene Railway por simplicidad de red privada y un solo proveedor.

## Consecuencias
Cuatro servicios + bucket (+ staging) tienen un costo que debe revisarse con los precios vigentes de Railway antes de contratar (D-10).
