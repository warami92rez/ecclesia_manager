/**
 * Token CSRF de la sesión (ADR-0005). Vive solo en memoria del módulo: se recibe de /auth/me o del login
 * y se envía en X-CSRF-Token en peticiones que modifican datos. Nunca se persiste en localStorage.
 */
let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function getCsrfToken(): string | null {
  return csrfToken;
}
