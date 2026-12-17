# ADR-0006 — Argon2id y recuperación de contraseña

**Estado:** Propuesto *(prompt: Argon2id)*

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
