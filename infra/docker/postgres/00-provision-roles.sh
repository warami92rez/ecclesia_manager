#!/usr/bin/env bash
# Se ejecuta una sola vez al inicializar el volumen de PostgreSQL en Docker Compose (desarrollo local).
set -euo pipefail

psql -U "$POSTGRES_USER" -d postgres \
  -v ON_ERROR_STOP=1 \
  -v dbname="${IPUC_DB_NAME:-ipuc}" \
  -v owner_pw="$IPUC_OWNER_PASSWORD" \
  -v app_pw="$IPUC_APP_PASSWORD" \
  -v worker_pw="$IPUC_WORKER_PASSWORD" \
  -f /provision/provision_roles.sql
