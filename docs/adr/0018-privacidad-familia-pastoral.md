# ADR-0018 — Privacidad de la familia pastoral

**Estado:** Propuesto *(prompt: permisos restringidos; no convertir información personal o espiritual en indicadores)*

## Decisión
- Tablas **separadas** (`people_records`, `special_dates`) y **permiso propio** `pastoral:read` / `pastoral:write`, asignable
  por rol (propuesta en doc 01; decisión D-03).
- **Minimización:** `display_name`, relación y fechas; año de nacimiento **opcional** (recomendado omitir en menores);
  sin direcciones, teléfonos, salud, ni campos espirituales. Campo `notes` opcional y desaconsejado.
- Las fechas pastorales aparecen en el calendario y en el dashboard **solo** para quien tiene el permiso; los avisos
  llevan el mínimo contenido (por ejemplo «Fecha especial mañana», con enlace) y no se envían a destinatarios sin permiso.
- **Auditoría de lectura** (`pastoral.viewed`) y de cambios.
- **Prohibido por diseño:** puntuaciones, rankings, asistencia, cumplimiento de diezmos, clasificaciones espirituales de
  ninguna persona. Cualquier campo nuevo de este tipo requiere revisión explícita del alcance.
- Retención y eliminación por iglesia documentadas (aviso de privacidad; ver riesgo R-19).

## Consecuencias
Una consulta más estricta en el dashboard/calendario (filtrado por permiso); pruebas específicas de que un rol sin permiso
no recibe estas fechas por ningún endpoint (incluidos calendario, dashboard, notificaciones y búsqueda).

## Implementación (Fase 4)
Tabla `people_records` solo con nombre visible y parentesco (sin notas ni nivel de privacidad: se prefirió no almacenar más) y `special_dates` (mes, día, año opcional). Permiso `pastoral:read/write`; `pastoral.viewed` se audita al listar y cuando el calendario incluye fechas pastorales. En el panel y el calendario solo se muestra título y «N años». Los avisos de fechas pastorales se ocultan a quien carece de `pastoral:read`. Verificado en e2e con un rol de consulta.
