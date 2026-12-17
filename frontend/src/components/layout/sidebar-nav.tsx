"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { visibleNavItems } from "@/components/layout/nav-items";
import { cn } from "@/lib/utils";

type Props = {
  permissions: readonly string[];
  /** Se invoca al navegar (para cerrar el cajón en móvil). */
  onNavigate?: () => void;
};

export function SidebarNav({ permissions, onNavigate }: Props) {
  const pathname = usePathname();
  const items = visibleNavItems(permissions);
  return (
    <nav aria-label="Principal">
      <ul className="space-y-1">
        {items.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "text-primary-foreground/85 flex items-center gap-3 rounded-md border-l-2 border-transparent px-3 py-2.5 text-sm font-medium transition-colors",
                  "hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-none",
                  active && "border-accent bg-white/10 text-white",
                )}
              >
                <item.icon className="size-4 shrink-0" aria-hidden />
                <span className="flex-1">{item.label}</span>
                {item.soon && (
                  <span className="rounded-full bg-white/15 px-2 py-0.5 text-[11px] font-semibold">
                    Pronto
                  </span>
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
