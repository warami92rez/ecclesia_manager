"use client";

import { useId, type ReactNode } from "react";

import { Label } from "@/components/ui/label";

type ControlProps = {
  id: string;
  "aria-invalid"?: true;
  "aria-describedby"?: string;
};

type Props = {
  label: string;
  error?: string;
  hint?: string;
  /** Recibe `id` y los atributos ARIA que enlazan la etiqueta, la ayuda y el error con el control. */
  children: (control: ControlProps) => ReactNode;
};

/** Etiqueta + control + ayuda + error, accesibles: el error se anuncia y queda asociado al campo. */
export function FormField({ label, error, hint, children }: Props) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ");
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      {children({
        id,
        ...(error ? { "aria-invalid": true as const } : {}),
        ...(describedBy ? { "aria-describedby": describedBy } : {}),
      })}
      {hint && (
        <p id={hintId} className="text-muted-foreground text-sm">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} role="alert" className="text-destructive text-sm">
          {error}
        </p>
      )}
    </div>
  );
}
