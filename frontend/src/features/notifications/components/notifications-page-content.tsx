"use client";

import { Bell } from "lucide-react";
import Link from "next/link";

import { DateText } from "@/components/shared/date-text";
import { EmptyState } from "@/components/shared/empty-state";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { problemMessage } from "@/features/auth/problem";
import { useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  hrefFor,
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "@/features/notifications/api/use-notifications";
import { notifyApiError, notifySuccess } from "@/services/notify";
import { cn } from "@/lib/utils";

export function NotificationsPageContent() {
  const timeZone = useTimeZone();
  const list = useNotifications();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();

  if (list.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando sus notificaciones…
      </p>
    );
  }
  if (list.isError) {
    return (
      <div className="max-w-md space-y-3">
        <Alert variant="destructive">{problemMessage(list.error)}</Alert>
        <Button variant="outline" onClick={() => list.refetch()}>
          Reintentar
        </Button>
      </div>
    );
  }
  const { items, unread_count: unread } = list.data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm" aria-live="polite">
          {unread === 0 ? "Está al día." : `${unread} sin leer`}
        </p>
        <Button
          variant="outline"
          disabled={unread === 0 || markAll.isPending}
          onClick={() =>
            markAll.mutate(undefined, {
              onSuccess: (n) =>
                notifySuccess(
                  n === 1 ? "1 aviso marcado como leído." : `${n} avisos marcados como leídos.`,
                ),
              onError: notifyApiError,
            })
          }
        >
          Marcar todas como leídas
        </Button>
      </div>
      <Card>
        <CardContent className="p-0">
          {items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={Bell}
                title="No tiene notificaciones"
                description="Aquí aparecerán los recordatorios de eventos, fechas especiales y tareas."
              />
            </div>
          ) : (
            <ul className="divide-y">
              {items.map((n) => {
                const href = hrefFor(n);
                return (
                  <li
                    key={n.id}
                    className={cn("flex items-start gap-3 p-4", !n.read && "bg-secondary/50")}
                  >
                    <span
                      aria-hidden
                      className={cn(
                        "mt-1.5 size-2 shrink-0 rounded-full",
                        n.read ? "bg-transparent" : "bg-primary",
                      )}
                    />
                    <div className="min-w-0 flex-1 space-y-1">
                      <p className="text-sm font-medium">
                        {!n.read && <span className="sr-only">Sin leer: </span>}
                        {href ? (
                          <Link href={href} className="underline-offset-2 hover:underline">
                            {n.title}
                          </Link>
                        ) : (
                          n.title
                        )}
                      </p>
                      {n.body && <p className="text-muted-foreground text-sm">{n.body}</p>}
                      <DateText
                        value={n.created_at}
                        timeZone={timeZone}
                        withTime
                        className="text-muted-foreground text-xs"
                      />
                    </div>
                    {!n.read && (
                      <Button
                        size="sm"
                        variant="ghost"
                        aria-label={`Marcar como leída: ${n.title}`}
                        disabled={markRead.isPending}
                        onClick={() => markRead.mutate(n.id, { onError: notifyApiError })}
                      >
                        Marcar como leída
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
