import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

type Props = {
  title: string;
  description?: ReactNode;
  /** Botones de acción de la página (a la derecha en pantallas anchas). */
  actions?: ReactNode;
  className?: string;
};

/** Encabezado de página: el único `h1` de cada pantalla. */
export function PageHeader({ title, description, actions, className }: Props) {
  return (
    <header
      className={cn("flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between", className)}
    >
      <div className="space-y-1">
        <div className="bg-accent h-1 w-10 rounded-full" aria-hidden />
        <h1 className="text-primary text-2xl font-bold tracking-tight">{title}</h1>
        {description && <p className="text-muted-foreground max-w-prose text-sm">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
