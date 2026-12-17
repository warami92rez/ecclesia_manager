"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Alert } from "@/components/ui/alert";
import { useLogout, useSelectOrganization } from "@/features/auth/api/use-auth-actions";
import { useSession } from "@/features/auth/api/use-session";
import { SessionView } from "@/features/auth/components/session-view";
import { problemMessage } from "@/features/auth/problem";

/** Muestra la sesión o redirige a /login si no hay sesión (la protección real es la del backend). */
export function SessionCard() {
  const router = useRouter();
  const session = useSession();
  const logout = useLogout();
  const select = useSelectOrganization();

  useEffect(() => {
    if (session.status === "anonymous") router.replace("/login");
  }, [session.status, router]);

  if (session.status === "loading" || session.status === "anonymous") {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Verificando su sesión…
      </p>
    );
  }
  if (session.status === "error") {
    return <Alert variant="destructive">No se pudo verificar su sesión. Recargue la página.</Alert>;
  }
  return (
    <SessionView
      me={session.me}
      busy={logout.isPending || select.isPending}
      error={select.isError ? problemMessage(select.error) : null}
      onSelectOrganization={(id) => select.mutate(id)}
      onLogout={() => logout.mutate(undefined, { onSettled: () => router.replace("/login") })}
    />
  );
}
