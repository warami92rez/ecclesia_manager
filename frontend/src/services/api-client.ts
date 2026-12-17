import createClient, { type Middleware } from "openapi-fetch";

import { getCsrfToken } from "@/services/csrf";
import type { paths } from "@/types/api";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/** Añade el token CSRF a toda petición que modifica datos. El navegador añade `Origin` por sí mismo. */
export const csrfMiddleware: Middleware = {
  onRequest({ request }) {
    const token = getCsrfToken();
    if (token && !SAFE_METHODS.has(request.method.toUpperCase())) {
      request.headers.set("X-CSRF-Token", token);
    }
    return request;
  },
};

/**
 * Cliente tipado de la API. Siempre mismo origen: el proxy (src/proxy.ts) reenvía /api/* al backend,
 * por lo que la cookie de sesión (HttpOnly) viaja sin CORS y nunca se guarda nada en localStorage.
 */
export const api = createClient<paths>({ baseUrl: "", credentials: "same-origin" });
api.use(csrfMiddleware);
