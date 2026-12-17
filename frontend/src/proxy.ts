import { NextResponse, type NextRequest } from "next/server";

/**
 * Reenvía /api/* al backend por la red privada (ADR-0005).
 * El navegador solo habla con este origen, de modo que la cookie de sesión es de primera parte.
 * BACKEND_INTERNAL_URL se lee en tiempo de ejecución: la misma imagen sirve en todos los entornos.
 */
export function proxy(request: NextRequest) {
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
  const target = new URL(request.nextUrl.pathname + request.nextUrl.search, backend);
  return NextResponse.rewrite(target);
}

export const config = { matcher: "/api/:path*" };
