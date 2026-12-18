"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type NotificationItem = components["schemas"]["NotificationOut"];
export type NotificationList = components["schemas"]["NotificationList"];

const KEY = ["notifications"] as const;

export function useNotifications(unreadOnly = false) {
  return useQuery({
    queryKey: [...KEY, { unreadOnly }],
    // Sin push ni correo (D-19): la bandeja se actualiza al abrirla y cada minuto.
    refetchInterval: 60_000,
    queryFn: async (): Promise<NotificationList> => {
      const { data, error } = await api.GET("/api/v1/notifications", {
        params: { query: { unread_only: unreadOnly } },
      });
      if (!data) throw error ?? new Error("notifications");
      return data;
    },
  });
}

export function useMarkRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string): Promise<void> => {
      const { response, error } = await api.POST("/api/v1/notifications/{notification_id}/read", {
        params: { path: { notification_id: id } },
      });
      if (!response.ok) throw error ?? new Error("network");
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

export function useMarkAllRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<number> => {
      const { data, error } = await api.POST("/api/v1/notifications/read-all");
      if (!data) throw error ?? new Error("network");
      return data.marked;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  });
}

/** Pantalla a la que lleva un aviso según el registro al que se refiere. */
export function hrefFor(item: Pick<NotificationItem, "entity_type">): string | null {
  switch (item.entity_type) {
    case "event":
      return "/calendario";
    case "task":
      return "/tareas";
    case "special_date":
      return "/familia-pastoral";
    case "obligation":
      return "/finanzas";
    case "bill":
      return "/secretaria";
    default:
      return null;
  }
}
