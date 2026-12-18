import Link from "next/link";

import { DateText } from "@/components/shared/date-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { DashboardWidget } from "@/features/dashboard/api/use-dashboard-summary";
import { WIDGET_META } from "@/features/dashboard/widget-meta";

const OVERDUE_TEXT: Partial<Record<DashboardWidget["key"], [string, string]>> = {
  tasks: ["vencida", "vencidas"],
  projects: ["atrasado", "atrasados"],
  due_commitments: ["vencido", "vencidos"],
  pending_utilities: ["vencida", "vencidas"],
};

function overdueText(widget: DashboardWidget): string {
  const [one, many] = OVERDUE_TEXT[widget.key] ?? ["vencido", "vencidos"];
  return widget.overdue_count === 1 ? `1 ${one}` : `${widget.overdue_count} ${many}`;
}

/** Un recuadro del panel. Distingue «módulo no disponible» de «sin registros»: nunca inventa cifras. */
export function DashboardWidgetCard({
  widget,
  timeZone,
}: {
  widget: DashboardWidget;
  timeZone: string;
}) {
  const meta = WIDGET_META[widget.key];
  const Icon = meta.icon;
  const titleId = `widget-${widget.key}`;
  return (
    <Card role="region" aria-labelledby={titleId} className="flex flex-col">
      <CardHeader className="flex-row items-center gap-3 pb-3">
        <span className="bg-secondary text-secondary-foreground flex size-9 items-center justify-center rounded-md">
          <Icon className="size-4" aria-hidden />
        </span>
        <CardTitle id={titleId} className="text-base">
          {meta.href ? (
            <Link href={meta.href} className="hover:underline focus-visible:underline">
              {meta.title}
            </Link>
          ) : (
            meta.title
          )}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex-1">
        {widget.state === "unavailable" && (
          <p className="text-muted-foreground text-sm">{meta.unavailable}</p>
        )}
        {widget.state === "empty" && <p className="text-muted-foreground text-sm">{meta.empty}</p>}
        {widget.state === "ready" && (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <p className="text-2xl font-semibold" aria-label={`${widget.count} en total`}>
                {widget.count}
              </p>
              {widget.overdue_count > 0 && (
                <StatusBadge tone="danger">{overdueText(widget)}</StatusBadge>
              )}
            </div>
            <ul className="mt-3 divide-y text-sm">
              {widget.items.map((item) => (
                <li key={item.id} className="py-2">
                  <Link href={item.href} className="block hover:underline focus-visible:underline">
                    <span className="font-medium">{item.title}</span>
                    {item.detail && (
                      <span className="text-muted-foreground block">{item.detail}</span>
                    )}
                  </Link>
                  {item.date && (
                    <DateText
                      value={item.date}
                      timeZone={timeZone}
                      className="text-muted-foreground text-xs"
                    />
                  )}
                </li>
              ))}
            </ul>
            {widget.count > widget.items.length && meta.href && (
              <Link
                href={meta.href}
                className="text-primary mt-2 inline-block text-sm font-medium underline"
              >
                Ver todos ({widget.count})
              </Link>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
