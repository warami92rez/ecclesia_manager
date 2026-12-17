import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { DateText } from "@/components/shared/date-text";
import type { DashboardSummary } from "@/features/dashboard/api/use-dashboard-summary";
import { DashboardWidgetCard } from "@/features/dashboard/components/dashboard-widget-card";

export type DashboardState =
  | { kind: "loading" }
  | { kind: "error"; retry: () => void }
  | { kind: "ready"; summary: DashboardSummary };

/** Presentación pura del panel (sin datos propios), para probarla de forma aislada. */
export function DashboardView({ state }: { state: DashboardState }) {
  if (state.kind === "loading") {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando el resumen…
      </p>
    );
  }
  if (state.kind === "error") {
    return (
      <div className="max-w-md space-y-3">
        <Alert variant="destructive">No se pudo cargar el resumen. Intente de nuevo.</Alert>
        <Button variant="outline" onClick={state.retry}>
          Reintentar
        </Button>
      </div>
    );
  }
  const { summary } = state;
  return (
    <div className="space-y-4">
      {summary.widgets.length === 0 ? (
        <Alert>Su rol no tiene resúmenes disponibles en el panel.</Alert>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {summary.widgets.map((w) => (
            <DashboardWidgetCard key={w.key} widget={w} timeZone={summary.timezone} />
          ))}
        </div>
      )}
      <p className="text-muted-foreground text-xs">
        Actualizado: <DateText value={summary.generated_at} timeZone={summary.timezone} withTime />
      </p>
    </div>
  );
}
