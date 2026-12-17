"use client";

import { ShieldAlert } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { useMe } from "@/components/layout/session-context";
import { Button } from "@/components/ui/button";

export function ForbiddenView() {
  return (
    <EmptyState
      icon={ShieldAlert}
      title="No tiene acceso a esta sección"
      description="Su rol no incluye este módulo. Si cree que es un error, hable con la persona administradora de su iglesia."
      action={
        <Button asChild variant="outline">
          <Link href="/">Volver al inicio</Link>
        </Button>
      }
    />
  );
}

/** Muestra el contenido solo con alguno de los permisos (solo interfaz; el backend vuelve a comprobarlo). */
export function PermissionGate({
  anyOf,
  children,
}: {
  anyOf: readonly string[];
  children: ReactNode;
}) {
  const me = useMe();
  const allowed = anyOf.length === 0 || anyOf.some((p) => me.permissions.includes(p));
  return allowed ? <>{children}</> : <ForbiddenView />;
}
