"use client";

import { LogOut } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Me } from "@/features/auth/api/use-session";

export const ROLE_LABELS: Record<string, string> = {
  church_admin: "Administración de la iglesia",
  secretary: "Secretaría",
  pastor: "Pastor",
  treasurer: "Tesorería",
  deacon: "Diácono",
  viewer: "Consulta",
};

type Props = {
  me: Me;
  onSelectOrganization: (membershipId: string) => void;
  onLogout: () => void;
  busy?: boolean;
  error?: string | null;
};

/** Resumen de la sesión (Fase 2). El panel y la navegación llegan en la Fase 3. */
export function SessionView({ me, onSelectOrganization, onLogout, busy = false, error }: Props) {
  const needsChoice = me.organization === null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{me.organization ? me.organization.name : "Elija una iglesia"}</CardTitle>
        <CardDescription>
          {me.user.full_name} · {me.user.email}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <Alert variant="destructive">{error}</Alert>}

        {me.role && (
          <p className="text-sm">
            Rol: <Badge>{ROLE_LABELS[me.role] ?? me.role}</Badge>
          </p>
        )}

        {needsChoice && (
          <div className="space-y-2">
            <p className="text-muted-foreground text-sm">
              Su cuenta pertenece a varias iglesias. Elija con cuál desea trabajar:
            </p>
            <ul className="space-y-2">
              {me.memberships.map((m) => (
                <li key={m.membership_id}>
                  <Button
                    variant="outline"
                    className="w-full justify-between"
                    disabled={busy}
                    onClick={() => onSelectOrganization(m.membership_id)}
                  >
                    <span>{m.organization.name}</span>
                    <span className="text-muted-foreground text-xs">
                      {ROLE_LABELS[m.role] ?? m.role}
                    </span>
                  </Button>
                </li>
              ))}
            </ul>
            {me.memberships.length === 0 && (
              <Alert>
                Su cuenta no pertenece a ninguna iglesia activa. Contacte a su administrador.
              </Alert>
            )}
          </div>
        )}

        <Button variant="outline" onClick={onLogout} disabled={busy}>
          <LogOut className="size-4" aria-hidden /> Cerrar sesión
        </Button>
      </CardContent>
    </Card>
  );
}
