"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type DashboardSummary = components["schemas"]["DashboardSummary"];
export type DashboardWidget = components["schemas"]["DashboardWidget"];

export function useDashboardSummary() {
  return useQuery({
    queryKey: ["dashboard", "summary"],
    queryFn: async (): Promise<DashboardSummary> => {
      const { data, error } = await api.GET("/api/v1/dashboard/summary");
      if (!data) throw error ?? new Error("No se pudo cargar el resumen");
      return data;
    },
    staleTime: 60_000,
  });
}
