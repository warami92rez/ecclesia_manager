# IPUC Barrios Unidos — Plataforma de gestión eclesial (SaaS)

Plataforma web para centralizar calendario, tareas, proyectos, compromisos económicos,
secretaría, actas y recordatorios de una iglesia local, diseñada desde el inicio como
**SaaS multi-tenant** para poder atender a otras iglesias.

## Estado del proyecto

| Fase | Estado |
|------|--------|
| 0. Descubrimiento y planificación | ✅ Aprobada |
| 1. Fundaciones | ✅ Aprobada ([informe](docs/09-fase-1-fundaciones.md)) |
| 2. Multi-tenancy y autenticación | ✅ Aprobada ([informe](docs/10-fase-2-multitenancy-auth.md)) |
| 3. Interfaz y dashboard | ✅ Aprobada ([informe](docs/12-fase-3-interfaz-dashboard.md)) |
| 4. Calendario y tareas | ✅ Aprobada ([informe](docs/13-fase-4-calendario-pastoral-tareas.md)) |
| 5. Proyectos, finanzas y secretaría | ✅ Aprobada ([informe](docs/14-fase-5-proyectos-finanzas-secretaria.md)) |
| 6. Actas, configuración y avisos | 🟡 Entregada, a la espera de aprobación ([informe](docs/15-fase-6-reuniones-configuracion.md)) |
| 7. Pruebas y despliegue | No iniciada |

**Despliegue de pruebas:** ver [docs/runbooks/despliegue-railway.md](docs/runbooks/despliegue-railway.md).

La Fase 6 añade reuniones y actas con acuerdos (convertibles en tareas), Configuración (datos de la iglesia, personas con invitación por enlace, categorías, avisos propios) y la actividad reciente del inicio; correo y archivos siguen diferidos (D-19) y **el worker no está desplegado en Railway** (ver informe). La Fase 5 añadió proyectos, finanzas (obligaciones y pagos con saldo derivado) y Secretaría (facturas puntuales y recurrentes); la subida de archivos queda diferida y **el worker que genera facturas y alertas aún no está desplegado en Railway** (ver informe). La Fase 4 añadió calendario con recurrencia, familia pastoral (permiso propio), tareas (lista y tablero) y bandeja de notificaciones; el worker que genera recordatorios **aún no está desplegado en Railway** (ver informe). La Fase 3 añadió la interfaz (menú, panel de inicio, mi cuenta). La Fase 2 añadió iglesias (tenants) con aislamiento por RLS, inicio de sesión, restablecimiento asistido de contraseña, permisos por rol
y auditoría base. Los documentos quedan pendientes de la decisión de almacenamiento.
El alta de una iglesia y su administrador se hace por línea de comandos (ver [runbook](docs/runbooks/desarrollo-local.md)).

## Cómo arrancar

```bash
docker compose up --build     # todo el sistema (ver docs/runbooks/desarrollo-local.md; sin verificar en CI aún)
```

Frontend <http://localhost:3000> · API <http://localhost:8000/api/v1/docs>. Sin Docker, pruebas y comandos de calidad:
[docs/runbooks/desarrollo-local.md](docs/runbooks/desarrollo-local.md).

## Documentación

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

Next.js 16 · React 19 · TypeScript 5.9 · Tailwind 4 · shadcn/ui · FullCalendar 6.1 · Recharts 3 (Fase 3) ·
FastAPI · SQLAlchemy 2.1 · Alembic · Pydantic 2 · PostgreSQL 16+ · Docker · Railway.
Detalle y justificación en [ADR-0015](docs/adr/0015-versiones-y-toolchain.md).
