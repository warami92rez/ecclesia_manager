# Spike F-07 — compatibilidad de versiones, proxy y calendario

Fecha: 2026-12-17 · Entorno: Node 22.23.5, Python 3.13.18, PostgreSQL 16.15, Chromium preinstalado.
Objetivo: reducir los riesgos R-04 (versiones) y R-05 (cookies/proxy) antes de construir sobre ellos.

## 1. Versiones de TypeScript y herramientas

| Combinación probada | Resultado |
|---------------------|-----------|
| TypeScript 7.0.2 (última) | **Descartada**: `typescript-eslint` 8.76 y `eslint-config-next` 16.5 declaran `typescript < 6.1` |
| TypeScript 6.0.3 | **Descartada**: `openapi-typescript` 7.13 declara `peer typescript ^5.x` (npm falla con `ERESOLVE`) |
| **TypeScript 5.9.3** + ESLint 10.17 + typescript-eslint 8.76 + eslint-config-next 16.5.2 | **Adoptada.** `npm install` sin forzar nada; `eslint`, `tsc --noEmit`, `next build` y `vitest` en verde; se comprobó con una violación deliberada (`any`) que ESLint realmente falla |

Otras verificaciones:
- Starlette 1.10 marca `httpx` como obsoleto para su `TestClient`; se usa **`httpx2` 2.18.1** (`filterwarnings = error` lo detectó).
- `@vitejs/plugin-react` 6 requiere Vite 8; Vitest 5.1 acepta Vite 8. Instalado Vite 8.4.4.
- La CLI de `shadcn` descarga componentes de `ui.shadcn.com`, host **no permitido** en esta sesión: los componentes base se escribieron a mano con la convención shadcn (`components.json`, `cn`, CVA, Radix Slot).

## 2. Reenvío `/api/*` → backend (Next.js 16.5 `proxy.ts`)

Backend de eco desechable (no incluido en el repositorio) detrás del proxy real de Next, ejecutado con `next start`.

| Prueba | Resultado |
|--------|-----------|
| `Cookie` y `X-CSRF-Token` del cliente llegan al backend | ✅ |
| `Set-Cookie` del backend (`HttpOnly; Secure; SameSite=Lax`) llega al navegador, **dos cookies** en cabeceras separadas | ✅ |
| `Origin` se conserva | ✅ |
| `Host` recibido por el backend | ⚠ El del backend (`localhost:8001`), **no** el original |
| Cabeceras de reenvío | ✅ `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-Port`, `X-Forwarded-For` |
| Cuerpo de 1, 5 y 10 MB | ✅ íntegros |
| Cuerpo de 11/12 MB con el límite por defecto (10 MB) | ❌ **truncado en silencio**, respuesta 200 y `Content-Length` reescrito al tamaño truncado |
| Con `experimental.proxyClientMaxBodySize: "12mb"` | ✅ 12 MB íntegros; ❌ 13 MB y 25 MB siguen truncados a 12 MB con 200 |

Consecuencias (ya reflejadas en ADR-0005, ADR-0012 y riesgo R-05):
1. La verificación CSRF de `Origin` debe compararse con **`X-Forwarded-Host`**, no con `Host`. Eso solo es seguro si el backend **no es alcanzable desde Internet** (solo red privada); de lo contrario esa cabecera es falsificable.
2. Hay que fijar `proxyClientMaxBodySize` por encima del máximo de subida (hecho: 12 MB) y **no confiar en `Content-Length`**: las subidas declararán `size_bytes` y `sha256` en un campo previo y el backend los verificará contra lo recibido (Fase 5). La UI valida el tamaño antes de enviar.
3. `next start` no es válido con `output: "standalone"`: la imagen usa `node server.js`. Verificado: `/healthz`, `/` y el proxy funcionan desde el servidor standalone.

## 3. FullCalendar 7.2.0 + React 19.3

Proyecto Vite desechable, Chromium real.

| Hallazgo | Detalle |
|----------|---------|
| Licencia | MIT (`@fullcalendar/react`, `@fullcalendar/core`, `@full-ui/headless-calendar`) |
| **Estructura cambió en v7** | Ya no existen `@fullcalendar/daygrid|timegrid|list|interaction` 7.x: las vistas se importan desde subrutas de `@fullcalendar/react` (`/daygrid`, `/timegrid`, `/list`, `/interaction`, `/multimonth`), y hay que cargar un **plugin de tema** (`/themes/classic`) y sus CSS. Requiere `temporal-polyfill` (peer) |
| Render | ✅ Mes, semana (timeGrid) y agenda (list) montan sin errores; evento con hora `-05:00` ubicado el día correcto; título «diciembre de 2026», días en español (`/locales/es`) |
| Ruido | Un único 404 (favicon del servidor de prueba) |

Conclusión: **viable**. En la Fase 4 se usará `@fullcalendar/react@7.2.0` con subrutas, un tema propio sobre los tokens de diseño y `timeZone="America/Bogota"` configurado por iglesia. Plan B si apareciera un bloqueo: 6.1.22 (`legacy`).
