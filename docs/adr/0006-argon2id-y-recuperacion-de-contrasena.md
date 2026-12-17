# ADR-0006 — Argon2id y recuperación de contraseña

**Estado:** Implementado en la Fase 2 *(prompt: Argon2id)*

## Decisión
- **Argon2id** con `argon2-cffi`; parámetros iniciales según la guía vigente de OWASP, calibrados en Fase 2 sobre el tamaño
  de contenedor de Railway; **rehash transparente** al iniciar sesión si cambian los parámetros.
- Política de contraseña: longitud mínima 12, sin reglas de composición arbitrarias, bloqueo de contraseñas triviales
  (lista corta). Sin expiración periódica forzada.
- **Recuperación (token genérico):** token de 256 bits de un solo uso, solo su hash en BD, caducidad corta, respuesta idéntica exista o no el
  correo, invalida todas las sesiones al completarse, auditoría del evento.
- **Fuerza bruta:** contador por (correo, IP) en PostgreSQL con retardo/bloqueo temporal; mensajes uniformes; tiempo de
  respuesta equivalente cuando el usuario no existe (hash ficticio).
- **Restablecimiento asistido** (D-01: sin dominio propio por ahora): `church_admin` o la CLI de plataforma generan el mismo
  tipo de token de un solo uso, que se entrega fuera de banda; queda auditado quién lo generó. No requiere correo.
- Las contraseñas nunca se registran en logs ni en auditoría.

## Alternativas
- *bcrypt*: aceptable según el DOCX, pero el prompt exige Argon2id.
- *SSO/OAuth*: fuera del MVP.
- *2FA*: valioso (P2); el modelo de sesión lo admite después.

## Consecuencias
Sin correo en producción (D-01), el restablecimiento asistido es el **único** flujo de recuperación; el token por correo queda diferido. Con memoria alta de Argon2id hay que dimensionar el contenedor
y limitar la concurrencia de hashes.

## Implementación (Fase 2)
- **Argon2id** (`argon2-cffi` 25.1) con los valores por defecto actuales de la librería (t=2, m=19 456 KiB, p=1; perfil mínimo
  de OWASP), configurables por variables `ARGON2_*`; semáforo para limitar hashes concurrentes; *rehash* en el inicio de sesión;
  verificación con hash ficticio si el usuario no existe. **La calibración sobre el contenedor real queda para la Fase 7.**
- **Política:** 12–128 caracteres, lista de contraseñas triviales, distinta del correo. Una contraseña débil **no consume** el enlace de reset.
- **Fuerza bruta:** `login_attempts` guarda un HMAC del identificador (no el correo): 5 fallos/15 min por identificador y
  30/15 min por IP; los intentos bloqueados no se registran; un éxito reinicia el contador; respuesta `429` + `Retry-After`.
  La IP del cliente es la **última** entrada de `X-Forwarded-For` (validada como IP). *Riesgo R-22:* si tras el proxy todos
  comparten IP, el bucket por IP puede bloquear a todos; se calibra con la IP real al desplegar.
- **Restablecimiento asistido:** `POST /users/{id}/password-reset` (permiso `users:manage`) y `admin reset-link`. Token de
  256 bits, solo el hash en BD, 120 min, uno vigente por usuario (el nuevo invalida el anterior), de un solo uso; completar el
  restablecimiento o cambiar la contraseña **revoca todas las sesiones**. Auditado con quién lo generó. No hay correo.
