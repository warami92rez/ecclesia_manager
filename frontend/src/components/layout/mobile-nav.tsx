"use client";

import { Menu } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Brand } from "@/components/layout/brand";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

type Props = {
  organizationName: string;
  permissions: readonly string[];
};

/** Menú de navegación como cajón lateral (< 1024 px). Es un diálogo modal: atrapa el foco y se cierra con Esc. */
export function MobileNav({ organizationName, permissions }: Props) {
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Abrir menú">
          <Menu className="size-5" aria-hidden />
        </Button>
      </DialogTrigger>
      <DialogContent
        placement="left"
        closeLabel="Cerrar menú"
        className="bg-primary text-primary-foreground flex flex-col gap-4 overflow-y-auto p-4 [&>button]:text-white/80"
      >
        <DialogTitle className="sr-only">Menú de navegación</DialogTitle>
        <DialogDescription className="sr-only">Secciones de la aplicación</DialogDescription>
        <div className="pt-2">
          <Brand name={organizationName} />
        </div>
        <SidebarNav permissions={permissions} onNavigate={close} />
        <Link
          href="/cuenta"
          onClick={close}
          className="text-primary-foreground/85 mt-auto rounded-md px-3 py-2.5 text-sm font-medium hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-none"
        >
          Mi cuenta
        </Link>
      </DialogContent>
    </Dialog>
  );
}
