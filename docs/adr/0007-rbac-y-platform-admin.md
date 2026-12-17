# ADR-0007 — RBAC en backend y `platform_admin` como atributo de usuario

**Estado:** Implementado en la Fase 2

## Contexto
El prompt lista siete roles. Seis tienen sentido **dentro** de una iglesia; `platform_admin` opera sobre la plataforma
y el DOCX exige que no consulte contenido privado salvo procedimiento autorizado y auditado.

## Decisión
- `memberships.role ∈ {church_admin, secretary, pastor, treasurer, deacon, viewer}`.
- `platform_admin` es **`users.is_platform_admin`**: no es una membresía, no tiene `organization_id` y **no obtiene
  contexto de tenant** automáticamente. Sus capacidades en el MVP: crear/suspender iglesias y administradores mediante
  **comandos administrativos** (CLI) con auditoría — no hay API pública ni UI de plataforma. Cualquier acceso de soporte
  a datos privados requeriría un mecanismo explícito, temporal y auditado (fuera del MVP).
- **Permisos** como cadenas `recurso:acción` (p. ej. `tasks:write`, `pastoral:read`, `finance:write`) definidas en un único
  módulo `core/permissions.py` que mapea rol → permisos. Cada ruta declara `require_permission(...)`; denegar por defecto.
- Reglas por objeto cuando aplica (p. ej. `deacon` solo ve/actualiza tareas asignadas a su membresía).
- El frontend recibe la lista de permisos efectivos solo para **adaptar la interfaz**; no es control de acceso.
- Invariante: toda iglesia activa mantiene ≥ 1 `church_admin` activo.

## Alternativas
- *Permisos en BD editables por iglesia*: flexible pero prematuro; la tabla rol→permiso en código es auditable y testeable.
- *`platform_admin` como membresía especial*: obligaría a un `organization_id` nulo/«comodín» y debilita RLS.

## Consecuencias
Añadir un rol o permiso es un cambio de código con pruebas (matriz rol × endpoint generada y verificada en CI).

## Implementación (Fase 2)
- `core/permissions.py` (`Role`, `Permission`, `ROLE_PERMISSIONS`) y la dependencia `require_permission(...)`: `401` sin sesión,
  `403 organization_required` sin organización activa, `403 forbidden` sin permiso.
- Según D-03, `secretary` tiene `pastoral:read/write`; solo `church_admin` tiene `users:manage`, `audit:read` y `settings:write`;
  `deacon` solo `tasks:read_own`/`tasks:update_own`.
- `platform_admin` es `users.is_platform_admin`; **sin endpoints** en el MVP (solo CLI) y no omite RLS.
- Prueba de arquitectura: enumera todas las rutas desde OpenAPI y falla si alguna (salvo las públicas declaradas) no exige sesión.
- Pendiente (Fase 6): invariante «≥ 1 `church_admin` activo» al gestionar membresías (aún no hay endpoints para cambiar roles).
