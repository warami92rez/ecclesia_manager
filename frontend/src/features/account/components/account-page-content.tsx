"use client";

import { useRouter } from "next/navigation";

import { useMe } from "@/components/layout/session-context";
import { PageHeader } from "@/components/shared/page-header";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  useMySessions,
  useRevokeOtherSessions,
  useRevokeSession,
} from "@/features/account/api/use-account";
import { ChangePasswordForm } from "@/features/account/components/change-password-form";
import { SessionsPanel } from "@/features/account/components/sessions-panel";
import { useSelectOrganization } from "@/features/auth/api/use-auth-actions";
import { problemMessage } from "@/features/auth/problem";
import { roleLabel } from "@/features/auth/roles";
import { notifyApiError, notifySuccess } from "@/services/notify";

export function AccountPageContent() {
  const me = useMe();
  const router = useRouter();
  const sessions = useMySessions();
  const revoke = useRevokeSession();
  const revokeOthers = useRevokeOtherSessions();
  const select = useSelectOrganization();
  const timeZone = "America/Bogota";
  const otherChurches = me.memberships.filter((m) => m.organization.id !== me.organization?.id);

  return (
    <>
      <PageHeader
        title="Mi cuenta"
        description={`${me.user.full_name} · ${me.user.email} · ${roleLabel(me.role)}`}
      />

      <Card>
        <CardHeader>
          <CardTitle>Cambiar contraseña</CardTitle>
          <CardDescription>Use una contraseña larga que no use en otros sitios.</CardDescription>
        </CardHeader>
        <CardContent>
          <ChangePasswordForm />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Sesiones abiertas</CardTitle>
          <CardDescription>Dispositivos donde su cuenta tiene la sesión iniciada.</CardDescription>
        </CardHeader>
        <CardContent>
          {sessions.isPending && (
            <p role="status" className="text-muted-foreground text-sm">
              Cargando sesiones…
            </p>
          )}
          {sessions.isError && (
            <div className="space-y-3">
              <Alert variant="destructive">{problemMessage(sessions.error)}</Alert>
              <Button variant="outline" onClick={() => void sessions.refetch()}>
                Reintentar
              </Button>
            </div>
          )}
          {sessions.data && (
            <SessionsPanel
              sessions={sessions.data}
              timeZone={timeZone}
              busy={revoke.isPending || revokeOthers.isPending}
              onRevoke={(id) =>
                revoke.mutate(id, {
                  onSuccess: () => notifySuccess("Sesión cerrada."),
                  onError: notifyApiError,
                })
              }
              onRevokeOthers={() =>
                revokeOthers.mutate(undefined, {
                  onSuccess: (n) =>
                    notifySuccess(n === 1 ? "Se cerró 1 sesión." : `Se cerraron ${n} sesiones.`),
                  onError: notifyApiError,
                })
              }
            />
          )}
        </CardContent>
      </Card>

      {otherChurches.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Cambiar de iglesia</CardTitle>
            <CardDescription>Su cuenta pertenece a más de una iglesia.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {otherChurches.map((m) => (
                <li key={m.membership_id}>
                  <Button
                    variant="outline"
                    disabled={select.isPending}
                    onClick={() =>
                      select.mutate(m.membership_id, {
                        onSuccess: () => router.replace("/"),
                        onError: notifyApiError,
                      })
                    }
                  >
                    {m.organization.name} · {roleLabel(m.role)}
                  </Button>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </>
  );
}
