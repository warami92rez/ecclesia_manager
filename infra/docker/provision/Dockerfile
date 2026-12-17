# Trabajo de un solo uso: crea los roles ipuc_* y la base de datos en una instancia de PostgreSQL administrada
# (p. ej. Railway, donde la única cuenta inicial es un superusuario). Contexto de build: raíz del repositorio.
# Ver docs/runbooks/despliegue-railway.md.
FROM postgres:18-alpine
RUN apk add --no-cache bash
WORKDIR /app
COPY infra/docker/postgres/provision_roles.sql infra/docker/postgres/provision_roles.sql
COPY infra/scripts/provision_db_roles.sh infra/scripts/provision_db_roles.sh
COPY infra/docker/provision/run.sh run.sh
RUN chmod +x run.sh infra/scripts/provision_db_roles.sh
CMD ["bash", "/app/run.sh"]
