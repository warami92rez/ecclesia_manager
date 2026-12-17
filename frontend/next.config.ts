import type { NextConfig } from "next";

const isProd = process.env.NODE_ENV === "production";

/**
 * CSP v1 (ADR-0005). Bloquea scripts/estilos/recursos de otros orígenes, formularios hacia otros sitios, plugins y
 * el enmarcado. `'unsafe-inline'` en script/style es necesario para la hidratación de Next sin nonces; endurecerlo
 * con nonces por petición queda para la Fase 7 (el código no usa dangerouslySetInnerHTML). En desarrollo no se
 * aplica porque el recargador en caliente requiere `eval`.
 */
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  experimental: {
    // El proxy (src/proxy.ts) trunca EN SILENCIO los cuerpos mayores a este límite (10 MB por defecto)
    // y responde 200. Se sube por encima del máximo de documentos (10 MB + sobrecarga multipart);
    // el backend rechaza lo que exceda su propio límite y la UI valida el tamaño antes de enviar.
    proxyClientMaxBodySize: "12mb",
  },
  // El reenvío de /api/* al backend ocurre en tiempo de ejecución en src/proxy.ts
  // (así la misma imagen sirve para staging y producción). Ver docs/adr/0005.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          ...(isProd
            ? [
                { key: "Content-Security-Policy", value: CONTENT_SECURITY_POLICY },
                // Solo tiene efecto por HTTPS (Railway termina TLS). Sin `preload`: no es irreversible.
                {
                  key: "Strict-Transport-Security",
                  value: "max-age=31536000; includeSubDomains",
                },
              ]
            : []),
        ],
      },
    ];
  },
};

export default nextConfig;
