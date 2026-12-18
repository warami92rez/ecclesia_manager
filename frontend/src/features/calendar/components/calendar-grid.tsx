"use client";

import type { DatesSetArg, EventClickArg, EventContentArg, EventInput } from "@fullcalendar/core";
import esLocale from "@fullcalendar/core/locales/es";
import dayGridPlugin from "@fullcalendar/daygrid";
import interactionPlugin from "@fullcalendar/interaction";
import listPlugin from "@fullcalendar/list";
import FullCalendar from "@fullcalendar/react";
import timeGridPlugin from "@fullcalendar/timegrid";
import { useMemo } from "react";

import type { CalendarData, Occurrence } from "@/features/calendar/api/use-calendar";
import { addDays, isoToLocal, localToIso } from "@/lib/datetime";

type Props = {
  data: CalendarData | undefined;
  timeZone: string;
  onRange: (range: { from: string; to: string }) => void;
  onSelectOccurrence: (occurrence: Occurrence) => void;
  onSelectDate: (date: string) => void;
  canWrite: boolean;
};

/**
 * FullCalendar solo dibuja. Se usa `timeZone="UTC"` con horas «de pared» de la iglesia (sin desfase),
 * de modo que lo que se ve es la hora de la iglesia sin importar la zona del navegador.
 * Las ocurrencias llegan ya expandidas del backend; aquí no se calcula ninguna repetición.
 */
export default function CalendarGrid({
  data,
  timeZone,
  onRange,
  onSelectOccurrence,
  onSelectDate,
  canWrite,
}: Props) {
  const byId = useMemo(() => {
    const map = new Map<string, Occurrence>();
    for (const o of data?.occurrences ?? []) map.set(`${o.event_id}|${o.original_start}`, o);
    return map;
  }, [data]);

  const events = useMemo<EventInput[]>(() => {
    if (!data) return [];
    const fromOccurrences = data.occurrences.map((o): EventInput => {
      const start = isoToLocal(o.starts_at, timeZone);
      const end = o.ends_at ? isoToLocal(o.ends_at, timeZone) : null;
      return {
        id: `${o.event_id}|${o.original_start}`,
        title: o.title,
        // «Todo el día»: FullCalendar usa fin exclusivo; la API entrega el último día incluido.
        start: o.all_day ? start.slice(0, 10) : start,
        end: o.all_day ? (end ? addDays(end.slice(0, 10), 1) : undefined) : (end ?? undefined),
        allDay: o.all_day,
        backgroundColor: "var(--secondary)",
        borderColor: o.color ?? "var(--primary)",
        textColor: "var(--secondary-foreground)",
        classNames: o.status === "completed" ? ["fc-event-done"] : [],
        extendedProps: { kind: "occurrence" },
      };
    });
    // Fechas pastorales: solo llegan si la persona tiene permiso (el backend decide); contenido mínimo.
    const fromSpecial = data.special_dates.map((s): EventInput => ({
      id: `special|${s.special_date_id}|${s.date}`,
      title: s.years ? `${s.title} · ${s.years} años` : s.title,
      start: s.date,
      allDay: true,
      backgroundColor: "var(--card)",
      borderColor: "var(--accent)",
      textColor: "var(--foreground)",
      classNames: ["fc-event-special"],
      extendedProps: { kind: "special" },
    }));
    return [...fromOccurrences, ...fromSpecial];
  }, [data, timeZone]);

  const handleDates = (arg: DatesSetArg) => {
    // Con timeZone UTC, `start`/`end` llevan la hora de pared de la iglesia en sus campos UTC.
    const from = localToIso(arg.start.toISOString().slice(0, 16), timeZone);
    const to = localToIso(arg.end.toISOString().slice(0, 16), timeZone);
    if (from && to) onRange({ from, to });
  };

  const handleClick = (arg: EventClickArg) => {
    arg.jsEvent.preventDefault();
    const occurrence = byId.get(arg.event.id);
    if (occurrence) onSelectOccurrence(occurrence);
  };

  /**
   * En la agenda (una tabla) el título es un botón real: se enfoca con Tab y se activa con Enter o Espacio.
   * En las cuadrículas FullCalendar ya hace enfocable cada evento (`eventInteractive`) y se le da rol de botón.
   */
  const renderEvent = (arg: EventContentArg) =>
    arg.view.type.startsWith("list") ? (
      <button type="button" className="text-left underline-offset-2 hover:underline">
        {arg.event.title}
      </button>
    ) : (
      <span className="block truncate">
        {arg.timeText && <span className="mr-1 font-semibold">{arg.timeText}</span>}
        {arg.event.title}
      </span>
    );

  const narrow = typeof window !== "undefined" && window.innerWidth < 640;

  return (
    <div className="ipuc-calendar">
      <FullCalendar
        plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
        locales={[esLocale]}
        locale="es"
        timeZone="UTC"
        initialView={narrow ? "listMonth" : "dayGridMonth"}
        headerToolbar={{
          left: "prev,next today",
          center: "title",
          right: "dayGridMonth,timeGridWeek,listMonth",
        }}
        buttonText={{
          prev: "Anterior",
          next: "Siguiente",
          today: "Hoy",
          month: "Mes",
          week: "Semana",
          list: "Agenda",
        }}
        height="auto"
        firstDay={1}
        events={events}
        eventInteractive
        views={{ listMonth: { eventInteractive: false } }}
        eventContent={renderEvent}
        eventDidMount={(arg) => {
          // El nombre accesible sale del contenido visible (hora + título); solo falta el rol de botón.
          if (!arg.view.type.startsWith("list")) arg.el.setAttribute("role", "button");
        }}
        moreLinkDidMount={(arg) => arg.el.setAttribute("role", "button")}
        // La celda se nombra por su contenido (FullCalendar la etiqueta solo con el número y oculta los eventos).
        dayCellDidMount={(arg) => arg.el.removeAttribute("aria-labelledby")}
        buttonIcons={false}
        dayMaxEventRows={3}
        nowIndicator
        datesSet={handleDates}
        eventClick={handleClick}
        dateClick={canWrite ? (arg) => onSelectDate(arg.dateStr.slice(0, 10)) : undefined}
        eventTimeFormat={{ hour: "numeric", minute: "2-digit", meridiem: "short" }}
      />
    </div>
  );
}
