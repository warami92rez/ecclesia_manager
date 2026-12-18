"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Person = components["schemas"]["PersonOut"];
export type PersonBody = components["schemas"]["PersonBody"];
export type SpecialDate = components["schemas"]["SpecialDateOut"];
export type SpecialDateBody = components["schemas"]["SpecialDateBody"];

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function usePeople(includeArchived: boolean) {
  return useQuery({
    queryKey: ["pastoral", "people", includeArchived],
    queryFn: async (): Promise<Person[]> => {
      const { data, error } = await api.GET("/api/v1/pastoral/people", {
        params: { query: { include_archived: includeArchived } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useSpecialDates(includeArchived: boolean) {
  return useQuery({
    queryKey: ["pastoral", "special-dates", includeArchived],
    queryFn: async (): Promise<SpecialDate[]> => {
      const { data, error } = await api.GET("/api/v1/pastoral/special-dates", {
        params: { query: { include_archived: includeArchived } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

/** Cambiar fechas pastorales afecta al calendario, al panel de inicio y a los avisos. */
function useInvalidatePastoral() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["pastoral"] }),
      queryClient.invalidateQueries({ queryKey: ["calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useSavePerson(personId?: string) {
  const invalidate = useInvalidatePastoral();
  return useMutation({
    mutationFn: async (body: PersonBody): Promise<Person> => {
      const { data, error } = personId
        ? await api.PUT("/api/v1/pastoral/people/{person_id}", {
            params: { path: { person_id: personId } },
            body,
          })
        : await api.POST("/api/v1/pastoral/people", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useArchivePerson() {
  const invalidate = useInvalidatePastoral();
  return useMutation({
    mutationFn: async (personId: string): Promise<Person> => {
      const { data, error } = await api.POST("/api/v1/pastoral/people/{person_id}/archive", {
        params: { path: { person_id: personId } },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useSaveSpecialDate(specialDateId?: string) {
  const invalidate = useInvalidatePastoral();
  return useMutation({
    mutationFn: async (body: SpecialDateBody): Promise<SpecialDate> => {
      const { data, error } = specialDateId
        ? await api.PUT("/api/v1/pastoral/special-dates/{special_date_id}", {
            params: { path: { special_date_id: specialDateId } },
            body,
          })
        : await api.POST("/api/v1/pastoral/special-dates", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useArchiveSpecialDate() {
  const invalidate = useInvalidatePastoral();
  return useMutation({
    mutationFn: async (specialDateId: string): Promise<SpecialDate> => {
      const { data, error } = await api.POST(
        "/api/v1/pastoral/special-dates/{special_date_id}/archive",
        { params: { path: { special_date_id: specialDateId } } },
      );
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
