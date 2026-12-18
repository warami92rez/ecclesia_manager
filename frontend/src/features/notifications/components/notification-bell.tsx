"use client";

import { Bell } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { useNotifications } from "@/features/notifications/api/use-notifications";

/** Campana del encabezado con el número de avisos sin leer (solo si el servidor lo informó). */
export function NotificationBell() {
  const { data } = useNotifications(true);
  const unread = data?.unread_count ?? 0;
  const label = unread > 0 ? `Notificaciones: ${unread} sin leer` : "Notificaciones";
  return (
    <Button asChild variant="ghost" size="icon" className="relative">
      <Link href="/notificaciones" aria-label={label}>
        <Bell className="size-5" aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="bg-destructive absolute top-1 right-1 flex min-w-4 items-center justify-center rounded-full px-1 text-[10px] leading-4 font-semibold text-white"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </Link>
    </Button>
  );
}
