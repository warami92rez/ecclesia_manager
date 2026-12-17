# ADR-0008 — SQLAlchemy 2 síncrono con psycopg 3

**Estado:** Propuesto (decisión D-14)

## Contexto
FastAPI admite rutas síncronas (en *threadpool*) y asíncronas. La carga esperada es baja; el factor crítico es la
corrección del contexto RLS por transacción y la sencillez de pruebas.

## Decisión
`Session` síncrona de SQLAlchemy 2.x (estilo 2.0, `Mapped[]`, `select()`) con **psycopg 3**; una transacción por petición
gestionada por una dependencia que fija el contexto de tenant. Rutas `def` (no `async def`) para acceso a datos. El worker
usa el mismo código. Se evitan cargas perezosas implícitas en la capa de servicio (DTOs Pydantic explícitos).

## Alternativas
- *Async (SQLAlchemy asyncio + asyncpg)*: mayor *throughput* con muchas conexiones concurrentes; más fuentes de errores
  (greenlets, `MissingGreenlet`), pruebas más complejas; no necesario aquí.

## Consecuencias
Migrar a asíncrono más adelante es posible porque repositorios y servicios aíslan el acceso a datos.
