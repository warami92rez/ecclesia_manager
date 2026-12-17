"use client";

import { LogOut } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Me } from "@/features/auth/api/use-session";
import { roleLabel } from "@/features/auth/roles";

type Props = {
  me: Me;
  onSelect: (membershipId: string) => void;
  onLogout: () => void;
  busy?: boolean;
  error?: string | null;
};

/** Se muestra cuando la cuenta pertenece a varias iglesias y todavía no eligió una. */
export function OrganizationPicker({ me, onSelect, onLogout, busy = false, error }: Props) {
  return (
    <Card className="w-full max-w-md">
      <CardHeader>
        <CardTitle>Elija una iglesia</CardTitle>
        <CardDescription>
          {me.user.full_name} · {me.user.email}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <Alert variant="destructive">{error}</Alert>}
        {me.memberships.length === 0 ? (
          <Alert>
            Su cuenta no pertenece a ninguna iglesia activa. Contacte a su administrador.
          </Alert>
        ) : (
          <>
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
                    onClick={() => onSelect(m.membership_id)}
                  >
                    <span>{m.organization.name}</span>
                    <span className="text-muted-foreground text-xs">{roleLabel(m.role)}</span>
                  </Button>
                </li>
              ))}
            </ul>
          </>
        )}
        <Button variant="outline" onClick={onLogout} disabled={busy}>
          <LogOut className="size-4" aria-hidden /> Cerrar sesión
        </Button>
      </CardContent>
    </Card>
  );
}
