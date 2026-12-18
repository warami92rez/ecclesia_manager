"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type CalendarData = components["schemas"]["CalendarOut"];
export type Occurrence = components["schemas"]["OccurrenceOut"];
export type SpecialDateOccurrence = components["schemas"]["SpecialDateOccurrenceOut"];
export type EventDetail = components["schemas"]["EventOut"];
export type EventBody = components["schemas"]["EventBody"];

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export type CalendarRange = { from: string; to: string; categoryId: string | null };

export function useCalendar(range: CalendarRange | null) {
  return useQuery({
    queryKey: ["calendar", "occurrences", range],
    enabled: range !== null,
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<CalendarData> => {
      if (!range) throw new Error("range");
      const { data, error } = await api.GET("/api/v1/calendar/occurrences", {
        params: {
          query: {
            from: range.from,
            to: range.to,
            ...(range.categoryId ? { category_id: range.categoryId } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useEvent(eventId: string | null) {
  return useQuery({
    queryKey: ["calendar", "event", eventId],
    enabled: eventId !== null,
    queryFn: async (): Promise<EventDetail> => {
      const { data, error } = await api.GET("/api/v1/events/{event_id}", {
        params: { path: { event_id: eventId! } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

/** Lo que cambia al modificar el calendario: sus vistas, el panel de inicio y las notificaciones. */
function useInvalidateCalendar() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useCreateEvent() {
  const invalidate = useInvalidateCalendar();
  return useMutation({
    mutationFn: async (body: EventBody): Promise<EventDetail> => {
      const { data, error } = await api.POST("/api/v1/events", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateEvent(eventId: string) {
  const invalidate = useInvalidateCalendar();
  return useMutation({
    mutationFn: async (body: EventBody): Promise<EventDetail> => {
      const { data, error } = await api.PUT("/api/v1/events/{event_id}", {
        params: { path: { event_id: eventId } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

type EventAction = "cancel" | "complete" | "reopen";

export function useEventAction() {
  const invalidate = useInvalidateCalendar();
  return useMutation({
    mutationFn: async ({
      eventId,
      action,
    }: {
      eventId: string;
      action: EventAction;
    }): Promise<EventDetail> => {
      const path = { event_id: eventId };
      const { data, error } =
        action === "cancel"
          ? await api.POST("/api/v1/events/{event_id}/cancel", { params: { path } })
          : action === "complete"
            ? await api.POST("/api/v1/events/{event_id}/complete", { params: { path } })
            : await api.POST("/api/v1/events/{event_id}/reopen", { params: { path } });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useCancelOccurrence() {
  const invalidate = useInvalidateCalendar();
  return useMutation({
    mutationFn: async ({
      eventId,
      originalStart,
    }: {
      eventId: string;
      originalStart: string;
    }): Promise<EventDetail> => {
      const { data, error } = await api.POST("/api/v1/events/{event_id}/occurrences/cancel", {
        params: { path: { event_id: eventId } },
        body: { original_start: originalStart },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
