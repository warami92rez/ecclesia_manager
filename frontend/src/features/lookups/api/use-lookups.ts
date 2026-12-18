"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Category = components["schemas"]["CategoryOut"];
export type Member = components["schemas"]["MemberOut"];
export type OrganizationSettings = components["schemas"]["OrganizationSettingsOut"];

/** La zona horaria de Colombia mientras los ajustes de la iglesia cargan (único valor de la iglesia actual). */
export const DEFAULT_TIME_ZONE = "America/Bogota";

export function useCategories(scope: "event" | "task" | "bill", enabled = true) {
  return useQuery({
    queryKey: ["lookups", "categories", scope],
    enabled,
    staleTime: 5 * 60_000,
    queryFn: async (): Promise<Category[]> => {
      const { data, error } = await api.GET("/api/v1/categories", { params: { query: { scope } } });
      if (!data) throw error ?? new Error("categories");
      return data;
    },
  });
}

export function useMembers(enabled = true) {
  return useQuery({
    queryKey: ["lookups", "members"],
    enabled,
    staleTime: 5 * 60_000,
    queryFn: async (): Promise<Member[]> => {
      const { data, error } = await api.GET("/api/v1/members");
      if (!data) throw error ?? new Error("members");
      return data;
    },
  });
}

export function useOrganizationSettings() {
  return useQuery({
    queryKey: ["lookups", "organization-settings"],
    staleTime: 10 * 60_000,
    queryFn: async (): Promise<OrganizationSettings> => {
      const { data, error } = await api.GET("/api/v1/organization/settings");
      if (!data) throw error ?? new Error("settings");
      return data;
    },
  });
}

/** Zona horaria de la iglesia activa. */
export function useTimeZone(): string {
  return useOrganizationSettings().data?.timezone ?? DEFAULT_TIME_ZONE;
}
