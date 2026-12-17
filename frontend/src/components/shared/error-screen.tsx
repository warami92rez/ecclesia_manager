import type { ReactNode } from "react";

type Props = {
  code?: string;
  title: string;
  description: string;
  actions?: ReactNode;
};

/** Pantalla completa de error (404, 500). Nunca muestra mensajes técnicos ni rastros de pila. */
export function ErrorScreen({ code, title, description, actions }: Props) {
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="max-w-md space-y-4 text-center">
        <div className="bg-accent mx-auto h-1 w-12 rounded-full" aria-hidden />
        {code && <p className="text-muted-foreground text-sm font-semibold">{code}</p>}
        <h1 className="text-primary text-2xl font-bold tracking-tight">{title}</h1>
        <p className="text-muted-foreground text-sm">{description}</p>
        {actions && <div className="flex justify-center gap-2">{actions}</div>}
      </div>
    </main>
  );
}
