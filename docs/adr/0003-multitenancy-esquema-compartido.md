# ADR-0003 — Multi-tenancy: esquema compartido, `organization_id` y FKs compuestas

**Estado:** Propuesto *(prompt)*

## Contexto
Cada iglesia es un tenant. Una fuga entre iglesias es el peor fallo posible del producto. Se espera pocas iglesias y
poco volumen por tenant.

## Decisión
- **Base de datos y esquema compartidos.** Toda tabla de negocio tiene `organization_id UUID NOT NULL`.
- Toda tabla de negocio declara `UNIQUE (organization_id, id)`, y **toda relación entre entidades de negocio es una FK
  compuesta** `(organization_id, x_id) → x(organization_id, id)`. La base de datos rechaza referencias cruzadas.
- Todos los índices habituales comienzan por `organization_id`.
- La organización activa **se deduce de la sesión** (membresía activa); el cliente nunca decide el tenant.
- Las entidades globales (`organizations`, `users`, sesiones) tienen políticas propias (ADR-0004).
- La creación de iglesias es una operación administrativa (comando), no un endpoint público.

## Alternativas
- *Esquema por tenant*: aislamiento más fuerte, pero migraciones × N, pool de conexiones y herramientas más complejos.
- *Base de datos por tenant*: máximo aislamiento y mayor costo/operación; no justificado en el MVP.
- *Solo filtros en el código*: un olvido filtra datos; descartado como única barrera.

## Consecuencias
- (+) Una migración por cambio; simple de operar; añadir iglesias no cambia el modelo.
- (+) Defensa en profundidad con ADR-0004.
- (−) Las FKs compuestas añaden verbosidad y un `UNIQUE` extra por tabla (aceptable).
- (−) Migrar un tenant a su propia base en el futuro requiere exportación por `organization_id` (posible gracias al diseño).
