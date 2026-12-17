#!/usr/bin/env bash
# Valida que las contraseñas existan y sean largas (sin imprimirlas) y aprovisiona roles y base de datos. Idempotente.
set -euo pipefail

for name in IPUC_OWNER_PASSWORD IPUC_APP_PASSWORD IPUC_WORKER_PASSWORD; do
  value="${!name:-}"
  if [ "${#value}" -lt 32 ] || [[ "$value" == *"secret("* ]]; then
    echo "ERROR: $name falta, es corta (< 32) o no se generó (valor literal)." >&2
    exit 1
  fi
done

export ADMIN_DATABASE_URL
exec /app/infra/scripts/provision_db_roles.sh
