# ADR-0020 — Administración de personas y configuración de la iglesia

- Estado: **Implementado (Fase 6)**
- Fecha: 2026-12-19
- Relacionados: [ADR-0004](0004-rls-y-roles-de-base-de-datos.md) (RLS y roles), [ADR-0006](0006-argon2id-y-recuperacion-de-contrasena.md) (recuperación asistida), [ADR-0007](0007-rbac-y-platform-admin.md), [ADR-0014](0014-auditoria.md), riesgo R-23.

## Contexto

Hasta la Fase 5 las cuentas, los roles y los ajustes de la iglesia se manejaban solo con el CLI y la base de datos. La Fase 6 (G-01…G-03) pone esas tareas en manos de `church_admin` desde la interfaz, **sin** darle a la aplicación más poder del necesario: el rol `ipuc_app` no podía crear usuarios ni cambiar roles, y no hay correo en producción (D-01, D-19), de modo que una invitación no puede enviarse por correo.

## Decisión

1. **Ajustes de la iglesia (G-01).** `ipuc_app` recibe `UPDATE` solo sobre las columnas `name, short_name, city, reminder_time, due_alert_offsets` de `organizations` (RLS ya limita la fila a la iglesia activa). `slug`, `status` y **`timezone` no son editables** desde la aplicación: cambiar la zona movería las horas de eventos y recurrencias ya guardadas. Un `CHECK` limita los avisos de vencimiento a 1–6 valores.
2. **Rol y estado de membresías (G-02).** `ipuc_app` recibe `UPDATE (role, status)` sobre `memberships` (sin `INSERT`/`DELETE`). Un disparador `memberships_keep_admin` (con candado consultivo por iglesia) rechaza —con `23514`— cualquier cambio que deje a la iglesia sin `church_admin` activo; el servicio lo traduce a 409 `last_admin`. La invariante vive en la base, así que también la respetan el CLI y las carreras entre dos administradores.
3. **Invitar (G-02).** Una única función `SECURITY DEFINER`, `admin_invite_user(email, nombre, rol, hash, hash_del_token, vence)`, de dueño `ipuc_definer`, con `EXECUTE` solo para `ipuc_app`. Comprueba **dentro** de la base que quien la llama es un `church_admin` activo de la iglesia activa, y en una sola transacción crea el usuario (con una contraseña aleatoria que nadie conoce), su membresía y un enlace de restablecimiento de un solo uso. El enlace se muestra una vez y se entrega fuera de banda (D-01, D-19). Un correo ya usado devuelve siempre el mismo mensaje (409 `email_unavailable`), exista o no en otra iglesia.
4. **Desactivar es revocar la membresía** (`status = revoked`); no se borra a nadie y sus registros se conservan. Nadie puede quitarse el acceso a sí mismo (409 `cannot_deactivate_self`).
5. **Preferencias de avisos (W-05).** Una tabla `notification_mutes` por persona y tipo; `insert_once` no inserta el aviso si el destinatario lo silenció. La bandeja es el único canal.
6. **Limpieza (W-07).** El worker llama a la función existente `purge_auth_data` una vez por pasada (retención `AUTH_RETENTION_DAYS`, 30 por defecto).

## Consecuencias

- Es la **segunda** función `SECURITY DEFINER` con `BYPASSRLS` que escribe datos (R-23): se añadió a la prueba que enumera las funciones y al conjunto de pruebas de seguridad de la Fase 6 (rechaza a roles no administradores, a administradores de otra iglesia, al worker y es atómica).
- El rol de la aplicación sigue sin poder crear usuarios por su cuenta, borrar membresías ni cambiar `user_id`/`organization_id` de una membresía.
- Quitar el acceso no cierra la cookie del navegador, pero la persona deja de tener membresía activa: sus peticiones reciben 403 de inmediato.
- Si más adelante hay correo, bastará con enviar el mismo enlace; el flujo no cambia.
