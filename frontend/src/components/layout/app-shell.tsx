"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Brand } from "@/components/layout/brand";
import { Header } from "@/components/layout/header";
import { MeProvider } from "@/components/layout/session-context";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useLogout, useSelectOrganization } from "@/features/auth/api/use-auth-actions";
import { useSession } from "@/features/auth/api/use-session";
import { OrganizationPicker } from "@/features/auth/components/organization-picker";
import { problemMessage } from "@/features/auth/problem";

function Centered({ children }: { children: ReactNode }) {
  return <div className="flex min-h-screen items-center justify-center p-6">{children}</div>;
}

/**
 * Marco de la aplicación autenticada: barra lateral, encabezado y contenido.
 * La redirección a /login es solo comodidad; la autorización real la hace siempre el backend.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const session = useSession();
  const logout = useLogout();
  const select = useSelectOrganization();

  useEffect(() => {
    if (session.status === "anonymous") router.replace("/login");
  }, [session.status, router]);

  const signOut = () => logout.mutate(undefined, { onSettled: () => router.replace("/login") });

  if (session.status === "loading" || session.status === "anonymous") {
    return (
      <Centered>
        <p role="status" className="text-muted-foreground text-sm">
          Verificando su sesión…
        </p>
      </Centered>
    );
  }
  if (session.status === "error") {
    return (
      <Centered>
        <div className="max-w-sm space-y-3">
          <Alert variant="destructive">No se pudo verificar su sesión. Intente de nuevo.</Alert>
          <Button onClick={() => window.location.reload()}>Recargar</Button>
        </div>
      </Centered>
    );
  }

  const { me } = session;
  if (me.organization === null) {
    return (
      <Centered>
        <OrganizationPicker
          me={me}
          busy={logout.isPending || select.isPending}
          error={select.isError ? problemMessage(select.error) : null}
          onSelect={(id) => select.mutate(id)}
          onLogout={signOut}
        />
      </Centered>
    );
  }

  const organizationName = me.organization.name;
  return (
    <MeProvider value={me}>
      <a
        href="#contenido"
        className="bg-primary text-primary-foreground sr-only z-50 rounded-md px-4 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Saltar al contenido
      </a>
      <div className="min-h-screen lg:grid lg:grid-cols-[16rem_1fr]">
        <aside className="bg-primary sticky top-0 hidden h-screen flex-col gap-6 overflow-y-auto p-4 lg:flex">
          <div className="pt-2">
            <Brand name={organizationName} />
          </div>
          <SidebarNav permissions={me.permissions} />
        </aside>
        <div className="flex min-w-0 flex-col">
          <Header
            me={me}
            organizationName={organizationName}
            onLogout={signOut}
            loggingOut={logout.isPending}
          />
          <main
            id="contenido"
            tabIndex={-1}
            className="mx-auto w-full max-w-6xl flex-1 space-y-6 p-4 outline-none sm:p-6 lg:p-8"
          >
            {children}
          </main>
        </div>
      </div>
    </MeProvider>
  );
}
