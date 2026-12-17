"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/services/api-client";

export function useSystemStatus() {
  return useQuery({
    queryKey: ["system", "status"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/system/status");
      if (error || !data) throw new Error("No se pudo consultar el estado del sistema");
      return data;
    },
    refetchInterval: 30_000,
  });
}
