import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

type Props = {
  title: string;
  description?: ReactNode;
  icon?: LucideIcon;
  action?: ReactNode;
  className?: string;
};

/** Estado vacío honesto: explica qué falta y, si procede, ofrece el siguiente paso. Nunca muestra datos de relleno. */
export function EmptyState({ title, description, icon: Icon, action, className }: Props) {
  return (
    <div className={cn("flex flex-col items-center gap-2 px-4 py-8 text-center", className)}>
      {Icon && (
        <span className="bg-muted text-muted-foreground flex size-10 items-center justify-center rounded-full">
          <Icon className="size-5" aria-hidden />
        </span>
      )}
      <p className="font-medium">{title}</p>
      {description && <p className="text-muted-foreground max-w-prose text-sm">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
