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
