# ADR-0005 — Sesiones server-side, cookies, mismo origen y CSRF

**Estado:** Propuesto *(el prompt exige cookies HttpOnly/Secure/SameSite y prohíbe tokens en `localStorage`; el resto es propuesta)*

## Contexto
Frontend y backend serán servicios distintos de Railway con dominios distintos. Las cookies *cross-site* complican
`SameSite` y CORS, y un JWT de larga vida en el navegador es difícil de revocar.

## Decisión
- **Sesión opaca server-side:** token aleatorio de 256 bits en cookie `HttpOnly; Secure; SameSite=Lax; Path=/`
  (prefijo `__Host-` cuando sea posible); en BD solo `SHA-256(token)`. Expiración por inactividad y absoluta;
  regeneración del token al iniciar sesión; revocación inmediata (cierre de sesión, cambio/restablecimiento de contraseña,
  «cerrar otras sesiones»).
- **Mismo origen vía *rewrite***: el navegador solo habla con el frontend; Next.js reenvía `/api/*` al backend por la red
  privada de Railway. La cookie la establece el origen del frontend (*first-party*). El backend no queda expuesto por
  CORS abierto; si tiene dominio público, solo acepta el origen del frontend.
- **CSRF:** `SameSite=Lax` + verificación de `Origin` contra **`X-Forwarded-Host`** (el proxy reescribe `Host`; ver spike F-07) + token CSRF por sesión (cabecera `X-CSRF-Token`) en
  métodos no seguros. Las respuestas con datos llevan `Cache-Control: no-store`.
- **Cabeceras:** CSP estricta, `Strict-Transport-Security`, `X-Content-Type-Options`, `frame-ancestors 'none'`,
  `Referrer-Policy`.
- Sin tokens ni datos sensibles en `localStorage`/`sessionStorage`.

- **Backend solo en red privada:** como la comprobación de `Origin` confía en `X-Forwarded-Host`/`-For`/`-Proto`, el backend
  no debe ser accesible desde Internet; si algún día lo fuera, esas cabeceras solo se aceptarán de proxies de confianza.
- **Implementación del reenvío:** `frontend/src/proxy.ts` (Next 16 `proxy`), leyendo `BACKEND_INTERNAL_URL` **en tiempo de
  ejecución**. Se prefiere a `rewrites()` de `next.config`, que se resuelven en el *build* y obligarían a una imagen por entorno.
- **Cuerpos grandes:** el proxy trunca en silencio y reescribe `Content-Length` por encima de `proxyClientMaxBodySize`
  (fijado en 12 MB). Ver ADR-0012 para la verificación de integridad en subidas.

## Alternativas
- *JWT en cookie*: sin ventajas aquí y revocación más difícil.
- *Dominio propio con subdominios hermanos y cookie compartida*: válido; queda como alternativa si el *spike* F-07
  detectara problemas con el rewrite (p. ej., límite de tamaño de cuerpo en subidas).
- *CORS con `credentials` entre dominios `*.up.railway.app`*: depende de que las cookies *cross-site* sigan siendo
  aceptadas por los navegadores; frágil.

## Consecuencias
- (+) Revocación inmediata, sin secretos de firma que rotar, superficie XSS menor (cookie no legible por JS).
- (−) Una consulta a BD por petición para resolver la sesión (aceptable; índice por `token_hash`).
- (−) Dependencia del *rewrite* de Next.js: se valida en el *spike* (cookies, redirecciones, cuerpos grandes).
