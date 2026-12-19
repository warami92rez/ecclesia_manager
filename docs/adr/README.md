# Registro de decisiones técnicas (ADR)

Formato: *Contexto → Decisión → Alternativas → Consecuencias*. Estado: **Propuesto** (a aprobar con la Fase 0),
**Aceptado** (tras su aprobación) o **Sustituido**. Las decisiones que vienen impuestas por el prompt se marcan *(prompt)*.

| ADR | Título | Estado |
|-----|--------|--------|
| [0001](0001-monolito-modular.md) | Monolito modular con worker separado *(prompt)* | Propuesto |
| [0002](0002-monorepo.md) | Monorepo | Propuesto |
| [0003](0003-multitenancy-esquema-compartido.md) | Multi-tenancy: esquema compartido, `organization_id` y FKs compuestas *(prompt)* | Propuesto |
| [0004](0004-rls-y-roles-de-base-de-datos.md) | RLS, roles de BD y contexto por transacción *(prompt)* | Implementado (Fase 2) |
| [0005](0005-sesiones-cookies-mismo-origen-csrf.md) | Sesiones server-side, cookies, mismo origen y CSRF *(prompt parcial)* | Implementado (Fase 2) |
| [0006](0006-argon2id-y-recuperacion-de-contrasena.md) | Argon2id y recuperación de contraseña *(prompt)* | Implementado (Fase 2) |
| [0007](0007-rbac-y-platform-admin.md) | RBAC en backend y `platform_admin` como atributo de usuario | Implementado (Fase 2) |
| [0008](0008-sqlalchemy-sincrono.md) | SQLAlchemy 2 síncrono con psycopg 3 | Propuesto |
| [0009](0009-fechas-zonas-horarias-recurrencia.md) | Fechas, zonas horarias y recurrencia | Propuesto |
| [0010](0010-outbox-notificaciones-worker.md) | Notificaciones: outbox, idempotencia y worker *(prompt)* | Propuesto |
| [0011](0011-dinero-saldos-pagos.md) | Dinero, saldos derivados y pagos inmutables | Propuesto |
| [0012](0012-documentos-almacenamiento-privado.md) | Documentos: almacenamiento privado y vínculos tipados | Propuesto |
| [0013](0013-categorias-configurables.md) | Categorías configurables por iglesia | Propuesto |
| [0014](0014-auditoria.md) | Auditoría append-only | Propuesto |
| [0015](0015-versiones-y-toolchain.md) | Versiones y toolchain *(prompt: verificar versiones)* | Propuesto |
| [0016](0016-estrategia-de-pruebas.md) | Estrategia de pruebas | Propuesto |
| [0017](0017-despliegue-railway.md) | Despliegue en Railway | Propuesto |
| [0018](0018-privacidad-familia-pastoral.md) | Privacidad de la familia pastoral | Propuesto |
| [0019](0019-panel-honesto-y-marco-de-aplicacion.md) | Panel con estados honestos y marco de aplicación | Implementado (Fase 3) |
| [0020](0020-administracion-de-personas-y-configuracion.md) | Administración de personas y configuración de la iglesia | Implementado (Fase 6) |

Para añadir un ADR: copiar el último, numerar de forma consecutiva, no reescribir los aceptados (sustituirlos con uno nuevo).
