"use client";

import { Toaster as Sonner } from "sonner";

/** Avisos efímeros (errores de la API, confirmaciones). Sonner los publica en una región `aria-live`. */
export function Toaster() {
  return (
    <Sonner
      position="top-center"
      richColors={false}
      closeButton
      toastOptions={{
        classNames: {
          toast: "!bg-card !text-card-foreground !border-border !shadow-lg",
          error: "!border-destructive/50",
          success: "!border-success/50",
        },
      }}
    />
  );
}
