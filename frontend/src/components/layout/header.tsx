"use client";

import { Bell, LogOut, UserRound } from "lucide-react";
import Link from "next/link";

import { MobileNav } from "@/components/layout/mobile-nav";
import { Button } from "@/components/ui/button";
import type { Me } from "@/features/auth/api/use-session";
import { roleLabel } from "@/features/auth/roles";

type Props = {
  me: Me;
  organizationName: string;
  onLogout: () => void;
  loggingOut?: boolean;
};

export function Header({ me, organizationName, onLogout, loggingOut = false }: Props) {
  return (
    <header className="bg-card sticky top-0 z-30 flex h-14 items-center gap-2 border-b px-3 sm:px-6">
      <MobileNav organizationName={organizationName} permissions={me.permissions} />
      <p className="text-primary min-w-0 flex-1 truncate text-sm font-semibold lg:hidden">
        {organizationName}
      </p>
      <div className="hidden flex-1 lg:block" />

      {/* Sin contador: la bandeja de notificaciones aún no existe y no se muestran cifras inventadas. */}
      <Button asChild variant="ghost" size="icon">
        <Link href="/notificaciones" aria-label="Notificaciones">
          <Bell className="size-5" aria-hidden />
        </Link>
      </Button>

      <Link
        href="/cuenta"
        className="hover:bg-muted focus-visible:ring-ring flex items-center gap-2 rounded-md px-2 py-1.5 text-left focus-visible:ring-2 focus-visible:outline-none"
      >
        <UserRound className="text-muted-foreground size-5" aria-hidden />
        <span className="hidden leading-tight sm:block">
          <span className="block text-sm font-medium">{me.user.full_name}</span>
          <span className="text-muted-foreground block text-xs">{roleLabel(me.role)}</span>
        </span>
        <span className="sr-only sm:hidden">Mi cuenta: {me.user.full_name}</span>
      </Link>

      <Button
        variant="ghost"
        size="icon"
        onClick={onLogout}
        disabled={loggingOut}
        aria-label="Cerrar sesión"
      >
        <LogOut className="size-5" aria-hidden />
      </Button>
    </header>
  );
}
