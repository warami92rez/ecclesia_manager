import { CircleAlert, CircleCheck, LoaderCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export type SystemStatusState =
  | { kind: "loading" }
  | { kind: "error" }
  | { kind: "ready"; service: string; version: string; database: "ok" | "unavailable" };

/** Presentación pura: sin datos propios ni efectos, para poder probarla de forma aislada. */
export function SystemStatusView({ state }: { state: SystemStatusState }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Estado del sistema</CardTitle>
        <CardDescription>Información real consultada a la API en este momento.</CardDescription>
      </CardHeader>
      <CardContent aria-live="polite">
        {state.kind === "loading" && (
          <p className="text-muted-foreground flex items-center gap-2 text-sm">
            <LoaderCircle className="size-4 animate-spin" aria-hidden /> Consultando…
          </p>
        )}
        {state.kind === "error" && (
          <p role="alert" className="text-destructive flex items-center gap-2 text-sm">
            <CircleAlert className="size-4" aria-hidden /> No se pudo contactar con la API.
          </p>
        )}
        {state.kind === "ready" && (
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-6 gap-y-3 text-sm">
            <dt className="text-muted-foreground">Servicio</dt>
            <dd className="font-medium">{state.service}</dd>
            <dt className="text-muted-foreground">Versión de la API</dt>
            <dd className="font-medium">{state.version}</dd>
            <dt className="text-muted-foreground">Base de datos</dt>
            <dd>
              {state.database === "ok" ? (
                <Badge variant="success">
                  <CircleCheck className="size-3" aria-hidden /> Conectada
                </Badge>
              ) : (
                <Badge variant="danger">
                  <CircleAlert className="size-3" aria-hidden /> No disponible
                </Badge>
              )}
            </dd>
          </dl>
        )}
      </CardContent>
    </Card>
  );
}
