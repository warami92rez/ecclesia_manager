# Despliegue en Railway

Proyecto `ipuc-barrios-unidos`, entorno `production`, desplegado desde la rama `master` de GitHub.
Este despliegue es de **pruebas funcionales** con datos de prueba (D-19: nada que genere un pago adicional).

## Servicios

| Servicio   | Origen                         | Notas                                                                            |
|------------|--------------------------------|----------------------------------------------------------------------------------|
| `Postgres` | Plantilla Postgres de Railway  | Solo red privada. El superusuario `postgres` **nunca** lo usa la aplicación.     |
| `backend`  | `/backend` (Dockerfile)        | Sin dominio público (ADR-0005). `preDeploy`: `alembic upgrade head`. Salud: `/health/ready`. |
| `frontend` | `/frontend` (Dockerfile)       | Único servicio con dominio público. Reenvía `/api/*` al backend por red privada. |

El *worker* aún no se despliega (llega en la Fase 6).

## Secretos

- `IPUC_OWNER_PASSWORD`, `IPUC_APP_PASSWORD`, `IPUC_WORKER_PASSWORD` y `SECRET_KEY` son variables compartidas del
  entorno con valor `${{ secret(N) }}`: las genera Railway y nadie las ha visto ni están en el repositorio.
- El backend usa `ipuc_app` (sujeto a RLS) en `DATABASE_URL` y `ipuc_owner` solo en `DATABASE_URL_OWNER` (migraciones y CLI).
- `LOGIN_IP_MAX_FAILURES=300`: detrás del proxy de Railway todos los usuarios podrían compartir cubeta de IP (riesgo R-22).

## Primer aprovisionamiento (una sola vez)

1. Servicio temporal `db-setup` (`infra/docker/provision/Dockerfile`) con `ADMIN_DATABASE_URL=${{Postgres.DATABASE_URL}}`:
   crea los roles `ipuc_owner`, `ipuc_app`, `ipuc_worker`, `ipuc_definer` y la base `ipuc`. Se **elimina** al terminar
   porque contiene la URL del superusuario.
2. Conectar `backend` y `frontend` a `master`. El backend aplica las migraciones antes de arrancar.
3. Dominio público solo para el frontend.
4. Servicio temporal `admin-setup` (mismo Dockerfile del backend, comando de inicio personalizado, sin reinicios) que ejecuta
   `python -m app.cli.admin create-organization` con una contraseña aleatoria enviada por *stdin* (nunca se imprime)
   y luego `reset-link`. El enlace de un solo uso (120 min) se entrega a la persona administradora; el servicio se **elimina**
   porque contiene `DATABASE_URL_OWNER`.

La persona administradora fija su propia contraseña con ese enlace; la contraseña aleatoria queda inutilizada.

## Operación

- Nuevo enlace de restablecimiento: repetir el paso 4 solo con `reset-link --email …`, o usar *church_admin* desde la aplicación.
- Redespliegue: cada *push* a `master` reconstruye `backend` y `frontend`.
- Costo: plan Hobby ($5/mes con $5 de uso incluido, facturación por uso). Se recomienda fijar un **límite de gasto** en el panel de Railway.
- Los Dockerfiles se construyeron por primera vez en Railway (no hay Docker en el entorno de desarrollo).
