import {
  BookOpen,
  CalendarDays,
  FileText,
  FolderKanban,
  Heart,
  House,
  ListChecks,
  Settings,
  Wallet,
  Building2,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Se muestra si el usuario tiene AL MENOS UNO de estos permisos (solo adapta la interfaz; el backend decide). */
  anyOf: readonly string[];
  /** Módulo aún sin construir: se muestra con la etiqueta «Pronto» y una página informativa. */
  soon: boolean;
  /** Descripción de la página del módulo. */
  summary: string;
};

/** Los 10 ítems de la barra lateral (prompt maestro; docs/01-analisis-producto.md §1.8). */
export const NAV_ITEMS: readonly NavItem[] = [
  {
    href: "/",
    label: "Inicio",
    icon: House,
    anyOf: ["dashboard:read"],
    soon: false,
    summary: "Resumen de la iglesia.",
  },
  {
    href: "/calendario",
    label: "Calendario",
    icon: CalendarDays,
    anyOf: ["events:read"],
    soon: false,
    summary: "Eventos de la iglesia, únicos y recurrentes, con recordatorios.",
  },
  {
    href: "/familia-pastoral",
    label: "Familia pastoral",
    icon: Heart,
    anyOf: ["pastoral:read"],
    soon: false,
    summary:
      "Fechas especiales de la familia pastoral: cumpleaños, aniversarios y reconocimientos.",
  },
  {
    href: "/tareas",
    label: "Tareas",
    icon: ListChecks,
    anyOf: ["tasks:read", "tasks:read_own"],
    soon: false,
    summary: "Tareas con responsable, prioridad y estado, en lista y tablero.",
  },
  {
    href: "/proyectos",
    label: "Proyectos",
    icon: FolderKanban,
    anyOf: ["projects:read"],
    soon: false,
    summary: "Proyectos de la iglesia con sus actualizaciones y compromisos.",
  },
  {
    href: "/finanzas",
    label: "Finanzas",
    icon: Wallet,
    anyOf: ["finance:read"],
    soon: false,
    summary: "Compromisos económicos, pagos y saldos (informativo, no es contabilidad).",
  },
  {
    href: "/secretaria",
    label: "Secretaría",
    icon: Building2,
    anyOf: ["secretaria:read"],
    soon: false,
    summary: "Arriendo, servicios públicos y facturas con sus vencimientos.",
  },
  {
    href: "/reuniones",
    label: "Reuniones y actas",
    icon: BookOpen,
    anyOf: ["meetings:read"],
    soon: false,
    summary: "Actas de reunión y acuerdos con responsable y fecha.",
  },
  {
    href: "/documentos",
    label: "Documentos",
    icon: FileText,
    anyOf: ["documents:read"],
    soon: true,
    summary: "Biblioteca de documentos y comprobantes vinculados.",
  },
  {
    href: "/configuracion",
    label: "Configuración",
    icon: Settings,
    anyOf: [],
    soon: false,
    summary:
      "Mis avisos y, para la administración, los datos de la iglesia, las personas y las categorías.",
  },
];

/** Ítems visibles con los permisos dados. `anyOf` vacío = visible para cualquier persona con sesión. */
export function visibleNavItems(permissions: readonly string[]): NavItem[] {
  const granted = new Set(permissions);
  return NAV_ITEMS.filter((i) => i.anyOf.length === 0 || i.anyOf.some((p) => granted.has(p)));
}

export function navItemFor(pathname: string): NavItem | undefined {
  return NAV_ITEMS.find((i) =>
    i.href === "/" ? pathname === "/" : pathname === i.href || pathname.startsWith(`${i.href}/`),
  );
}
