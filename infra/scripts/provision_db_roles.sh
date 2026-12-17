#!/usr/bin/env bash
# Crea/actualiza los roles ipuc_owner, ipuc_app, ipuc_worker y la BD (idempotente).
# Variables requeridas: ADMIN_DATABASE_URL, IPUC_OWNER_PASSWORD, IPUC_APP_PASSWORD, IPUC_WORKER_PASSWORD
# Opcional: IPUC_DB_NAME (por defecto "ipuc"; en Railway suele ser "railway").
set -euo pipefail

: "${ADMIN_DATABASE_URL:?Falta ADMIN_DATABASE_URL (URL libpq de un usuario administrador)}"
: "${IPUC_OWNER_PASSWORD:?Falta IPUC_OWNER_PASSWORD}"
: "${IPUC_APP_PASSWORD:?Falta IPUC_APP_PASSWORD}"
: "${IPUC_WORKER_PASSWORD:?Falta IPUC_WORKER_PASSWORD}"

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

psql "$ADMIN_DATABASE_URL" \
  -v ON_ERROR_STOP=1 \
  -v dbname="${IPUC_DB_NAME:-ipuc}" \
  -v owner_pw="$IPUC_OWNER_PASSWORD" \
  -v app_pw="$IPUC_APP_PASSWORD" \
  -v worker_pw="$IPUC_WORKER_PASSWORD" \
  -f "$here/../docker/postgres/provision_roles.sql"
