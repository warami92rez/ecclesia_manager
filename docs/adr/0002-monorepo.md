# ADR-0002 — Monorepo

**Estado:** Propuesto

## Contexto
Frontend y backend evolucionan juntos; el contrato OpenAPI debe mantenerse sincronizado; infraestructura y documentación
son compartidas.

## Decisión
Un solo repositorio con `frontend/`, `backend/`, `infra/`, `docs/`, `docker-compose.yml`. Cada servicio tiene su propio
`Dockerfile` y su configuración de Railway (directorio raíz por servicio). CI por rutas (`paths:`) para no reconstruir todo.
Los tipos del frontend se **generan** desde el OpenAPI del backend y se verifica en CI.

## Alternativas
- *Repositorios separados*: más fricción para cambios que cruzan capas y para mantener el contrato.
- *Herramienta de monorepo (Nx/Turborepo)*: innecesaria con solo un paquete JS.

## Consecuencias
- (+) Cambios atómicos entre API y UI; un único historial.
- (−) Railway despliega cada servicio de forma independiente al hacer *push*; se configuran *watch paths* para evitar
  despliegues innecesarios (verificar en Fase 7).
