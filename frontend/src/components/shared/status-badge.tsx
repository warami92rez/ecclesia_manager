import { AlertTriangle, CheckCircle2, CircleDot, XCircle, type LucideIcon } from "lucide-react";

import { Badge } from "@/components/ui/badge";

export type StatusTone = "neutral" | "success" | "warning" | "danger";

const ICONS: Record<StatusTone, LucideIcon> = {
  neutral: CircleDot,
  success: CheckCircle2,
  warning: AlertTriangle,
  danger: XCircle,
};

/** El estado nunca se comunica solo con color: cada tono lleva un icono distinto además del texto. */
export function StatusBadge({
  tone = "neutral",
  children,
}: {
  tone?: StatusTone;
  children: string;
}) {
  const Icon = ICONS[tone];
  return (
    <Badge variant={tone}>
      <Icon className="size-3" aria-hidden />
      {children}
    </Badge>
  );
}
