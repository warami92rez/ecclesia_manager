import createClient from "openapi-fetch";

import type { paths } from "@/types/api";

/**
 * Cliente tipado de la API. Siempre mismo origen: el proxy (src/proxy.ts) reenvía /api/* al backend,
 * por lo que la cookie de sesión viaja sin CORS y nunca se guarda nada en localStorage.
 */
export const api = createClient<paths>({ baseUrl: "", credentials: "same-origin" });
