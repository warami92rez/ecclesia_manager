# ADR-0013 — Categorías configurables por iglesia

**Estado:** Propuesto

## Contexto
El prompt define categorías iniciales de tareas; eventos y facturas también necesitan categorías. Cada iglesia querrá las suyas.

## Decisión
Tabla `categories (organization_id, scope ∈ {event, task, bill}, name, color, is_system, sort_order, archived_at)`
con `UNIQUE (organization_id, scope, lower(name))`. Se **siembran** al crear la iglesia (comando de alta). Las semilla
no se borran, se archivan. Las entidades referencian `category_id` con FK compuesta.
Semillas de tareas: Aseo, Apertura, Preparación del templo, Cierre, Mantenimiento, Administración, Actividades especiales.

## Alternativas
- *`CHECK (category IN (...))`*: cada categoría nueva exige migración; descartado.
- *Enum de aplicación*: igual problema.

## Consecuencias
Un `JOIN` adicional (trivial). Un archivo de semillas versionado y probado (`core/seeds.py`).
