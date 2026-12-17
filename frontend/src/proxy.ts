import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIES = ["__Host-ipuc_session", "ipuc_session"];

/**
 * 1) Reenvía /api/* al backend por la red privada (ADR-0005). El navegador solo habla con este origen, de modo
 *    que la cookie de sesión es de primera parte. BACKEND_INTERNAL_URL se lee en tiempo de ejecución: la misma
 *    imagen sirve en todos los entornos.
 * 2) Páginas protegidas: sin cookie de sesión se redirige a /login. Es solo una mejora de experiencia (evita
 *    mostrar la interfaz protegida un instante); la autorización real la hace SIEMPRE el backend.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  if (pathname.startsWith("/api/")) {
    const backend = process.env.BACKEND_INTERNAL_URL;
    if (!backend) {
      return NextResponse.json(
        {
          type: "about:blank",
          title: "Backend no configurado",
          status: 502,
          code: "backend_not_configured",
        },
        { status: 502, headers: { "Content-Type": "application/problem+json" } },
      );
    }
    return NextResponse.rewrite(new URL(pathname + search, backend));
  }

  const hasSession = SESSION_COOKIES.some((name) => request.cookies.has(name));
  if (!hasSession) {
    const login = new URL("/login", request.url);
    if (pathname !== "/") login.searchParams.set("next", pathname + search);
    return NextResponse.redirect(login);
  }
  return NextResponse.next();
}

export const config = {
  // Páginas protegidas = todo salvo recursos de Next, /healthz, /login, /restablecer-contrasena y archivos estáticos.
  matcher: [
    "/api/:path*",
    "/((?!_next/|healthz|login|restablecer-contrasena|favicon\\.ico|.*\\..*).*)",
  ],
};
