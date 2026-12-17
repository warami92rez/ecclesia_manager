"use client";

import { ErrorScreen } from "@/components/shared/error-screen";
import { Button } from "@/components/ui/button";

/** Error inesperado en una pantalla. El detalle técnico nunca se muestra (queda en los registros del servidor). */
export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <ErrorScreen
      code="Error"
      title="Algo salió mal"
      description="Ocurrió un problema inesperado. Intente de nuevo; si continúa, avise a la persona administradora."
      actions={<Button onClick={reset}>Intentar de nuevo</Button>}
    />
  );
}
