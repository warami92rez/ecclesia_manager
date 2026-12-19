import {
  Activity,
  CalendarDays,
  FolderKanban,
  Heart,
  ListChecks,
  Receipt,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import type { DashboardWidget } from "@/features/dashboard/api/use-dashboard-summary";

type Meta = {
  title: string;
  icon: LucideIcon;
  /** Módulo al que lleva el widget; `null` si aún no hay pantalla destino. */
  href: string | null;
  /** Texto cuando el módulo existe pero no hay registros. */
  empty: string;
  /** Texto cuando el módulo todavía no está disponible. */
  unavailable: string;
};

export const WIDGET_META: Record<DashboardWidget["key"], Meta> = {
  upcoming_events: {
    title: "Próximos eventos",
    icon: CalendarDays,
    href: "/calendario",
    empty: "Aún no hay eventos próximos.",
    unavailable: "Se mostrará aquí cuando el calendario esté disponible.",
  },
  special_dates: {
    title: "Fechas especiales",
    icon: Heart,
    href: "/familia-pastoral",
    empty: "No hay fechas especiales próximas.",
    unavailable: "Se mostrará aquí cuando el módulo de familia pastoral esté disponible.",
  },
  tasks: {
    title: "Tareas pendientes y vencidas",
    icon: ListChecks,
    href: "/tareas",
    empty: "No hay tareas pendientes.",
    unavailable: "Se mostrará aquí cuando el módulo de tareas esté disponible.",
  },
  projects: {
    title: "Proyectos activos",
    icon: FolderKanban,
    href: "/proyectos",
    empty: "Aún no hay proyectos activos.",
    unavailable: "Se mostrará aquí cuando el módulo de proyectos esté disponible.",
  },
  due_commitments: {
    title: "Compromisos por vencer",
    icon: Wallet,
    href: "/finanzas",
    empty: "No hay compromisos por vencer.",
    unavailable: "Se mostrará aquí cuando el módulo de finanzas esté disponible.",
  },
  pending_utilities: {
    title: "Servicios y facturas pendientes",
    icon: Receipt,
    href: "/secretaria",
    empty: "No hay servicios ni facturas pendientes.",
    unavailable: "Se mostrará aquí cuando el módulo de secretaría esté disponible.",
  },
  recent_activity: {
    title: "Actividad reciente",
    icon: Activity,
    href: null,
    empty: "Aún no hay actividad registrada.",
    unavailable: "La actividad reciente la ve la administración de la iglesia.",
  },
};
