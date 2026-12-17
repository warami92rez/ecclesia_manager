import type { NextConfig } from "next";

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
        ],
      },
    ];
  },
};

export default nextConfig;
