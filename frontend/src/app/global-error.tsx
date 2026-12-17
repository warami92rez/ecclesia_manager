"use client";

/** Último recurso: falla el propio diseño raíz, así que no depende de componentes ni estilos de la aplicación. */
export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="es-CO">
      <body style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", textAlign: "center" }}>
        <h1>Algo salió mal</h1>
        <p>Ocurrió un problema inesperado. Intente de nuevo.</p>
        <button onClick={reset}>Intentar de nuevo</button>
      </body>
    </html>
  );
}
