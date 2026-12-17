# ADR-0016 — Estrategia de pruebas

**Estado:** Propuesto *(prompt: pytest, Vitest, Playwright; pruebas reales, sin mocks en producción)*

## Decisión
1. **PostgreSQL real** en pruebas de integración (contenedor o servicio de CI). Las pruebas de seguridad se ejecutan con el
   rol **`ipuc_app`** (sin privilegios), nunca con superusuario, para que RLS sea real.
2. **Pirámide:** muchas unitarias de reglas de dominio (recurrencia, saldos, estados, recordatorios) con **reloj inyectable**;
   integración por endpoint; seguridad; pocas E2E de flujos principales.
3. **Suite de aislamiento multi-tenant** reutilizable: se parametriza por recurso y verifica leer/listar/editar/borrar/
   vincular/descargar/buscar entre iglesias A y B, y la inyección de `organization_id` en cuerpo/consulta.
4. **Pruebas de arquitectura:** rutas sin auth; tablas con `organization_id` sin RLS ni `UNIQUE (organization_id,id)`;
   `FORCE ROW LEVEL SECURITY`; capas que se saltan reglas; `/openapi.json` sincronizado con los tipos del frontend.
5. **Cobertura mínima exigida** (prompt §11): autenticación, autorización, aislamiento, CRUD de eventos, recurrencias,
   CRUD de tareas, proyectos, saldos, vencimientos, notificaciones duplicadas, acceso a documentos, validación de entradas.
6. **Frontend:** Vitest + Testing Library para formularios, esquemas Zod y componentes con lógica; **Playwright** en escritorio
   y móvil contra `docker compose` real (sin interceptar la API).
7. **Mocks:** solo en pruebas y únicamente para servicios externos (proveedor de correo, S3); nunca para la BD ni para
   RLS; ningún mock en el código de producción.
8. **Datos de prueba:** fábricas explícitas; nunca semillas con datos «de muestra» en entornos desplegados.
9. **CI** bloqueante: ruff, mypy, pytest, eslint, tsc, vitest, build; E2E en rama principal/PR a `main`.
10. **Prohibido** desactivar validaciones, marcar `xfail`/`skip` o relajar aserciones para lograr verde sin justificarlo por
    escrito en el PR.

## Consecuencias
Las pruebas requieren Docker o un PostgreSQL local; se verifica en la Fase 1 (riesgo R-16).
