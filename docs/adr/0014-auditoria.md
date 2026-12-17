# ADR-0014 — Auditoría append-only

**Estado:** Propuesto

## Decisión
- Tabla `audit_logs` **append-only**: `REVOKE UPDATE, DELETE` para `ipuc_app` e `ipuc_worker`.
- Un único `AuditService` invocado desde la capa de servicios, en la **misma transacción** que el cambio auditado
  (si el cambio hace *rollback*, el registro también).
- **Qué se audita:** inicio/cierre de sesión y fallos relevantes; restablecimiento de contraseña; cambios de membresía y de
  rol; creación/anulación/cancelación de pagos y obligaciones; cambios de importes y fechas de vencimiento; subida/descarga/
  borrado de documentos; **lectura de familia pastoral**; conversión de acuerdo en tarea; acciones de plataforma.
- **Qué no contiene:** contraseñas, tokens, contenido de actas, descripciones largas ni datos personales innecesarios;
  solo identificadores, acción y diferencias mínimas (`metadata` JSON acotado).
- Visible para `church_admin`; retención definida por la iglesia (documentada).

## Alternativas
- *Triggers de BD genéricos*: capturan todo pero sin contexto de negocio (actor, motivo); se pueden añadir después.
- *Solo logs de aplicación*: no consultables ni inmutables.

## Consecuencias
Pequeño costo de escritura por operación sensible; la tabla puede particionarse por fecha si crece.
