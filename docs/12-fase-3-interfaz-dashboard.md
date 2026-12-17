# 12. Informe de la Fase 3 — Interfaz y dashboard

Fecha: 2026-12-17 · Rama: `claude/awesome-allen-h3fsp4`. Cubre las historias U-01 … U-07 del backlog (U-06 diferida). Ver también
[11-sistema-de-diseno.md](11-sistema-de-diseno.md) y [ADR-0019](adr/0019-panel-honesto-y-marco-de-aplicacion.md).

## Qué funciona (verificado)

| Historia | Resultado | Evidencia |
|----------|-----------|-----------|
| U-01 Sistema de diseño | ✅ | Tokens documentados; contraste calculado por prueba sobre el CSS publicado (halló y corrigió 2 defectos); axe-core sin violaciones |
| U-02 Layout | ✅ | Barra lateral de 10 ítems por permisos, encabezado (iglesia, notificaciones, persona/rol, salir), cajón móvil, «Saltar al contenido», `aria-current`; probado en 375/768/1280 px sin desbordes |
| U-03 Componentes compartidos | ✅ | `PageHeader`, `EmptyState`, `StatusBadge`, `MoneyText`, `DateText`, `DataTable`, `ConfirmDialog`, `FormField` con pruebas Vitest. `MoneyText` aún sin uso real (Finanzas, Fase 5) |
| U-04 `GET /dashboard/summary` + Inicio | ✅ | Widgets filtrados por permisos **en el backend**; ninguno inventa cifras (`unavailable`/`empty`/`ready`) |
| U-05 Tarjetas y listas del panel | ✅ (estructura) | 7 widgets definidos; hoy todos `unavailable` porque ningún módulo existe. El render de `empty`/`ready` está probado con datos de prueba en Vitest, **no con datos reales** (no los hay aún) |
| U-06 Gráficas | ⏸ Diferida | Sin datos serían ejes vacíos; se hará con datos reales (fases 4–5) |
| U-07 404/403/500 y avisos | ✅ | `not-found`, `error`, `global-error`, `ForbiddenView`, `toast` con mensajes en español |
| Pantallas diferidas de la Fase 2 | ✅ | **Mi cuenta**: cambiar contraseña y gestionar sesiones (cerrar una / las otras, con confirmación); cambio de iglesia si hay varias |

Alcance añadido por necesidad: el backend ahora limita «mis sesiones» a 50 (el e2e dejó cientos de sesiones y la pantalla era inutilizable) y
`revoke-others` devuelve un esquema con nombre. `POST /auth/organization` descarta la caché del cliente (datos de la iglesia anterior).

### Resultados de las pruebas (ejecución final)

| Suite | Resultado |
|-------|-----------|
| Backend `pytest` (PostgreSQL 16 real, `REQUIRE_DB_TESTS=1`) | **172 pasan, 0 fallan, 0 omitidas** (+12: panel por rol, aislamiento de zona horaria, tope de sesiones, ruta protegida) |
| Backend `ruff check` / `ruff format --check` / `mypy --strict` (72 archivos) | Sin errores |
| Frontend `eslint` / `tsc --noEmit` / `prettier --check` / `next build` | Sin errores |
| Frontend `vitest` | **119 pasan** (16 archivos) |
| Contrato `openapi.json` / `api.d.ts` | Regenerado; sin diferencias pendientes |
| Playwright e2e (API real + PostgreSQL real + Next de producción; escritorio y móvil) | **59 pasan, 5 omitidas por diseño** (pruebas solo-móvil/solo-escritorio), repetido 3 veces seguidas sin fallos |
| axe-core (WCAG 2.0/2.1 A y AA) | 0 violaciones en `/login`, `/`, `/calendario`, `/cuenta` y menú móvil abierto |
| Revisión visual (capturas a 375, 768 y 1280 px) | Revisadas: inicio, cuenta, cajón móvil |

## Defectos encontrados y corregidos durante la fase

1. **Desbordamiento horizontal oculto en móvil** (intermitente): un texto `sr-only` dentro de la tabla de sesiones escapaba del contenedor con
   desplazamiento y ensanchaba la página (495 px en 375). El contenedor de `DataTable` ahora es `relative`. Lo detectó la prueba de anchos.
2. **Contraste:** ámbar de advertencia 4.39:1 y borde de campos ≈1.3:1 (ver doc 11).
3. **Lista de sesiones sin tope:** cientos de filas; ahora máximo 50.
4. **Fechas de sesiones partidas en 5 líneas en móvil:** `whitespace-nowrap`.
5. **Pruebas e2e en competencia:** dos pruebas usaban la misma cuenta (una cambia la contraseña y cierra las demás sesiones); ahora son seriales.
6. **Falsos fallos por servidor antiguo:** al reiniciar el servidor de pruebas, un proceso previo seguía sirviendo un *build* borrado; se verificó por PID.

## Lo que NO se pudo verificar (honestidad)

- **Docker/Compose y GitHub Actions** siguen sin ejecutarse (sin daemon de Docker; R-16). `ci-e2e.yml` aún no existe.
- **Datos reales en el panel:** como no hay módulos, los estados `empty` y `ready` solo se probaron con datos de prueba en Vitest.
- **Cambio de iglesia entre varias** (selector en *Mi cuenta*): cubierto por pruebas de componente y de API, no por e2e (la base de prueba tiene una sola iglesia por cuenta).
- **Lectores de pantalla reales** y **navegadores distintos de Chromium**: no probados; axe cubre las reglas automáticas, no la experiencia real.
- **Límite de intentos por IP:** repetir el e2e muchas veces desde una IP lo agota (comportamiento diseñado; ver R-22).
- La tarjeta «Estado del sistema» (`features/system`) ya no se muestra en el inicio (es técnica para Secretaría); queda sin uso hasta *Configuración* (Fase 6).
- No se creó ni modificó nada en Railway.

## Archivos creados o modificados (resumen)

- `backend/app/`: `schemas/dashboard.py`, `services/dashboard.py`, `repositories/organizations.py`, `api/v1/dashboard.py`; ajustes en `api/v1/auth.py`, `schemas/auth.py`, `repositories/auth.py`
- `backend/tests/integration/test_dashboard.py`; ajustes en `test_auth.py`, `test_route_protection.py`
- `frontend/src/components/{layout,shared,ui/dialog.tsx,ui/toaster.tsx}` · `features/{dashboard,account}` · `app/(app)/**` (panel, 9 módulos, notificaciones, cuenta) · `app/{not-found,error,global-error}.tsx` · `lib/{contrast,design-tokens.test}.ts`
- `frontend/e2e/{helpers,app-shell}.spec.ts` (+ refactor de `auth.spec.ts`), `package.json` (`@radix-ui/react-dialog`, `sonner`, `@axe-core/playwright`, versiones exactas)
- `docs/`: este informe, 11 (diseño), ADR-0019, backlog, riesgos, runbook

## Qué falta (siguiente fase)

**Fase 4 — Calendario, familia pastoral y tareas:** eventos y recurrencia, FullCalendar, recordatorios, pastoral con permiso propio, tareas (lista y
Kanban) y sus widgets del panel. **No se inicia hasta su aprobación.** Antes, dos decisiones pendientes de la Fase 0 que esa fase necesita:
**D-04** (29 de febrero), **D-05** (destinatarios de recordatorios) y **D-06** (turnos recurrentes): ver [08-decisiones-pendientes.md](08-decisiones-pendientes.md).

## Pendiente del cliente

- Correo de Secretaría y quién recupera la cuenta (D-02).
