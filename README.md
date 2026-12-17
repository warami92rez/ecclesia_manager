# IPUC Barrios Unidos — Plataforma de gestión eclesial (SaaS)

Plataforma web para centralizar calendario, tareas, proyectos, compromisos económicos,
secretaría, actas y recordatorios de una iglesia local, diseñada desde el inicio como
**SaaS multi-tenant** para poder atender a otras iglesias.

## Estado del proyecto

| Fase | Estado |
|------|--------|
| 0. Descubrimiento y planificación | **Entregada — pendiente de aprobación** |
| 1. Fundaciones | No iniciada |
| 2. Multi-tenancy y autenticación | No iniciada |
| 3. Interfaz y dashboard | No iniciada |
| 4. Calendario y tareas | No iniciada |
| 5. Proyectos y secretaría | No iniciada |
| 6. Actas y notificaciones | No iniciada |
| 7. Pruebas y despliegue | No iniciada |

Todavía **no hay código de aplicación**. Esta fase produjo únicamente documentación.

## Documentación (Fase 0)

Empiece por [`docs/README.md`](docs/README.md), que indexa todo:

1. [Análisis del producto](docs/01-analisis-producto.md)
2. [Arquitectura propuesta](docs/02-arquitectura.md)
3. [Estructura del repositorio](docs/03-estructura-repositorio.md)
4. [Modelo de datos y diagrama de relaciones](docs/04-modelo-datos.md)
5. [Backlog priorizado](docs/05-backlog.md)
6. [Riesgos](docs/06-riesgos.md)
7. [Plan de implementación](docs/07-plan-implementacion.md)
8. [Decisiones pendientes para el cliente](docs/08-decisiones-pendientes.md)
9. [ADR — decisiones técnicas](docs/adr/README.md)

## Stack previsto (versiones verificadas el 2026-12-17)

Next.js 16 · React 19 · TypeScript 6.0 · Tailwind 4 · shadcn/ui · FullCalendar 7 · Recharts 3 ·
FastAPI · SQLAlchemy 2.1 · Alembic · Pydantic 2 · PostgreSQL 16+ · Docker · Railway.
Detalle y justificación en [ADR-0015](docs/adr/0015-versiones-y-toolchain.md).
