# ADR-0001 — Monolito modular con worker separado

**Estado:** Propuesto *(prompt)*

## Contexto
Producto SaaS pequeño, equipo mínimo, una iglesia inicial. Se necesita límites de dominio claros sin el costo operativo
de microservicios. Los recordatorios deben ejecutarse fuera del ciclo de petición HTTP.

## Decisión
- **Un único código base de backend** (FastAPI) organizado por capas (`api → services → repositories → models`) y por
  dominios (auth, organizations, calendar, pastoral, tasks, projects, finance, secretariat, meetings, documents,
  notifications, audit).
- **Frontend Next.js** separado, que consume la API REST.
- **Worker** como proceso distinto (mismo código, otro punto de entrada) para recordatorios, entregas y generación periódica.
- Sin microservicios, sin broker de mensajes, sin Redis en el MVP.

## Alternativas
- *Microservicios*: complejidad de despliegue, transacciones distribuidas y observabilidad desproporcionadas.
- *Next.js full-stack con Route Handlers*: contradice el prompt (backend Python/FastAPI) y mezclaría lógica de negocio con la capa web.
- *Cron de Railway en lugar de worker*: menos control de reintentos y concurrencia; ver ADR-0010.

## Consecuencias
- (+) Un solo despliegue de lógica; pruebas de integración sencillas; refactor barato.
- (+) Los límites por dominio permiten extraer servicios más adelante si hiciera falta.
- (−) La disciplina de capas depende de pruebas de arquitectura (se incluyen en CI).
