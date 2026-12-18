# Documentación — IPUC Barrios Unidos

Entregables de la **Fase 0 (Descubrimiento y planificación)**. Fecha: 2026-12-17.

| # | Documento | Contenido |
|---|-----------|-----------|
| 1 | [01-analisis-producto.md](01-analisis-producto.md) | Visión, alcance, usuarios, matriz de permisos propuesta, reconciliación entre el DOCX de arquitectura y el prompt maestro |
| 2 | [02-arquitectura.md](02-arquitectura.md) | Arquitectura lógica, multi-tenancy + RLS, autenticación, recordatorios/outbox, despliegue en Railway |
| 3 | [03-estructura-repositorio.md](03-estructura-repositorio.md) | Árbol del monorepo y reglas de dependencia entre capas |
| 4 | [04-modelo-datos.md](04-modelo-datos.md) | Modelo relacional completo, diagrama ER (Mermaid), restricciones, índices, RLS |
| 5 | [05-backlog.md](05-backlog.md) | Backlog priorizado con criterios de aceptación, trazado a las historias US-01…US-08 |
| 6 | [06-riesgos.md](06-riesgos.md) | Registro de riesgos con mitigaciones |
| 7 | [07-plan-implementacion.md](07-plan-implementacion.md) | Plan por fases, criterios de salida, definición de terminado |
| 8 | [08-decisiones-pendientes.md](08-decisiones-pendientes.md) | Preguntas que requieren decisión del cliente, con alternativas y recomendación |
| 9 | [09-fase-1-fundaciones.md](09-fase-1-fundaciones.md) | Informe de la Fase 1: qué funciona, qué no se pudo verificar |
| 10 | [10-fase-2-multitenancy-auth.md](10-fase-2-multitenancy-auth.md) | Informe de la Fase 2: tenancy, autenticación, RBAC, qué falta |
| 11 | [11-sistema-de-diseno.md](11-sistema-de-diseno.md) | Sistema de diseño: tokens, contraste verificado, componentes, navegación |
| 12 | [12-fase-3-interfaz-dashboard.md](12-fase-3-interfaz-dashboard.md) | Informe de la Fase 3 |
| 13 | [13-fase-4-calendario-pastoral-tareas.md](13-fase-4-calendario-pastoral-tareas.md) | Informe de la Fase 4 |
| 14 | [14-fase-5-proyectos-finanzas-secretaria.md](14-fase-5-proyectos-finanzas-secretaria.md) | Informe de la Fase 5 |
| — | [runbooks/](runbooks/desarrollo-local.md) | Desarrollo local · [spike F-07](runbooks/spike-f07.md) |
| — | [adr/](adr/README.md) | Registro de decisiones técnicas (ADR-0001 … ADR-0019) |

## Fuentes

- Prompt maestro de la sesión (alcance, stack obligatorio, metodología por fases).
- `IPUC_Barrios_Unidos_Arquitectura_MVP.docx` (v1.0, diciembre 2026), referido aquí como «el DOCX».
  Cuando el prompt y el DOCX difieren, **prevalece el prompt** y la diferencia queda registrada en
  [01-analisis-producto.md §1.8](01-analisis-producto.md#18-reconciliación-docx-vs-prompt-maestro).

## Convenciones de estos documentos

- Idioma: español para documentación y UI; inglés para código, tablas, columnas y enums de la API.
- Lo marcado **«Propuesto»** requiere su confirmación; lo marcado **«Decidido»** viene del prompt.
- Ninguna cifra financiera, saldo o condición de proyecto se asume: los datos reales los aporta la iglesia.
