-- Aprovisionamiento de roles y base de datos (ADR-0004). Idempotente.
--
-- Se ejecuta con un usuario administrador (superusuario / propietario de la instancia), conectado a una BD de
-- mantenimiento (p. ej. "postgres"), pasando las variables con -v. NUNCA se escriben contraseñas aquí.
--
--   psql "$ADMIN_URL" -v ON_ERROR_STOP=1 -v dbname=ipuc \
--        -v owner_pw="$IPUC_OWNER_PASSWORD" -v app_pw="$IPUC_APP_PASSWORD" \
--        -v worker_pw="$IPUC_WORKER_PASSWORD" -f provision_roles.sql
--
-- Roles:
--   ipuc_owner   migraciones (propietario de los objetos). No lo usa la aplicación en ejecución.
--   ipuc_app     API.     Sin superusuario, sin BYPASSRLS, sin CREATE.
--   ipuc_worker  worker.  Igual que ipuc_app.
--   ipuc_definer NOLOGIN con BYPASSRLS. Solo es DUEÑO de un puñado de funciones SECURITY DEFINER (flujo de
--                autenticación y listado de iglesias para el worker, Fase 2). Nadie se conecta con él.

\set ON_ERROR_STOP on

SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE', r)
FROM (VALUES ('ipuc_owner'), ('ipuc_app'), ('ipuc_worker')) AS t(r)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = t.r)
\gexec

SELECT format('ALTER ROLE ipuc_owner  LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD %L', :'owner_pw')  \gexec
SELECT format('ALTER ROLE ipuc_app    LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD %L', :'app_pw')    \gexec
SELECT format('ALTER ROLE ipuc_worker LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD %L', :'worker_pw') \gexec

-- Dueño de las funciones SECURITY DEFINER. BYPASSRLS exige superusuario: por eso se crea aquí y no en migraciones.
SELECT 'CREATE ROLE ipuc_definer NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEDB NOCREATEROLE'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ipuc_definer')
\gexec
ALTER ROLE ipuc_definer NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEDB NOCREATEROLE;
-- ipuc_owner necesita poder asignarle la propiedad de las funciones (ALTER FUNCTION ... OWNER TO).
GRANT ipuc_definer TO ipuc_owner;

SELECT format('CREATE DATABASE %I OWNER ipuc_owner ENCODING ''UTF8'' TEMPLATE template0', :'dbname')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'dbname')
\gexec

SELECT format('ALTER DATABASE %I OWNER TO ipuc_owner', :'dbname') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'dbname') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO ipuc_app, ipuc_worker', :'dbname') \gexec

\connect :"dbname"

-- El esquema public: solo el propietario crea objetos; la aplicación solo lo usa.
ALTER SCHEMA public OWNER TO ipuc_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO ipuc_app, ipuc_worker;
-- CREATE solo para poder ser dueño de funciones (PostgreSQL lo exige al cambiar el dueño). Rol NOLOGIN.
GRANT USAGE, CREATE ON SCHEMA public TO ipuc_definer;

-- Privilegios por defecto sobre lo que cree ipuc_owner en migraciones futuras.
ALTER DEFAULT PRIVILEGES FOR ROLE ipuc_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ipuc_app, ipuc_worker;
ALTER DEFAULT PRIVILEGES FOR ROLE ipuc_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO ipuc_app, ipuc_worker;
