"use client";

import { useState } from "react";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { DateText } from "@/components/shared/date-text";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { SessionInfo } from "@/features/account/api/use-account";

/** Reduce un User-Agent a «Navegador en Sistema» sin mostrar la cadena completa. */
export function describeUserAgent(ua: string | null | undefined): string {
  if (!ua) return "Dispositivo desconocido";
  const browser = /Edg\//.test(ua)
    ? "Edge"
    : /OPR\//.test(ua)
      ? "Opera"
      : /Firefox\//.test(ua)
        ? "Firefox"
        : /Chrome\//.test(ua)
          ? "Chrome"
          : /Safari\//.test(ua)
            ? "Safari"
            : "Navegador";
  const system = /Android/.test(ua)
    ? "Android"
    : /iPhone|iPad/.test(ua)
      ? "iOS"
      : /Windows/.test(ua)
        ? "Windows"
        : /Mac OS X/.test(ua)
          ? "macOS"
          : /Linux/.test(ua)
            ? "Linux"
            : "sistema desconocido";
  return `${browser} en ${system}`;
}

type Props = {
  sessions: SessionInfo[];
  timeZone: string;
  busy?: boolean;
  onRevoke: (id: string) => void;
  onRevokeOthers: () => void;
};

export function SessionsPanel({
  sessions,
  timeZone,
  busy = false,
  onRevoke,
  onRevokeOthers,
}: Props) {
  const [toRevoke, setToRevoke] = useState<SessionInfo | null>(null);
  const [confirmOthers, setConfirmOthers] = useState(false);
  const others = sessions.filter((s) => !s.current);

  const columns: Column<SessionInfo>[] = [
    {
      id: "device",
      header: "Dispositivo",
      cell: (s) => (
        <span className="flex items-center gap-2">
          {describeUserAgent(s.user_agent)}
          {s.current && <StatusBadge tone="success">Esta sesión</StatusBadge>}
        </span>
      ),
    },
    {
      id: "started",
      header: "Inicio",
      cell: (s) => (
        <DateText value={s.created_at} timeZone={timeZone} withTime className="whitespace-nowrap" />
      ),
    },
    {
      id: "seen",
      header: "Última actividad",
      cell: (s) => (
        <DateText
          value={s.last_seen_at}
          timeZone={timeZone}
          withTime
          className="whitespace-nowrap"
        />
      ),
    },
    {
      id: "actions",
      header: "Acciones",
      srOnlyHeader: true,
      cell: (s) =>
        s.current ? null : (
          <Button size="sm" variant="outline" disabled={busy} onClick={() => setToRevoke(s)}>
            Cerrar sesión <span className="sr-only">de {describeUserAgent(s.user_agent)}</span>
          </Button>
        ),
    },
  ];

  return (
    <div className="space-y-4">
      <DataTable
        caption="Sesiones activas de su cuenta"
        columns={columns}
        rows={sessions}
        getRowId={(s) => s.id}
        emptyTitle="No hay sesiones activas"
      />
      {others.length === 0 ? (
        <Alert>No tiene otras sesiones abiertas.</Alert>
      ) : (
        <Button variant="outline" disabled={busy} onClick={() => setConfirmOthers(true)}>
          Cerrar las otras sesiones ({others.length})
        </Button>
      )}

      <ConfirmDialog
        open={toRevoke !== null}
        onOpenChange={(open) => !open && setToRevoke(null)}
        title="¿Cerrar esta sesión?"
        description={`Se cerrará la sesión de ${describeUserAgent(toRevoke?.user_agent)}. Esa persona tendrá que iniciar sesión de nuevo.`}
        confirmLabel="Cerrar sesión"
        destructive
        busy={busy}
        onConfirm={() => {
          if (toRevoke) onRevoke(toRevoke.id);
          setToRevoke(null);
        }}
      />
      <ConfirmDialog
        open={confirmOthers}
        onOpenChange={setConfirmOthers}
        title="¿Cerrar las otras sesiones?"
        description="Se cerrarán todas sus sesiones salvo esta. Tendrá que iniciar sesión de nuevo en los demás dispositivos."
        confirmLabel="Cerrar las otras"
        destructive
        busy={busy}
        onConfirm={() => {
          onRevokeOthers();
          setConfirmOthers(false);
        }}
      />
    </div>
  );
}
